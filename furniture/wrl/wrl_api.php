<?php
/**
 * wrl_api.php — приём моделей поставщика (.wrl) для планировщика felix39.ru. Лежит рядом с planner/index.html.
 * Разбор .wrl делается в браузере (wrl_parse.js, wrl_import.js); сюда приходит уже лёгкий результат (.glb + описание)
 * и, для архива, исходный файл. Всё хранится в той же закрытой папке моделей, что отдаёт models.php
 * (вне сайта: ../../planner_models, или planner/models под запретом .htaccess). Исходники .wrl — в подпапке wrl_src,
 * models.php их не отдаёт никому (имя с «/» не проходит его проверку).
 *
 * Доступ: только администратор или маркетолог, вошедший в панель /manager; запросы на изменение — POST,
 * с ключом сессии (?sessid=) и только с этого же сайта. Загрузка частями по 1 МБ с докачкой.
 *
 * Действия (?action=):
 *   hello   GET   кто я, можно ли загружать, ключ сессии, лимиты PHP хостинга
 *   list    GET   загруженные модели (wrl_index.json)
 *   log     GET   журнал загрузок (последние 200 записей)
 *   status  POST  {up, kind} -> сколько байт уже принято (для докачки)
 *   chunk   POST  ?up=&kind=&off=   тело запроса = очередной кусок файла
 *   commit  POST  {up, item:{...}}  проверить принятые файлы и внести модель в базу (с миниатюрой, если прислана)
 *   tex     POST  {up, sha1, name, src_sha1, bind:[...]}  принять сжатую текстуру (.jpg) и привязать к именам из моделей
 *   bind    POST  {name, tex}       привязать имя текстуры из модели (tiara.JPG) к уже загруженной картинке; запоминается
 *   unbind  POST  {name}            снять привязку
 * Текстуры: t_<имя>_<хэш>.jpg в папке моделей, список и привязки — wrl_tex.json (одна картинка хранится один раз).
 */
define('STOP_STATISTICS', true);
define('NO_KEEP_STATISTIC', 'Y');
define('NO_AGENT_STATISTIC', 'Y');
define('DisableEventsCheck', true);
define('NOT_CHECK_PERMISSIONS', true);
define('SBMGR_LIB', true);
header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
header('X-Content-Type-Options: nosniff');
header('X-Robots-Tag: noindex, nofollow');
@ini_set('display_errors', '0');

const CHUNK_MAX = 1048576 + 1024;          // кусок не больше 1 МБ
const LIM = ['glb' => 4194304, 'meta' => 262144, 'src' => 33554432, 'thumb' => 262144, 'tex' => 2097152];   // .glb до 4 МБ, описание 256 КБ, исходник 32 МБ, миниатюра 256 КБ, текстура 2 МБ
const MAX_TEX = 2000;                      // сколько картинок-текстур всего
const MAX_MODELS = 3000;                   // сколько моделей поставщика всего можно хранить

function out($a, $code = 200) { http_response_code($code); echo json_encode($a, JSON_UNESCAPED_UNICODE); exit; }
function fail($msg, $code = 400) { out(['ok' => false, 'message' => $msg], $code); }

$DR = rtrim((string)($_SERVER['DOCUMENT_ROOT'] ?? ''), '/');
if ($DR === '' || !is_file($DR . '/bitrix/modules/main/include/prolog_before.php')) { fail('Не найден Битрикс', 500); }
require $DR . '/bitrix/modules/main/include/prolog_before.php';
$LIB = $DR . '/local/ajax/sbmgr/lib.php';
if (!is_file($LIB)) { fail('Не найдена серверная часть панели', 500); }
require_once $LIB;
$role = function_exists('sbmgr_role') ? (string)sbmgr_role() : '';
$can = in_array($role, ['admin', 'marketer'], true);

