// Тест окружения в реальном планировщике (planner/index.html):
// комната 5×4 м, окно + дверь, 8 типовых предметов; каждое покрытие пола × стили света
// «Естественный», «Объёмный», «Мягкий» -> renders/env/. Плюс вид «Глазами» (потолок, окно, дверь).
//   node scripts/env_test.mjs [--three <node_modules/three>] [--floors oak,tile] [--port 8770]
import {createRequire} from 'node:module';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const {chromium} = createRequire(import.meta.url)('playwright');
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const THREE_DIR = arg('--three', null), PORT = +arg('--port', 8770);
const OUT = path.join(ROOT, 'renders', 'env');
// --file другой_index.html (из planner/), --envdir папка с текстурами окружения (сравнение «до/после»)
const FILE = arg('--file', 'index.html'), ENVDIR = arg('--envdir', null);
fs.mkdirSync(OUT, {recursive: true});
const MIME = {'.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.glb': 'model/gltf-binary',
  '.jpg': 'image/jpeg', '.png': 'image/png', '.wasm': 'application/wasm'};
// planner/models и planner/textures -> models/ и textures/ (как на хостинге рядом с планировщиком)
const server = http.createServer((req, res) => {
  // models.php?f=X (закрытая выдача на хостинге) -> models/X; planner/models|textures -> models|textures
  const mq = req.url.match(/^\/planner\/models\.php\?(?:t=[^&]*&)?f=([a-z0-9_.]+)/);
  let u = mq ? '/models/' + mq[1] : decodeURIComponent(req.url.split('?')[0]).replace(/^\/planner\/(models|textures)\//, '/$1/');
  if (u === '/planner/index.html') u = '/planner/' + FILE;
  let p = path.join(ROOT, u);
  if (ENVDIR && u.startsWith('/textures/env/')) p = path.join(ENVDIR, u.slice(14));
  else if (!p.startsWith(ROOT)) { res.writeHead(404); return res.end(); }
  if (!fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); return res.end(); }
  res.writeHead(200, {'Content-Type': MIME[path.extname(p)] || 'application/octet-stream'});
  fs.createReadStream(p).pipe(res);
});
await new Promise(r => server.listen(PORT, r));

const env = JSON.parse(fs.readFileSync(path.join(ROOT, 'textures', 'env', 'env_catalog.json'), 'utf8'));
const floors = (arg('--floors', null) || env.floors.map(f => f.id).join(',')).split(',');
const LOOK_NAMES = ['natural', 'volume', 'soft', 'warm', 'evening'];
const LOOKS = arg('--looks', '0,1,2').split(',').map(Number).map(i => [i, LOOK_NAMES[i]]);
const PFX = arg('--prefix', '');

