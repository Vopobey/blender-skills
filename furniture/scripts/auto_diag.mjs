// Диагностика автоподбора расстановки: 8 тестовых комнат × сценарии, скриншоты 3D и плана, метрики.
//   node scripts/auto_diag.mjs --file index.html --out renders/auto/before [--three <node_modules/three>] [--only R2] [--seed 0]
// Мебель добавляется как у менеджера (addItem — к центру комнаты), затем autoPlace с настройками окна по умолчанию
// (или --opts '{"staff":"quad"}'). Метрики считает этот скрипт сам, независимо от алгоритма.
import {createRequire} from 'node:module';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const {chromium} = createRequire(import.meta.url)('playwright');
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const FILE = arg('--file', 'index.html'), OUT = path.join(ROOT, arg('--out', 'renders/auto/before'));
const THREE_DIR = arg('--three', null), PORT = +arg('--port', 8783), ONLY = arg('--only', null), SCN = arg('--scen', null);
const OPTS = JSON.parse(arg('--opts', '{}')), SHOTS = !process.argv.includes('--no-shots');
fs.mkdirSync(OUT, {recursive: true});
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

// ---------------------------------------------------------------- комнаты (м, точки по часовой на плане)
const rect = (w, d) => [[-w / 2, -d / 2], [w / 2, -d / 2], [w / 2, d / 2], [-w / 2, d / 2]];
function arcRoom() { // как «фрунзе28-2»: 8132×6995, 25 стен (21 сегмент дуги), высота 2900
  const W = 8.132, D = 6.995, x0 = -W / 2, z0 = -D / 2, R = 4.4, n = 21, pts = [];
  pts.push([x0, z0], [x0 + W - R, z0]);
  for (let i = 1; i < n; i++) { const a = -Math.PI / 2 + (Math.PI / 2) * i / n; pts.push([x0 + W - R + R * Math.cos(a), z0 + R + R * Math.sin(a)]); }
  pts.push([x0 + W, z0 + R], [x0 + W, z0 + D], [x0, z0 + D]);
  return pts;
}
const ROOMS = [
  {id: 'R1', name: '3×3', pts: rect(3, 3), h: 2.7, open: [['window', 0, 0, 1.4], ['door', 2, 0.6, 0.9]]},
  {id: 'R2', name: '5×4', pts: rect(5, 4), h: 2.7, open: [['window', 0, 0.3, 1.6], ['door', 2, -1.4, 0.9]]},
  {id: 'R3', name: '8×6', pts: rect(8, 6), h: 2.8, open: [['window', 0, -1.8, 1.6], ['window', 0, 1.8, 1.6], ['door', 2, 2.6, 0.9]]},
  {id: 'R4', name: '12×8', pts: rect(12, 8), h: 3.0, open: [['window', 0, -4, 1.8], ['window', 0, 0, 1.8], ['window', 0, 4, 1.8], ['window', 1, 0, 1.8], ['door', 2, 4.6, 1.0]]},
  {id: 'R5', name: 'Г-образная 8×7', pts: [[-4, -3.5], [4, -3.5], [4, 0.5], [1, 0.5], [1, 3.5], [-4, 3.5]], h: 2.8, open: [['window', 0, -1, 1.6], ['window', 0, 2.2, 1.4], ['door', 4, 0.8, 0.9]]},
  {id: 'R6', name: 'Радиусная стена (как «фрунзе28-2»)', pts: null, h: 2.9, open: 'arc', cols: [[-1.2, -0.6], [1.6, 1.4]]},
  {id: 'R7', name: 'С колоннами 9×7', pts: rect(9, 7), h: 3.0, open: [['window', 0, -2.5, 1.6], ['window', 0, 2.5, 1.6], ['door', 2, -3.4, 0.9]], cols: [[-1.5, 0], [1.5, 0], [4.3, 1.5]]},
  {id: 'R8', name: '7×5: дверь и три окна', pts: rect(7, 5), h: 2.8, open: [['window', 0, -2.3, 1.4], ['window', 0, 0, 1.4], ['window', 0, 2.3, 1.4], ['door', 3, 1.2, 0.9]]},
];
ROOMS[5].pts = arcRoom();
// R9: 8×6, правая стена — дуга R≈4000 мм наружу (16 сегментов по ~0,42 м), окна по дуге, дверь слева
function arcRoom9() { const C = [4 - Math.sqrt(16 - 9), 0], R = 4, a0 = Math.asin(3 / 4), pts = [[-4, -3]];
  for (let k = 0; k <= 16; k++) { const a = -a0 + 2 * a0 * k / 16; pts.push([C[0] + R * Math.cos(a), C[1] + R * Math.sin(a)]); }
  pts.push([-4, 3]); return pts; }
