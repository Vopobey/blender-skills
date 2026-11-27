// Автоподбор через интерфейс: окно, «Расставить», вариант 2, отмена одним шагом, замок, выделенная группа, телефон.
//   node scripts/auto_ui_test.mjs --file index.html [--three <node_modules/three>]
import {createRequire} from 'node:module';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const {chromium} = createRequire(import.meta.url)('playwright');
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const FILE = arg('--file', 'index.html'), THREE_DIR = arg('--three', null), PORT = +arg('--port', 8787);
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
async function open(w, h) {
  const ctx = await browser.newContext({viewport: {width: w, height: h}, hasTouch: w < 1000, isMobile: w < 1000});
  const page = await ctx.newPage();
  page.on('pageerror', e => errs.add(e.message));
  if (THREE_DIR) await page.route('https://cdn.jsdelivr.net/npm/three@0.163.0/**', route => {
    const f = path.join(THREE_DIR, route.request().url().replace('https://cdn.jsdelivr.net/npm/three@0.163.0/', ''));
    if (!fs.existsSync(f)) return route.fulfill({status: 404});
    route.fulfill({status: 200, contentType: MIME[path.extname(f)] || 'application/octet-stream', body: fs.readFileSync(f)});
  });
  await page.addInitScript(() => { try { localStorage.setItem('plan_onb', '1'); } catch (_) {} });
  await page.goto(`http://localhost:${PORT}/planner/index.html`);
  await page.waitForFunction(() => window.__planner && window.__planner.state, null, {timeout: 60000});
  await page.waitForTimeout(1500);
  return {ctx, page};
}
const pos = p => p.evaluate(() => JSON.stringify(window.__planner.state.items.map(i => [i.id, i.x, i.z, i.rot])));
{
  const {ctx, page} = await open(1280, 800);
  await page.evaluate(() => { const pl = window.__planner; pl.preset('open'); pl.loadState(pl.state); });
  await page.waitForTimeout(800);
  const p0 = await pos(page);
  // замок: первый стол не должен сдвинуться
  const lockId = await page.evaluate(() => { const it = window.__planner.state.items.find(i => /desk/.test(i.t)); it.lock = true; return it.id; });
  const lock0 = await page.evaluate(id => { const i = window.__planner.state.items.find(q => q.id === id); return [i.x, i.z, i.rot]; }, lockId);
  await page.click('#tMoreB'); await page.click('#tAuto'); await page.waitForTimeout(300);
  ok('Окно автоподбора открывается', await page.isVisible('#aGo'));
  const st = await page.$eval('#aSt', s => s.value);
  ok('По умолчанию «подобрать самому»', st === 'auto', st);
  await page.click('#aGo');
  await page.waitForFunction(() => !document.querySelector('#aGo').disabled && document.querySelector('#aRes').textContent.length > 0, null, {timeout: 60000});
  const m1 = await page.$eval('#aRes', e => e.textContent);
  const p1 = await pos(page);
  ok('«Расставить» меняет расстановку', p1 !== p0, m1.slice(0, 140));
  const lock1 = await page.evaluate(id => { const i = window.__planner.state.items.find(q => q.id === id); return [i.x, i.z, i.rot]; }, lockId);
  ok('Замок: стол с замком не сдвинулся', JSON.stringify(lock0) === JSON.stringify(lock1));
  if (!(await page.isVisible('#aGo'))) { await page.click('#tMoreB'); await page.click('#tAuto'); await page.waitForTimeout(300); }
  await page.click('#aGo');
  await page.waitForFunction(m => !document.querySelector('#aGo').disabled && document.querySelector('#aRes').textContent !== m, m1, {timeout: 60000}).catch(() => {});
  const m2 = await page.$eval('#aRes', e => e.textContent);
  const p2 = await pos(page);
  ok('Повторное нажатие — другой вариант', /Вариант 2/.test(m2) || p2 !== p1, m2.slice(0, 60));
  await page.evaluate(() => document.querySelector('#modal').classList.remove('on'));
  await page.click('#bUndo'); await page.waitForTimeout(500);
  ok('Отмена возвращает прежнюю расстановку одним шагом', (await pos(page)) === p1);
  // выделенная группа: двигаются только выделенные
  const r = await page.evaluate(async () => { const pl = window.__planner, P = pl.state; const ids = P.items.filter(i => !pl.CAT[i.t].obst && !i.lock).slice(0, 4).map(i => i.id);
    const before = P.items.filter(i => !ids.includes(i.id)).map(i => [i.id, i.x, i.z]); await pl.autoPlace({}, ids);
    const after = P.items.filter(i => !ids.includes(i.id)).map(i => [i.id, i.x, i.z]); return {n: ids.length, same: JSON.stringify(before) === JSON.stringify(after)}; });
  ok('Выделенная группа: остальное не двигается', r.same, r.n + ' выделено');
  // «Разное» и старый проект: сохранить/открыть json
  const back = await page.evaluate(() => { const pl = window.__planner; const s = JSON.stringify(pl.state); pl.loadState(JSON.parse(s)); return pl.state.items.length; });
  ok('Проект сохраняется и открывается', back > 0, back + ' предметов');
  await ctx.close();
}
{
  const {ctx, page} = await open(390, 844);
  await page.evaluate(() => { const pl = window.__planner; pl.preset('office'); pl.loadState(pl.state); });
  const t0 = Date.now();
  const r = await page.evaluate(async () => { const x = await window.__planner.autoPlace({}); return {placed: x.placed, total: x.total, v: x.variants}; });
  ok('Телефон: автоподбор', r.placed > 0, `${r.placed}/${r.total}, вариантов ${r.v}, ${Date.now() - t0} мс`);
  await page.evaluate(() => window.__planner.setStep('furn', true)); await page.waitForTimeout(400);
  const hasX = await page.isVisible('#dclose');
  if (hasX) { await page.tap('#dclose'); await page.waitForTimeout(300); }
  ok('Телефон: панель закрывается кнопкой ✕', hasX && !(await page.evaluate(() => !!document.querySelector('aside.show'))));
  await ctx.close();
}
await browser.close(); server.close();
for (const [k, v, n] of res) console.log((v ? 'OK  ' : 'НЕТ ') + k + (n ? '  — ' + n : ''));
console.log(errs.size ? 'Ошибки страницы:\n  ' + [...errs].join('\n  ') : 'Ошибок страницы нет');
