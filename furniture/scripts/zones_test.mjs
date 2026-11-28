// Подписи зон: переименовать, скрыть, вернуть, своя подпись (добавить, переставить), сохранение в проекте, клиент — только чтение.
//   node scripts/zones_test.mjs --file index.html [--three <node_modules/three>] [--out renders/auto/zones]
import {createRequire} from 'node:module';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const {chromium} = createRequire(import.meta.url)('playwright');
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const FILE = arg('--file', 'index.html'), THREE_DIR = arg('--three', null), PORT = +arg('--port', 8788), OUT = path.join(ROOT, arg('--out', 'renders/auto/zones'));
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
const res = [], errs = new Set();
const ok = (n, v, note = '') => res.push([n, !!v, note]);
async function open(w, h, url) {
  const ctx = await browser.newContext({viewport: {width: w, height: h}});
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
  await page.waitForTimeout(1500);
  return {ctx, page};
}
const labels = p => p.$$eval('.lb.zone', l => l.map(x => x.textContent));
{
  const {ctx, page} = await open(1400, 860);
  await page.evaluate(async () => { const pl = window.__planner; pl.preset('office'); pl.loadState(pl.state); await pl.autoPlace({}); pl.select(null); pl.setMode('plan'); document.querySelector('#tFit').click(); });
  await page.waitForTimeout(1200);
  const l0 = await labels(page);
  ok('Подписи зон есть', l0.length > 0, l0.join(', '));
  // переименовать первую подпись
  const first = page.locator('.lb.zone.ed').first();
  await first.click(); await page.waitForTimeout(200);
  ok('Клик открывает поле', await page.isVisible('#zlEdit'));
  await page.fill('#zlT', 'Кабинет директора'); await page.keyboard.press('Enter'); await page.waitForTimeout(500);
  const l1 = await labels(page);
  ok('Переименование', l1.includes('Кабинет директора'), l1.join(', '));
  // скрыть вторую
  const before = (await labels(page)).length;
  await page.locator('.lb.zone.ed').nth(1).click(); await page.waitForTimeout(200);
  await page.click('#zlEdit [data-z=hide]'); await page.waitForTimeout(500);
  ok('Скрыть подпись', (await labels(page)).length === before - 1);
  // своя подпись: добавить, назвать, переставить кликом по полу
  await page.click('#tMoreB'); await page.click('#tZoneAdd'); await page.waitForTimeout(600);
  await page.fill('#zlT', 'Склад'); await page.keyboard.press('Enter'); await page.waitForTimeout(400);
  ok('Своя подпись «Склад»', (await labels(page)).includes('Склад'));
  const sk = page.locator('.lb.zone.ed', {hasText: 'Склад'}); await sk.click(); await page.waitForTimeout(200);
  await page.click('#zlEdit [data-z=mv]');
  const box = await page.locator('#cv').boundingBox(); await page.mouse.click(box.x + box.width * .3, box.y + box.height * .7); await page.waitForTimeout(400);
  const pos = await page.evaluate(() => window.__planner.state.zl.c[0]);
  ok('Переставить своей подписи', pos && (Math.abs(pos.x) > .1 || Math.abs(pos.z) > .1), JSON.stringify(pos));
  await page.screenshot({path: path.join(OUT, 'zones_plan_edit.png')});
  // сохранение в проекте
  const back = await page.evaluate(() => { const pl = window.__planner; const s = JSON.stringify(pl.state); pl.loadState(JSON.parse(s)); return pl.state.zl; });
  ok('Хранится в проекте', back && back.c.length === 1 && Object.keys(back.o).length >= 2, JSON.stringify(back).slice(0, 120));
  // вернуть скрытые
  await page.click('#tMoreB'); await page.click('#tZoneShow'); await page.waitForTimeout(400);
  ok('Вернуть скрытые', (await labels(page)).length === before + 1);
  // старый проект без zl
  const oldOk = await page.evaluate(() => { const pl = window.__planner; const s = JSON.parse(JSON.stringify(pl.state)); delete s.zl; pl.loadState(s); return document.querySelectorAll('.lb.zone').length >= 0; });
  ok('Старый проект без подписей открывается', oldOk);
  // клиент: только чтение
  await page.evaluate(() => { const pl = window.__planner; const P = pl.state; P.zl = {o: {}, c: [{id: 'z1', t: 'Касса', x: 0, z: 0}]}; pl.loadState(P); });
  const link = await page.evaluate(async () => await window.__mkLink());
  await ctx.close();
  const {ctx: c2, page: p2} = await open(1400, 860, link.replace(/^https?:\/\/[^/]+/, `http://localhost:${PORT}`));
  await p2.reload(); await p2.waitForFunction(() => window.__planner && window.__planner.state, null, {timeout: 60000}); await p2.waitForTimeout(2500);
  const vl = await labels(p2); const ed = await p2.$$('.lb.zone.ed');
  ok('Клиент видит подписи, правка закрыта', vl.includes('Касса') && ed.length === 0, vl.join(', '));
  await p2.screenshot({path: path.join(OUT, 'zones_client.png')});
  await c2.close();
}
await browser.close(); server.close();
for (const [k, v, n] of res) console.log((v ? 'OK  ' : 'НЕТ ') + k + (n ? '  — ' + n : ''));
console.log(errs.size ? 'Ошибки страницы:\n  ' + [...errs].join('\n  ') : 'Ошибок страницы нет');
