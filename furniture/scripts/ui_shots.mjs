// Скриншоты интерфейса планировщика на 4 ширинах + сценарий + скорость.
//   node scripts/ui_shots.mjs --file index.html --out renders/ui/after [--three <node_modules/three>] [--only 1280,390]
// Экраны: первый запуск, шаги 1–4, меню «⋯», План, Глазами, ссылка клиента, сценарий
// (нарисовать комнату, стол, кресло, шкаф, сменить цвет). Скорость: загрузка и кадры/с на 40 предметах.
import {createRequire} from 'node:module';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const {chromium} = createRequire(import.meta.url)('playwright');
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const FILE = arg('--file', 'index.html'), OUT = path.join(ROOT, arg('--out', 'renders/ui/after'));
const THREE_DIR = arg('--three', null), PORT = +arg('--port', 8771);
const ONLY = arg('--only', null);
fs.mkdirSync(OUT, {recursive: true});
const MIME = {'.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.glb': 'model/gltf-binary',
  '.jpg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp', '.wasm': 'application/wasm'};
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
const SIZES = [[1280, 800, 'pc'], [768, 1024, 'tab'], [390, 844, 'p390'], [360, 760, 'p360']].filter(s => !ONLY || ONLY.split(',').includes(String(s[0])));
const errs = new Set();
const report = {};

async function newPage(w, h, first) {
  const ctx = await browser.newContext({viewport: {width: w, height: h}, deviceScaleFactor: 1, hasTouch: w < 1000, isMobile: w < 1000});
  const page = await ctx.newPage();
  page.on('pageerror', e => errs.add(e.message));
  page.on('console', m => { if (m.type() === 'error' && !/planner_api|supplier|site\.json|404|Failed to load resource/.test(m.text())) errs.add(m.text()); });
  if (THREE_DIR) await page.route('https://cdn.jsdelivr.net/npm/three@0.163.0/**', route => {
    const f = path.join(THREE_DIR, route.request().url().replace('https://cdn.jsdelivr.net/npm/three@0.163.0/', ''));
    if (!fs.existsSync(f)) return route.fulfill({status: 404});
    route.fulfill({status: 200, contentType: MIME[path.extname(f)] || 'application/octet-stream', body: fs.readFileSync(f)});
  });
  if (!first) await page.addInitScript(() => { try { localStorage.setItem('plan_onb', '1'); } catch (_) {} });
  return {ctx, page};
}
const ready = p => p.waitForFunction(() => window.__planner && window.__planner.state, null, {timeout: 60000});
const shot = async (page, name) => { await page.waitForTimeout(700); await page.screenshot({path: path.join(OUT, name + '.png')}); };