ROOMS.push({id: 'R9', name: 'Дуга R≈4000 мм (8×6 + дуга)', pts: arcRoom9(), h: 2.8, open: [['window', 4, 0, .35], ['window', 8, 0, .35], ['window', 12, 0, .35], ['door', 18, 1.0, 0.9]]});
// ---------------------------------------------------------------- сценарии
const os = n => [['desk', n], ['chair', n], ['dscreen', Math.ceil(n / 2)], ['screen', 2], ['wardrobe', Math.ceil(n / 6) + 1]];
const SCEN = {
  exec: {name: 'Кабинет руководителя', items: [['exec', 1], ['chairx', 1], ['visitor', 2], ['sofa2', 1], ['wardrobe', 2], ['brief', 1]]},
  os6: {name: 'Open space 6', items: os(6)},
  os12: {name: 'Open space 12', items: os(12)},
  os20: {name: 'Open space 20', items: os(20)},
  meet: {name: 'Переговорная 2,4 м × 8', items: [['conf', 1], ['chair', 8]]},
  lounge: {name: 'Зона отдыха', items: [['rug', 1], ['sofa3', 1], ['armchair', 2], ['coffee', 1]]},
  arc: {name: 'Хранение и столы у дуги', items: [['credenza', 3], ['serv', 2], ['wardrobe', 2], ['desk', 4], ['chair', 4]]},
};
const PLAN = {R1: ['exec', 'meet', 'lounge'], R2: ['exec', 'os6', 'meet', 'lounge'], R3: ['exec', 'os6', 'os12', 'meet', 'lounge'],
  R4: ['os12', 'os20', 'meet', 'lounge'], R5: ['exec', 'os6', 'os12', 'lounge'], R6: ['exec', 'os6', 'os12', 'meet', 'lounge'],
  R7: ['os6', 'os12', 'os20', 'meet'], R8: ['exec', 'os6', 'os12', 'meet', 'lounge'], R9: ['exec', 'os6', 'os12', 'lounge']};

