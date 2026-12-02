<?php
/**
 * models.php — выдача 3D-моделей планировщика (.glb и .json) ТОЛЬКО:
 *   1) менеджерам, вошедшим в панель (/manager) — проверка той же авторизацией, что у
 *      планировщика: запрос planner_api.php {action:'list'} с cookie посетителя;
 *   2) по токену ссылки клиента (?v=ТОКЕН в адресе планировщика) — planner_api.php?action=get&t=ТОКЕН.
 * Прямой публичной ссылки на файлы нет: модели лежат вне сайта (или в закрытой папке).
 * Результат проверки запоминается на 2 часа в подписанной cookie (не нужно проверять каждый файл).
 *
 * Вызов из планировщика: models.php?f=exec.glb   (клиентская ссылка: models.php?t=ТОКЕН&f=exec.glb)
 * Также отдаёт картинки моделей поставщика: текстуры t_*.jpg и миниатюры *_t.jpg (их загружает wrl_api.php).
 */

// ---------------------------------------------------------------- настройки
// Где лежат модели. Сначала ищется папка ВНЕ сайта (рекомендуется), затем папка models рядом.
$CANDIDATES = [
    dirname($_SERVER['DOCUMENT_ROOT'] ?? __DIR__, 2) . '/planner_models',   // /var/www/ЛОГИН/data/planner_models
    __DIR__ . '/models',                                                    // запасной вариант (закрыт .htaccess)
];
const AUTH_TTL = 7200;                  // сколько секунд помнить успешную проверку

// ---------------------------------------------------------------- служебное
function fail($code, $msg) { http_response_code($code); header('Content-Type: text/plain; charset=utf-8');
    header('Cache-Control: no-store'); echo $msg; exit; }

$dir = null;
foreach ($CANDIDATES as $c) { if (is_dir($c) && is_file($c . '/index.json')) { $dir = $c; break; } }
if (!$dir) fail(500, 'Папка с моделями не найдена (см. УСТАНОВКА.txt, шаг 3)');

// папка моделей внутри сайта (запасной вариант): закрыть прямой доступ, если ещё не закрыт (иначе модели и ключ .models_secret скачиваются по ссылке)
$root = realpath((string)($_SERVER['DOCUMENT_ROOT'] ?? '')); $rd = realpath($dir);
if ($root && $rd && strpos($rd, $root) === 0 && !is_file($dir . '/.htaccess')) { @file_put_contents($dir . '/.htaccess', "Options -Indexes\n<IfModule mod_authz_core.c>\n    Require all denied\n    <FilesMatch \"^(site|supplier)\\.json$\">\n        Require all granted\n    </FilesMatch>\n</IfModule>\n<IfModule !mod_authz_core.c>\n    Order deny,allow\n    Deny from all\n    <FilesMatch \"^(site|supplier)\\.json$\">\n        Allow from all\n    </FilesMatch>\n</IfModule>\n"); }

$f = $_GET['f'] ?? '';
if (!preg_match('/^[a-z0-9_]{1,40}\.(glb|json)$/', $f) && !preg_match('/^[a-z0-9_]{1,60}\.jpg$/', $f)) fail(400, 'Неверное имя файла');
$path = $dir . '/' . $f;
if (!is_file($path)) fail(404, 'Нет такой модели');
$token = isset($_GET['t']) ? (string)$_GET['t'] : '';
if ($token !== '' && !preg_match('/^[A-Za-z0-9_-]{4,128}$/', $token)) fail(400, 'Неверный токен');

// секрет для подписи cookie — создаётся сам при первом запуске, хранится рядом с моделями
$secretFile = $dir . '/.models_secret';
if (!is_file($secretFile)) { @file_put_contents($secretFile, bin2hex(random_bytes(32))); @chmod($secretFile, 0600); }
$secret = @file_get_contents($secretFile);
if (!$secret) fail(500, 'Нет прав на запись в папку моделей (нужен файл .models_secret)');

function sign($data, $secret) { return hash_hmac('sha256', $data, $secret); }
function pass_cookie($secret) {
    $c = $_COOKIE['fxm'] ?? '';
    if (!$c || strpos($c, '.') === false) return null;
    [$b, $sig] = explode('.', $c, 2);
    if (!hash_equals(sign($b, $secret), $sig)) return null;
    $d = json_decode(base64_decode($b), true);
    if (!$d || ($d['exp'] ?? 0) < time()) return null;
    return $d;
}
function set_pass($kind, $val, $secret) {
    $b = base64_encode(json_encode(['k' => $kind, 'v' => $val, 'exp' => time() + AUTH_TTL]));
    $https = (!empty($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off');
    setcookie('fxm', $b . '.' . sign($b, $secret), ['expires' => time() + AUTH_TTL, 'path' => dirname($_SERVER['SCRIPT_NAME']) ?: '/',
        'secure' => $https, 'httponly' => true, 'samesite' => 'Lax']);
}
// Проверка менеджера и токена клиента — напрямую, без запроса к самому себе (быстрее и надёжнее):
// менеджер = тот, кого пускает панель (planner_is_manager() из planner_auth.php, как у planner_api.php);
// токен клиента = существует файл проекта с таким токеном в папке проектов планировщика.
function token_ok($t) {
    if (!preg_match('/^[a-f0-9]{12,16}$/', $t)) return false;
    $dirs = [dirname(rtrim($_SERVER['DOCUMENT_ROOT'] ?? __DIR__, '/'), 2) . '/planner_data', __DIR__ . '/planner_data'];
    foreach ($dirs as $d) { if (is_file($d . '/' . $t . '.json')) return true; }
    return false;
}
function manager_ok() {
    $f = __DIR__ . '/planner_auth.php';
    if (!is_file($f)) return false;
    try { require_once $f; return function_exists('planner_is_manager') && planner_is_manager(); }
    catch (\Throwable $e) { return false; }
}

// ---------------------------------------------------------------- проверка доступа
$ok = false;
$p = pass_cookie($secret);
if ($p && ($p['k'] === 'm' || ($p['k'] === 't' && $token !== '' && hash_equals((string)$p['v'], $token)))) $ok = true;
if (!$ok && $token !== '' && token_ok($token)) { $ok = true; set_pass('t', $token, $secret); }   // ссылка клиента ?v=ТОКЕН
if (!$ok && !empty($_SERVER['HTTP_COOKIE']) && manager_ok()) { $ok = true; set_pass('m', '', $secret); }   // менеджер, вошедший в панель
if (!$ok) fail(403, 'Доступ только для менеджеров (войдите в панель) или по ссылке клиента');

// ---------------------------------------------------------------- выдача
$etag = '"' . md5_file($path) . '"';
$ext = substr($f, strrpos($f, '.') + 1);
header('Content-Type: ' . ($ext === 'glb' ? 'model/gltf-binary' : ($ext === 'jpg' ? 'image/jpeg' : 'application/json; charset=utf-8')));
header('Cache-Control: private, max-age=86400');
header('X-Content-Type-Options: nosniff');
header('ETag: ' . $etag);
if (($_SERVER['HTTP_IF_NONE_MATCH'] ?? '') === $etag) { http_response_code(304); exit; }
header('Content-Length: ' . filesize($path));
readfile($path);