const browser = await chromium.launch({args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
const page = await browser.newPage({viewport: {width: 1700, height: 1000}, deviceScaleFactor: 1});
const errs = [];
page.on('pageerror', e => errs.push(e.message));
page.on('console', m => { if (m.type() === 'error' && !/planner_api|supplier|site\.json|404|Failed to load resource/.test(m.text())) errs.push(m.text()); });
if (THREE_DIR) await page.route('https://cdn.jsdelivr.net/npm/three@0.163.0/**', route => {
  const f = path.join(THREE_DIR, route.request().url().replace('https://cdn.jsdelivr.net/npm/three@0.163.0/', ''));
  if (!fs.existsSync(f)) return route.fulfill({status: 404});
  route.fulfill({status: 200, contentType: MIME[path.extname(f)] || 'application/octet-stream', body: fs.readFileSync(f)});
});
await page.addInitScript(() => { try { localStorage.setItem('plan_onb', '1'); } catch (_) {} });
page.on('load', () => page.addStyleTag({content: '#hint{display:none!important}'}).catch(() => {}));
await page.goto(`http://localhost:${PORT}/planner/index.html`);
await page.waitForFunction(() => window.__planner && window.__planner.state, null, {timeout: 60000});

// сцена: 5×4 м, окно на стене 0, дверь на стене 2, мебель в типовых цветах палитры
await page.evaluate((process_white) => {
  const pl = window.__planner; pl.preset('blank');
  const P = pl.state, PI = Math.PI; P.name = 'Тест окружения 5×4'; P.room.h = 2.7; P.room.wall = '#f2f1ed';
  P.openings.push({id: 'w1', type: 'window', wall: 0, x: 0.6, w: 1.8, h: 1.5, sill: 0.85}, {id: 'd1', type: 'door', wall: 2, x: -1.6, w: 0.9, h: 2.05, sill: 0});
  const C = pl.CAT; let n = 0;
  const A = (t, x, z, rot, o) => { const d = C[t]; P.items.push({id: 'it' + (n++), t, name: d.name, w: d.w, d: d.d, h: d.hRoom ? P.room.h : d.h, x, z, rot: rot || 0, elev: d.elev || 0, base: t, ...(o || {})}); };
  A('exec', 0.5, -0.55, PI, {color: '#7b5437'}); A('chairx', 0.5, -1.45, 0, {color: '#5a3a28'});
  A('visitor', 0.1, 0.4, PI, {color: '#3b4f66'}); A('visitor', 0.9, 0.4, PI, {color: '#3b4f66'});
  A('combo', 2.28, -1.2, -PI / 2, {color: process_white ? '#f1efe9' : '#7b5437'}); A('shelf2', 2.28, 0.6, -PI / 2, {color: '#d9bb8e'});
  A('sofa2', -2.05, 0.6, PI / 2, {color: '#9ba3a9'}); A('coffee', -1.25, 0.6, PI / 2, {color: '#f1efe9'});
  A('pedside', -0.7, -1.7, 0, {color: '#f1efe9'}); A('radiator', 0.6, -1.95, 0);
  pl.loadState(P);
}, !!arg('--white', ''));
const settle = ms => page.waitForTimeout(ms);
await settle(6000);
const shots = [];
for (const fl of floors) {
  for (const [li, tag] of LOOKS) {
    await page.evaluate(([fl, li]) => { const pl = window.__planner, P = pl.state; P.room.floor = fl; P.room.look = {i: li, br: 0}; pl.loadState(P); pl.applySun(); }, [fl, li]);
    await settle(li === 0 ? 2500 : 1200);
    const f = path.join(OUT, `${PFX}${fl}_${tag}.png`);
    await page.locator('#cv').screenshot({path: f});
    shots.push(f);
    process.stdout.write('.');
  }
}
if (process.argv.includes('--no-extra')) { await browser.close(); server.close(); console.log(`\nскриншотов: ${shots.length}`); if (errs.length) console.log([...new Set(errs)].join('\n')); process.exit(0); }
// вид «Глазами»: потолок, окно, дверь
await page.evaluate(() => { const pl = window.__planner, P = pl.state; P.room.floor = 'oak'; P.room.look = {i: 0, br: 0}; pl.loadState(P); pl.setMode('eye'); });
await settle(3000);
await page.locator('#cv').screenshot({path: path.join(OUT, 'eye_oak.png')});
// поворот взгляда к двери (перетаскивание по холсту в режиме «Глазами»)
{const bb = await page.locator('#cv').boundingBox(); const cx = bb.x + bb.width / 2, cy = bb.y + bb.height / 2;
 await page.mouse.move(cx, cy); await page.mouse.down(); for (let i = 1; i <= 20; i++) await page.mouse.move(cx + i * 24, cy + i * 3); await page.mouse.up();}
await settle(1500);
await page.locator('#cv').screenshot({path: path.join(OUT, 'eye_door.png')});
// гладкий потолок
await page.evaluate(() => { const pl = window.__planner, P = pl.state; P.room.ceil = 'smooth'; pl.loadState(P); pl.setMode('eye'); });
await settle(2000);
await page.locator('#cv').screenshot({path: path.join(OUT, 'eye_smooth_ceiling.png')});
// акцентная стена (глубокий синий) + графитовый плинтус, 3D
await page.evaluate(() => { const pl = window.__planner, P = pl.state; P.room.ceil = 'armstrong'; P.room.accent = {i: 3, c: '#2f4157'}; P.room.skirt = '#3a3c40'; P.room.floor = 'herring'; pl.loadState(P); pl.setMode('3d'); });
await settle(3000);
await page.locator('#cv').screenshot({path: path.join(OUT, 'accent_skirt_3d.png')});
await browser.close();
server.close();
console.log(`\nскриншотов: ${shots.length + 1}`);
if (errs.length) { console.log('Ошибки страницы:'); [...new Set(errs)].slice(0, 15).forEach(e => console.log('  ' + e)); }
