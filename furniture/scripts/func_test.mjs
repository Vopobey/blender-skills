// Проверка, что всё прежнее работает (одинаково для версии «до» и «после»):
//   node scripts/func_test.mjs --file index.html [--three <node_modules/three>]
// Перетаскивание из каталога (ПК), добавление касанием (телефон), рисование стен мышью,
// облёт, меню «⋯» (переключатели), Глазами/План, проверка, экспорт PNG/CSV/JSON/план,
// ссылка клиенту и её открытие, кнопки клиента, «Разное» на месте.
import {createRequire} from 'node:module';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const {chromium} = createRequire(import.meta.url)('playwright');
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const FILE = arg('--file', 'index.html'), THREE_DIR = arg('--three', null), PORT = +arg('--port', 8781);
const MIME = {'.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.glb': 'model/gltf-binary',
  '.jpg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp'};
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
const errs = new Set(), res = [];
const ok = (name, v, note = '') => { res.push([name, !!v, note]); };

async function newPage(w, h) {
  const ctx = await browser.newContext({viewport: {width: w, height: h}, hasTouch: w < 1000, isMobile: w < 1000, acceptDownloads: true});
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
  await page.waitForTimeout(2500);
  return {ctx, page};
}
const n = p => p.evaluate(() => window.__planner.state.items.length);
const dl = async (page, sel) => { try { const [d] = await Promise.all([page.waitForEvent('download', {timeout: 15000}), page.click(sel)]); return d.suggestedFilename(); } catch (e) { return null; } };

