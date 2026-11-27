// Проверка пакета для хостинга: PHP-сервер + planner/ из пакета + заглушка planner_api.php.
//   node scripts/deploy_test.mjs <папка deploy> [--three <node_modules/three>]
// 1) менеджер (cookie панели) — модели приходят через models.php (200);
// 2) аноним — models.php отвечает 403, планировщик работает на прежних моделях без ошибок.
import {createRequire} from 'node:module';
import {spawn} from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';

const {chromium} = createRequire(import.meta.url)('playwright');
const DEPLOY = path.resolve(process.argv[2]);
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const THREE_DIR = arg('--three', null);
const site = fs.mkdtempSync(path.join(os.tmpdir(), 'site-'));
fs.mkdirSync(path.join(site, 'manager'), {recursive: true});
fs.cpSync(path.join(DEPLOY, 'planner'), path.join(site, 'manager', 'planner'), {recursive: true});
fs.writeFileSync(path.join(site, 'manager', 'planner', 'planner_api.php'), `<?php
header('Content-Type: application/json');
$in = json_decode(file_get_contents('php://input'), true) ?: [];
$mgr = ($_COOKIE['sess'] ?? '') === 'good';
if (($in['action'] ?? '') === 'list') { echo json_encode($mgr ? ['ok'=>true,'projects'=>[],'me'=>'Тест'] : ['ok'=>false]); exit; }
if (($_GET['action'] ?? '') === 'get') { echo json_encode(['ok'=>false]); exit; }
echo json_encode(['ok'=>false]);`);
const php = spawn('php', ['-S', '127.0.0.1:8098', '-t', site], {env: {...process.env, PHP_CLI_SERVER_WORKERS: '4'}, stdio: 'ignore'});
await new Promise(r => setTimeout(r, 1200));
const MIME = {'.js': 'text/javascript', '.wasm': 'application/wasm'};
const browser = await chromium.launch({args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});

async function run(label, cookie) {
  const ctx = await browser.newContext({viewport: {width: 1500, height: 900}});
  if (cookie) await ctx.addCookies([{name: 'sess', value: 'good', domain: '127.0.0.1', path: '/'}]);
  const page = await ctx.newPage();
  const errs = [], codes = {};
  page.on('pageerror', e => errs.push(e.message));
  page.on('response', r => { if (r.url().includes('models.php')) codes[r.status()] = (codes[r.status()] || 0) + 1; });
  if (THREE_DIR) await page.route('https://cdn.jsdelivr.net/npm/three@0.163.0/**', route => {
    const f = path.join(THREE_DIR, route.request().url().replace('https://cdn.jsdelivr.net/npm/three@0.163.0/', ''));
    if (!fs.existsSync(f)) return route.fulfill({status: 404});
    route.fulfill({status: 200, contentType: MIME[path.extname(f)] || 'application/octet-stream', body: fs.readFileSync(f)});
  });
  await page.addInitScript(() => { try { localStorage.setItem('plan_onb', '1'); } catch (_) {} });
  await page.goto('http://127.0.0.1:8098/manager/planner/index.html');
  await page.waitForFunction(() => window.__planner && window.__planner.state, null, {timeout: 60000});
  await page.evaluate(() => { const pl = window.__planner; pl.preset('office'); pl.loadState(pl.state); pl.setMode('3d'); });
  await page.waitForTimeout(7000);
  const out = path.join(path.dirname(DEPLOY), `deploy_test_${label}.png`);
  await page.locator('#cv').screenshot({path: out});
  console.log(`${label}: ответы models.php ${JSON.stringify(codes)}; ошибок страницы: ${errs.length}${errs.length ? ' — ' + errs.slice(0, 3).join(' | ') : ''}`);
  await ctx.close();
}
await run('manager', true);
await run('anonymous', false);
await browser.close();
php.kill();
