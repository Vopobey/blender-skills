// Смешанный офис (руководитель + рабочие места + отдых + хранение) — отладка и снимки автоподбора.
//   node scripts/auto_mixed.mjs --file index.html --out renders/auto/mixed [--three <node_modules/three>] [--room 8x6]
import {createRequire} from 'node:module';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const {chromium} = createRequire(import.meta.url)('playwright');
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const FILE = arg('--file', 'index.html'), OUT = path.join(ROOT, arg('--out', 'renders/auto/mixed'));
const THREE_DIR = arg('--three', null), PORT = +arg('--port', 8786);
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
page.on('pageerror', e => console.log('ERR', e.message));
if (THREE_DIR) await page.route('https://cdn.jsdelivr.net/npm/three@0.163.0/**', route => {
  const f = path.join(THREE_DIR, route.request().url().replace('https://cdn.jsdelivr.net/npm/three@0.163.0/', ''));
  if (!fs.existsSync(f)) return route.fulfill({status: 404});
  route.fulfill({status: 200, contentType: MIME[path.extname(f)] || 'application/octet-stream', body: fs.readFileSync(f)});
});
await page.addInitScript(() => { try { localStorage.setItem('plan_onb', '1'); } catch (_) {} });
page.on('load', () => page.addStyleTag({content: '#hint,#toast,.tools,#vbar,#status,#fab{visibility:hidden!important}'}).catch(() => {}));
await page.goto(`http://localhost:${PORT}/planner/index.html`);
await page.waitForFunction(() => window.__planner && window.__planner.state, null, {timeout: 60000});
await page.waitForTimeout(1200);
const [RW, RD] = arg('--room', '8x6').split('x').map(Number);
const rounds = +arg('--rounds', 3);
const res = await page.evaluate(async ({RW, RD, rounds}) => {
  const pl = window.__planner; pl.preset('blank'); const P = pl.state;
  P.room.pts = [[-RW / 2, -RD / 2], [RW / 2, -RD / 2], [RW / 2, RD / 2], [-RW / 2, RD / 2]]; P.room.h = 2.8; P.items = [];
  P.openings = [{id: 'w1', type: 'window', wall: 0, x: -RW / 4, w: 1.6, h: 1.5, sill: .85}, {id: 'w2', type: 'window', wall: 0, x: RW / 4, w: 1.6, h: 1.5, sill: .85}, {id: 'd1', type: 'door', wall: 2, x: RW / 2 - 1.4, w: .9, h: 2.05, sill: 0}];
  pl.loadState(P);
  for (const [t, n] of [['exec', 1], ['chairx', 1], ['visitor', 2], ['desk', 6], ['chair', 6], ['dscreen', 3], ['wardrobe', 3], ['sofa2', 1], ['armchair', 2], ['coffee', 1], ['rug', 1], ['plant', 2]]) for (let i = 0; i < n; i++) pl.addItem(t);
  pl.loadState(pl.state); pl.select(null);
  const out = [];
  for (let k = 0; k < rounds; k++) { const r = await pl.autoPlace({}); out.push({variant: r.variant, variants: r.variants, placed: r.placed, total: r.total, fail: r.fail, issues: r.issues, score: r.score, ms: r.ms}); }
  pl.select(null); pl.setMode('plan'); return out;
}, {RW, RD, rounds});
console.log(JSON.stringify(res, null, 1));
await page.evaluate(() => document.querySelector('#tFit')?.click());
await page.waitForTimeout(1500);
await page.locator('#cv').screenshot({path: path.join(OUT, `mixed_${RW}x${RD}_plan.png`)});
await page.evaluate(() => { window.__planner.setMode('3d'); document.querySelector('#tFit')?.click(); });
await page.waitForTimeout(2500);
await page.locator('#cv').screenshot({path: path.join(OUT, `mixed_${RW}x${RD}_3d.png`)});
await browser.close(); server.close();