/* ---------- папка моделей: та же, что у models.php ---------- */
function models_dir() {
    $c = [dirname($_SERVER['DOCUMENT_ROOT'] ?? __DIR__, 2) . '/planner_models', __DIR__ . '/models'];
    foreach ($c as $d) { if (is_dir($d) && is_file($d . '/index.json')) { return $d; } }
    return null;
}
function same_site() {
    $src = (string)($_SERVER['HTTP_ORIGIN'] ?? '') ?: (string)($_SERVER['HTTP_REFERER'] ?? '');
    if ($src === '') { return false; }
    $host = (string)parse_url($src, PHP_URL_HOST); $mine = (string)preg_replace('/:\d+$/', '', (string)($_SERVER['HTTP_HOST'] ?? ''));
    return $host !== '' && strcasecmp($host, $mine) === 0;
}
function ini_bytes($v) { $v = trim((string)$v); $n = (float)$v; $u = strtolower(substr($v, -1)); return (int)($n * ($u === 'g' ? 1073741824 : ($u === 'm' ? 1048576 : ($u === 'k' ? 1024 : 1)))); }
function clean_id($s) {   // имя модели -> безопасный id: латиница, цифры, «_», до 40 знаков (как требует models.php)
    $s = strtolower((string)$s);
    $s = strtr($s, ['а'=>'a','б'=>'b','в'=>'v','г'=>'g','д'=>'d','е'=>'e','ё'=>'e','ж'=>'zh','з'=>'z','и'=>'i','й'=>'y','к'=>'k','л'=>'l','м'=>'m','н'=>'n','о'=>'o','п'=>'p','р'=>'r','с'=>'s','т'=>'t','у'=>'u','ф'=>'f','х'=>'h','ц'=>'c','ч'=>'ch','ш'=>'sh','щ'=>'sch','ы'=>'y','э'=>'e','ю'=>'yu','я'=>'ya','ь'=>'','ъ'=>'']);
    $s = trim(preg_replace('/[^a-z0-9]+/', '_', $s), '_');
    return $s === '' ? '' : substr('w_' . $s, 0, 40);
}
function clean_text($s, $max) { $s = preg_replace('/[\x00-\x1F\x7F<>]/u', ' ', (string)$s); return trim(mb_substr((string)$s, 0, $max)); }
function index_path($dir) { return $dir . '/wrl_index.json'; }
function index_read($dir) { $p = index_path($dir); $j = is_file($p) ? json_decode((string)file_get_contents($p), true) : null; return is_array($j) && isset($j['items']) ? $j : ['v' => 1, 'items' => []]; }
function tex_read($dir) { $p = $dir . '/wrl_tex.json'; $j = is_file($p) ? json_decode((string)file_get_contents($p), true) : null;
    if (!is_array($j)) { $j = []; } $j += ['v' => 1, 'textures' => [], 'bind' => [], 'manual' => []]; foreach (['textures', 'bind', 'manual'] as $k) { $j[$k] = (array)$j[$k]; } return $j; }
function json_save($p, $data) { $t = $p . '.new'; return @file_put_contents($t, json_encode($data, JSON_UNESCAPED_UNICODE), LOCK_EX) !== false && @rename($t, $p); }
function tex_key($n) { return mb_strtolower(clean_text(basename(str_replace('\\', '/', (string)$n)), 80)); }   // имя из модели без пути, без учёта регистра
function is_jpeg($p) { $h = (string)file_get_contents($p, false, null, 0, 3); return $h === "\xFF\xD8\xFF"; }
function log_add($dir, $row) { @file_put_contents($dir . '/wrl_log.jsonl', json_encode($row, JSON_UNESCAPED_UNICODE) . "\n", FILE_APPEND | LOCK_EX); }

$act = (string)($_GET['action'] ?? '');
$dir = models_dir();
// папка моделей внутри сайта (запасной вариант): закрыть прямой доступ, если ещё не закрыт
if ($dir) { $rt = realpath($DR); $rd = realpath($dir); if ($rt && $rd && strpos($rd, $rt) === 0 && !is_file($dir . '/.htaccess')) { @file_put_contents($dir . '/.htaccess', "Options -Indexes\n<IfModule mod_authz_core.c>\n    Require all denied\n    <FilesMatch \"^(site|supplier)\\.json$\">\n        Require all granted\n    </FilesMatch>\n</IfModule>\n<IfModule !mod_authz_core.c>\n    Order deny,allow\n    Deny from all\n    <FilesMatch \"^(site|supplier)\\.json$\">\n        Allow from all\n    </FilesMatch>\n</IfModule>\n"); } }

