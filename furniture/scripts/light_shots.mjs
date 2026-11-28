// П.6: свет и картинка — каждый стиль света и каждый стиль помещения на комнате с мебелью (белая + дерево + тёмные кресла),
// плюс вид клиента. Кадры/с на 40 предметах.
//   node scripts/light_shots.mjs --file index.html --out renders/light/before [--three <node_modules/three>]
import {createRequire} from 'node:module';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const {chromium} = createRequire(import.meta.url)('playwright');
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const FILE = arg('--file', 'index.html'), OUT = path.join(ROOT, arg('--out', 'renders/light/before'));
const THREE_DIR = arg('--three', null), PORT = +arg('--port', 8790);
fs.mkdirSync(OUT, {recursive: true});
const MIME = {'.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.glb': 'model/gltf-binary', '.jpg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp'};
const server = http.createServer((req, res) => {
  const mq = req.url.match(/^\/planner\/models\.php\?(?:t=[^&]*&)?f=([a-z0-9_.]+)/);
  let u = mq ? '/models/' + mq[1] : decodeURIComponent(req.url.split('?')[0]).replace(/^\/planner\/(models|textures)\//, '/$1/');
  if (u === '/planner/index.html') u = '/planner/' + FILE;
  const p = path.join(ROOT, u);
  if (!p.startsWith(ROOT) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); return res.end(); }
  res.writeHead(200, {'Content-Type': MIME[path.extname(p)] || 'application/octet-stream'});
  fs.createReadStream(p).pipe(res);
});
await new Promise(r => server.listen(PORT, r));
const browser = await chromium.launch({args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
const errs = new Set();
async function open(url, w = 1300, h = 850) {
  const page = await browser.newPage({viewport: {width: w, height: h}, deviceScaleFactor: 1});
  page.on('pageerror', e => errs.add(e.message));
  if (THREE_DIR) await page.route('https://cdn.jsdelivr.net/npm/three@0.163.0/**', route => {
    const f = path.join(THREE_DIR, route.request().url().replace('https://cdn.jsdelivr.net/npm/three@0.163.0/', ''));
    if (!fs.existsSync(f)) return route.fulfill({status: 404});
    route.fulfill({status: 200, contentType: MIME[path.extname(f)] || 'application/octet-stream', body: fs.readFileSync(f)});
  });
  await page.addInitScript(() => { try { localStorage.setItem('plan_onb', '1'); } catch (_) {} });
  page.on('load', () => page.addStyleTag({content: '#hint,#toast,.lb:not(.zone){display:none!important}'}).catch(() => {}));
  await page.goto(url || `http://localhost:${PORT}/planner/index.html`);
  await page.waitForFunction(() => window.__planner && window.__planner.state, null, {timeout: 60000});
  await page.waitForTimeout(1200);
  return page;
}
const page = await open();
// комната 6×5: белые столы и шкафы, дуб, орех у руководителя, тёмные кресла, диван — на светлом полу
await page.evaluate(() => {
  const pl = window.__planner; pl.preset('blank'); const P = pl.state, C = pl.CAT, PI = Math.PI;
  P.room.pts = [[-3, -2.5], [3, -2.5], [3, 2.5], [-3, 2.5]]; P.room.h = 2.8; P.room.floor = 'birch'; P.room.wall = '#f4f2ee'; P.items = [];
  P.openings = [{id: 'w1', type: 'window', wall: 0, x: -1.2, w: 1.6, h: 1.5, sill: .85}, {id: 'w2', type: 'window', wall: 0, x: 1.4, w: 1.6, h: 1.5, sill: .85}, {id: 'd1', type: 'door', wall: 2, x: 2, w: .9, h: 2.05, sill: 0}];
  let n = 0; const A = (t, x, z, rot, o) => { const d = C[t]; P.items.push({id: 'L' + (n++), t, name: d.name, w: d.w, d: d.d, h: d.h, x, z, rot: rot || 0, elev: 0, base: t, ...(o || {})}); };
  const W = '#f1efe9', OAK = '#d9bb8e', NUT = '#7b5437';
  A('desk', -2.1, -1.2, PI / 2, {color: W}); A('desk', -2.1, 0.22, PI / 2, {color: W}); A('chair', -1.45, -1.2, -PI / 2, {color: '#1d1e21'}); A('chair', -1.45, 0.22, -PI / 2, {color: '#1d1e21'});
  A('exec', 1.0, -1.1, PI, {color: NUT}); A('chairx', 1.0, -1.95, 0, {color: '#1d1e21'}); A('visitor', .6, -.3, PI, {color: '#3b4f66'}); A('visitor', 1.4, -.3, PI, {color: '#3b4f66'});
  A('wardrobe', 2.75, .4, -PI / 2, {color: W}); A('wardrobe', 2.75, 1.3, -PI / 2, {color: W}); A('shelf2', -0.4, 2.27, PI, {color: OAK});
  A('sofa2', -2.1, 1.75, PI / 2, {color: '#9ba3a9'}); A('coffee', -1.2, 1.75, PI / 2, {color: W}); A('plant', 2.7, -2.2, 0);
  pl.loadState(P); pl.select(null); pl.setMode('3d');
});
await page.waitForTimeout(6000);
const cam = () => page.evaluate(() => document.querySelector('#tFit').click());
const shot = async n => { await page.waitForTimeout(1600); await page.locator('#cv').screenshot({path: path.join(OUT, n + '.png')}); };
const nLooks = await page.evaluate(() => document.querySelector('#tLook') ? 5 : 5);
for (let i = 0; i < nLooks; i++) {
  await page.evaluate(i => { const pl = window.__planner, P = pl.state; P.room.look = {i, br: 0}; pl.applySun(); }, i);
  await cam(); await shot(`look_${i}`);
}
// стили помещения
await page.evaluate(() => { const pl = window.__planner; pl.state.room.look = {i: 0, br: 0}; pl.applySun(); pl.setStep('room', true); });
await page.waitForTimeout(500);
const ns = await page.$$eval('[data-rstyle]', b => b.length);
for (let k = 0; k < ns; k++) {
  await page.evaluate(k => { window.__planner.setStep('room', true); document.querySelector(`[data-rstyle="${k}"]`).click(); document.querySelector('#left')?.classList.remove('show'); }, k);
  await cam(); await shot(`room_${k}`);
}
// вид клиента
await page.evaluate(() => { const pl = window.__planner; document.querySelector('[data-rstyle="0"]')?.click(); });
const link = await page.evaluate(async () => window.__mkLink ? await window.__mkLink() : null);
// кадры/с: 40 предметов
await page.evaluate(() => { const pl = window.__planner; pl.preset('blank'); const P = pl.state, C = pl.CAT; P.room.pts = [[-5, -4], [5, -4], [5, 4], [-5, 4]];
  const types = ['desk', 'chair', 'pedestal', 'wardrobe', 'shelf', 'sofa2', 'coffee', 'combo', 'visitor', 'credenza']; P.items = [];
  for (let i = 0; i < 40; i++) { const t = types[i % types.length], d = C[t]; P.items.push({id: 'p' + i, t, name: d.name, w: d.w, d: d.d, h: d.h, x: -4 + (i % 8) * 1.1, z: -3 + Math.floor(i / 8) * 1.5, rot: 0, elev: 0, base: t}); }
  pl.loadState(P); pl.setMode('3d'); });
await page.waitForTimeout(9000);
const perf = await page.evaluate(async () => window.__perf ? await window.__perf.orbit(90) : null);
if (link) { const p2 = await open(link.replace(/^https?:\/\/[^/]+/, `http://localhost:${PORT}`)); await p2.reload(); await p2.waitForFunction(() => window.__planner && window.__planner.state, null, {timeout: 60000}); await p2.waitForTimeout(5000); await p2.screenshot({path: path.join(OUT, 'client.png')}); }
await browser.close(); server.close();
fs.writeFileSync(path.join(OUT, '_report.json'), JSON.stringify({perf, errors: [...errs]}, null, 1));
console.log(JSON.stringify(perf), errs.size ? 'Ошибки: ' + [...errs].join('; ') : 'Ошибок страницы нет');
