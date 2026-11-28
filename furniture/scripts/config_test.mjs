// config.json: телефон, компания, акцент, сайт — у менеджера (логотип, цвет) и у клиента (титул); без файла — как раньше.
//   node scripts/config_test.mjs --file index.html [--three <node_modules/three>] [--cfg путь_к_config.json]
import {createRequire} from 'node:module';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const {chromium} = createRequire(import.meta.url)('playwright');
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const FILE = arg('--file', 'index.html'), THREE_DIR = arg('--three', null), PORT = +arg('--port', 8789), CFG = arg('--cfg', null);
const MIME = {'.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.glb': 'model/gltf-binary', '.jpg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp'};
let serveCfg = null;
const server = http.createServer((req, res) => {
  if (req.url.startsWith('/planner/config.json')) { if (!serveCfg) { res.writeHead(404); return res.end(); } res.writeHead(200, {'Content-Type': 'application/json'}); return res.end(serveCfg); }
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
const res = [], errs = new Set();
const ok = (n, v, note = '') => res.push([n, !!v, note]);
async function open(url) {
  const ctx = await browser.newContext({viewport: {width: 1280, height: 800}});
  const page = await ctx.newPage();
  page.on('pageerror', e => errs.add(e.message));
  if (THREE_DIR) await page.route('https://cdn.jsdelivr.net/npm/three@0.163.0/**', route => {
    const f = path.join(THREE_DIR, route.request().url().replace('https://cdn.jsdelivr.net/npm/three@0.163.0/', ''));
    if (!fs.existsSync(f)) return route.fulfill({status: 404});
    route.fulfill({status: 200, contentType: MIME[path.extname(f)] || 'application/octet-stream', body: fs.readFileSync(f)});
  });
  await page.addInitScript(() => { try { localStorage.setItem('plan_onb', '1'); } catch (_) {} });
  await page.goto(url || `http://localhost:${PORT}/planner/index.html`);
  await page.waitForFunction(() => window.__planner && window.__planner.state, null, {timeout: 60000});
  await page.waitForTimeout(1200);
  return {ctx, page};
}
// 1. без файла — как раньше
{ serveCfg = null; const {ctx, page} = await open();
  const lg = await page.textContent('.logo b'); ok('Без config.json — как раньше', lg.trim() === 'Феликс', lg); await ctx.close(); }
// 2. с файлом
serveCfg = CFG ? fs.readFileSync(CFG, 'utf8') : JSON.stringify({phone: '+7 (4012) 00-00-00', company: 'Тест-мебель', accent: '#1f6feb', site: 'https://example.com/'});
{ const {ctx, page} = await open();
  const lg = await page.textContent('.logo b'); const acc = await page.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue('--acc').trim());
  ok('Логотип и цвет из config.json', lg.trim() !== 'Феликс' && /^#/.test(acc), lg + ' · ' + acc);
  await page.evaluate(() => { const pl = window.__planner; pl.preset('office'); pl.loadState(pl.state); });
  const link = await page.evaluate(async () => await window.__mkLink()); await ctx.close();
  const {ctx: c2, page: p2} = await open(link.replace(/^https?:\/\/[^/]+/, `http://localhost:${PORT}`)); await p2.reload();
  await p2.waitForFunction(() => document.querySelector('#ctitle'), null, {timeout: 60000});
  const t = await p2.textContent('#ctitle span'); const tel = await p2.$('#ctitle a[href^="tel:"]');
  ok('Клиент: компания, телефон, сайт на титуле', tel && /Тест-мебель|00-00-00|example/.test(t), t); await c2.close(); }
// 3. битый файл — не ломается
serveCfg = '{phone: "битый json';
{ const {ctx, page} = await open(); const lg = await page.textContent('.logo b'); ok('Битый config.json — работает как раньше', lg.trim() === 'Феликс'); await ctx.close(); }
await browser.close(); server.close();
for (const [k, v, n] of res) console.log((v ? 'OK  ' : 'НЕТ ') + k + (n ? '  — ' + n : ''));
console.log(errs.size ? 'Ошибки страницы:\n  ' + [...errs].join('\n  ') : 'Ошибок страницы нет');