for (const [w, h, tag] of SIZES) {
  // первый запуск (подсказка) + время загрузки
  {
    const {ctx, page} = await newPage(w, h, true);
    const t0 = Date.now();
    await page.goto(`http://localhost:${PORT}/planner/index.html`);
    await ready(page);
    const tReady = Date.now() - t0;
    await page.waitForLoadState('networkidle');
    const tIdle = Date.now() - t0;
    report[tag] = {loadReadyMs: tReady, loadAllMs: tIdle};
    await shot(page, `${tag}_00_first_run`);
    await ctx.close();
  }
  const {ctx, page} = await newPage(w, h, false);
  await page.goto(`http://localhost:${PORT}/planner/index.html`);
  await ready(page);
  await page.waitForTimeout(4000);
  const step = async (s, name) => { await page.evaluate(s => window.__planner.setStep(s, true), s); await shot(page, `${tag}_${name}`); };
  await shot(page, `${tag}_01_main`);
  await step('room', '02_step_room');
  await step('furn', '03_step_furn');
  await step('check', '04_step_check');
  await step('client', '05_step_client');
  await page.evaluate(() => { const l = document.querySelector('#left'); if (l) l.classList.remove('show'); });
  await page.click('#tMoreB').catch(() => {});
  await shot(page, `${tag}_06_menu_more`);
  await page.keyboard.press('Escape'); await page.mouse.click(5, h - 5).catch(() => {});
  await page.evaluate(() => { const m = document.querySelector('#tMore'); if (m) m.classList.remove('open'); window.__planner.setMode('plan'); });
  await shot(page, `${tag}_07_plan`);
  await page.evaluate(() => window.__planner.setMode('eye'));
  await shot(page, `${tag}_08_eye`);
  await page.evaluate(() => window.__planner.setMode('3d'));
  // сценарий: нарисовать комнату, поставить стол, кресло, шкаф, сменить цвет
  await page.evaluate(() => { const pl = window.__planner; pl.preset('blank'); pl.loadState(pl.state); pl.startDraw();
    for (const p of [[-2.5, -2], [2.5, -2], [2.5, 2], [-2.5, 2], [-2.5, -2]]) pl.drawClick(p); pl.finishDraw(); });
  await shot(page, `${tag}_09_drawn_room`);
  await page.evaluate(() => { const pl = window.__planner; pl.setMode('3d'); const P = pl.state, C = pl.CAT; let n = 0;
    const A = (t, x, z, rot, o) => { const d = C[t]; P.items.push({id: 'sc' + (n++), t, name: d.name, w: d.w, d: d.d, h: d.h, x, z, rot: rot || 0, elev: 0, base: t, ...(o || {})}); };
    A('exec', 0, -0.9, Math.PI, {color: '#7b5437'}); A('chairx', 0, -1.65, 0, {color: '#1d1e21'}); A('wardrobe', 2.28, 0, -Math.PI / 2, {color: '#d9bb8e'});
    pl.loadState(P); });
  await page.waitForTimeout(3500);
  await shot(page, `${tag}_10_furnished`);
  await page.evaluate(() => { const pl = window.__planner, P = pl.state; P.items.find(i => i.t === 'wardrobe').color = '#f1efe9'; pl.loadState(P); pl.select({k: 'item', id: P.items.find(i => i.t === 'wardrobe').id}); });
  await page.waitForTimeout(2500);
  await shot(page, `${tag}_11_color_changed`);
  // клиентская ссылка (как её открывает клиент)
  const link = await page.evaluate(async () => { const pl = window.__planner; pl.select(null); return await (window.__mkLink ? window.__mkLink() : null); });
  if (link) {
    const {ctx: c2, page: p2} = await newPage(w, h, false);
    await p2.goto(link.replace(/^https?:\/\/[^/]+/, `http://localhost:${PORT}`));
    await ready(p2); await p2.waitForTimeout(4000);
    await shot(p2, `${tag}_12_client_link`);
    await c2.close();
  }
  // скорость: 40 предметов, облёт
  if (w === 1280 || w === 390) {
    await page.evaluate(() => { const pl = window.__planner; pl.preset('blank'); const P = pl.state, C = pl.CAT; P.room.pts = [[-5, -4], [5, -4], [5, 4], [-5, 4]];
      const types = ['desk', 'chair', 'pedestal', 'wardrobe', 'shelf', 'sofa2', 'coffee', 'combo', 'visitor', 'credenza']; let n = 0;
      for (let i = 0; i < 40; i++) { const t = types[i % types.length], d = C[t]; P.items.push({id: 'p' + i, t, name: d.name, w: d.w, d: d.d, h: d.h, x: -4 + (i % 8) * 1.1, z: -3 + Math.floor(i / 8) * 1.5, rot: 0, elev: 0, base: t}); }
      pl.loadState(P); pl.setMode('3d'); });
    await page.waitForTimeout(9000);
    report[tag].perf40 = await page.evaluate(async () => window.__perf ? await window.__perf.orbit(90) : null);
    await shot(page, `${tag}_13_perf40`);
  }
  await ctx.close();
}
await browser.close(); server.close();
fs.writeFileSync(path.join(OUT, '_report.json'), JSON.stringify({report, errors: [...errs]}, null, 1));
console.log(JSON.stringify(report));
console.log(errs.size ? 'Ошибки страницы:\n  ' + [...errs].slice(0, 12).join('\n  ') : 'Ошибок страницы нет');