if ($act === 'hello') {
    if (!$USER->IsAuthorized()) { out(['ok' => false, 'can' => false]); }
    $lim = ['upload_max_filesize' => ini_get('upload_max_filesize'), 'post_max_size' => ini_get('post_max_size'), 'max_execution_time' => ini_get('max_execution_time'),
        'memory_limit' => ini_get('memory_limit'), 'zip' => class_exists('ZipArchive'), 'zlib' => function_exists('gzdecode'), 'php' => PHP_VERSION];
    $chunk = min(1048576, max(65536, (int)(min(ini_bytes($lim['post_max_size']) ?: 1048576, ini_bytes($lim['upload_max_filesize']) ?: 1048576) * 0.8)));
    out(['ok' => true, 'role' => $role, 'can' => $can, 'sessid' => $can ? bitrix_sessid() : '', 'dir' => $dir ? (strpos(realpath($dir), realpath($DR)) === 0 ? 'в папке сайта (закрыта)' : 'вне сайта') : 'не найдена',
        'chunk' => $chunk, 'limits' => $lim, 'max' => LIM]);
}
if (!$can) { fail('Загружать модели поставщика может только администратор или маркетолог, вошедший в панель', 403); }
if (!$dir) { fail('Папка с моделями не найдена (см. инструкцию к планировщику)', 500); }
if ($act === 'log') {    // журнал загрузок: последние 200 записей, новые сверху (только админ и маркетолог; models.php его не отдаёт)
    $p = $dir . '/wrl_log.jsonl'; $rows = [];
    if (is_file($p)) { $sz = filesize($p); $fh = fopen($p, 'rb'); if ($sz > 524288) { fseek($fh, $sz - 524288); fgets($fh); }
        while (($l = fgets($fh)) !== false) { $r = json_decode($l, true); if (is_array($r)) { $rows[] = $r; } } fclose($fh); }
    out(['ok' => true, 'rows' => array_slice(array_reverse($rows), 0, 200)]);
}
if ($act === 'list') { $t = tex_read($dir); out(['ok' => true, 'tex' => $t] + index_read($dir)); }

/* ---------- всё, что меняет данные: только POST, ключ сессии, этот же сайт ---------- */
if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') { fail('Нужен POST', 405); }
if (!check_bitrix_sessid() || !same_site()) { fail('Страница устарела или запрос не с этого сайта. Обновите страницу.', 403); }
$tmp = $dir . '/.wrl_tmp';
if (!is_dir($tmp) && !@mkdir($tmp, 0750, true)) { fail('Нет прав на запись в папку моделей', 500); }
@file_put_contents($tmp . '/.htaccess', "Require all denied\nDeny from all\n");
foreach ((array)glob($tmp . '/*.part') as $old) { if (is_file($old) && filemtime($old) < time() - 86400) { @unlink($old); } }   // недокачанное старше суток

$up = (string)($_GET['up'] ?? ''); $kind = (string)($_GET['kind'] ?? '');
if ($act === 'bind' || $act === 'unbind') {
    $in = json_decode((string)file_get_contents('php://input'), true) ?: []; $k = tex_key($in['name'] ?? ''); if ($k === '') { fail('Пустое имя текстуры'); }
    $T = tex_read($dir);
    if ($act === 'bind') { $f = (string)($in['tex'] ?? ''); if (!isset($T['textures'][$f]) || !is_file($dir . '/' . $f)) { fail('Картинка не найдена на сервере'); } $T['bind'][$k] = $f;
        if (!empty($in['manual'])) { $T['manual'][$k] = 1; } else { unset($T['manual'][$k]); } }   // «вручную» — выбрано человеком, а не найдено по имени
    else { unset($T['bind'][$k], $T['manual'][$k]); }
    if (!json_save($dir . '/wrl_tex.json', $T)) { fail('Не удалось сохранить привязку', 500); }
    log_add($dir, ['ts' => time(), 'by' => clean_text($USER->GetFullName(), 80), 'act' => $act, 'name' => $k, 'tex' => $T['bind'][$k] ?? '']);
    out(['ok' => true, 'tex' => $T]);
}
if ($act === 'status' || $act === 'commit' || $act === 'tex') { $in = json_decode((string)file_get_contents('php://input'), true) ?: []; $up = (string)($in['up'] ?? $up); $kind = (string)($in['kind'] ?? $kind); }
if (!preg_match('/^[a-f0-9]{16,40}$/', $up)) { fail('Неверный номер загрузки'); }
$part = function ($k) use ($tmp, $up) { return $tmp . '/' . $up . '.' . $k . '.part'; };

