// Смоук-тест планировщика: пресеты и старый проект (обратная совместимость). На основе env_test.mjs.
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
const OUT = path.join(ROOT, 'renders', 'smoke');
fs.mkdirSync(OUT, {recursive: true});
const MIME = {'.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.glb': 'model/gltf-binary',
  '.jpg': 'image/jpeg', '.png': 'image/png', '.wasm': 'application/wasm'};
// planner/models и planner/textures -> models/ и textures/ (как на хостинге рядом с планировщиком)
const server = http.createServer((req, res) => {
  // models.php?f=X (закрытая выдача на хостинге) -> models/X; planner/models|textures -> models|textures
  const mq = req.url.match(/^\/planner\/models\.php\?(?:t=[^&]*&)?f=([a-z0-9_.]+)/);
  let u = mq ? '/models/' + mq[1] : decodeURIComponent(req.url.split('?')[0]).replace(/^\/planner\/(models|textures)\//, '/$1/');
  const p = path.join(ROOT, u);
  if (!p.startsWith(ROOT) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); return res.end(); }
  res.writeHead(200, {'Content-Type': MIME[path.extname(p)] || 'application/octet-stream'});
  fs.createReadStream(p).pipe(res);
});
await new Promise(r => server.listen(PORT, r));

const env = JSON.parse(fs.readFileSync(path.join(ROOT, 'textures', 'env', 'env_catalog.json'), 'utf8'));
const floors = (arg('--floors', null) || env.floors.map(f => f.id).join(',')).split(',');
const LOOKS = [[0, 'natural'], [1, 'volume'], [2, 'soft']];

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

// пресеты планировщика и старый проект (без новых полей) — не должно быть ошибок
const res = [];
for (const k of ['office', 'open', 'meet', 'arch', 'blank']) {
  await page.evaluate(k => { const pl = window.__planner; pl.preset(k); pl.loadState(pl.state); pl.setMode('3d'); }, k);
  await page.waitForTimeout(4000);
  await page.locator('#cv').screenshot({path: path.join(OUT, 'preset_' + k + '.png')});
  res.push(k);
}
await page.evaluate(() => { const pl = window.__planner;
  const old = {v: 2, name: 'Старый проект', room: {h: 2.7, floor: 'walnut', wall: '#e8e4dc', pts: [[-2.5, -2], [2.5, -2], [2.5, 2], [-2.5, 2]]},
    openings: [{id: 'o1', type: 'window', wall: 0, x: 0, w: 1.4, h: 1.4, sill: 0.9}], items: [{id: 'a', t: 'desk', name: 'Стол', w: 1.4, d: 0.7, h: 0.75, x: 0, z: 0, rot: 0, color: '#7b5437'},
      {id: 'b', t: 'rug', name: 'Ковёр', w: 2, d: 1.4, h: 0.015, x: 0, z: 1, rot: 0, color: '#a9aeb6'}, {id: 'c', t: 'plant', name: 'Растение', w: .5, d: .5, h: 1.3, x: 2, z: 1.5, rot: 0}], seq: 10};
  pl.loadState(old); pl.setMode('3d'); });
await page.waitForTimeout(4000);
await page.locator('#cv').screenshot({path: path.join(OUT, 'old_project.png')});
await browser.close(); server.close();
console.log('пресеты:', res.join(', '), '+ старый проект');
if (errs.length) { console.log('Ошибки страницы:'); [...new Set(errs)].slice(0, 15).forEach(e => console.log('  ' + e)); } else console.log('Ошибок страницы нет');