const browser = await chromium.launch({args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
// --cpu N — замедлить процессор в N раз (оценка телефона), --phone — экран 390×844
const PHONE = process.argv.includes('--phone'), CPU = +arg('--cpu', 1);
const page = await browser.newPage(PHONE ? {viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true} : {viewport: {width: 1760, height: 900}, deviceScaleFactor: 1});
if (CPU > 1) { const cdp = await page.context().newCDPSession(page); await cdp.send('Emulation.setCPUThrottlingRate', {rate: CPU}); }
const errs = new Set();
page.on('pageerror', e => errs.add(e.message));
if (THREE_DIR) await page.route('https://cdn.jsdelivr.net/npm/three@0.163.0/**', route => {
  const f = path.join(THREE_DIR, route.request().url().replace('https://cdn.jsdelivr.net/npm/three@0.163.0/', ''));
  if (!fs.existsSync(f)) return route.fulfill({status: 404});
  route.fulfill({status: 200, contentType: MIME[path.extname(f)] || 'application/octet-stream', body: fs.readFileSync(f)});
});
await page.addInitScript(() => { try { localStorage.setItem('plan_onb', '1'); } catch (_) {} });
page.on('load', () => page.addStyleTag({content: '#hint,#toast,.tools,#vbar,#status,#fab,#ctitle,#cbar,aside,header,.topbar{visibility:hidden!important}'}).catch(() => {}));
await page.goto(`http://localhost:${PORT}/planner/index.html`);
await page.waitForFunction(() => window.__planner && window.__planner.state, null, {timeout: 60000});
await page.waitForTimeout(1500);

// ---------------------------------------------------------------- метрики (в странице)
const METRICS = () => {
  const pl = window.__planner, P = pl.state, C = pl.CAT, PI = Math.PI;
  const pts = P.room.pts, n = pts.length;
  const pin = (x, z) => { let c = false; for (let i = 0, j = n - 1; i < n; j = i++) { const [xi, zi] = pts[i], [xj, zj] = pts[j]; if ((zi > z) !== (zj > z) && x < (xj - xi) * (z - zi) / (zj - zi) + xi) c = !c; } return c; };
  const W = pts.map((a, i) => { const b = pts[(i + 1) % n], dx = b[0] - a[0], dz = b[1] - a[1], L = Math.hypot(dx, dz), dir = [dx / L, dz / L];
    let nn = [-dir[1], dir[0]]; const m = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]; if (!pin(m[0] + nn[0] * .05, m[1] + nn[1] * .05)) nn = [-nn[0], -nn[1]]; return {a, b, L, dir, n: nn, m}; });
  const rv = (lx, lz, R) => [lx * Math.cos(R) + lz * Math.sin(R), -lx * Math.sin(R) + lz * Math.cos(R)];
  const box = (x, z, w, d, R) => [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([sx, sz]) => { const [a, b] = rv(sx * w / 2, sz * d / 2, R); return [x + a, z + b]; });
  const corners = it => box(it.x, it.z, it.w, it.d, it.rot);
  const sat = (A, B) => { for (const P2 of [A, B]) for (let i = 0; i < 4; i++) { const p = P2[i], q = P2[(i + 1) % 4], ax = [q[1] - p[1], p[0] - q[0]];
    const pa = A.map(v => v[0] * ax[0] + v[1] * ax[1]), pb = B.map(v => v[0] * ax[0] + v[1] * ax[1]);
    if (Math.max(...pa) <= Math.min(...pb) + 1e-3 || Math.max(...pb) <= Math.min(...pa) + 1e-3) return false; } return true; };
  const segD = (p, a, b) => { const dx = b[0] - a[0], dz = b[1] - a[1], t = Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dz) / (dx * dx + dz * dz))); return Math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dz); };
  const minWall = cs => Math.min(...cs.map(c => Math.min(...W.map(w => segD(c, w.a, w.b)))));
  const items = P.items.filter(i => C[i.t] && !C[i.t].obst && !C[i.t].flat);
  const bid = i => (C[i.t] || {}).base || i.base || i.t, cat = i => (C[bid(i)] || C[i.t] || {}).cat;
  const D = {};
  // 1. пересечения и выход за стены (по планировщику)
  D.overlaps = pl.conf().length;
  const nm = id => { const i = P.items.find(q => q.id === id); return i ? (i.name || C[i.t].name) + '@' + (i.elev || 0) : id; };
  D.confPairs = pl.conf().map(c => nm(c.a) + ' × ' + nm(c.b) + ' ' + (c.k || ''));
  D.narrow = pl.nar || 0;
  // 2. двери (проём шириной двери, глубиной ширина+0,3 м внутрь) и окна (0,45 м перед окном — высокая мебель >1 м)
  let doorBlk = 0, winBlk = 0; const doorPos = [], winPos = [];
  for (const o of P.openings) { const w = W[o.wall]; if (!w) continue; const cx = w.m[0] + w.dir[0] * o.x, cz = w.m[1] + w.dir[1] * o.x, R = Math.atan2(w.dir[0], w.dir[1]) - PI / 2;
    const dep = o.type === 'door' ? o.w + .3 : .45; const zb = box(cx + w.n[0] * dep / 2, cz + w.n[1] * dep / 2, o.w, dep, Math.atan2(-w.dir[1], w.dir[0]));
    (o.type === 'door' ? doorPos : winPos).push([cx, cz]);
    for (const it of items) { if (o.type !== 'door' && it.h <= 1.0) continue; if (sat(corners(it), zb)) { if (o.type === 'door') doorBlk++; else winBlk++; } } }
  for (const c of P.items.filter(i => C[i.t] && C[i.t].obst)) {}
  D.doorBlocked = doorBlk; D.winBlocked = winBlk;
  // 3. не параллельно ближайшей стене
  const wallAng = (x, z) => { let best = null, bd = 1e9; for (const w of W) { const d = segD([x, z], w.a, w.b); if (d < bd) { bd = d; best = w; } } return Math.atan2(best.dir[1], best.dir[0]); };
  const angOff = (r, a) => { let d = ((r + a) % (PI / 2) + PI / 2) % (PI / 2); return Math.min(d, PI / 2 - d); };
  // параллельно ближайшей стене или главной (самой длинной) стене комнаты — у дуги мебель ставят ровно по прямым стенам
  const mainW = W.reduce((a, b) => b.L > a.L ? b : a), mainA = Math.atan2(mainW.dir[1], mainW.dir[0]);
  // у дуги (короткие сегменты < 1 м) — по касательной: допуск 0,06 рад (половина угла между сегментами)
  const nearW = (x, z) => { let best = null, bd = 1e9; for (const w of W) { const d = segD([x, z], w.a, w.b); if (d < bd) { bd = d; best = w; } } return best; };
  D.notParallel = items.filter(i => { if (bid(i) === 'round') return false; const w = nearW(i.x, i.z); const tol = w.L < 1 ? .06 : .03; return angOff(i.rot, Math.atan2(w.dir[1], w.dir[0])) > tol && angOff(i.rot, mainA) > 0.03; }).length;
  // 4. кресло без стола (дальше 0,35 м от края любого стола)
  const tables = items.filter(i => cat(i) === 'Столы' && i.h > .6);
  const chairs = items.filter(i => ['chair', 'chairx'].includes(bid(i)));
  const edge = (p, t) => { const [lx, lz] = rv(p[0] - t.x, p[1] - t.z, -t.rot); return Math.hypot(Math.max(0, Math.abs(lx) - t.w / 2), Math.max(0, Math.abs(lz) - t.d / 2)); };
  D.chairNoDesk = chairs.filter(c => !tables.some(t => edge([c.x, c.z], t) < .6)).length; // центр кресла дальше 0,6 м от края стола
  // 5. шкафы не у стены (задняя грань дальше 0,15 м от стены)
  const tall = items.filter(i => cat(i) === 'Хранение' && i.h >= 1.1);
  D.storeOffWall = tall.filter(i => minWall(corners(i)) > .15).length;
  // 6. ряды: столы (рабочие), не выровненные ни с одним другим (центр/край по x или z в пределах 2 см)
  const desks = items.filter(i => ['desk', 'desk160', 'bench2', 'bench4'].includes(bid(i)));
  const al = (a, b) => [[a.x, b.x], [a.z, b.z]].some(([p, q]) => Math.abs(p - q) < .02);
  D.deskUnaligned = desks.length > 1 ? desks.filter(a => !desks.some(b => b !== a && al(a, b))).length : 0;
  // 7. свет: рабочее место лицом к окну или спиной (±35°) — должно быть боком
  const face = c => [-Math.sin(c.rot), -Math.cos(c.rot)]; // направление взгляда сидящего: к столу
  const lookAt = c => { let best = null, bd = 1e9; for (const t of tables) { const d = Math.hypot(t.x - c.x, t.z - c.z); if (d < bd) { bd = d; best = t; } } if (!best) return null; const L = Math.hypot(best.x - c.x, best.z - c.z) || 1; return [(best.x - c.x) / L, (best.z - c.z) / L]; };
  const deskOf = c => { let best = null, bd = 1e9; for (const t of tables) { const d = Math.hypot(t.x - c.x, t.z - c.z); if (d < bd) { bd = d; best = t; } } return best; };
  // свет считается от «главной» стены с окнами (где окна в сумме шире); окна на коротких сегментах дуги — одна стена
  const wg = new Map(); P.openings.filter(o => o.type !== 'door').forEach(o => { const w = W[o.wall]; if (!w) return; const key = w.L < 1 ? 'arc' : 'w' + o.wall; const cx = w.m[0] + w.dir[0] * o.x, cz = w.m[1] + w.dir[1] * o.x;
    const g = wg.get(key) || {sum: 0, pos: [], n: w.n}; g.sum += o.w; g.pos.push([cx, cz]); wg.set(key, g); });
  const mainG = [...wg.entries()].sort((a, b) => b[1].sum - a[1].sum)[0];
  // центр дуги: окружность через первую, среднюю и последнюю вершины цепочки коротких стен
  const sh = W.map((w, i) => w.L < 1 ? i : -1).filter(i => i >= 0); let arcC = [0, 0];
  if (sh.length >= 4) { const A = W[sh[0]].a, M = W[sh[Math.floor(sh.length / 2)]].a, Bv = W[sh[sh.length - 1]].b; const [ax, az] = A, [bx, bz] = M, [cx, cz] = Bv; const dd = 2 * (ax * (bz - cz) + bx * (cz - az) + cx * (az - bz));
    if (Math.abs(dd) > 1e-9) arcC = [((ax * ax + az * az) * (bz - cz) + (bx * bx + bz * bz) * (cz - az) + (cx * cx + cz * cz) * (az - bz)) / dd, ((ax * ax + az * az) * (cx - bx) + (bx * bx + bz * bz) * (ax - cx) + (cx * cx + cz * cz) * (bx - ax)) / dd]; }
  let lightBad = 0; for (const c of chairs.filter(c => bid(c) === 'chair')) { const f = lookAt(c); if (!f || !mainG) continue; const t = deskOf(c); if (t && ['conf', 'round'].includes(bid(t))) continue; // переговорная — не рабочее место
    const all = winPos; const wn = all.reduce((a, b) => Math.hypot(b[0] - c.x, b[1] - c.z) < Math.hypot(a[0] - c.x, a[1] - c.z) ? b : a); if (Math.hypot(wn[0] - c.x, wn[1] - c.z) > 6) continue;
    let dir; if (mainG[0] === 'arc') { const L = Math.hypot(arcC[0] - c.x, arcC[1] - c.z) || 1; dir = [(arcC[0] - c.x) / L, (arcC[1] - c.z) / L]; /* у дуги — к её центру */ } else dir = [-mainG[1].n[0], -mainG[1].n[1]];
    if (Math.abs(f[0] * dir[0] + f[1] * dir[1]) > Math.cos(35 * PI / 180)) lightBad++; }
  D.lightNotSide = lightBad;
  // 8. руководитель спиной к двери
  let execBack = 0; for (const c of chairs.filter(c => bid(c) === 'chairx')) { const f = lookAt(c); if (!f || !doorPos.length) continue; const d = doorPos[0], L = Math.hypot(d[0] - c.x, d[1] - c.z); if ((f[0] * (d[0] - c.x) + f[1] * (d[1] - c.z)) / L < -0.3) execBack++; }
  D.execBackToDoor = execBack;
  // 9. стулья посетителей не у стола руководителя / переговорного
  // экран на стол стоит на полу (не на столе)
  D.screenOnFloor = items.filter(i => bid(i) === 'dscreen' && !((i.elev || 0) > .6 && tables.some(t => edge([i.x, i.z], t) < .05))).length;
  // посетитель со стороны руководителя (на одной стороне стола с креслом руководителя)
  const ex = tables.find(t => bid(t) === 'exec'), cx = chairs.find(c => bid(c) === 'chairx');
  const side = (p, t) => rv(p.x - t.x, p.z - t.z, -t.rot)[1];
  D.visitorExecSide = ex && cx ? items.filter(i => bid(i) === 'visitor' && Math.sign(side(i, ex)) === Math.sign(side(cx, ex)) && edge([i.x, i.z], ex) < .9).length : 0;
  D.visitorFar = items.filter(i => bid(i) === 'visitor' && !tables.some(t => edge([i.x, i.z], t) < .9)).length;
  // 10. переговорная: кресла вокруг стола (кол-во в 0,35 м от края)
  // 11. зона отдыха: кресла/диван в 1,2 м от журнального стола, ковёр под ней
  const cof = items.find(i => bid(i) === 'coffee');
  D.loungeScattered = cof ? items.filter(i => ['sofa3', 'sofa2', 'armchair'].includes(bid(i)) && edge([i.x, i.z], cof) > 1.2).length : 0;
  const rug = P.items.find(i => i.t === 'rug'); D.rugNotUnder = rug && cof ? (edge([cof.x, cof.z], rug) > 0 ? 1 : 0) : 0;
  return D;
};

