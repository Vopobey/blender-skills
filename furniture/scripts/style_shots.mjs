// Часть 3: стили помещения (5 штук) и подписи зон; кадры/с на 40 предметах.
//   node scripts/style_shots.mjs --file index.html --out renders/auto/style [--three <node_modules/three>] [--perf-only]
import {createRequire} from 'node:module';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const {chromium} = createRequire(import.meta.url)('playwright');
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const FILE = arg('--file', 'index.html'), OUT = path.join(ROOT, arg('--out', 'renders/auto/style'));
const THREE_DIR = arg('--three', null), PORT = +arg('--port', 8785), PERF_ONLY = process.argv.includes('--perf-only');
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
const page = await browser.newPage({viewport: {width: 1500, height: 900}, deviceScaleFactor: 1});
const errs = new Set();
page.on('pageerror', e => errs.add(e.message));
if (THREE_DIR) await page.route('https://cdn.jsdelivr.net/npm/three@0.163.0/**', route => {
  const f = path.join(THREE_DIR, route.request().url().replace('https://cdn.jsdelivr.net/npm/three@0.163.0/', ''));
  if (!fs.existsSync(f)) return route.fulfill({status: 404});
  route.fulfill({status: 200, contentType: MIME[path.extname(f)] || 'application/octet-stream', body: fs.readFileSync(f)});
});
await page.addInitScript(() => { try { localStorage.setItem('plan_onb', '1'); } catch (_) {} });
page.on('load', () => page.addStyleTag({content: '#hint,#toast{display:none!important}'}).catch(() => {}));
await page.goto(`http://localhost:${PORT}/planner/index.html`);
await page.waitForFunction(() => window.__planner && window.__planner.state, null, {timeout: 60000});
await page.waitForTimeout(1500);
const report = {};
const shot = async n => { await page.waitForTimeout(2200); await page.locator('#cv').screenshot({path: path.join(OUT, n + '.png')}); };

if (!PERF_ONLY) {
  // офис 8×6: руководитель, переговорная, 6 рабочих мест, отдых — расставлено автоподбором
  await page.evaluate(async () => {
    const pl = window.__planner; pl.preset('blank'); const P = pl.state;
    P.room.pts = [[-4, -3], [4, -3], [4, 3], [-4, 3]]; P.room.h = 2.8; P.items = [];
    P.openings = [{id: 'w1', type: 'window', wall: 0, x: -1.8, w: 1.6, h: 1.5, sill: .85}, {id: 'w2', type: 'window', wall: 0, x: 1.8, w: 1.6, h: 1.5, sill: .85}, {id: 'd1', type: 'door', wall: 2, x: 2.6, w: .9, h: 2.05, sill: 0}];
    pl.loadState(P);
    for (const [t, n] of [['exec', 1], ['chairx', 1], ['visitor', 2], ['desk', 6], ['chair', 6], ['dscreen', 3], ['wardrobe', 3], ['sofa2', 1], ['armchair', 2], ['coffee', 1], ['rug', 1], ['plant', 2]]) for (let i = 0; i < n; i++) pl.addItem(t);
    pl.loadState(pl.state); pl.select(null);
    if (pl.autoPlace) await pl.autoPlace({});
    pl.select(null); pl.setMode('3d');
  });
  await page.evaluate(() => { window.__planner.setStep('room', true); });
  await page.waitForTimeout(600);
  const n = await page.$$eval('[data-rstyle]', b => b.length);
  report.styles = n;
  await page.evaluate(() => { document.querySelector('#left')?.classList.remove('show'); document.querySelector('#tFit')?.click(); });
  await shot('style_0_current');
  for (let k = 0; k < n; k++) {
    await page.evaluate(k => { window.__planner.setStep('room', true); document.querySelector(`[data-rstyle="${k}"]`).click(); document.querySelector('#tFit')?.click(); }, k);
    await shot(`style_${k + 1}`);
  }
  await page.evaluate(() => { window.__planner.setMode('plan'); document.querySelector('#tFit')?.click(); });
  await shot('zones_plan');
  await page.evaluate(() => { window.__planner.setMode('3d'); document.querySelector('#tFit')?.click(); });
  await shot('zones_3d');
  report.zoneLabels = await page.$$eval('.lb.zone', l => l.map(x => x.textContent));
}
// кадры/с: 40 предметов, облёт (тот же замер, что раньше)
await page.evaluate(() => { const pl = window.__planner; pl.preset('blank'); const P = pl.state, C = pl.CAT; P.room.pts = [[-5, -4], [5, -4], [5, 4], [-5, 4]];
  const types = ['desk', 'chair', 'pedestal', 'wardrobe', 'shelf', 'sofa2', 'coffee', 'combo', 'visitor', 'credenza']; P.items = [];
  for (let i = 0; i < 40; i++) { const t = types[i % types.length], d = C[t]; P.items.push({id: 'p' + i, t, name: d.name, w: d.w, d: d.d, h: d.h, x: -4 + (i % 8) * 1.1, z: -3 + Math.floor(i / 8) * 1.5, rot: 0, elev: 0, base: t}); }
  pl.loadState(P); pl.setMode('3d'); });
await page.waitForTimeout(9000);
report.perf40 = await page.evaluate(async () => window.__perf ? await window.__perf.orbit(90) : null);
await browser.close(); server.close();
fs.writeFileSync(path.join(OUT, '_report.json'), JSON.stringify({report, errors: [...errs]}, null, 1));
console.log(JSON.stringify(report), errs.size ? 'Ошибки: ' + [...errs].join('; ') : 'Ошибок страницы нет');