if ($act === 'status') {
    if (!isset(LIM[$kind])) { fail('Неверный вид файла'); }
    clearstatcache(); out(['ok' => true, 'have' => is_file($part($kind)) ? filesize($part($kind)) : 0]);
}
if ($act === 'chunk') {
    if (!isset(LIM[$kind])) { fail('Неверный вид файла'); }
    $off = (int)($_GET['off'] ?? -1); $p = $part($kind); clearstatcache(); $have = is_file($p) ? filesize($p) : 0;
    if ($off !== $have) { out(['ok' => false, 'have' => $have, 'message' => 'Докачка с ' . $have], 409); }
    $data = file_get_contents('php://input', false, null, 0, CHUNK_MAX + 1);
    if ($data === false || $data === '') { fail('Пустой кусок'); }
    if (strlen($data) > CHUNK_MAX) { fail('Слишком большой кусок', 413); }
    if ($have + strlen($data) > LIM[$kind]) { @unlink($p); fail('Файл больше допустимого (' . round(LIM[$kind] / 1048576) . ' МБ)', 413); }
    if (file_put_contents($p, $data, FILE_APPEND | LOCK_EX) === false) { fail('Не удалось записать', 500); }
    clearstatcache(); out(['ok' => true, 'have' => filesize($p)]);
}
if ($act === 'tex') {
    $p = $part('tex'); if (!is_file($p)) { fail('Картинка не дошла: загрузите ещё раз'); }
    if (isset($in['sha1']) && !hash_equals((string)$in['sha1'], sha1_file($p))) { @unlink($p); fail('Картинка повреждена при передаче: загрузите ещё раз'); }
    $gi = @getimagesize($p);
    if (!is_jpeg($p) || !$gi || $gi[2] !== IMAGETYPE_JPEG || $gi[0] < 16 || $gi[1] < 16 || $gi[0] > 4096 || $gi[1] > 4096) { @unlink($p); fail('Это не картинка JPEG нужного размера'); }
    $T = tex_read($dir); $ss = preg_match('/^[a-f0-9]{40}$/', (string)($in['src_sha1'] ?? '')) ? $in['src_sha1'] : sha1_file($p);
    $file = null; foreach ($T['textures'] as $f => $e) { if (($e['src_sha1'] ?? '') === $ss && is_file($dir . '/' . $f)) { $file = $f; } }   // та же картинка уже есть
    $name = clean_text(basename(str_replace('\\', '/', (string)($in['name'] ?? 'texture'))), 80);
    if ($file === null) {
        if (count($T['textures']) >= MAX_TEX) { @unlink($p); fail('Достигнут предел числа текстур (' . MAX_TEX . ')'); }
        $slug = substr(trim(preg_replace('/[^a-z0-9]+/', '_', strtolower(preg_replace('/\.[^.]*$/', '', $name))), '_'), 0, 40) ?: 'tex';
        $file = 't_' . $slug . '_' . substr($ss, 0, 8) . '.jpg';
        if (!@rename($p, $dir . '/' . $file)) { fail('Не удалось сохранить картинку', 500); }
        $T['textures'][$file] = ['name' => $name, 'src_sha1' => $ss, 'w' => $gi[0], 'h' => $gi[1], 'kb' => (int)round(filesize($dir . '/' . $file) / 1024), 'ts' => time()];
    } else { @unlink($p); }
    foreach ((array)($in['bind'] ?? []) as $b) { $k = tex_key($b); if ($k !== '') { $T['bind'][$k] = $file; if (!empty($in['manual'])) { $T['manual'][$k] = 1; } else { unset($T['manual'][$k]); } } }
    if (!json_save($dir . '/wrl_tex.json', $T)) { fail('Не удалось обновить список текстур', 500); }
    log_add($dir, ['ts' => time(), 'by' => clean_text($USER->GetFullName(), 80), 'act' => 'tex', 'file' => $file, 'name' => $name, 'bind' => array_map('tex_key', (array)($in['bind'] ?? []))]);
    out(['ok' => true, 'file' => $file, 'tex' => $T]);
}
if ($act === 'commit') {
    $it = is_array($in['item'] ?? null) ? $in['item'] : []; $hash = is_array($in['sha1'] ?? null) ? $in['sha1'] : [];
    $id = clean_id($it['file'] ?? ''); if ($id === '') { fail('Пустое имя модели'); }
    $g = $part('glb'); $m = $part('meta'); $s = $part('src'); $th = $part('thumb');
    if (!is_file($g) || !is_file($m)) { fail('Файлы модели не дошли полностью: загрузите ещё раз'); }
    foreach (['glb' => $g, 'meta' => $m, 'src' => $s] as $k => $p) {
        if (is_file($p) && isset($hash[$k]) && !hash_equals((string)$hash[$k], sha1_file($p))) { fail('Файл повреждён при передаче (' . $k . '): загрузите ещё раз'); }
    }
    $gh = (string)file_get_contents($g, false, null, 0, 20);
    if (substr($gh, 0, 4) !== 'glTF' || unpack('V', substr($gh, 4, 4))[1] !== 2) { fail('Результат разбора не похож на модель .glb'); }
    $meta = json_decode((string)file_get_contents($m), true); if (!is_array($meta) || !isset($meta['size'])) { fail('Описание модели повреждено'); }
    if (is_file($s)) { $sh = (string)file_get_contents($s, false, null, 0, 20);
        if (!(substr($sh, 0, 2) === "\x1f\x8b" || strpos($sh, '#VRML V2.0') === 0)) { @unlink($s); fail('Исходный файл не похож на VRML 2.0'); } }
    $sz = $meta['size']; $w = (float)($sz['w'] ?? 0); $d = (float)($sz['d'] ?? 0); $h = (float)($sz['h'] ?? 0);
    if (!($w > 0.02 && $w < 20 && $d > 0.02 && $d < 20 && $h > 0.005 && $h < 6)) { fail('Странные габариты модели: проверьте единицы в файле'); }
    $idx = index_read($dir); $items = $idx['items']; $was = null;
    foreach ($items as $k => $e) { if (($e['id'] ?? '') === $id) { $was = $k; } }
    if ($was === null && count($items) >= MAX_MODELS) { fail('Достигнут предел числа моделей поставщика (' . MAX_MODELS . ')'); }
    if (is_file($th) && !is_jpeg($th)) { @unlink($th); }
    // переносим файлы на место
    if (!@rename($g, $dir . '/' . $id . '.glb')) { fail('Не удалось сохранить модель', 500); }
    $meta['id'] = $id; @file_put_contents($dir . '/' . $id . '.json', json_encode($meta, JSON_UNESCAPED_UNICODE)); @unlink($m);
    if (is_file($s)) { $sd = $dir . '/wrl_src'; if (!is_dir($sd)) { @mkdir($sd, 0750, true); @file_put_contents($sd . '/.htaccess', "Require all denied\nDeny from all\n"); }
        $srcSha = sha1_file($s); @rename($s, $sd . '/' . $id . '.wrl.gz'); }   // исходник храним сжатым; наружу не отдаётся
    $thumb = ''; if (is_file($th) && @rename($th, $dir . '/' . $id . '_t.jpg')) { $thumb = $id . '_t.jpg'; }
    $slots = []; foreach ((array)($meta['parts'] ?? []) as $pp) { $sl = preg_replace('/[^a-z]/', '', (string)($pp['slot'] ?? '')); if ($sl !== '') { $slots[$sl] = 1; } }
    $e = ['id' => $id, 'file' => $id . '.glb', 'name' => clean_text($it['name'] ?? '', 120), 'type' => clean_text($it['type'] ?? '', 60), 'art' => clean_text($it['art'] ?? '', 60),
        'col' => clean_text($it['col'] ?? '', 80), 'w' => round($w, 4), 'd' => round($d, 4), 'h' => round($h, 4), 'src' => clean_text($it['src'] ?? '', 120),
        'textures' => array_values(array_map(function ($t) { return clean_text($t, 80); }, (array)($meta['textures_need'] ?? []))),
        'kb' => (int)round(filesize($dir . '/' . $id . '.glb') / 1024), 'tris' => (int)($meta['tris'] ?? 0),
        'texmap' => (function ($m) use ($dir) { $o = []; foreach ((array)$m as $k => $f) { $k = tex_key($k); if ($k !== '' && preg_match('/^t_[a-z0-9_]{1,60}\.jpg$/', (string)$f) && is_file($dir . '/' . $f)) { $o[$k] = $f; } } return (object)$o; })($it['texmap'] ?? []),
        'slots' => array_keys($slots), 'grain' => ($meta['grain'] ?? '') === 'along' ? 'along' : 'file', 'fixed' => !empty($meta['fixed']), 'thumb' => $thumb, 'src_sha1' => preg_match('/^[a-f0-9]{40}$/', (string)($it['src_sha1'] ?? '')) ? $it['src_sha1'] : ($srcSha ?? ''),
        'ts' => time(), 'confirmed' => !empty($it['confirmed'])];   // кто загрузил — только в журнале wrl_log.jsonl (его models.php не отдаёт)
    $who = clean_text($USER->GetFullName(), 80);
    if ($was === null) { $items[] = $e; } else { $items[$was] = $e; }
    $idx['items'] = array_values($items); $idx['ts'] = time();
    $ip = index_path($dir); $tmpf = $ip . '.new';
    if (@file_put_contents($tmpf, json_encode($idx, JSON_UNESCAPED_UNICODE), LOCK_EX) === false || !@rename($tmpf, $ip)) { fail('Не удалось обновить базу моделей', 500); }
    log_add($dir, ['ts' => time(), 'by' => $who, 'act' => $was === null ? 'add' : 'update', 'id' => $id, 'src' => $e['src'], 'kb' => $e['kb']]);
    out(['ok' => true, 'id' => $id, 'updated' => $was !== null, 'item' => $e]);
}
fail('Неизвестное действие');
