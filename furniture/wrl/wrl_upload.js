/* Окно «Загрузить модели поставщика» планировщика felix39.ru (только администратор и маркетолог).
 * Принимает файлы .wrl / .wrl.gz, архивы .zip (папки архива = коллекции, можно вложенные) и картинки текстур.
 * Всё разбирается здесь, в браузере (wrl_zip.js, wrl_parse.js, wrl_import.js): на сервер уходит лёгкая модель .glb,
 * её описание, миниатюра, сжатый исходник и сжатые текстуры. Загрузка по одной модели, частями, с докачкой при обрыве.
 * Повторная загрузка того же архива: модели с тем же именем файла обновляются, неизменённые пропускаются (без дублей).
 * Текстуры ищутся по точному имени (без учёта регистра и расширения .jpg/.jpeg/.png/.bmp): рядом с моделью → в той же
 * коллекции → во всём архиве. Ненайденную можно привязать вручную («Это текстура для: …»); привязка запоминается на сервере.
 * Одна плохая модель не останавливает остальные. Скрипты из файлов не выполняются.
 *   WRLUP.open({api:'wrl_api.php', hello:{...}, base:'models.php?f=', onDone:()=>{}})
 */
(function () {
  'use strict';
  const MAX_FILE = 32 * 1048576, MAX_RAW = 96 * 1048576, MAX_MODELS = 1000, MAX_IMG = 20 * 1048576;
  const ZIP = { maxFiles: 2000, maxTotal: 500 * 1048576, maxDepth: 8, allow: /\.(wrl|wrl\.gz|gz|jpe?g|png|bmp)$/i };
  const TEX_MAX_KB = 250, TEX_SIDE = 1280;   // tiara 1000×1208 остаётся в полном размере
  const TYPES = ['', 'Стол', 'Стол руководителя', 'Стол переговорный', 'Тумба', 'Шкаф', 'Стеллаж', 'Кресло', 'Стул', 'Диван', 'Ресепшн', 'Другое'];
  const IMG_RX = /\.(jpe?g|png|bmp)$/i, MODEL_RX = /\.(wrl|wrl\.gz|gz)$/i;
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const kb = (n) => n >= 1048576 ? (n / 1048576).toFixed(1).replace('.', ',') + ' МБ' : Math.max(1, Math.round(n / 1024)) + ' КБ';
  const mm = (v) => Math.round(v * 1000);
  const stem = (n) => String(n).toLowerCase().replace(/\.[^.]*$/, '');
  const key = (n) => String(n).split(/[\\/]/).pop().toLowerCase();
  // имя модели -> id, как на сервере (wrl_api.php clean_id)
  const TR = { а: 'a', б: 'b', в: 'v', г: 'g', д: 'd', е: 'e', ё: 'e', ж: 'zh', з: 'z', и: 'i', й: 'y', к: 'k', л: 'l', м: 'm', н: 'n', о: 'o', п: 'p', р: 'r', с: 's', т: 't', у: 'u', ф: 'f', х: 'h', ц: 'c', ч: 'ch', ш: 'sh', щ: 'sch', ы: 'y', э: 'e', ю: 'yu', я: 'ya', ь: '', ъ: '' };
  const cleanId = (s) => { s = [...String(s).toLowerCase()].map((c) => TR[c] !== undefined ? TR[c] : c).join('').replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, ''); return s ? ('w_' + s).slice(0, 40) : ''; };
  let Q = [], IM = [], ARC = [], SRV = { items: [], tex: { textures: {}, bind: {} } }, OPT = null, root = null, busy = false, phase = '';

  function css() {
    if (document.getElementById('wrlu-css')) return;
    const s = document.createElement('style'); s.id = 'wrlu-css';
    s.textContent = `.wrlu-bg{position:fixed;inset:0;z-index:9000;background:rgba(22,20,15,.42);display:flex;align-items:flex-start;justify-content:center;overflow:auto;padding:24px 12px}
.wrlu{width:min(1080px,100%);background:#fff;color:#16140f;border-radius:8px;box-shadow:0 28px 60px -30px rgba(22,20,15,.45);font:14px/1.45 Montserrat,Arial,sans-serif}
.wrlu header{display:flex;align-items:center;gap:12px;padding:18px 22px;border-bottom:1px solid rgba(22,20,15,.1)}
.wrlu header h3{margin:0;font:600 20px/1.2 'Noto Serif',Georgia,serif;flex:1}
.wrlu .x{width:40px;height:40px;border:0;background:none;font-size:22px;cursor:pointer;border-radius:8px}.wrlu .x:hover{background:#f3f1ee}
.wrlu .bd{padding:16px 22px 22px}
.wrlu .drop{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;min-height:110px;border:1.5px dashed rgba(22,20,15,.28);border-radius:8px;text-align:center;padding:16px;cursor:pointer;transition:background-color .15s,border-color .15s}
.wrlu .drop:hover,.wrlu .drop.on{background:#f6f0e6;border-color:#8a6326}
.wrlu .drop b{font-size:15px}.wrlu .s{color:#5e594f;font-size:12.5px}
.wrlu .lim{margin:10px 0 0;color:#5e594f;font-size:12.5px}
.wrlu h4{margin:18px 0 6px;font-size:13px;letter-spacing:.04em;text-transform:uppercase;color:#4a4640}
.wrlu table{width:100%;border-collapse:collapse;margin:8px 0 0}
.wrlu td,.wrlu th{padding:8px;border-bottom:1px solid rgba(22,20,15,.09);vertical-align:top;text-align:left}
.wrlu th{font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:#68635b;font-weight:600}
.wrlu .st{font-weight:600}.wrlu .ok{color:#2e6a45}.wrlu .er{color:#b01c25}.wrlu .wa{color:#8a5a00}.wrlu .wt{color:#68635b}
.wrlu .f{display:grid;grid-template-columns:2fr 1.2fr 2fr 1fr;gap:6px 8px;margin-top:6px}
.wrlu .f label{display:flex;flex-direction:column;gap:2px;font-size:11.5px;color:#4a4640;font-weight:600}
.wrlu input,.wrlu select{height:32px;padding:0 8px;border:1px solid rgba(22,20,15,.18);border-radius:6px;font:inherit;font-weight:400;color:#16140f;background:#fff;min-width:0}
.wrlu input:focus,.wrlu select:focus{outline:0;border-color:#8a6326;box-shadow:0 0 0 3px rgba(138,99,38,.25)}
.wrlu .pt{margin-top:6px;font-size:12.5px;color:#4a4640}
.wrlu .btn{height:36px;padding:0 14px;border:1px solid rgba(22,20,15,.18);border-radius:8px;background:#fff;font:inherit;font-weight:500;cursor:pointer}
.wrlu .btn.sm{height:30px;padding:0 10px;font-size:12.5px}
.wrlu .btn:hover{border-color:#4a4640}.wrlu .btn.pri{background:#be1e28;border-color:#be1e28;color:#fff}.wrlu .btn:disabled{opacity:.5;cursor:default}
.wrlu .acts{display:flex;flex-wrap:wrap;align-items:center;gap:10px;margin-top:14px}
.wrlu .bar{height:4px;border-radius:2px;background:#eceae6;overflow:hidden;margin-top:6px}.wrlu .bar i{display:block;height:100%;background:#2e6a45;transition:width .2s}
.wrlu .ck{display:flex;align-items:center;gap:6px;font-weight:600;white-space:nowrap;margin-top:4px}
.wrlu .plan{display:flex;flex-wrap:wrap;gap:8px 18px;padding:10px 12px;margin-top:12px;border-radius:8px;background:#f6f4f0;font-size:13.5px}
.wrlu .plan b{font-size:15px}
.wrlu .tag{display:inline-block;padding:1px 7px;border-radius:10px;font-size:11.5px;font-weight:600;background:#eceae6;color:#4a4640;white-space:nowrap}
.wrlu .tag.add{background:#e3f0e7;color:#2e6a45}.wrlu .tag.upd{background:#fbefd9;color:#7a4f00}.wrlu .tag.skip{background:#eceae6;color:#68635b}
.wrlu .tx{display:flex;gap:10px;align-items:center;padding:8px 0;border-bottom:1px solid rgba(22,20,15,.09);flex-wrap:wrap}
.wrlu .tx img{width:44px;height:44px;object-fit:cover;border-radius:4px;border:1px solid rgba(22,20,15,.12);flex:none}
.wrlu .tx .g{flex:1;min-width:220px}
.wrlu .cf{padding:8px 10px;border-radius:8px;background:#fff6e5;border:1px solid #e9c987;margin-top:6px;width:100%}
.wrlu .prog{margin-top:10px;font-weight:600}
.wrlu details summary{cursor:pointer;color:#5e594f;font-size:12.5px;margin-top:4px}
@media (max-width:760px){.wrlu .f{grid-template-columns:1fr 1fr}.wrlu td:nth-child(3),.wrlu th:nth-child(3){display:none}}`;
    document.head.appendChild(s);
  }

  /* ---------- окно ---------- */
  async function open(opt) {
    OPT = opt; css(); Q = []; IM = []; ARC = []; phase = '';
    root = document.createElement('div'); root.className = 'wrlu-bg';
    const L = opt.hello && opt.hello.limits || {};
    root.innerHTML = `<div class="wrlu" role="dialog" aria-label="Загрузить модели поставщика"><header><h3>Модели поставщика</h3><button class="x" type="button" aria-label="Закрыть">×</button></header><div class="bd">
<label class="drop" tabindex="0"><b>Перетащите сюда архив .zip, файлы .wrl / .wrl.gz или картинки текстур</b><span class="s">или нажмите, чтобы выбрать. Папки в архиве станут коллекциями. Всё разбирается здесь, в браузере: скрипты из файлов не выполняются.</span><input type="file" multiple accept=".zip,.ZIP,.wrl,.WRL,.gz,.GZ,.jpg,.JPG,.jpeg,.png,.PNG,.bmp,.BMP" hidden></label>
<div class="lim">Лимиты хостинга: загрузка файла ${esc(L.upload_max_filesize || '?')}, запрос ${esc(L.post_max_size || '?')}, время работы PHP ${esc(L.max_execution_time || '?')} с. Модели уходят на сервер по одной, кусками по ${kb(opt.hello && opt.hello.chunk || 1048576)}, поэтому лимит хостинга на размер архива не влияет.
Свои пределы: архив до ${ZIP.maxFiles} файлов и ${kb(ZIP.maxTotal)} после распаковки, вложенность папок до ${ZIP.maxDepth}, модель до ${kb(MAX_FILE)} (текст до ${kb(MAX_RAW)}), за раз до ${MAX_MODELS} моделей. Только .zip: .rar и .7z перепакуйте в zip.</div>
<details id="wrlu-log"><summary>Журнал загрузок</summary><div class="s">загружается…</div></details><div id="wrlu-arc"></div><div id="wrlu-plan"></div><div id="wrlu-tex"></div><div id="wrlu-q"></div>
<div class="acts"><button class="btn pri" type="button" id="wrlu-go" disabled>Принять отмеченные</button><span class="s" id="wrlu-sum"></span></div><div class="prog" id="wrlu-prog"></div></div></div>`;
    document.body.appendChild(root);
    const inp = root.querySelector('input[type=file]'), drop = root.querySelector('.drop');
    root.querySelector('.x').onclick = close;
    root.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !busy) close(); });
    inp.onchange = () => { add([...inp.files]); inp.value = ''; };
    drop.ondragover = (e) => { e.preventDefault(); drop.classList.add('on'); };
    drop.ondragleave = () => drop.classList.remove('on');
    drop.ondrop = (e) => { e.preventDefault(); drop.classList.remove('on'); add([...e.dataTransfer.files]); };
    root.querySelector('#wrlu-go').onclick = uploadAll;
    root.querySelector('#wrlu-log').ontoggle = (ev) => { if (ev.target.open) journal(); };
    drop.focus();
    await refresh();
  }
  function close() { if (busy) return; root.remove(); root = null; if (OPT && OPT.onDone) OPT.onDone(); }
  async function refresh() {
    try { const r = await fetch(OPT.api + '?action=list', { credentials: 'same-origin' }); const j = await r.json(); if (j && j.ok) SRV = { items: j.items || [], tex: j.tex || { textures: {}, bind: {} } }; } catch (_) { }
    plan(); draw();
  }
  const ACT = { add: 'добавлена модель', update: 'обновлена модель', tex: 'загружена текстура', bind: 'привязана текстура', unbind: 'снята привязка' };
  async function journal() {
    const box = root && root.querySelector('#wrlu-log'); if (!box) return;
    let j = null; try { j = await (await fetch(OPT.api + '?action=log', { credentials: 'same-origin' })).json(); } catch (_) { }
    const rows = j && j.ok ? j.rows : null; const d = (t) => new Date(t * 1000).toLocaleString('ru', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' });
    box.innerHTML = '<summary>Журнал загрузок' + (rows ? ' (последние ' + rows.length + ')' : '') + '</summary>' + (!rows ? '<div class="er">Журнал не открылся</div>' : !rows.length ? '<div class="s">Пока пусто</div>' :
      `<table><thead><tr><th>Когда</th><th>Кто</th><th>Что</th></tr></thead><tbody>${rows.map((r) => `<tr><td class="s">${esc(d(r.ts))}</td><td>${esc(r.by || '')}</td><td>${esc(ACT[r.act] || r.act)}: <b>${esc(r.src || r.name || r.id || '')}</b>${r.tex || r.file ? ' → ' + esc(r.tex || r.file) : ''}${r.kb ? ' <span class="s">' + r.kb + ' КБ</span>' : ''}</td></tr>`).join('')}</tbody></table>`);
  }
  const prog = (t) => { const p = root && root.querySelector('#wrlu-prog'); if (p) p.textContent = t || ''; };

  /* ---------- приём файлов: архивы, модели, картинки ---------- */
  async function add(files) {
    if (busy) return; busy = true; sum();
    try {
      for (const f of files) {
        if (/\.zip$/i.test(f.name)) await addZip(f);
        else if (/\.(rar|7z)$/i.test(f.name)) ARC.push({ name: f.name, err: 'архивы .rar и .7z не читаются без сторонних программ: перепакуйте в .zip' });
        else if (IMG_RX.test(f.name)) addImg({ name: f.name, path: f.name, dir: '', size: f.size, get: async () => new Uint8Array(await f.arrayBuffer()), loose: true });
        else addModel({ name: f.name, path: f.name, dir: '', col: '', size: f.size, get: async () => new Uint8Array(await f.arrayBuffer()) });
      }
      draw();
      const todo = Q.filter((e) => e.st === 'wait'); let k = 0;
      for (const e of todo) { k++; prog(`Разбор: модель ${k} из ${todo.length}`); e.st = 'run'; e.msg = 'разбор…'; drawRow(e); await new Promise((r) => setTimeout(r, 0)); await prepare(e); drawRow(e); }
      prog(''); await resolveTex(); plan();
    } finally { busy = false; draw(); }
  }
  async function addZip(f) {
    const a = { name: f.name, models: 0, images: 0, skipped: [], err: '' }; ARC.push(a); prog('Читаю архив ' + f.name + '…');
    let z; try { z = await WRLZIP.open(f, ZIP); } catch (err) { a.err = err.message; return; }
    a.skipped = z.skipped; a.total = z.total; const base = f.name.replace(/\.zip$/i, '');
    for (const en of z.entries) {
      const get = (max) => z.read(en, max);
      if (IMG_RX.test(en.name)) { a.images++; addImg({ name: en.name, path: en.path, dir: en.dir, size: en.size, get, arc: f.name }); }
      else if (MODEL_RX.test(en.name)) { a.models++; addModel({ name: en.name, path: en.path, dir: en.dir, col: en.dir ? en.dir.split('/').join(' / ') : base, size: en.size, get, arc: f.name }); }
    }
  }
  function addModel(o) {
    const e = Object.assign(o, { st: 'wait', msg: 'ждёт разбора', pick: true, quarter: undefined, n: Q.length });
    if (Q.length >= MAX_MODELS) { e.st = 'er'; e.msg = 'больше ' + MAX_MODELS + ' моделей за раз: загрузите остальные следующим заходом'; e.pick = false; }
    else if (!/\.(wrl|wrl\.gz)$/i.test(o.name) && !/\.gz$/i.test(o.name)) { e.st = 'er'; e.msg = 'ошибка: не тот формат, нужен .wrl или .wrl.gz'; e.pick = false; }
    else if (o.size > MAX_RAW) { e.st = 'er'; e.msg = 'ошибка: файл больше ' + kb(MAX_RAW); e.pick = false; }
    Q.push(e);
  }
  function addImg(o) { if (o.size > MAX_IMG) { o.err = 'картинка больше ' + kb(MAX_IMG); } IM.push(o); }

  async function prepare(e) {
    try {
      let raw = await e.get(MAX_RAW);
      if (raw.byteLength > MAX_FILE) throw new Error('файл больше ' + kb(MAX_FILE));
      const gz = raw[0] === 0x1f && raw[1] === 0x8b;
      const u = await WRLIMP.gunzipLimited(raw, MAX_RAW);
      const r = WRLIMP.convert(WRLIMP.decodeText(u), { fileName: e.name, quarter: e.quarter });
      const srcSha = await sha1(u), src = gz ? raw : await gzip(raw); raw = null;
      const base = e.name.replace(/\.gz$/i, '').replace(/\.wrl$/i, '');
      // всё сразу, без пауз: окно может перерисоваться в любой момент
      e.glb = r.glb; e.rawSize = u.byteLength; e.fileSize = e.size; e.srcSha = srcSha; e.src = src;
      if (e.quarter === undefined) e.quarter = r.meta.front.quarter;
      e.form = e.form || { name: r.meta.suggest.name || '', type: r.meta.suggest.type || '', col: e.col || '', art: '', file: base, grain: 'along' };
      e.meta = r.meta;
      e.st = 'ready'; e.msg = 'готово к приёму'; e.thumb = null;
    } catch (err) { e.st = 'er'; e.msg = 'ошибка: ' + (err && err.message || err); e.pick = false; }
  }
  async function gzip(u8) {
    if (typeof CompressionStream === 'undefined') return null;
    const s = new Blob([u8]).stream().pipeThrough(new CompressionStream('gzip')); return new Uint8Array(await new Response(s).arrayBuffer());
  }

  /* ---------- id и план: добавить / обновить / пропустить ---------- */
  function plan() {
    const ready = Q.filter((e) => e.meta);
    const cnt = {}; for (const e of ready) { const b = cleanId(e.form.file); cnt[b] = (cnt[b] || 0) + 1; }
    const srv = new Map(SRV.items.map((i) => [i.id, i]));
    for (const e of ready) {
      let id = cleanId(e.form.file); if (cnt[id] > 1 && e.form.col) id = cleanId(e.form.col + '_' + e.form.file);   // одинаковые имена в разных папках
      e.id = id; const was = srv.get(id);
      if (!was) e.plan = 'add';
      else if (was.src_sha1 === e.srcSha && (was.col || '') === e.form.col && (was.name || '') === e.form.name && (was.type || '') === e.form.type && (was.art || '') === e.form.art && (was.grain || 'file') === e.form.grain) e.plan = 'skip';
      else e.plan = 'upd';
      if (e.st === 'ready' && e.planSet !== e.plan) { e.pick = e.plan !== 'skip'; e.planSet = e.plan; }
    }
  }

  /* ---------- текстуры: поиск по имени, конфликты, ручная привязка ---------- */
  const topDir = (d) => (d || '').split('/')[0];
  async function imgSha(im) { if (!im.sha) { const u = await im.get(MAX_IMG); im.sha = await sha1(u); } return im.sha; }
  function needMap() {      // имя текстуры из модели -> {name, models:[...]}
    const m = new Map(); for (const e of Q) if (e.meta) for (const t of e.meta.textures) { const k = key(t.file); if (!m.has(k)) m.set(k, { name: t.file, models: [] }); m.get(k).models.push(e); }
    return m;
  }
  async function resolveTex() {
    const need = needMap();
    for (const e of Q) if (e.meta) e.tex = {};
    for (const [k, n] of need) {
      for (const e of n.models) {
        const exact = IM.filter((i) => !i.err && key(i.name) === k), same = IM.filter((i) => !i.err && stem(i.name) === stem(k) && key(i.name) !== k);
        const pool = exact.length ? exact : same;
        const lvl = (i) => i.loose ? 3 : i.dir === e.dir ? 0 : (topDir(i.dir) === topDir(e.dir) && i.arc === e.arc) ? 1 : 2;
        let r = null;
        if (pool.length) {
          const best = Math.min(...pool.map(lvl)); const c = pool.filter((i) => lvl(i) === best);
          const shas = [...new Set(await Promise.all(c.map(imgSha)))];
          r = { img: c[0], how: ['рядом с моделью', 'в той же коллекции', 'в архиве', 'отдельным файлом'][best], conflict: shas.length > 1 ? c.slice(1) : [] };
        } else if (SRV.tex.bind[k]) { const t = SRV.tex.textures[SRV.tex.bind[k]] || {}; r = { server: SRV.tex.bind[k], how: 'уже на сервере' + ((SRV.tex.manual || {})[k] ? ' (привязана вручную: ' + t.name + ')' : t.name && key(t.name) !== k ? ' (картинка ' + t.name + ')' : '') }; }
        e.tex[k] = r;
      }
    }
  }
  const used = () => { const s = new Set(); for (const e of Q) if (e.tex) for (const r of Object.values(e.tex)) if (r && r.img) { s.add(r.img); (r.conflict || []).forEach((c) => s.add(c)); } return s; };
  function similar(a, b) {   // похожесть имён: одно содержит другое или общий кусок от 4 букв
    a = stem(a).replace(/[^a-zа-я0-9]+/g, ''); b = stem(b).replace(/[^a-zа-я0-9]+/g, ''); if (!a || !b) return 0;
    if (a.includes(b) || b.includes(a)) return 100 + Math.min(a.length, b.length);
    let best = 0; for (let i = 0; i < a.length; i++) for (let j = i + 4; j <= a.length; j++) { if (b.includes(a.slice(i, j))) best = Math.max(best, j - i); else break; }
    return best >= 4 ? best : 0;
  }

  /* ---------- сжатие текстуры: не больше 1024 px по длинной стороне, около 150–250 КБ ---------- */
  async function compress(u8) {
    let bmp; try { bmp = await createImageBitmap(new Blob([u8])); } catch (_) { throw new Error('картинка не открывается (повреждена или неизвестный формат)'); }
    if (bmp.width > 8192 || bmp.height > 8192) throw new Error('картинка больше 8192 точек');
    let sc = Math.min(1, TEX_SIDE / Math.max(bmp.width, bmp.height)), out = null, q = 0.86;
    for (let t = 0; t < 8; t++) {
      const w = Math.max(16, Math.round(bmp.width * sc)), h = Math.max(16, Math.round(bmp.height * sc));
      const c = document.createElement('canvas'); c.width = w; c.height = h; const g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, w, h); g.drawImage(bmp, 0, 0, w, h);
      const b = await new Promise((ok) => c.toBlob(ok, 'image/jpeg', q)); out = { u8: new Uint8Array(await b.arrayBuffer()), w, h, from: [bmp.width, bmp.height] };
      if (out.u8.byteLength <= TEX_MAX_KB * 1024) break;
      if (q > 0.62) q -= 0.08; else sc *= 0.85;
    }
    return out;
  }
  async function sendTex(im, bind, manual) {     // картинку — на сервер один раз (по содержимому), имена из моделей — привязать
    const sha = await imgSha(im);
    const have = Object.entries(SRV.tex.textures).find(([, t]) => t.src_sha1 === sha);
    if (have) { for (const b of bind) await api('bind', '', { name: b, tex: have[0], manual: !!manual }, true).then((j) => { if (j.ok) SRV.tex = j.tex; }); return have[0]; }
    if (!im.jpg) im.jpg = await compress(await im.get(MAX_IMG));
    const up = rnd(); await sendFile(up, 'tex', im.jpg.u8, () => { });
    const j = await api('tex', '', { up, sha1: await sha1(im.jpg.u8), name: im.name, src_sha1: sha, bind, manual: !!manual }, true);
    if (!j.ok) throw new Error(j.message || 'сервер не принял картинку');
    SRV.tex = j.tex; return j.file;
  }

  /* ---------- отрисовка ---------- */
  function draw() {
    if (!root) return;
    // архивы
    root.querySelector('#wrlu-arc').innerHTML = ARC.map((a) => `<div class="pt">Архив <b>${esc(a.name)}</b>: ${a.err ? `<span class="er">ошибка: ${esc(a.err)}</span>` : `моделей ${a.models}, картинок ${a.images}, после распаковки ${kb(a.total || 0)}${a.skipped.length ? `<details><summary>пропущено файлов: ${a.skipped.length}</summary>${a.skipped.map((s) => esc(s.path) + ' — ' + esc(s.why)).join('<br>')}</details>` : ''}`}</div>`).join('');
    // план
    const r = Q.filter((e) => e.meta && e.st !== 'er'); const c = (p) => r.filter((e) => e.plan === p).length;
    const cols = [...new Set(r.map((e) => e.form.col || 'без коллекции'))];
    root.querySelector('#wrlu-plan').innerHTML = r.length ? `<div class="plan"><span>Будет добавлено: <b>${c('add')}</b></span><span>обновлено: <b>${c('upd')}</b></span><span>пропущено (не изменились): <b>${c('skip')}</b></span><span>ошибок: <b>${Q.filter((e) => e.st === 'er').length}</b></span><span class="s">Коллекции: ${esc(cols.join('; '))}</span></div>` : '';
    drawTex(); drawQ(); sum();
  }
  function drawTex() {
    const box = root.querySelector('#wrlu-tex'); const need = needMap(); if (!need.size && !IM.length && !Object.keys(SRV.tex.bind).length) { box.innerHTML = ''; return; }
    const found = [], miss = [];
    for (const [k, n] of need) {
      const rs = n.models.map((e) => e.tex && e.tex[k]); const names = n.models.map((e) => e.form.file);
      if (rs.every((x) => x)) found.push({ k, n, r: rs[0], rs, names }); else miss.push({ k, n, names: n.models.filter((e) => !(e.tex && e.tex[k])).map((e) => e.form.file) });
    }
    const u = used(); const free = IM.filter((i) => !u.has(i));
    const onSrv = (im) => { if (!im.sha) return null; const f = Object.keys(SRV.tex.textures).find((x) => SRV.tex.textures[x].src_sha1 === im.sha); return f ? Object.keys(SRV.tex.bind).filter((k) => SRV.tex.bind[k] === f) : null; };
    const missNames = miss.map((m) => m.n.name);
    let h = '<h4>Текстуры</h4>';
    h += found.map((f) => { const r = f.r; const src = r.img ? (r.img.path + ' (' + r.how + ')') : r.how;
      const conf = f.rs.flatMap((x) => x.conflict || []); const by = new Map(); f.n.models.forEach((e, i) => { const x = f.rs[i]; const p = x.img ? x.img.path : x.how; if (!by.has(p)) by.set(p, []); by.get(p).push(e.form.file); });
      if (by.size > 1) return `<div class="tx"><div class="g"><b class="ok">${esc(f.n.name)}</b> <span class="wa">— в архиве несколько разных картинок с этим именем; каждой модели взята ближайшая к ней:</span>${[...by].map(([p, ms]) => `<div class="s">${esc(p)} → ${esc(short(ms))}</div>`).join('')}</div></div>`;
      return `<div class="tx"><div class="g"><b class="ok">${esc(f.n.name)}</b> → ${esc(src)}<div class="s">модели: ${esc(short(f.names))}</div>${conf.length ? `<div class="wa">Конфликт: есть другие картинки с тем же именем, но другим содержимым: ${esc([...new Set(conf.map((c) => c.path))].join(', '))}. Взята ближайшая к модели.</div>` : ''}</div></div>`; }).join('');
    h += miss.map((m) => `<div class="tx"><div class="g"><b class="wa">нет текстуры: ${esc(m.n.name)}</b> <span class="s">(модели: ${esc(short(m.names))})</span><div class="s">Пока будет нейтральный цвет. Пришлите картинку с этим именем или привяжите подходящую ниже.</div></div></div>`).join('');
    if (free.length) {
      h += `<h4>Картинки без привязки</h4>`;
      h += free.map((im, i) => { const idx = IM.indexOf(im); let best = '', bs = 0; for (const n of missNames) { const s = similar(im.name, n); if (s > bs) { bs = s; best = n; } }
        const opts = [...new Set([...missNames, ...[...need.values()].map((n) => n.name)])];
        return `<div class="tx" data-im="${idx}">${im.url ? `<img src="${im.url}" alt="">` : ''}<div class="g"><b>${esc(im.name)}</b> <span class="s">${esc(im.path !== im.name ? im.path : 'отдельный файл')}, ${kb(im.size)}</span>${im.err ? `<div class="er">${esc(im.err)}</div>` : ''}${best ? `<div class="s">Похоже на <b>${esc(best)}</b> — проверьте и подтвердите.</div>` : ''}${im.done ? `<div class="ok">${esc(im.done)}</div>` : ''}${!im.done && (onSrv(im) || []).length ? `<div class="ok">Уже на сервере, привязана к: ${esc(onSrv(im).join(', '))}</div>` : ''}</div>
${!im.err && opts.length && !im.done && !(onSrv(im) || []).length ? `<label class="s">Это текстура для: <select data-bsel="${idx}">${opts.map((o) => `<option${o === best ? ' selected' : ''}>${esc(o)}</option>`).join('')}</select></label><button class="btn sm" type="button" data-bind="${idx}">Привязать…</button>` : ''}
${im.ask ? `<div class="cf">Привязать <b>${esc(im.name)}</b> к имени <b>${esc(im.ask)}</b>? Картинка будет сжата и загружена; все модели, которые просят «${esc(im.ask)}», покажут её. Привязка запомнится для следующих загрузок. <button class="btn sm pri" type="button" data-yes="${idx}">Да, привязать</button> <button class="btn sm" type="button" data-no="${idx}">Отмена</button></div>` : ''}</div>`; }).join('');
    }
    const binds = Object.entries(SRV.tex.bind).filter(([k, f]) => SRV.tex.textures[f] && (SRV.tex.manual || {})[k]);
    if (binds.length) h += `<details><summary>Запомненные привязки вручную: ${binds.length}</summary>${binds.map(([k, f]) => `<div class="tx"><div class="g">«${esc(k)}» → ${esc(SRV.tex.textures[f].name)} <span class="s">(${SRV.tex.textures[f].w}×${SRV.tex.textures[f].h}, ${SRV.tex.textures[f].kb} КБ)</span></div><button class="btn sm" type="button" data-unbind="${esc(k)}">Забыть</button></div>`).join('')}</details>`;
    box.innerHTML = h;
    free.forEach((im) => { if (!im.url && !im.err && !im.loading) { im.loading = true; im.get(MAX_IMG).then(async (u8) => { im.url = URL.createObjectURL(new Blob([u8])); if (!im.sha) im.sha = await sha1(u8); }, (e) => { im.err = 'не читается: ' + e.message; }).then(() => { if (root) drawTex(); }); } });
    box.querySelectorAll('[data-bind]').forEach((b) => { b.onclick = () => { const im = IM[+b.dataset.bind]; im.ask = box.querySelector(`[data-bsel="${b.dataset.bind}"]`).value; drawTex(); }; });
    box.querySelectorAll('[data-no]').forEach((b) => { b.onclick = () => { IM[+b.dataset.no].ask = ''; drawTex(); }; });
    box.querySelectorAll('[data-yes]').forEach((b) => { b.onclick = async () => { const im = IM[+b.dataset.yes]; const name = im.ask; b.disabled = true; b.textContent = 'Загружаю…';
      try { const f = await sendTex(im, [name], true); const t = SRV.tex.textures[f]; im.ask = ''; im.done = `Привязана к «${name}» и запомнена. Сжато: ${kb(im.size)} → ${t ? t.kb + ' КБ, ' + t.w + '×' + t.h : 'уже была на сервере'}.`; im.bound = name; await resolveTex(); }
      catch (err) { im.ask = ''; im.err = 'не удалось: ' + err.message; }
      draw(); }; });
    box.querySelectorAll('[data-unbind]').forEach((b) => { b.onclick = async () => { const j = await api('unbind', '', { name: b.dataset.unbind }, true).catch(() => null); if (j && j.ok) SRV.tex = j.tex; await resolveTex(); draw(); }; });
  }
  const short = (a) => a.length > 6 ? a.slice(0, 6).join(', ') + ' и ещё ' + (a.length - 6) : a.join(', ');
  function drawQ() {
    const box = root.querySelector('#wrlu-q');
    if (!Q.length) { box.innerHTML = ''; return; }
    box.innerHTML = `<h4>Модели</h4><table><thead><tr><th>Файл</th><th>Состояние и данные</th><th>Вес и детальность</th></tr></thead><tbody>${Q.map(row).join('')}</tbody></table>`;
    box.querySelectorAll('[data-k]').forEach((el) => {
      el.oninput = () => { const e = Q[+el.dataset.i]; if (el.type === 'checkbox') e.pick = el.checked; else e.form[el.dataset.k] = el.value; sum(); };
      el.onchange = () => { el.oninput(); if (el.type !== 'checkbox') { const e = Q[+el.dataset.i]; e.planSet = null; plan(); draw(); } };   // план (добавить/обновить/пропустить) зависит от полей
    });
    box.querySelectorAll('[data-rot]').forEach((b) => { b.onclick = async () => { const e = Q[+b.dataset.rot]; e.quarter = ((e.quarter || 0) + 1) % 4; e.st = 'run'; e.msg = 'поворот…'; drawRow(e); await prepare(e); await resolveTex(); plan(); draw(); }; });
  }
  function drawRow(e) { const tr = root && root.querySelector(`tr[data-row="${e.n}"]`); if (tr) tr.outerHTML = row(e); else if (root) drawQ(); sum(); }
  function row(e) {
    const i = e.n, m = e.meta, st = { wait: 'wt', run: 'wt', ready: 'wt', up: 'wt', ok: 'ok', warn: 'wa', er: 'er', skip: 'wt' }[e.st] || 'wt';
    let w = '';
    if (m) w = `было ${kb(e.fileSize)}${e.rawSize !== e.fileSize ? ' (текст ' + kb(e.rawSize) + ')' : ''} → стало <b>${kb(m.glb_bytes)}</b><br>треугольников ${m.source.tris.toLocaleString('ru')} → ${m.tris.toLocaleString('ru')}${m.simplified ? ' (упрощено)' : ''}`;
    let f = '';
    if (m && (e.st === 'ready' || e.st === 'run')) {
      const s = m.size;
      const tx = m.textures.map((t) => { const r = e.tex && e.tex[key(t.file)]; return r ? `<span class="ok">${esc(t.file)} ✓</span>` : `<span class="wa">нет текстуры: ${esc(t.file)}</span>`; });
      f = `<div class="f"><label>Название<input data-i="${i}" data-k="name" value="${esc(e.form.name)}" placeholder="заполните"></label>
<label>Тип<select data-i="${i}" data-k="type">${TYPES.map((t) => `<option${t === e.form.type ? ' selected' : ''}>${esc(t)}</option>`).join('')}</select></label>
<label>Коллекция<input data-i="${i}" data-k="col" value="${esc(e.form.col)}" placeholder="нет в файле"></label>
<label>Артикул<input data-i="${i}" data-k="art" value="${esc(e.form.art)}" placeholder="нет в файле"></label></div>
<div class="pt">Габариты Ш×Г×В: <b>${mm(s.w)} × ${mm(s.d)} × ${mm(s.h)} мм</b> (из файла, единицы: ${esc(m.source.unit)}). Перед: ${m.front.sure ? 'определён по ' + esc(m.front.by.join(', ')) : 'не уверен, проверьте'} <button class="btn sm" type="button" data-rot="${i}">Повернуть на 90°</button>
${m.suggest.why ? '<br>Подсказка типа: ' + esc(m.suggest.why) + '.' : ''}
<details><summary>Части: ${m.parts.length}</summary>${m.parts.map((p) => esc(p.label) + (p.slot ? ' <span class="s">[' + esc(p.slot) + ']</span>' : '')).join(', ')}.</details>
${tx.length ? 'Текстуры: ' + tx.join(', ') + '. ' : ''}${tx.length || m.parts.some((p) => p.slot === 'top' || p.slot === 'body' || p.slot === 'front') ? `<label class="s">Волокна: <select data-i="${i}" data-k="grain"><option value="along"${e.form.grain === 'along' ? ' selected' : ''}>вдоль длинной стороны, как у наших моделей</option><option value="file"${e.form.grain === 'file' ? ' selected' : ''}>как в файле поставщика</option></select></label>` : ''}
<br><span class="s">${/Кресло|Стул/.test(e.form.type) ? 'Кресла и стулья не растягиваются по деталям: при смене размера модель масштабируется целиком.' : 'Растягивание по деталям: столешница и корпус тянутся, боковины, опоры и ручки сохраняют размер.'}</span>
${m.cad.scripts_skipped ? '<br>Скриптов пропущено (не выполнялись): ' + m.cad.scripts_skipped + '.' : ''}${Object.keys(m.cad.animations).length ? '<br>Анимация в файле есть (ящики, двери или поворот), пока не используется.' : ''}</div>`;
    }
    const tag = e.plan && m && e.st === 'ready' ? ` <span class="tag ${e.plan}">${{ add: 'будет добавлена', upd: 'будет обновлена', skip: 'не изменилась' }[e.plan]}</span>` : '';
    const pick = e.st === 'ready' ? `<label class="ck"><input type="checkbox" data-i="${i}" data-k="pick"${e.pick ? ' checked' : ''}> принять</label>` : '';
    return `<tr data-row="${i}"><td><b>${esc(e.name)}</b>${e.path !== e.name ? `<div class="s">${esc(e.dir)}</div>` : ''}<div class="s">${kb(e.size)}</div>${pick}</td><td><span class="st ${st}">${esc(e.msg)}</span>${tag}${e.prog !== undefined && e.st === 'up' ? `<div class="bar"><i style="width:${Math.round(e.prog * 100)}%"></i></div>` : ''}${f}</td><td class="s">${w}${e.thumbUrl ? `<br><img src="${e.thumbUrl}" alt="" width="96" height="96" style="margin-top:6px;border-radius:4px">` : ''}</td></tr>`;
  }
  function sum() {
    if (!root) return;
    const n = Q.filter((e) => e.st === 'ready' && e.pick).length, ok = Q.filter((e) => e.st === 'ok' || e.st === 'warn').length, er = Q.filter((e) => e.st === 'er').length;
    const b = root.querySelector('#wrlu-go'); b.disabled = busy || !n; b.textContent = busy ? (phase || 'Подождите…') : 'Принять отмеченные' + (n ? ' (' + n + ')' : '');
    root.querySelector('#wrlu-sum').textContent = Q.length ? `Всего моделей ${Q.length}: принято ${ok}, ошибок ${er}` : '';
  }

  /* ---------- миниатюра модели (рисуется здесь же, three.js из планировщика) ---------- */
  let R3 = null;
  async function thumb(e) {
    try {
      if (!R3) {
        const THREE = await import('three'); const { GLTFLoader } = await import('three/addons/loaders/GLTFLoader.js');
        const c = document.createElement('canvas'); c.width = c.height = 256;
        const r = new THREE.WebGLRenderer({ canvas: c, antialias: true, preserveDrawingBuffer: true }); r.setSize(256, 256, false); r.outputColorSpace = THREE.SRGBColorSpace;
        R3 = { THREE, GLTFLoader, r, c, tex: new Map() };
      }
      const { THREE, GLTFLoader, r } = R3;
      const g = await new GLTFLoader().parseAsync(e.glb.buffer.slice(e.glb.byteOffset, e.glb.byteOffset + e.glb.byteLength), '');
      const sc = new THREE.Scene(); sc.background = new THREE.Color(0xf4f2ee);
      sc.add(new THREE.HemisphereLight(0xffffff, 0xb8b2a8, 1.6)); const d = new THREE.DirectionalLight(0xffffff, 1.8); d.position.set(2, 4, 3); sc.add(d);
      const m = g.scene; sc.add(m);
      for (const o of m.children) if (o.isMesh && o.material && o.material.userData && o.material.userData.texture) {
        const k = key(o.material.userData.texture), rr = e.tex && e.tex[k]; let t = null;
        if (rr && rr.img) { if (!R3.tex.has(rr.img)) { const u8 = await rr.img.get(MAX_IMG); const bm = await createImageBitmap(new Blob([u8])); const tt = new THREE.Texture(bm); tt.needsUpdate = true; R3.tex.set(rr.img, tt); } t = R3.tex.get(rr.img); }
        else if (rr && rr.server && OPT.base) { if (!R3.tex.has(rr.server)) R3.tex.set(rr.server, await new THREE.TextureLoader().loadAsync(OPT.base + rr.server)); t = R3.tex.get(rr.server); }
        if (t) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace; t.flipY = false; o.material.map = t; o.material.color.set(0xffffff); o.material.needsUpdate = true; }
      }
      const b = new THREE.Box3().setFromObject(m), s = b.getSize(new THREE.Vector3()), ctr = b.getCenter(new THREE.Vector3());
      const cam = new THREE.PerspectiveCamera(30, 1, 0.01, 100); const R = Math.max(s.x, s.y, s.z);
      cam.position.set(ctr.x + R * 1.25, ctr.y + R * 0.95, ctr.z + R * 1.9); cam.lookAt(ctr); r.render(sc, cam);
      m.traverse((o) => { if (o.isMesh) { o.geometry.dispose(); } });
      const bl = await new Promise((ok) => R3.c.toBlob(ok, 'image/jpeg', 0.82)); const u8 = new Uint8Array(await bl.arrayBuffer());
      e.thumbUrl = URL.createObjectURL(bl); return u8;
    } catch (err) { console.warn('миниатюра', err); return null; }
  }

  /* ---------- отправка частями с докачкой ---------- */
  const rnd = () => Array.from(crypto.getRandomValues(new Uint8Array(12)), (b) => b.toString(16).padStart(2, '0')).join('');
  async function sha1(u8) { const h = await crypto.subtle.digest('SHA-1', u8); return Array.from(new Uint8Array(h), (b) => b.toString(16).padStart(2, '0')).join(''); }
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  async function api(action, q, body, json) {
    const url = OPT.api + '?action=' + action + '&sessid=' + encodeURIComponent(OPT.hello.sessid) + (q || '');
    const r = await fetch(url, { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': json ? 'application/json' : 'application/octet-stream' }, body: json ? JSON.stringify(body) : body });
    let j = null; try { j = await r.json(); } catch (_) { }
    if (!j) throw new Error('сервер не ответил (' + r.status + ')');
    return j;
  }
  async function sendFile(up, kind, u8, onp) {
    const chunk = OPT.hello.chunk || 1048576; let have = 0, tries = 0;
    const st = await api('status', '', { up, kind }, true); if (st.ok) have = st.have;
    while (have < u8.byteLength) {
      try {
        const part = u8.subarray(have, Math.min(u8.byteLength, have + chunk));
        const j = await api('chunk', '&up=' + up + '&kind=' + kind + '&off=' + have, part);
        if (!j.ok && j.have === undefined) throw Object.assign(new Error(j.message || 'ошибка'), { hard: true });
        have = j.have; tries = 0; onp(have / u8.byteLength);
      } catch (err) {
        if (err.hard || ++tries > 6) throw err;
        await sleep(800 * tries);                                  // обрыв: ждём и докачиваем с того места, где остановились
        const s2 = await api('status', '', { up, kind }, true).catch(() => null); if (s2 && s2.ok) have = s2.have;
      }
    }
  }
  async function uploadAll() {
    if (busy) return; busy = true; phase = 'Идёт приём…'; sum();
    const list = Q.filter((e) => e.st === 'ready' && e.pick); let k = 0;
    // 1) текстуры, найденные в архиве: каждая картинка — один раз
    const imgs = new Map(); for (const e of list) for (const [kk, r] of Object.entries(e.tex || {})) if (r && r.img) { if (!imgs.has(r.img)) imgs.set(r.img, new Set()); imgs.get(r.img).add(kk); }
    let ti = 0;
    for (const [im, names] of imgs) {
      ti++; prog(`Текстура ${ti} из ${imgs.size}: ${im.name}`);
      try { im.file = await sendTex(im, [...names]); } catch (err) { im.err = 'не загрузилась: ' + err.message; }
    }
    // 2) модели по одной
    for (const e of list) {
      k++; e.st = 'up'; e.prog = 0; e.msg = `приём: модель ${k} из ${list.length}`; prog(`Модель ${k} из ${list.length}: ${e.name}`); drawRow(e);
      try {
        const th = await thumb(e);
        const meta = Object.assign({}, e.meta, { textures_need: e.meta.textures.map((t) => t.file), grain: e.form.grain === 'file' ? 'file' : 'along', fixed: /Кресло|Стул/.test(e.form.type) });
        const metaU8 = new TextEncoder().encode(JSON.stringify(meta)); const up = rnd();
        const files = [['glb', e.glb], ['meta', metaU8]].concat(e.src ? [['src', e.src]] : []).concat(th ? [['thumb', th]] : []);
        const total = files.reduce((s, f) => s + f[1].byteLength, 0); let done = 0, last = 0;
        for (const [kind, u8] of files) { await sendFile(up, kind, u8, (p) => { e.prog = (done + p * u8.byteLength) / total; if (Date.now() - last > 150) { last = Date.now(); drawRow(e); } }); done += u8.byteLength; }
        const hashes = {}; for (const [kind, u8] of files) hashes[kind] = await sha1(u8);
        const texmap = {}; for (const [kk, r] of Object.entries(e.tex || {})) { if (r && r.img && r.img.file) texmap[kk] = r.img.file; }   // своя картинка у каждой модели (одинаковые имена в разных коллекциях)
        const j = await api('commit', '', { up, sha1: hashes, item: Object.assign({}, e.form, { file: e.id.replace(/^w_/, ''), src: e.path, src_sha1: e.srcSha, texmap, confirmed: true }) }, true);
        if (!j.ok) throw new Error(j.message || 'сервер не принял модель');
        const miss = e.meta.textures.map((t) => t.file).filter((t) => !texmap[key(t)] && !SRV.tex.bind[key(t)]);
        e.st = miss.length ? 'warn' : 'ok'; e.msg = (j.updated ? 'обновлено' : 'принято') + (miss.length ? ', нужны текстуры: ' + miss.join(', ') : '');
        e.glb = null; e.src = null;                                 // память браузера не держим
      } catch (err) { e.st = 'er'; e.msg = 'ошибка: ' + (err && err.message || err); }
      drawRow(e);
    }
    prog(`Готово: принято ${Q.filter((e) => e.st === 'ok' || e.st === 'warn').length}, ошибок ${Q.filter((e) => e.st === 'er').length}.`);
    busy = false; phase = ''; await refresh();
  }
  window.WRLUP = { open, _q: () => Q, _im: () => IM };
})();
