/* Приём моделей поставщика (.wrl, .wrl.gz) планировщиком felix39.ru: VRML -> лёгкий .glb как у наших моделей.
 *  - единицы: метры (1 = 1 м), ось вверх Y, начало в центре основания на полу, перед модели смотрит на +Z;
 *  - части получают понятные имена (столешница, боковина, фасад, ручка, каркас, опоры...) и слоты материалов
 *    (mat_top, mat_body, mat_front, mat_edge, mat_metal, mat_fabric) как у наших моделей;
 *  - линии контура, служебные данные CAD, скрипты и анимации в модель не попадают;
 *  - одинаковые детали одного вида объединяются, тяжёлые сетки упрощаются (кластеризация вершин);
 *  - текстуры не вшиваются: в отчёте список имён картинок, которые просит модель.
 * Требует wrl_parse.js (window.WRL / require). Без внешних библиотек.
 *   const r = WRLIMP.convert(text, {fileName, maxTris});  // -> {glb:Uint8Array, meta:{...}}
 */
(function (root) {
  'use strict';
  const WRL = root.WRL || (typeof require !== 'undefined' ? require('./wrl_parse.js') : null);
  const PLACEHOLDER = [0.35, 0.56, 0.88];            // цвет-заглушка поставщика под текстурой
  const LABEL = { top: 'Столешница', side: 'Боковина', modesty: 'Царга (задняя панель)', front: 'Фасад', handle: 'Ручка', frame: 'Металлокаркас',
    feet: 'Опоры (подпятники, колёса)', grommet: 'Заглушка кабель-канала', hardware: 'Крепёж', drawer: 'Короб ящика', body: 'Корпус', plastic: 'Пластик (колёса, опоры)', fabric: 'Обивка', other: 'Деталь' };
  const SLOT = { top: 'mat_top', side: 'mat_body', modesty: 'mat_front', front: 'mat_front', handle: 'mat_metal', frame: 'mat_metal', feet: '', grommet: '', hardware: '',
    drawer: '', body: 'mat_body', plastic: '', fabric: 'mat_fabric', other: '' };

  /* ---------- 1. формы -> треугольники в координатах сцены ---------- */
  function shapeToMesh(s) {
    const g = s.geom, pts = g.coord && g.coord.f && g.coord.f.point || [], ci = g.coordIndex || [];
    const tc = g.texCoord && g.texCoord.f && g.texCoord.f.point || null, tci = g.texCoordIndex && g.texCoordIndex.length ? g.texCoordIndex : null;
    const M = s.M, det = M[0] * (M[5] * M[10] - M[6] * M[9]) - M[1] * (M[4] * M[10] - M[6] * M[8]) + M[2] * (M[4] * M[9] - M[5] * M[8]);
    const flip = (g.ccw === false) !== (det < 0);
    const P = [], U = [], idx = [];
    const nv = pts.length / 3;
    for (let k = 0; k < nv; k++) { const x = pts[k * 3], y = pts[k * 3 + 1], z = pts[k * 3 + 2];
      P.push(M[0] * x + M[1] * y + M[2] * z + M[3], M[4] * x + M[5] * y + M[6] * z + M[7], M[8] * x + M[9] * y + M[10] * z + M[11]); }
    // вершины «угол грани» (у VRML своя индексация для UV), собираем уникальные пары (позиция, uv)
    const key = new Map(); const pos = [], uv = [];
    const vert = (pi, ti) => { const k = pi + ':' + (tc ? ti : -1); let v = key.get(k);
      if (v === undefined) { v = pos.length / 3; key.set(k, v); pos.push(P[pi * 3], P[pi * 3 + 1], P[pi * 3 + 2]); if (tc) uv.push(tc[ti * 2] || 0, 1 - (tc[ti * 2 + 1] || 0)); } return v; };
    let poly = [], polyT = [];
    const flush = () => {
      for (let i = 1; i + 1 < poly.length; i++) {             // веер (грани CAD выпуклые)
        const a = vert(poly[0], polyT[0]), b = vert(poly[i], polyT[i]), c = vert(poly[i + 1], polyT[i + 1]);
        if (a === b || b === c || a === c) continue;
        if (flip) idx.push(a, c, b); else idx.push(a, b, c);
      }
      poly = []; polyT = [];
    };
    for (let i = 0; i < ci.length; i++) {
      const v = ci[i];
      if (v < 0) { flush(); continue; }
      if (v >= nv) throw new Error('повреждён список граней (номер вершины вне списка)');
      poly.push(v); polyT.push(tci ? tci[i] : v);
    }
    flush();
    return { pos, uv: tc ? uv : null, idx, src: s };
  }
  /* форма в файле может содержать несколько отдельных деталей (4 подпятника, 2 заглушки): делим на связные куски */
  function splitParts(m) {
    const nv = m.pos.length / 3, parent = new Int32Array(nv); for (let i = 0; i < nv; i++) parent[i] = i;
    const find = (a) => { while (parent[a] !== a) { parent[a] = parent[parent[a]]; a = parent[a]; } return a; };
    const unite = (a, b) => { a = find(a); b = find(b); if (a !== b) parent[a] = b; };
    const weld = new Map();                                   // вершины в одной точке (с точностью 0,1 мм) считаются одной
    for (let i = 0; i < nv; i++) { const k = Math.round(m.pos[i * 3] * 1e4) + ',' + Math.round(m.pos[i * 3 + 1] * 1e4) + ',' + Math.round(m.pos[i * 3 + 2] * 1e4);
      const w = weld.get(k); if (w === undefined) weld.set(k, i); else unite(i, w); }
    for (let t = 0; t < m.idx.length; t += 3) { unite(m.idx[t], m.idx[t + 1]); unite(m.idx[t + 1], m.idx[t + 2]); }
    const groups = new Map();
    for (let t = 0; t < m.idx.length; t += 3) { const r = find(m.idx[t]); let g = groups.get(r); if (!g) groups.set(r, g = []); g.push(t); }
    if (groups.size <= 1 || groups.size > 400) return [m];   // очень дробные сетки (мягкая мебель) не делим
    const out = [];
    for (const tris of groups.values()) {
      const map = new Map(), pos = [], uv = m.uv ? [] : null, idx = [];
      for (const t of tris) for (let k = 0; k < 3; k++) { const v = m.idx[t + k]; let n = map.get(v);
        if (n === undefined) { n = pos.length / 3; map.set(v, n); pos.push(m.pos[v * 3], m.pos[v * 3 + 1], m.pos[v * 3 + 2]); if (uv) uv.push(m.uv[v * 2], m.uv[v * 2 + 1]); } idx.push(n); }
      out.push({ pos, uv, idx, src: m.src });
    }
    return out;
  }
  function bbox(pos) { const b = [Infinity, Infinity, Infinity, -Infinity, -Infinity, -Infinity];
    for (let i = 0; i < pos.length; i += 3) for (let a = 0; a < 3; a++) { const v = pos[i + a]; if (v < b[a]) b[a] = v; if (v > b[a + 3]) b[a + 3] = v; } return b; }

  /* ---------- 2. ориентация: перед -> +Z ---------- */
  function rotY(meshes, quarter) {            // поворот на quarter × 90° вокруг вертикали
    const q = ((quarter % 4) + 4) % 4; if (!q) return;
    for (const m of meshes) for (let i = 0; i < m.pos.length; i += 3) { const x = m.pos[i], z = m.pos[i + 2];
      if (q === 1) { m.pos[i] = z; m.pos[i + 2] = -x; } else if (q === 2) { m.pos[i] = -x; m.pos[i + 2] = -z; } else { m.pos[i] = -z; m.pos[i + 2] = x; } }
  }
  const isPlaceholder = (m) => Math.abs(m.src.mat.diffuse[0] - PLACEHOLDER[0]) < 0.02 && Math.abs(m.src.mat.diffuse[1] - PLACEHOLDER[1]) < 0.02 && Math.abs(m.src.mat.diffuse[2] - PLACEHOLDER[2]) < 0.02;
  const isWood = (m) => !!m.src.tex || isPlaceholder(m);
  function guessFront(meshes, B) {
    const W = B[3] - B[0], H = B[4] - B[1], D = B[5] - B[2], cx = (B[0] + B[3]) / 2, cz = (B[2] + B[5]) / 2;
    const votes = { '+x': 0, '-x': 0, '+z': 0, '-z': 0 }, back = { '+x': 0, '-x': 0, '+z': 0, '-z': 0 }; const why = [];
    for (const m of meshes) {
      const b = m.bb, sx = b[3] - b[0], sy = b[4] - b[1], sz = b[5] - b[2], mx = (b[0] + b[3]) / 2, mz = (b[2] + b[5]) / 2;
      // фасады ящиков: тонкие вертикальные панели под текстурой, не во всю высоту
      if (isWood(m) && sy > 0.08 && sy < H * 0.6) {
        if (sx < 0.03 && sz > 0.15 && Math.abs(mx - cx) > W * 0.3) { votes[mx > cx ? '+x' : '-x'] += 2; why.push('фасад'); }
        if (sz < 0.03 && sx > 0.15 && Math.abs(mz - cz) > D * 0.3) { votes[mz > cz ? '+z' : '-z'] += 2; why.push('фасад'); }
      }
      // царга стола: длинная тонкая панель у одного края -> это зад
      if (isWood(m) && sy > 0.15 && sy < H * 0.75 && b[1] > B[1] + 0.05) {
        if (sz < 0.03 && sx > W * 0.6 && Math.abs(mz - cz) > D * 0.15) { back[mz > cz ? '-z' : '+z'] += 3; }
        if (sx < 0.03 && sz > D * 0.6 && Math.abs(mx - cx) > W * 0.15 && W > D * 1.3) { back[mx > cx ? '-x' : '+x'] += 3; }
      }
    }
    // царга стола (зад) учитывается, только если фасадов ящиков нет: у тумбы фасады похожи на царгу
    if (Object.values(votes).reduce((a, b) => a + b, 0) < 4 && Object.values(back).some((v) => v > 0)) { for (const k in back) votes[k] += back[k]; why.push('царга'); }
    let best = null, bv = 0; for (const k in votes) if (votes[k] > bv) { bv = votes[k]; best = k; }
    // сколько четвертей повернуть, чтобы перед оказался на +Z
    const q = { '+z': 0, '-x': 1, '-z': 2, '+x': 3 }[best || '+z'];
    return { quarter: q, side: best, sure: bv >= 4, why: [...new Set(why)] };
  }

  /* ---------- 3. роли частей ---------- */
  function classify(m, B, i) {
    const b = m.bb, W = B[3] - B[0], H = B[4] - B[1], D = B[5] - B[2];
    const sx = b[3] - b[0], sy = b[4] - b[1], sz = b[5] - b[2], mx = (b[0] + b[3]) / 2, mz = (b[2] + b[5]) / 2;
    const d = m.src.mat.diffuse, dark = d[0] + d[1] + d[2] < 0.3, grey = !m.src.tex && !isPlaceholder(m) && Math.abs(d[0] - d[1]) < 0.05 && Math.abs(d[1] - d[2]) < 0.05 && !dark;
    const colored = !m.src.tex && !isPlaceholder(m) && !dark && !grey;
    if (isWood(m)) {
      if (sy <= 0.06 && b[4] >= B[4] - 0.006 && sx * sz >= W * D * 0.3) return 'top';
      if (sx <= 0.04 && sy >= H * 0.55 && sz >= D * 0.4) return 'side';
      if (sz <= 0.04 && sy >= 0.08 && sx >= 0.15) return mz > 0 ? 'front' : 'modesty';
      return 'body';
    }
    if (colored) return 'fabric';
    if (grey || dark) {
      const big = Math.max(sx, sy, sz);
      if (b[1] <= B[1] + 0.02 && sy < 0.06 && big < 0.12) return 'feet';
      if (big < 0.12 && b[4] >= B[4] - 0.004 && b[1] >= B[4] - 0.06) return 'grommet';   // выходит на поверхность столешницы
      if (big < 0.2 && b[1] > B[1] + 0.05 && b[5] >= B[5] - 0.04) return 'handle';   // ручка на передней грани
      if (big < 0.12 && b[1] > B[1] + 0.05) return 'hardware';
    }
    if (dark) return 'plastic';
    if (grey) {
      if (/\//.test(m.src.path || '')) return 'drawer';   // внутри подсборки ящика/двери (в файле у неё своя анимация)
      if (sy >= 0.06 && sx > 0.2 && sz > 0.2 && sy < 0.2 && b[1] > B[1] + 0.03) return 'drawer';
      return 'frame';
    }
    return 'other';
  }

  /* ---------- 4. объединение и упрощение ---------- */
  function merge(list) {
    const pos = [], uv = [], idx = []; let hasUV = list.every((m) => m.uv);
    for (const m of list) { const o = pos.length / 3; for (const v of m.pos) pos.push(v); if (hasUV) for (const v of m.uv) uv.push(v); for (const v of m.idx) idx.push(v + o); }
    return { pos, uv: hasUV ? uv : null, idx };
  }
  // упрощение кластеризацией вершин по сетке: вершины в одной ячейке сливаются в среднюю точку
  function cluster(m, cell) {
    const map = new Map(), rep = [], cnt = [], rmap = new Int32Array(m.pos.length / 3), ruv = [];
    for (let i = 0; i < m.pos.length / 3; i++) {
      const k = Math.floor(m.pos[i * 3] / cell) + ',' + Math.floor(m.pos[i * 3 + 1] / cell) + ',' + Math.floor(m.pos[i * 3 + 2] / cell);
      let r = map.get(k); if (r === undefined) { r = cnt.length; map.set(k, r); rep.push(0, 0, 0); cnt.push(0); if (m.uv) ruv.push(0, 0); }
      rep[r * 3] += m.pos[i * 3]; rep[r * 3 + 1] += m.pos[i * 3 + 1]; rep[r * 3 + 2] += m.pos[i * 3 + 2]; cnt[r]++;
      if (m.uv) { ruv[r * 2] += m.uv[i * 2]; ruv[r * 2 + 1] += m.uv[i * 2 + 1]; }
      rmap[i] = r;
    }
    for (let r = 0; r < cnt.length; r++) { rep[r * 3] /= cnt[r]; rep[r * 3 + 1] /= cnt[r]; rep[r * 3 + 2] /= cnt[r]; if (m.uv) { ruv[r * 2] /= cnt[r]; ruv[r * 2 + 1] /= cnt[r]; } }
    const idx = [], seen = new Set();
    for (let t = 0; t < m.idx.length; t += 3) {
      const a = rmap[m.idx[t]], b = rmap[m.idx[t + 1]], c = rmap[m.idx[t + 2]];
      if (a === b || b === c || a === c) continue;
      const s = [a, b, c].sort((x, y) => x - y).join(','); if (seen.has(s)) continue; seen.add(s);
      idx.push(a, b, c);
    }
    return { pos: rep, uv: m.uv ? ruv : null, idx };
  }
  function simplify(m, target) {
    const tris = m.idx.length / 3; if (tris <= target) return m;
    const b = bbox(m.pos), diag = Math.hypot(b[3] - b[0], b[4] - b[1], b[5] - b[2]);
    let lo = diag / 4000, hi = diag / 15, best = null;
    for (let it = 0; it < 14; it++) {                       // подбор размера ячейки под нужное число треугольников
      const mid = Math.sqrt(lo * hi), r = cluster(m, mid);
      if (r.idx.length / 3 > target) lo = mid; else { best = r; hi = mid; }
    }
    return best || cluster(m, hi);
  }
  /* нормали с учётом острых рёбер: вершина делится, если грани расходятся больше чем на crease */
  function withNormals(m, creaseDeg) {
    const cosT = Math.cos(creaseDeg * Math.PI / 180), P = m.pos, I = m.idx, nT = I.length / 3;
    const fn = new Float32Array(nT * 3);
    for (let t = 0; t < nT; t++) { const a = I[t * 3] * 3, b = I[t * 3 + 1] * 3, c = I[t * 3 + 2] * 3;
      const ux = P[b] - P[a], uy = P[b + 1] - P[a + 1], uz = P[b + 2] - P[a + 2], vx = P[c] - P[a], vy = P[c + 1] - P[a + 1], vz = P[c + 2] - P[a + 2];
      const nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx, l = Math.hypot(nx, ny, nz) || 1; fn[t * 3] = nx / l; fn[t * 3 + 1] = ny / l; fn[t * 3 + 2] = nz / l; }
    const byV = new Map(); for (let t = 0; t < nT; t++) for (let k = 0; k < 3; k++) { const v = I[t * 3 + k]; let L = byV.get(v); if (!L) byV.set(v, L = []); L.push(t); }
    const pos = [], nor = [], uv = m.uv ? [] : null, idx = new Array(I.length);
    for (const [v, L] of byV) {
      const groups = [];
      for (const t of L) { let g = groups.find((q) => fn[q.t0 * 3] * fn[t * 3] + fn[q.t0 * 3 + 1] * fn[t * 3 + 1] + fn[q.t0 * 3 + 2] * fn[t * 3 + 2] >= cosT); if (!g) groups.push(g = { t0: t, ts: [] }); g.ts.push(t); }
      for (const g of groups) {
        let nx = 0, ny = 0, nz = 0; for (const t of g.ts) { nx += fn[t * 3]; ny += fn[t * 3 + 1]; nz += fn[t * 3 + 2]; } const l = Math.hypot(nx, ny, nz) || 1;
        const ni = pos.length / 3; pos.push(P[v * 3], P[v * 3 + 1], P[v * 3 + 2]); nor.push(nx / l, ny / l, nz / l); if (uv) uv.push(m.uv[v * 2], m.uv[v * 2 + 1]);
        for (const t of g.ts) for (let k = 0; k < 3; k++) if (I[t * 3 + k] === v) idx[t * 3 + k] = ni;
      }
    }
    return { pos, nor, uv, idx };
  }

  /* ---------- 5. запись .glb (glTF 2.0) ---------- */
  function writeGLB(parts, materials, extras) {
    const bin = []; let off = 0; const views = [], acc = [];
    const push = (typed, target) => { const pad = (4 - (off % 4)) % 4; if (pad) { bin.push(new Uint8Array(pad)); off += pad; }
      const u8 = new Uint8Array(typed.buffer, typed.byteOffset, typed.byteLength); bin.push(u8);
      views.push({ buffer: 0, byteOffset: off, byteLength: u8.byteLength, target }); off += u8.byteLength; return views.length - 1; };
    const meshes = [], nodes = [];
    parts.forEach((pt, i) => {
      const p = new Float32Array(pt.pos), n = new Float32Array(pt.nor), nv = p.length / 3;
      const mn = [Infinity, Infinity, Infinity], mx = [-Infinity, -Infinity, -Infinity]; for (let k = 0; k < p.length; k++) { const a = k % 3; if (p[k] < mn[a]) mn[a] = p[k]; if (p[k] > mx[a]) mx[a] = p[k]; }
      const attrs = {};
      attrs.POSITION = acc.push({ bufferView: push(p, 34962), componentType: 5126, count: nv, type: 'VEC3', min: mn, max: mx }) - 1;
      attrs.NORMAL = acc.push({ bufferView: push(n, 34962), componentType: 5126, count: nv, type: 'VEC3' }) - 1;
      if (pt.uv) attrs.TEXCOORD_0 = acc.push({ bufferView: push(new Float32Array(pt.uv), 34962), componentType: 5126, count: nv, type: 'VEC2' }) - 1;
      const big = nv > 65535, ix = big ? new Uint32Array(pt.idx) : new Uint16Array(pt.idx);
      const ia = acc.push({ bufferView: push(ix, 34963), componentType: big ? 5125 : 5123, count: ix.length, type: 'SCALAR' }) - 1;
      meshes.push({ name: pt.name, primitives: [{ attributes: attrs, indices: ia, material: pt.material }] });
      nodes.push({ name: pt.name, mesh: i, extras: Object.assign({ role: pt.role, label: pt.label }, pt.rule || {}) });
    });
    const json = { asset: { version: '2.0', generator: 'felix39 wrl_import' }, scene: 0, scenes: [{ name: 'model', nodes: nodes.map((_, i) => i) }], nodes, meshes, materials,
      accessors: acc, bufferViews: views, buffers: [{ byteLength: off }], extras };
    let js = new TextEncoder().encode(JSON.stringify(json)); const jpad = (4 - (js.length % 4)) % 4;
    const jsonChunk = new Uint8Array(js.length + jpad); jsonChunk.set(js); jsonChunk.fill(32, js.length);
    const binPad = (4 - (off % 4)) % 4, binLen = off + binPad;
    const total = 12 + 8 + jsonChunk.length + 8 + binLen, out = new Uint8Array(total), dv = new DataView(out.buffer);
    dv.setUint32(0, 0x46546C67, true); dv.setUint32(4, 2, true); dv.setUint32(8, total, true);
    dv.setUint32(12, jsonChunk.length, true); dv.setUint32(16, 0x4E4F534A, true); out.set(jsonChunk, 20);
    let o = 20 + jsonChunk.length; dv.setUint32(o, binLen, true); dv.setUint32(o + 4, 0x004E4942, true); o += 8;
    for (const b of bin) { out.set(b, o); o += b.byteLength; }
    return out;
  }

  /* ---------- растягивание по деталям (как у наших моделей: правила fit/knots, их выполняет планировщик) ----------
   По каждой оси деталь делится на отдельные куски (кластеры). Для каждого куска правило:
   - касается обоих краёв изделия (столешница, задняя стенка, корпус) — тянется, отступы от краёв сохраняются;
   - касается одного края и мелкий, до 15% размера (боковина, опора) — едет вместе с этим краем, свой размер не меняет;
   - касается одного края и крупный (царга от верха вниз) — край на месте, другой конец пропорционально;
   - не касается краёв и крупный (фасады ящиков по высоте) — пропорционально;
   - не касается краёв и мелкий (ручки, заглушки) — свой размер, середина сдвигается пропорционально.
   Выражение [a, k]: координата = a + k × размер изделия по оси. Модель стоит по центру по X и Z, низ на полу (Y = 0). */
  function stretchRule(pt, size) {
    const P = pt.pos, I = pt.idx, nv = P.length / 3, par = new Int32Array(nv); for (let i = 0; i < nv; i++) par[i] = i;
    const f = (a) => { while (par[a] !== a) { par[a] = par[par[a]]; a = par[a]; } return a; }, u = (a, b) => { a = f(a); b = f(b); if (a !== b) par[a] = b; };
    const w = new Map(); for (let i = 0; i < nv; i++) { const k = Math.round(P[i * 3] * 1e4) + ',' + Math.round(P[i * 3 + 1] * 1e4) + ',' + Math.round(P[i * 3 + 2] * 1e4); const o = w.get(k); if (o === undefined) w.set(k, i); else u(i, o); }
    for (let t = 0; t < I.length; t += 3) { u(I[t], I[t + 1]); u(I[t + 1], I[t + 2]); }
    const comp = new Map(); for (let i = 0; i < nv; i++) { const r = f(i); let b = comp.get(r); if (!b) comp.set(r, b = [Infinity, Infinity, Infinity, -Infinity, -Infinity, -Infinity]); for (let a = 0; a < 3; a++) { const v = P[i * 3 + a]; if (v < b[a]) b[a] = v; if (v > b[a + 3]) b[a + 3] = v; } }
    const L = { x: size.w, y: size.h, z: size.d }, E0 = { x: -size.w / 2, y: 0, z: -size.d / 2 }, E1 = { x: size.w / 2, y: size.h, z: size.d / 2 }, K0 = { x: -0.5, y: 0, z: -0.5 }, K1 = { x: 0.5, y: 1, z: 0.5 };
    const r4 = (v) => Math.round(v * 1e5) / 1e5, knots = {}, fit = {};
    ['x', 'y', 'z'].forEach((ax, ai) => {
      const iv = [...comp.values()].map((b) => [b[ai], b[ai + 3]]).sort((a, b) => a[0] - b[0]), cl = [];
      for (const v of iv) { const c = cl[cl.length - 1]; if (c && v[0] <= c[1] + 1e-4) c[1] = Math.max(c[1], v[1]); else cl.push([v[0], v[1]]); }
      const l = L[ax], tol = Math.max(0.04, 0.06 * l), K = [];
      for (const [a, b] of cl) {
        const lo = a - E0[ax] < tol, hi = E1[ax] - b < tol, big = (b - a) > 0.15 * l; let ea, eb;
        if (lo && hi) { ea = [a - E0[ax], K0[ax]]; eb = [b - E1[ax], K1[ax]]; }
        else if (lo) { ea = [a - E0[ax], K0[ax]]; eb = big ? [0, b / l] : [b - E0[ax], K0[ax]]; }
        else if (hi) { eb = [b - E1[ax], K1[ax]]; ea = big ? [0, a / l] : [a - E1[ax], K1[ax]]; }
        else if (big) { ea = [0, a / l]; eb = [0, b / l]; }
        else { const c = (a + b) / 2; ea = [a - c, c / l]; eb = [b - c, c / l]; }
        K.push([r4(a), [r4(ea[0]), r4(ea[1])]]); if (b - a > 1e-5) K.push([r4(b), [r4(eb[0]), r4(eb[1])]]);
      }
      knots[ax] = K; fit[ax] = [K[0][1], K[K.length - 1][1]];
    });
    return { fit, knots };
  }

  /* UV «по метрам», как у наших моделей (1 единица = 1 м; волокно вдоль длинной стороны столешницы, на боковинах и фасадах вертикально) */
  function boxUV(m, wide) {
    const P = m.pos, N = m.nor, uv = new Array(P.length / 3 * 2);
    for (let i = 0; i < P.length / 3; i++) { const nx = Math.abs(N[i * 3]), ny = Math.abs(N[i * 3 + 1]), nz = Math.abs(N[i * 3 + 2]), x = P[i * 3], y = P[i * 3 + 1], z = P[i * 3 + 2];
      let u, v; if (ny >= nx && ny >= nz) { if (wide) { u = z; v = x; } else { u = x; v = z; } } else if (nx >= nz) { u = z; v = y; } else { u = x; v = y; }
      uv[i * 2] = u; uv[i * 2 + 1] = v; }
    return uv;
  }

  /* ---------- 6. подсказки названия и типа (только по данным, без выдумок) ---------- */
  function suggest(meta, roles, fileBase) {
    const n = (r) => roles.filter((x) => x === r).length; const H = meta.size.h;
    let type = '', why = '';
    if (n('front') >= 2 && H > 1.2) { type = 'Шкаф'; why = 'фасадов: ' + n('front') + ', высота ' + Math.round(H * 1000) + ' мм'; }
    else if (n('front') >= 2) { type = 'Тумба'; why = 'фасадов ящиков: ' + n('front'); }
    else if (n('top') >= 1 && n('side') >= 2 && H > 0.68 && H < 0.8) { type = 'Стол'; why = 'столешница на двух боковинах, высота ' + Math.round(H * 1000) + ' мм'; }
    else if (n('fabric') >= 1 && H > 0.85 && n('top') === 0) { type = ''; why = 'похоже на кресло (обивка, высота ' + Math.round(H * 1000) + ' мм), но в файле это не подтверждено'; }
    const legs = n('frame') ? ' на металлокаркасе' : '';
    return { name: type ? (type + (type === 'Стол' ? legs : '') + ' ' + fileBase).trim() : '', type, why };
  }

  /* ---------- главная функция ---------- */
  function convert(text, opt) {
    opt = opt || {}; const fileName = String(opt.fileName || 'model.wrl'); const maxTris = opt.maxTris || 20000;
    const r = WRL.parse(text, opt.limits);
    let meshes = [].concat(...r.shapes.map(shapeToMesh).filter((m) => m.idx.length).map(splitParts));
    if (!meshes.length) throw new Error('в файле нет объёмной геометрии (только линии или пусто)');
    let trisBefore = 0, vertsBefore = 0; for (const s of r.shapes) { const ci = s.geom.coordIndex || []; let run = 0; for (const x of ci) { if (x < 0) { if (run > 2) trisBefore += run - 2; run = 0; } else run++; } if (run > 2) trisBefore += run - 2; vertsBefore += (s.geom.coord && s.geom.coord.f.point || []).length / 3; }
    // единицы: метры или миллиметры
    for (const m of meshes) m.bb = bbox(m.pos);
    let B = bbox([].concat(...meshes.map((m) => [m.bb[0], m.bb[1], m.bb[2], m.bb[3], m.bb[4], m.bb[5]])));
    let unit = 'м'; const big = Math.max(B[3] - B[0], B[4] - B[1], B[5] - B[2]);
    if (big > 20) { unit = 'мм'; for (const m of meshes) for (let i = 0; i < m.pos.length; i++) m.pos[i] *= 0.001; }
    else if (big > 2.5 && big <= 20) unit = 'м (крупный предмет)';
    for (const m of meshes) m.bb = bbox(m.pos);
    B = bbox([].concat(...meshes.map((m) => m.bb)));
    // ориентация
    const fr = guessFront(meshes, B); const q = opt.quarter !== undefined ? opt.quarter : fr.quarter;
    rotY(meshes, q);
    for (const m of meshes) m.bb = bbox(m.pos);
    B = bbox([].concat(...meshes.map((m) => m.bb)));
    const cx = (B[0] + B[3]) / 2, cz = (B[2] + B[5]) / 2, y0 = B[1];
    for (const m of meshes) for (let i = 0; i < m.pos.length; i += 3) { m.pos[i] -= cx; m.pos[i + 1] -= y0; m.pos[i + 2] -= cz; }
    for (const m of meshes) m.bb = bbox(m.pos);
    B = bbox([].concat(...meshes.map((m) => m.bb)));
    const size = { w: +(B[3] - B[0]).toFixed(4), h: +(B[4] - B[1]).toFixed(4), d: +(B[5] - B[2]).toFixed(4) };
    // роли и группы для объединения
    const groups = new Map(); const roles = [];
    meshes.forEach((m, i) => {
      const role = classify(m, B, i); roles.push(role);
      let key = role; if (role === 'side') key = role + ((m.bb[0] + m.bb[3]) / 2 < 0 ? '_L' : '_R');
      if (!groups.has(key)) groups.set(key, []); groups.get(key).push(m);
    });
    // материалы
    const texNames = [...new Set(meshes.filter((m) => m.src.tex).map((m) => m.src.tex))];
    const texBase = (u) => String(u).split(/[\\/]/).pop();
    const matIndex = new Map(), materials = [];
    const matFor = (role, m) => {
      const slot = SLOT[role] || ''; const name = slot || (role === 'plastic' || (role !== 'drawer' && m.src.mat.diffuse.reduce((a, b) => a + b, 0) < 0.3) ? 'plastic_black' : (role === 'drawer' || role === 'feet' || role === 'grommet' || role === 'hardware') ? 'plastic_grey' : 'other_' + m.src.mat.diffuse.map((v) => Math.round(v * 255).toString(16).padStart(2, '0')).join(''));
      if (matIndex.has(name)) return matIndex.get(name);
      const d = m.src.mat.diffuse; const neutral = m.src.tex || isPlaceholder(m);
      const col = neutral ? [0.78, 0.74, 0.68, 1] : name === 'plastic_black' ? [0.02, 0.02, 0.02, 1] : name === 'plastic_grey' ? [0.58, 0.6, 0.63, 1] : [d[0], d[1], d[2], 1 - (m.src.mat.transparency || 0)];
      const mat = { name, doubleSided: true, pbrMetallicRoughness: { baseColorFactor: col, metallicFactor: slot === 'mat_metal' ? 0.6 : 0, roughnessFactor: slot === 'mat_metal' ? 0.35 : 0.6 },
        extras: { slot: slot.replace('mat_', ''), texture: m.src.tex ? texBase(m.src.tex) : '', texture_missing: !!m.src.tex } };
      matIndex.set(name, materials.length); materials.push(mat); return materials.length - 1;
    };
    // части: объединение, упрощение, нормали
    const parts = []; let trisAfter = 0;
    const totalTris = meshes.reduce((s, m) => s + m.idx.length / 3, 0);
    const area = (mm) => { let a = 0; const P = mm.pos, I = mm.idx; for (let t = 0; t < I.length; t += 3) { const i = I[t] * 3, j = I[t + 1] * 3, k = I[t + 2] * 3;
      const ux = P[j] - P[i], uy = P[j + 1] - P[i + 1], uz = P[j + 2] - P[i + 2], vx = P[k] - P[i], vy = P[k + 1] - P[i + 1], vz = P[k + 2] - P[i + 2];
      a += Math.hypot(uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx) / 2; } return a; };
    // бюджет треугольников делится пополам: по площади (крупные видимые поверхности) и по исходной детальности
    const totalArea = meshes.reduce((s, m) => s + area(m), 0) || 1;
    for (const [key, list] of groups) {
      const role = key.replace(/_[LR]$/, ''); const byMat = new Map();
      for (const m of list) { const mi = matFor(role, m); if (!byMat.has(mi)) byMat.set(mi, []); byMat.get(mi).push(m); }
      let n = 0;
      for (const [mi, ml] of byMat) {
        let mm = merge(ml); if (!(ml.some((m) => m.src.tex))) mm.uv = null;   // UV нужны только там, где есть текстура
        const share = 0.5 * (mm.idx.length / 3) / totalTris + 0.5 * area(mm) / totalArea; const target = Math.max(200, Math.min(mm.idx.length / 3, Math.floor(maxTris * share)));
        if (totalTris > maxTris) mm = simplify(mm, target);
        const wn = withNormals(mm, 40); trisAfter += wn.idx.length / 3;
        if (!wn.uv && SLOT[role] && SLOT[role] !== 'mat_metal') wn.uv = boxUV(wn, size.w >= size.d);   // чтобы на деталь ложился декор ЛДСП
        const name = key + (byMat.size > 1 ? '_' + (++n) : '');
        parts.push(Object.assign(wn, { name, role, label: LABEL[role] + (key.endsWith('_L') ? ' левая' : key.endsWith('_R') ? ' правая' : ''), material: mi }));
      }
    }
    for (const pt of parts) pt.rule = stretchRule(pt, size);
    const fileBase = fileName.replace(/\.gz$/i, '').replace(/\.wrl$/i, '');
    const sug = suggest({ size }, roles, fileBase);
    const meta = {
      source: { file: fileName, unit, shapes: r.shapes.length, verts: vertsBefore, tris: trisBefore },
      size, front: { side: fr.side, quarter: q, sure: fr.sure, by: fr.why },
      parts: parts.map((p) => ({ node: p.name, label: p.label, role: p.role, slot: materials[p.material].extras.slot, tris: p.idx.length / 3 })),
      textures: texNames.map((t) => ({ path: t, file: texBase(t), found: false })),
      tris: trisAfter, simplified: totalTris > maxTris,
      cad: { lines_dropped: r.info.lineSets, connection_points: r.info.connection.points, connection_places: r.info.connection.places, up: r.info.connection.upVec,
        scripts_skipped: r.info.scripts, routes_skipped: r.info.routes, animations: r.info.interpolators, sensors: r.info.sensors, inlines_skipped: r.info.inlines },
      suggest: sug, grain: 'along', stretch: 'parts',
    };
    const glb = writeGLB(parts, materials, { source: 'wrl', file: fileBase, size, textures: meta.textures.map((t) => t.file) });
    meta.glb_bytes = glb.byteLength;
    return { glb, meta };
  }

  /* ---------- распаковка gzip с лимитом (браузер: DecompressionStream; Node: zlib) ---------- */
  async function gunzipLimited(u8, maxOut) {
    if (!(u8[0] === 0x1f && u8[1] === 0x8b)) return u8;
    if (typeof DecompressionStream === 'undefined') {
      if (typeof require !== 'undefined') { const z = require('zlib'); try { return new Uint8Array(z.gunzipSync(Buffer.from(u8), { maxOutputLength: maxOut })); } catch (e) { throw new Error(/maxOutputLength|buffer/i.test(e.message) ? 'после распаковки файл больше ' + Math.round(maxOut / 1048576) + ' МБ: похоже на ошибку или «бомбу»' : 'сжатый файл .gz повреждён или обрезан'); } }
      throw new Error('браузер не умеет распаковывать gzip: обновите браузер');
    }
    const ds = new Blob([u8]).stream().pipeThrough(new DecompressionStream('gzip')); const rd = ds.getReader(); const chunks = []; let tot = 0;
    for (;;) { let x; try { x = await rd.read(); } catch (_) { throw new Error('сжатый файл .gz повреждён или обрезан'); } const { done, value } = x; if (done) break; tot += value.byteLength; if (tot > maxOut) { try { rd.cancel(); } catch (_) {} throw new Error('после распаковки файл больше ' + Math.round(maxOut / 1048576) + ' МБ: похоже на ошибку или «бомбу»'); } chunks.push(value); }
    const out = new Uint8Array(tot); let o = 0; for (const c of chunks) { out.set(c, o); o += c.byteLength; } return out;
  }
  function decodeText(u8) { return new TextDecoder('utf-8').decode(u8); }

  const WRLIMP = { convert, gunzipLimited, decodeText, LABEL, SLOT };
  if (typeof module !== 'undefined' && module.exports) module.exports = WRLIMP; else root.WRLIMP = WRLIMP;
})(typeof self !== 'undefined' ? self : this);
