// Автотест растягивания и смены текстур на test_variants.html (Playwright + Chromium).
//   node scripts/test_variants.mjs [--three <путь к node_modules/three>] [--port 8765]
// Запросы к cdn.jsdelivr.net/npm/three@0.163.0 подменяются локальной копией three,
// если она указана (в закрытой сети CDN недоступен). Скриншоты -> renders/variants/.
import {createRequire} from 'node:module';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const {chromium} = createRequire(import.meta.url)('playwright');   // глобальная установка тоже подходит
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const THREE_DIR = arg('--three', null);
const PORT = +arg('--port', 8765);
const OUT = path.join(ROOT, 'renders', 'variants');
fs.mkdirSync(OUT, {recursive: true});

const MIME = {'.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json',
  '.glb': 'model/gltf-binary', '.jpg': 'image/jpeg', '.png': 'image/png', '.wasm': 'application/wasm'};
const server = http.createServer((req, res) => {
  const p = path.join(ROOT, decodeURIComponent(req.url.split('?')[0]));
  if (!p.startsWith(ROOT) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); return res.end(); }
  res.writeHead(200, {'Content-Type': MIME[path.extname(p)] || 'application/octet-stream'});
  fs.createReadStream(p).pipe(res);
});
await new Promise(r => server.listen(PORT, r));

const browser = await chromium.launch({args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
const page = await browser.newPage({viewport: {width: 900, height: 700}, deviceScaleFactor: 1});
page.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') console.log('  [page]', m.text()); });
page.on('pageerror', e => console.log('  [pageerror]', e.message));
if (THREE_DIR) {
  await page.route('https://cdn.jsdelivr.net/npm/three@0.163.0/**', route => {
    const rel = route.request().url().replace('https://cdn.jsdelivr.net/npm/three@0.163.0/', '');
    const f = path.join(THREE_DIR, rel);
    if (!fs.existsSync(f)) return route.fulfill({status: 404});
    route.fulfill({status: 200, contentType: MIME[path.extname(f)] || 'application/octet-stream', body: fs.readFileSync(f)});
  });
}
await page.goto(`http://localhost:${PORT}/test_variants.html`);
await page.waitForFunction(() => window.TV && window.TV.ready, null, {timeout: 60000});

const meta = id => JSON.parse(fs.readFileSync(path.join(ROOT, 'models', id + '.json'), 'utf8'));
// какие типы проверять: аргумент --only id1,id2 или все из models/index.json
const only = arg('--only', null);
const ids = only ? only.split(',') : JSON.parse(fs.readFileSync(path.join(ROOT, 'models', 'index.json'), 'utf8')).models.map(m => m.id);
const cases = [];
for (const id of ids) {
  const m = meta(id);
  if (m.fixed) { cases.push({id, tag: 'def', ...m.size}); continue; }
  cases.push({id, tag: 'min', ...m.min});
  cases.push({id, tag: 'def', ...m.size});
  cases.push({id, tag: 'max', ...m.max});
  if (m.rules && m.rules.flip) cases.push({id, tag: 'flip', ...m.size, flip: true});
}
if (ids.includes('exec')) cases.push({id: 'exec', tag: 'tex_sonoma_bely', ...meta('exec').size, tex: {top: 'dub_sonoma', body: 'dub_sonoma', front: 'bely'}});
if (ids.includes('combo')) {
  cases.push({id: 'combo', tag: 'tex_venge_beige', ...meta('combo').size, tex: {top: 'venge_magiya', body: 'venge_magiya', front: 'buk_tiara'}});
  cases.push({id: 'combo', tag: 'w1.2_2sec', w: 1.2, d: 0.42, h: 2.0});
}

let fails = 0;
console.log('тип     случай            задано Ш×Г×В         получено Ш×Г×В       узлов  итог');
for (const c of cases) {
  const r = await page.evaluate(o => window.TV.set(o), {type: c.id, w: c.w, d: c.d, h: c.h, tex: c.tex || {}, flip: c.flip});
  await page.evaluate(() => window.TV.view(-0.6, 0.35));
  await page.waitForTimeout(200);
  await page.locator('canvas').screenshot({path: path.join(OUT, `${c.id}_${c.tag}.png`)});
  const [sx, sy, sz] = r.size;
  // ручки/подпятники выходят за габарит: проверяем ширину и высоту корпуса с допуском 3 см, глубину 4 см
  const m = meta(c.id);
  const sq = m.rules && m.rules.square;
  const want = m.fixed ? [m.size.w, m.size.h, m.size.d] : [c.w, c.h, sq ? c.w : c.d];
  const ok = Math.abs(sx - want[0]) < 0.03 && Math.abs(sy - want[1]) < 0.03 && Math.abs(sz - want[2]) < 0.04;
  if (!ok) fails++;
  console.log(`${c.id.padEnd(7)} ${c.tag.padEnd(17)} ${want.map(v => v.toFixed(3)).join('×').padEnd(20)} ${[sx, sy, sz].map(v => v.toFixed(3)).join('×').padEnd(20)} ${String(r.nodes).padStart(5)}  ${ok ? 'ok' : 'НЕ СОВПАДАЕТ'}`);
}
await browser.close();
server.close();
console.log(fails ? `\nОшибок: ${fails}` : '\nВсе размеры совпали.');
process.exit(fails ? 1 : 0);
