/* Окно «Загрузить модели поставщика» планировщика felix39.ru (только администратор и маркетолог).
 * Файлы .wrl и .wrl.gz разбираются здесь, в браузере (wrl_parse.js + wrl_import.js): на сервер уходит лёгкая модель .glb,
 * её описание и сжатый исходник. Загрузка частями (размер куска сообщает сервер под лимиты хостинга) с докачкой при обрыве.
 * Одна плохая модель не останавливает остальные. Скрипты из файлов не выполняются.
 *   WRLUP.open({api:'wrl_api.php', hello:{...}, onDone:()=>{}})
 */
(function () {
  'use strict';
  const MAX_FILE = 32 * 1048576, MAX_RAW = 96 * 1048576, MAX_FILES = 200;
  const TYPES = ['', 'Стол', 'Стол руководителя', 'Стол переговорный', 'Тумба', 'Шкаф', 'Стеллаж', 'Кресло', 'Стул', 'Диван', 'Ресепшн', 'Другое'];
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const kb = (n) => n >= 1048576 ? (n / 1048576).toFixed(1).replace('.', ',') + ' МБ' : Math.max(1, Math.round(n / 1024)) + ' КБ';
  const mm = (v) => Math.round(v * 1000);
  let Q = [], OPT = null, root = null, busy = false;

  function css() {
    if (document.getElementById('wrlu-css')) return;
    const s = document.createElement('style'); s.id = 'wrlu-css';
    s.textContent = `.wrlu-bg{position:fixed;inset:0;z-index:9000;background:rgba(22,20,15,.42);display:flex;align-items:flex-start;justify-content:center;overflow:auto;padding:24px 12px}
.wrlu{width:min(980px,100%);background:#fff;color:#16140f;border-radius:8px;box-shadow:0 28px 60px -30px rgba(22,20,15,.45);font:14px/1.45 Montserrat,Arial,sans-serif}
.wrlu header{display:flex;align-items:center;gap:12px;padding:18px 22px;border-bottom:1px solid rgba(22,20,15,.1)}
.wrlu header h3{margin:0;font:600 20px/1.2 'Noto Serif',Georgia,serif;flex:1}
.wrlu .x{width:40px;height:40px;border:0;background:none;font-size:22px;cursor:pointer;border-radius:8px}.wrlu .x:hover{background:#f3f1ee}
.wrlu .bd{padding:16px 22px 22px}
.wrlu .drop{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;min-height:120px;border:1.5px dashed rgba(22,20,15,.28);border-radius:8px;text-align:center;padding:16px;cursor:pointer;transition:background-color .15s,border-color .15s}
.wrlu .drop:hover,.wrlu .drop.on{background:#f6f0e6;border-color:#8a6326}
.wrlu .drop b{font-size:15px}.wrlu .s{color:#5e594f;font-size:12.5px}
.wrlu .lim{margin:10px 0 0;color:#5e594f;font-size:12.5px}
.wrlu table{width:100%;border-collapse:collapse;margin:14px 0 0}
.wrlu td,.wrlu th{padding:10px 8px;border-bottom:1px solid rgba(22,20,15,.09);vertical-align:top;text-align:left}
.wrlu th{font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:#68635b;font-weight:600}
.wrlu .st{font-weight:600;white-space:nowrap}.wrlu .ok{color:#2e6a45}.wrlu .er{color:#b01c25}.wrlu .wa{color:#8a5a00}.wrlu .wt{color:#68635b}
.wrlu .f{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px 8px;margin-top:8px}
.wrlu .f label{display:flex;flex-direction:column;gap:2px;font-size:11.5px;color:#4a4640;font-weight:600}
.wrlu .f input,.wrlu .f select{height:34px;padding:0 8px;border:1px solid rgba(22,20,15,.18);border-radius:6px;font:inherit;font-weight:400;color:#16140f;background:#fff;min-width:0}
.wrlu .f input:focus,.wrlu .f select:focus{outline:0;border-color:#8a6326;box-shadow:0 0 0 3px rgba(138,99,38,.25)}
.wrlu .pt{margin-top:6px;font-size:12.5px;color:#4a4640}
.wrlu .btn{height:38px;padding:0 14px;border:1px solid rgba(22,20,15,.18);border-radius:8px;background:#fff;font:inherit;font-weight:500;cursor:pointer}
.wrlu .btn:hover{border-color:#4a4640}.wrlu .btn.pri{background:#be1e28;border-color:#be1e28;color:#fff}.wrlu .btn.pri:disabled{opacity:.5;cursor:default}
.wrlu .acts{display:flex;flex-wrap:wrap;align-items:center;gap:10px;margin-top:16px}
.wrlu .bar{height:4px;border-radius:2px;background:#eceae6;overflow:hidden;margin-top:6px}.wrlu .bar i{display:block;height:100%;background:#2e6a45;transition:width .2s}
.wrlu .ck{display:flex;align-items:center;gap:6px;font-weight:600;white-space:nowrap}
@media (max-width:700px){.wrlu .f{grid-template-columns:1fr 1fr}.wrlu td:nth-child(3),.wrlu th:nth-child(3){display:none}}`;
    document.head.appendChild(s);
  }

  function open(opt) {
    OPT = opt; css(); Q = [];
    root = document.createElement('div'); root.className = 'wrlu-bg';
    const L = opt.hello && opt.hello.limits || {};
    root.innerHTML = `<div class="wrlu" role="dialog" aria-label="Загрузить модели поставщика"><header><h3>Модели поставщика</h3><button class="x" type="button" aria-label="Закрыть">×</button></header><div class="bd">
<label class="drop" tabindex="0"><b>Перетащите сюда файлы .wrl или .wrl.gz</b><span class="s">или нажмите, чтобы выбрать. Можно сразу много файлов (до ${MAX_FILES}). Модель разбирается здесь, в браузере: скрипты из файлов не выполняются.</span><input type="file" multiple accept=".wrl,.WRL,.gz,.GZ" hidden></label>
<div class="lim">Лимиты хостинга: загрузка файла ${esc(L.upload_max_filesize || '?')}, запрос ${esc(L.post_max_size || '?')}, время работы PHP ${esc(L.max_execution_time || '?')} с. Модели отправляются кусками по ${kb(opt.hello && opt.hello.chunk || 1048576)}, поэтому размер исходника лимитом хостинга не ограничен (не больше ${kb(MAX_FILE)} на файл).</div>
<div id="wrlu-q"></div>
<div class="acts"><button class="btn pri" type="button" id="wrlu-go" disabled>Принять отмеченные</button><span class="s" id="wrlu-sum"></span></div></div></div>`;
    document.body.appendChild(root);
    const inp = root.querySelector('input[type=file]'), drop = root.querySelector('.drop');
    root.querySelector('.x').onclick = close;
    root.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !busy) close(); });
    inp.onchange = () => add([...inp.files]);
    drop.ondragover = (e) => { e.preventDefault(); drop.classList.add('on'); };
    drop.ondragleave = () => drop.classList.remove('on');
    drop.ondrop = (e) => { e.preventDefault(); drop.classList.remove('on'); add([...e.dataTransfer.files]); };
    root.querySelector('#wrlu-go').onclick = uploadAll;
    drop.focus();
  }
  function close() { if (busy) return; root.remove(); root = null; if (OPT && OPT.onDone) OPT.onDone(); }

  async function add(files) {
    for (const f of files) {
      if (Q.length >= MAX_FILES) { break; }
      const e = { file: f, name: f.name, st: 'wait', msg: 'ждёт разбора', pick: true, quarter: undefined };
      if (!/\.(wrl|wrl\.gz|gz)$/i.test(f.name)) { e.st = 'er'; e.msg = 'не тот формат: нужен .wrl или .wrl.gz'; e.pick = false; }
      else if (f.size > MAX_FILE) { e.st = 'er'; e.msg = 'файл больше ' + kb(MAX_FILE); e.pick = false; }
      Q.push(e);
    }
    draw();
    for (const e of Q) if (e.st === 'wait') { e.st = 'run'; e.msg = 'разбор…'; draw(); await new Promise((r) => setTimeout(r, 20)); await prepare(e); draw(); }
  }
  async function prepare(e) {
    try {
      if (!e.raw) e.raw = new Uint8Array(await e.file.arrayBuffer());
      const gz = e.raw[0] === 0x1f && e.raw[1] === 0x8b;
      const u = await WRLIMP.gunzipLimited(e.raw, MAX_RAW);
      const r = WRLIMP.convert(WRLIMP.decodeText(u), { fileName: e.name, quarter: e.quarter });
      e.glb = r.glb; e.meta = r.meta; e.rawSize = u.byteLength;
      if (e.quarter === undefined) e.quarter = r.meta.front.quarter;
      e.src = gz ? e.raw : await gzip(e.raw);
      const base = e.name.replace(/\.gz$/i, '').replace(/\.wrl$/i, '');
      e.form = e.form || { name: r.meta.suggest.name || '', type: r.meta.suggest.type || '', col: '', art: '', file: base };
      e.st = 'ready'; e.msg = 'готово к приёму';
    } catch (err) { e.st = 'er'; e.msg = 'ошибка: ' + (err && err.message || err); e.pick = false; }
  }
  async function gzip(u8) {
    if (typeof CompressionStream === 'undefined') return null;
    const s = new Blob([u8]).stream().pipeThrough(new CompressionStream('gzip')); return new Uint8Array(await new Response(s).arrayBuffer());
  }

  function draw() {
    if (!root) return;
    const box = root.querySelector('#wrlu-q');
    if (!Q.length) { box.innerHTML = ''; } else {
      box.innerHTML = `<table><thead><tr><th>Файл</th><th>Состояние</th><th>Вес и детальность</th></tr></thead><tbody>${Q.map((e, i) => row(e, i)).join('')}</tbody></table>`;
      box.querySelectorAll('[data-k]').forEach((el) => { el.oninput = el.onchange = () => { const e = Q[+el.dataset.i]; if (el.type === 'checkbox') e.pick = el.checked; else e.form[el.dataset.k] = el.value; sum(); }; });
      box.querySelectorAll('[data-rot]').forEach((b) => { b.onclick = async () => { const e = Q[+b.dataset.rot]; e.quarter = ((e.quarter || 0) + 1) % 4; e.st = 'run'; e.msg = 'поворот…'; draw(); await prepare(e); draw(); }; });
    }
    sum();
  }
  function row(e, i) {
    const m = e.meta, st = { wait: 'wt', run: 'wt', ready: 'wt', up: 'wt', ok: 'ok', warn: 'wa', er: 'er' }[e.st] || 'wt';
    let w = '';
    if (m) w = `было ${kb(e.raw.byteLength)}${e.rawSize !== e.raw.byteLength ? ' (текст ' + kb(e.rawSize) + ')' : ''} → стало <b>${kb(m.glb_bytes)}</b><br>треугольников ${m.source.tris.toLocaleString('ru')} → ${m.tris.toLocaleString('ru')}${m.simplified ? ' (упрощено)' : ''}`;
    let f = '';
    if (m && e.st !== 'er' && e.st !== 'ok' && e.st !== 'warn') {
      const s = m.size; const need = m.textures.map((t) => t.file);
      f = `<div class="f"><label>Название<input data-i="${i}" data-k="name" value="${esc(e.form.name)}" placeholder="заполните"></label>
<label>Тип<select data-i="${i}" data-k="type">${TYPES.map((t) => `<option${t === e.form.type ? ' selected' : ''}>${esc(t)}</option>`).join('')}</select></label>
<label>Коллекция<input data-i="${i}" data-k="col" value="${esc(e.form.col)}" placeholder="нет в файле"></label>
<label>Артикул<input data-i="${i}" data-k="art" value="${esc(e.form.art)}" placeholder="нет в файле"></label></div>
<div class="pt">Габариты Ш×Г×В: <b>${mm(s.w)} × ${mm(s.d)} × ${mm(s.h)} мм</b> (из файла, единицы: ${esc(m.source.unit)}). Перед: ${m.front.sure ? 'определён по ' + esc(m.front.by.join(', ')) : 'не уверен, проверьте'} <button class="btn" type="button" data-rot="${i}" style="height:30px">Повернуть на 90°</button>
${m.suggest.why ? '<br>Подсказка типа: ' + esc(m.suggest.why) + '.' : ''}
<br>Части: ${m.parts.map((p) => esc(p.label) + (p.slot ? ' <span class="s">[' + esc(p.slot) + ']</span>' : '')).join(', ')}.
${need.length ? '<br><span class="wa">Нужна текстура: ' + esc(need.join(', ')) + '.</span> Пока будет нейтральный цвет, текстуру можно докинуть позже.' : ''}
${m.cad.scripts_skipped ? '<br>Скриптов пропущено (не выполнялись): ' + m.cad.scripts_skipped + '.' : ''}${Object.keys(m.cad.animations).length ? '<br>Анимация ящиков и дверей в файле есть, пока не используется.' : ''}</div>`;
    }
    const pick = (e.st === 'ready') ? `<label class="ck"><input type="checkbox" data-i="${i}" data-k="pick"${e.pick ? ' checked' : ''}> принять</label>` : '';
    return `<tr><td><b>${esc(e.name)}</b><div class="s">${kb(e.file.size)}</div>${pick}</td><td><span class="st ${st}">${esc(e.msg)}</span>${e.prog !== undefined && e.st === 'up' ? `<div class="bar"><i style="width:${Math.round(e.prog * 100)}%"></i></div>` : ''}${f}</td><td class="s">${w}</td></tr>`;
  }
  function sum() {
    if (!root) return;
    const n = Q.filter((e) => e.st === 'ready' && e.pick).length, ok = Q.filter((e) => e.st === 'ok' || e.st === 'warn').length, er = Q.filter((e) => e.st === 'er').length;
    const b = root.querySelector('#wrlu-go'); b.disabled = busy || !n; b.textContent = busy ? 'Идёт приём…' : 'Принять отмеченные' + (n ? ' (' + n + ')' : '');
    root.querySelector('#wrlu-sum').textContent = Q.length ? `Всего ${Q.length}: принято ${ok}, ошибок ${er}` : '';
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
        if (err.hard || ++tries > 5) throw err;
        await sleep(800 * tries);                                  // обрыв: ждём и докачиваем с того места, где остановились
        const s2 = await api('status', '', { up, kind }, true).catch(() => null); if (s2 && s2.ok) have = s2.have;
      }
    }
  }
  async function uploadAll() {
    if (busy) return; busy = true; sum();
    const list = Q.filter((e) => e.st === 'ready' && e.pick); let k = 0;
    for (const e of list) {
      k++; e.st = 'up'; e.prog = 0; e.msg = `приём ${k} из ${list.length}`; draw();
      try {
        const meta = Object.assign({}, e.meta, { textures_need: e.meta.textures.map((t) => t.file) });
        const metaU8 = new TextEncoder().encode(JSON.stringify(meta)); const up = rnd();
        const files = [['glb', e.glb], ['meta', metaU8]].concat(e.src ? [['src', e.src]] : []);
        const total = files.reduce((s, f) => s + f[1].byteLength, 0); let done = 0;
        for (const [kind, u8] of files) { await sendFile(up, kind, u8, (p) => { e.prog = (done + p * u8.byteLength) / total; draw(); }); done += u8.byteLength; }
        const hashes = {}; for (const [kind, u8] of files) hashes[kind] = await sha1(u8);
        const j = await api('commit', '', { up, sha1: hashes, item: Object.assign({}, e.form, { src: e.name, confirmed: true }) }, true);
        if (!j.ok) throw new Error(j.message || 'сервер не принял модель');
        const need = e.meta.textures.map((t) => t.file);
        e.st = need.length ? 'warn' : 'ok'; e.msg = (j.updated ? 'обновлено' : 'принято') + (need.length ? ', нужна текстура: ' + need.join(', ') : '');
      } catch (err) { e.st = 'er'; e.msg = 'ошибка: ' + (err && err.message || err); }
      draw();
    }
    busy = false; sum();
  }
  window.WRLUP = { open };
})();
