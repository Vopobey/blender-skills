/* Разбор VRML 2.0 (.wrl) моделей поставщика для планировщика felix39.ru.
 * Безопасно: скрипты (Script, vrmlscript) НЕ выполняются, ROUTE и Inline (внешние файлы) пропускаются,
 * ничего не скачивается. Берётся только геометрия IndexedFaceSet, материалы, текстуры (по имени файла),
 * трансформации, а также (для отчёта) интерполяторы движения ящиков/дверей и служебные данные CAD.
 * Работает и в браузере, и в Node (для проверки). Без внешних библиотек.
 *   const r = WRL.parse(text, {maxNodes, maxNumbers});   // -> {shapes:[...], info:{...}}
 */
(function (root) {
  'use strict';
  const LIMITS = { maxTokens: 30e6, maxNodes: 200000, maxDepth: 200 };

  /* ---------- токенизатор: слова, числа, строки, скобки; запятые и комментарии пропускаются ---------- */
  function tokenize(src, lim) {
    const T = []; const n = src.length; let i = 0;
    const isWS = (c) => c === 32 || c === 9 || c === 10 || c === 13 || c === 44;   // пробелы и запятая
    while (i < n) {
      const c = src.charCodeAt(i);
      if (isWS(c)) { i++; continue; }
      if (c === 35) { while (i < n && src.charCodeAt(i) !== 10) i++; continue; }      // # комментарий
      if (c === 123 || c === 125 || c === 91 || c === 93) { T.push(src[i]); i++; continue; }   // { } [ ]
      if (c === 34) {                                                                 // "строка"
        let j = i + 1, s = '';
        while (j < n && src.charCodeAt(j) !== 34) { if (src.charCodeAt(j) === 92 && j + 1 < n) j++; s += src[j]; j++; if (s.length > 100000) throw new Error('слишком длинная строка'); }
        T.push({ s }); i = j + 1; continue;
      }
      let j = i; while (j < n) { const d = src.charCodeAt(j); if (isWS(d) || d === 123 || d === 125 || d === 91 || d === 93 || d === 34 || d === 35) break; j++; }
      T.push(src.slice(i, j)); i = j;
      if (T.length > lim.maxTokens) throw new Error('файл слишком большой для разбора');
    }
    return T;
  }
  const isNum = (t) => typeof t === 'string' && /^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$/.test(t);
  const isWord = (t) => typeof t === 'string' && /^[A-Za-z_$][A-Za-z0-9_$.\-]*$/.test(t);

  /* ---------- разбор узлов ---------- */
  function parse(text, opt) {
    const lim = Object.assign({}, LIMITS, opt || {});
    const head = String(text).slice(0, 64);
    if (!/^#VRML V2\.0 utf8/.test(head)) throw new Error(/^#VRML V1/.test(head) ? 'старый формат VRML 1.0 не поддерживается' : 'это не файл VRML 2.0 (нет строки «#VRML V2.0 utf8» в начале)');
    const T = tokenize(text, lim); let p = 0; let nodes = 0;
    const DEFS = Object.create(null); const PROTOS = Object.create(null);
    const info = { protos: [], scripts: 0, routes: 0, inlines: 0, interpolators: {}, sensors: {}, lineSets: 0, pointSets: 0, connection: { places: 0, points: 0, upVec: null }, textures: [] };
    const peek = (k) => T[p + (k || 0)]; const next = () => T[p++];
    const expect = (v) => { const t = next(); if (t !== v) throw new Error('ошибка структуры файла около элемента ' + p + ': ждали «' + v + '»'); };
    function skipBlock(open, close) { let d = 0; do { const t = next(); if (t === undefined) throw new Error('файл оборван'); if (t === open) d++; else if (t === close) d--; } while (d > 0); }

    function parseProto() {   // PROTO имя [ интерфейс ] { тело }: запоминаем имя и поля, которые тело выводит через IS
      const name = next(); const isF = new Set();
      if (peek() !== '[') throw new Error('ошибка в PROTO ' + name); skipBlock('[', ']');
      if (peek() !== '{') throw new Error('ошибка в PROTO ' + name);
      const start = p; skipBlock('{', '}');
      for (let k = start; k < p; k++) if (T[k] === 'IS' && isWord(T[k + 1])) isF.add(T[k + 1]);
      PROTOS[name] = { isFields: isF }; info.protos.push(name);
    }
    function parseValue(depth) {
      const t = peek();
      if (t === '[') {
        next(); const arr = [];
        while (peek() !== ']') {
          if (peek() === undefined) throw new Error('файл оборван');
          const u = peek();
          if (u === 'DEF' || u === 'USE' || (isWord(u) && peek(1) === '{')) arr.push(parseNode(depth + 1));
          else if (isNum(u)) arr.push(+next());
          else if (u && u.s !== undefined) arr.push(next().s);
          else arr.push(next());
        }
        next(); return arr;
      }
      if (t === 'DEF' || t === 'USE' || t === 'NULL' || (isWord(t) && peek(1) === '{')) { if (t === 'NULL') { next(); return null; } return parseNode(depth + 1); }
      const vals = [];
      while (peek() !== undefined) {
        const u = peek();
        if (isNum(u)) vals.push(+next());
        else if (u && u.s !== undefined) vals.push(next().s);
        else if (u === 'TRUE' || u === 'FALSE') vals.push(next() === 'TRUE');
        else break;
      }
      return vals.length === 1 ? vals[0] : vals;
    }
    function parseNode(depth) {
      if (depth > lim.maxDepth) throw new Error('слишком глубокая вложенность');
      let t = next(), def = null;
      if (t === 'USE') { const n = next(); return DEFS[n] || null; }
      if (t === 'DEF') { def = next(); t = next(); }
      if (++nodes > lim.maxNodes) throw new Error('слишком много узлов');
      const node = { type: t, f: Object.create(null) };
      if (def) { node.def = def; DEFS[def] = node; }
      if (t === 'Script') { info.scripts++; expect('{'); p--; skipBlock('{', '}'); node.skipped = true; return node; }   // скрипт не разбираем и не выполняем
      expect('{');
      while (peek() !== '}') {
        const k = peek(); if (k === undefined) throw new Error('файл оборван');
        if (k === 'ROUTE') { next(); next(); next(); next(); info.routes++; continue; }
        if (k === 'PROTO') { next(); parseProto(); continue; }
        if (k === 'EXTERNPROTO') { next(); next(); skipBlock('[', ']'); parseValue(depth); continue; }
        if (k === 'eventIn' || k === 'eventOut' || k === 'field' || k === 'exposedField') { next(); next(); next(); if (k === 'field' || k === 'exposedField') parseValue(depth); continue; }
        const name = next();
        if (peek() === 'IS') { next(); next(); continue; }
        node.f[name] = parseValue(depth);
      }
      next();
      const ty = node.type;
      if (/Interpolator$/.test(ty)) info.interpolators[ty] = (info.interpolators[ty] || 0) + 1;
      if (/Sensor$/.test(ty)) info.sensors[ty] = (info.sensors[ty] || 0) + 1;
      if (ty === 'IndexedLineSet') info.lineSets++;
      if (ty === 'PointSet') info.pointSets++;
      if (ty === 'Inline') info.inlines++;
      if (ty === 'ImageTexture') { const u = [].concat(node.f.url || []).filter((x) => typeof x === 'string'); if (u.length) info.textures.push(u[0]); }
      return node;
    }
    const top = [];
    if (T[0] === undefined) throw new Error('файл пустой');
    while (p < T.length) {
      const t = peek();
      if (t === 'PROTO') { next(); parseProto(); continue; }
      if (t === 'EXTERNPROTO') { next(); next(); skipBlock('[', ']'); parseValue(0); continue; }
      if (t === 'ROUTE') { next(); next(); next(); next(); info.routes++; continue; }
      if (t === 'DEF' || t === 'USE' || isWord(t)) { top.push(parseNode(0)); continue; }
      throw new Error('непонятный фрагмент файла около элемента ' + p);
    }
    return collect(top, PROTOS, info);
  }

  /* ---------- обход сцены: трансформации, формы, материалы ---------- */
  function mIdent() { return [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]; }
  function mMul(a, b) { const r = new Array(16); for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) { let s = 0; for (let k = 0; k < 4; k++) s += a[i * 4 + k] * b[k * 4 + j]; r[i * 4 + j] = s; } return r; }
  function mT(x, y, z) { const m = mIdent(); m[3] = x; m[7] = y; m[11] = z; return m; }
  function mS(x, y, z) { const m = mIdent(); m[0] = x; m[5] = y; m[10] = z; return m; }
  function mR(ax, ay, az, a) { const l = Math.hypot(ax, ay, az) || 1; const x = ax / l, y = ay / l, z = az / l, c = Math.cos(a), s = Math.sin(a), t = 1 - c;
    return [t * x * x + c, t * x * y - s * z, t * x * z + s * y, 0, t * x * y + s * z, t * y * y + c, t * y * z - s * x, 0, t * x * z - s * y, t * y * z + s * x, t * z * z + c, 0, 0, 0, 0, 1]; }
  const v3 = (v, d) => (Array.isArray(v) && v.length >= 3 ? v.slice(0, 3).map(Number) : d);
  function transformOf(f) {
    const tr = v3(f.translation, [0, 0, 0]), ce = v3(f.center, [0, 0, 0]), sc = v3(f.scale, [1, 1, 1]);
    const ro = Array.isArray(f.rotation) && f.rotation.length >= 4 ? f.rotation.map(Number) : [0, 0, 1, 0];
    const so = Array.isArray(f.scaleOrientation) && f.scaleOrientation.length >= 4 ? f.scaleOrientation.map(Number) : [0, 0, 1, 0];
    // M = T * C * R * SR * S * -SR * -C (спецификация VRML 97)
    let m = mT(tr[0], tr[1], tr[2]); m = mMul(m, mT(ce[0], ce[1], ce[2])); m = mMul(m, mR(ro[0], ro[1], ro[2], ro[3]));
    m = mMul(m, mR(so[0], so[1], so[2], so[3])); m = mMul(m, mS(sc[0], sc[1], sc[2])); m = mMul(m, mR(so[0], so[1], so[2], -so[3])); m = mMul(m, mT(-ce[0], -ce[1], -ce[2]));
    return m;
  }
  function collect(top, PROTOS, info) {
    const shapes = [];
    const walk = (node, M, path) => {
      if (!node || node.skipped) return;
      const ty = node.type, f = node.f;
      if (ty === 'Transform') { const M2 = mMul(M, transformOf(f)); for (const c of [].concat(f.children || [])) walk(c, M2, path.concat(node.def || '')); return; }
      if (ty === 'Group' || ty === 'Collision' || ty === 'Anchor' || ty === 'Billboard') { for (const c of [].concat(f.children || [])) walk(c, M, path.concat(node.def || '')); return; }
      if (ty === 'Switch') { const ch = [].concat(f.choice || []); const w = typeof f.whichChoice === 'number' ? f.whichChoice : -1; if (w >= 0 && ch[w]) walk(ch[w], M, path); return; }
      if (ty === 'LOD') { const lv = [].concat(f.level || []); if (lv[0]) walk(lv[0], M, path); return; }
      if (ty === 'Shape') {
        const g = f.geometry; if (!g || g.type !== 'IndexedFaceSet') return;
        const ap = f.appearance && f.appearance.f || {}; const mat = ap.material && ap.material.f || {};
        const tex = ap.texture && ap.texture.type === 'ImageTexture' ? [].concat(ap.texture.f.url || []).filter((x) => typeof x === 'string')[0] || null : null;
        const tt = ap.textureTransform && ap.textureTransform.f || null;
        shapes.push({ def: node.def || '', path: path.filter(Boolean).join('/'), M, geom: g.f,
          mat: { diffuse: v3(mat.diffuseColor, [0.8, 0.8, 0.8]), transparency: typeof mat.transparency === 'number' ? mat.transparency : 0, appearanceDef: f.appearance && f.appearance.def || '' },
          tex, texTransform: tt });
        return;
      }
      if (PROTOS[ty]) { for (const k of PROTOS[ty].isFields) for (const c of [].concat(f[k] || [])) if (c && c.type) walk(c, M, path.concat(node.def || ty));
        if (f.ConnectionPlaces) info.connection.places += [].concat(f.ConnectionPlaces).length;
        if (f.ConnectionPoints) info.connection.points += [].concat(f.ConnectionPoints).length;
        if (Array.isArray(f.UpVec)) info.connection.upVec = f.UpVec;
        return; }
      // прочие узлы (интерполяторы, датчики, свет, точки обзора) геометрией не являются
    };
    for (const n of top) walk(n, mIdent(), []);
    return { shapes, info };
  }

  const WRL = { parse, tokenize, LIMITS };
  if (typeof module !== 'undefined' && module.exports) module.exports = WRL; else root.WRL = WRL;
})(typeof self !== 'undefined' ? self : this);