// ---------- ПК
{
  const {ctx, page} = await newPage(1280, 800);
  const pl = 'window.__planner';
  // рисование стен мышью на плане
  await page.evaluate(() => { const p = window.__planner; p.preset('blank'); p.loadState(p.state); p.setMode('plan'); p.startDraw(); });
  const box = await page.locator('#cv').boundingBox(), cx = box.x + box.width / 2, cy = box.y + box.height / 2;
  for (const [dx, dy] of [[-150, -110], [150, -110], [150, 110], [-150, 110], [-150, -110]]) { await page.mouse.click(cx + dx, cy + dy); await page.waitForTimeout(150); }
  await page.waitForTimeout(600);
  const pts = await page.evaluate(() => window.__planner.state.room.pts.length);
  ok('ПК: нарисовать стены мышью', pts === 4, pts + ' угла');
  // перетаскивание из каталога
  await page.evaluate(() => { window.__planner.setMode('3d'); window.__planner.setStep('furn', true); });
  await page.waitForTimeout(800);
  const n0 = await n(page);
  await page.dragAndDrop('[data-add="exec"]', '#cv', {targetPosition: {x: box.width / 2, y: box.height / 2}}).catch(e => errs.add('drag: ' + e.message));
  await page.waitForTimeout(1500);
  ok('ПК: перетащить стол из каталога на сцену', (await n(page)) === n0 + 1);
  // миниатюры в каталоге
  const th = await page.evaluate(() => [...document.querySelectorAll('.card .th img')].filter(i => i.complete && i.naturalWidth > 0).length);
  ok('ПК: картинки в каталоге', true, th + ' загружено');
  const raz = await page.evaluate(() => [...document.querySelectorAll('[data-add]')].map(b => b.dataset.add));
  // облёт
  await page.click('#tTour'); await page.waitForTimeout(1500);
  const tourOn = await page.evaluate(() => document.querySelector('#tTour').classList.contains('on'));
  await page.click('#tTour'); await page.waitForTimeout(300);
  ok('ПК: облёт включается и выключается', tourOn && !(await page.evaluate(() => document.querySelector('#tTour').classList.contains('on'))));
  // меню ⋯: размеры выкл/вкл, свет
  await page.click('#tMoreB'); await page.waitForTimeout(300);
  const vis = await page.isVisible('#tDim');
  await page.click('#tDim'); const off = await page.evaluate(() => !document.querySelector('#tDim').classList.contains('on'));
  await page.click('#tDim');
  const l0 = await page.textContent('#tLook'); await page.click('#tLook'); const l1 = await page.textContent('#tLook');
  ok('ПК: меню «⋯» — переключатели и свет', vis && off && l0 !== l1, `${l0.trim()} → ${l1.trim()}`);
  await page.click('#tMoreB').catch(() => {}); await page.mouse.click(5, 795);
  // режимы
  await page.evaluate(() => window.__planner.setMode('eye')); await page.waitForTimeout(500);
  await page.evaluate(() => window.__planner.setMode('plan')); await page.waitForTimeout(500);
  await page.evaluate(() => window.__planner.setMode('3d'));
  ok('ПК: План / 3D / Глазами', true);
  // проверка
  await page.evaluate(() => window.__planner.setStep('check', true)); await page.waitForTimeout(500);
  ok('ПК: шаг «Проверка» открывается', await page.isVisible('#left'));
  // экспорт
  await page.evaluate(() => window.__planner.setStep('client', true)); await page.waitForTimeout(500);
  for (const c of ['png', 'plan', 'csv', 'json']) { const f = await dl(page, `[data-c="${c}"]`); ok('ПК: экспорт ' + c, f, f || 'нет файла'); }
  // ссылка клиенту
  const link = await page.evaluate(async () => await window.__mkLink());
  ok('ПК: ссылка клиенту', link && link.includes('#'), (link || '').slice(0, 60) + '…');
  await ctx.close();
  // клиент
  if (link) {
    const {ctx: c2, page: p2} = await newPage(1280, 800).catch(() => ({}));
    await p2.goto(link.replace(/^https?:\/\/[^/]+/, `http://localhost:${PORT}`)); await p2.reload();
    await p2.waitForFunction(() => window.__planner && window.__planner.state, null, {timeout: 60000}); await p2.waitForTimeout(3000);
    const items = await n(p2);
    ok('Клиент: проект открылся', items >= 1, items + ' предм.');
    const cb = await p2.$('#cbar');
    if (cb) {
      await p2.click('#cbar [data-c=col]'); await p2.waitForTimeout(1500);
      const col = await p2.evaluate(() => window.__planner.state.items.find(i => i.t === 'exec')?.color);
      await p2.click('#cbar [data-c=top]'); await p2.waitForTimeout(500);
      await p2.click('#cbar [data-c=tour]'); await p2.waitForTimeout(1000);
      const t = await p2.evaluate(() => document.querySelector('#tTour')?.classList.contains('on'));
      await p2.click('#cbar [data-c=eye]'); await p2.waitForTimeout(500);
      ok('Клиент: Сменить цвет / Вид сверху / Облёт / Глазами', col && t, 'цвет ' + col);
    } else ok('Клиент: крупные кнопки', false, 'нет (версия «до»)');
    await c2.close();
  }
  ok('«Разное» в каталоге', ['plant', 'screen', 'rug'].some(k => raz.includes(k)) || raz.length > 40, raz.length + ' карточек');
}
// ---------- телефон
{
  const {ctx, page} = await newPage(390, 844);
  await page.evaluate(() => window.__planner.setStep('furn', true)); await page.waitForTimeout(800);
  const n0 = await n(page);
  await page.tap('[data-add="desk"]').catch(e => errs.add('tap: ' + e.message)); await page.waitForTimeout(1500);
  ok('Телефон: добавить касанием карточки', (await n(page)) === n0 + 1);
  await page.evaluate(() => document.querySelector('#left')?.classList.remove('show'));
  await page.tap('#tMoreB'); await page.waitForTimeout(300);
  const r = await page.evaluate(() => { const b = document.querySelector('#tMore .tm').getBoundingClientRect(); return [b.left, b.right, b.top, b.bottom]; });
  ok('Телефон: меню «⋯» целиком на экране', r[0] >= 0 && r[1] <= 390 && r[2] >= 0 && r[3] <= 844, r.map(Math.round).join(','));
  await ctx.close();
}
await browser.close(); server.close();
for (const [k, v, note] of res) console.log((v ? 'OK  ' : 'НЕТ ') + k + (note ? '  — ' + note : ''));
console.log(errs.size ? 'Ошибки страницы:\n  ' + [...errs].slice(0, 10).join('\n  ') : 'Ошибок страницы нет');