const rows = [];
const shot = async name => { if (!SHOTS) return; await page.waitForTimeout(500); await page.locator('#cv').screenshot({path: path.join(OUT, name + '.png')}); };
for (const R of ROOMS) {
  if (ONLY && !ONLY.split(',').includes(R.id)) continue;
  for (const sk of (SCN ? SCN.split(',') : PLAN[R.id])) {
    const S = SCEN[sk];
    const res = await page.evaluate(async ({R, S, OPTS}) => {
      const pl = window.__planner; pl.preset('blank'); const P = pl.state;
      P.name = R.name; P.room.pts = R.pts; P.room.h = R.h; P.items = []; P.openings = [];
      const n = R.pts.length;
      if (R.open === 'arc') { // окна по дуге (сегменты 3, 8, 13, 18), дверь на левой стене
        for (const i of [3, 8, 13, 18]) P.openings.push({id: 'w' + i, type: 'window', wall: i, x: 0, w: .3, h: 1.6, sill: .8});
        P.openings.push({id: 'd1', type: 'door', wall: n - 1, x: 0.8, w: 0.9, h: 2.05, sill: 0});
      } else R.open.forEach(([t, wall, x, w], k) => P.openings.push(t === 'door' ? {id: 'o' + k, type: t, wall, x, w, h: 2.05, sill: 0} : {id: 'o' + k, type: t, wall, x, w, h: 1.5, sill: .85}));
      pl.loadState(P);
      for (const c of (R.cols || [])) { const it = pl.addItem('column', {x: c[0], z: c[1]}); it.x = c[0]; it.z = c[1]; }
      for (const [t, k] of S.items) for (let i = 0; i < k; i++) pl.addItem(t);
      pl.loadState(pl.state); pl.select(null);
      const t0 = performance.now(); const r = await pl.autoPlace(OPTS); const ms = performance.now() - t0; if (r) { r.S = null; r.ap = window.__ap; window.__ap = null; }
      pl.select(null); pl.setMode('3d');
      return {r, ms: Math.round(ms), n: pl.state.items.filter(i => !pl.CAT[i.t].obst).length};
    }, {R, S, OPTS});
    await page.waitForTimeout(400);
    const m = await page.evaluate(METRICS);
    const tag = `${R.id}_${sk}`;
    await page.evaluate(() => { window.__planner.setMode('3d'); document.querySelector('#tFit').click(); });
    await page.waitForTimeout(1800);
    await shot(tag + '_3d');
    await page.evaluate(() => { window.__planner.setMode('plan'); document.querySelector('#tFit').click(); });
    await shot(tag + '_plan');
    rows.push({room: R.id, roomName: R.name, scen: sk, scenName: S.name, items: res.n, placed: res.r.placed, total: res.r.total, fail: res.r.fail, tight: res.r.tight, split: res.r.split, ms: res.ms, prof: res.r.prof, ap: res.r.ap, tried: res.r.tried, variant: res.r.variant, variants: res.r.variants, top: res.r.top, issues: res.r.issues, ...m});
    process.stdout.write('.');
  }
}
await browser.close(); server.close();
fs.writeFileSync(path.join(OUT, '_metrics.json'), JSON.stringify({rows, errors: [...errs]}, null, 1));
console.log('\n' + rows.length + ' прогонов' + (errs.size ? '\nОшибки:\n  ' + [...errs].join('\n  ') : ', ошибок страницы нет'));
