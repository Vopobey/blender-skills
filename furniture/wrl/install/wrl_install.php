<?php
/**
 * Установщик wrl_v1: приём моделей поставщика (.wrl, архивы .zip) в планировщике felix39.ru.
 * Лежит в папке планировщика (manager/planner/) рядом с папкой wrl_new. Ставит файлы ПРЯМО в manager/planner/:
 *   index.html (планировщик с окном загрузки), models.php (выдаёт ещё и текстуры), wrl_api.php, wrl_*.js,
 *   vendor/three/ (three.js 0.163 внутри планировщика, лицензия MIT), models/.htaccess (закрывает папку моделей внутри сайта).
 * НЕ трогает: загруженные модели (planner_models и planner/models), проекты (planner_data), config.json, текстуры, миниатюры.
 * После установки сверяет, что эти папки побайтно те же.
 * Копии заменяемых файлов — ТОЛЬКО вне папок сайта (рядом с www: wrl_backup/), хранятся 3 последние установки. Умеет откатить
 * последнюю установку и удалить себя вместе с wrl_new.
 * Если файл на сайте изменён позже копии, с которой собран установщик, строка красная, и без отдельной галочки он не заменяется.
 * Доступен только администратору или маркетологу, вошедшему в панель. Запросы — только с этого сайта и с ключом сессии.
 */
define('STOP_STATISTICS', true);
define('NO_KEEP_STATISTIC', 'Y');
define('NO_AGENT_STATISTIC', 'Y');
define('DisableEventsCheck', true);
define('NOT_CHECK_PERMISSIONS', true);
define('SBCHAT_LIB', true);
define('SBMGR_LIB', true);
header('X-Robots-Tag: noindex, nofollow');
header('Cache-Control: no-store, no-cache, must-revalidate');
header('Content-Type: text/html; charset=utf-8');
@ini_set('display_errors', '0');

$DR = rtrim((string)($_SERVER['DOCUMENT_ROOT'] ?? ''), '/');
if ($DR === '' || !is_file($DR . '/bitrix/modules/main/include/prolog_before.php')) { http_response_code(500); exit('Не найден Битрикс.'); }
require $DR . '/bitrix/modules/main/include/prolog_before.php';
if (!is_file($DR . '/local/ajax/sbmgr/lib.php')) { http_response_code(500); exit('Не найдена серверная часть панели (/local/ajax/sbmgr).'); }
require_once $DR . '/local/ajax/sbmgr/lib.php';

$PL = __DIR__;                 // папка планировщика: manager/planner
$NEW = $PL . '/wrl_new';
$ROLE = function_exists('sbmgr_role') ? sbmgr_role() : '';
if (!in_array($ROLE, ['admin', 'marketer'], true)) {
    http_response_code(403);
    exit('<meta charset="utf-8"><p style="font:16px sans-serif;padding:24px">Нет доступа. Откройте <b>/manager/</b>, войдите как администратор или маркетолог, затем обновите эту страницу.</p>');
}

/* ---- известные версии файлов на сайте (контрольные суммы): копия сайта от 02.12.2026 ---- */
$BASE = [
    'index.html' => ['1a47ca6adf049451dec192346b18188d'],
    'models.php' => ['31ed767562f3e1821fdd2b8ce330b7a0'],
];
/* время этих файлов в копии сайта (секунды Unix из архива): с ним сравнивается время файла на сайте */
$SNAP = [
    'index.html' => 0 /*SNAP_INDEX*/,
    'models.php' => 0 /*SNAP_MODELS*/,
];
$SNAP_NAME = 'manager.2026-12-02_12_11_57.zip';
$KEEP = 3;
/* что можно ставить: только эти пути (файл в wrl_new => путь в планировщике) */
$ALLOW = '~^(index\.html|models\.php|wrl_api\.php|wrl_(parse|import|upload|zip)\.js|models\.htaccess|vendor/three/(LICENSE\.txt|three\.module\.min\.js|addons/(controls|environments|geometries|loaders|utils)/[A-Za-z]+\.js|draco/draco_(decoder\.js|decoder\.wasm|wasm_wrapper\.js)))$~';
/* что установка не трогает и сверяет после неё */
$KEEP_DIRS = [
    'загруженные модели (вне сайта)' => dirname($DR, 2) . '/planner_models',
    'модели в папке планировщика' => $PL . '/models',
    'проекты (вне сайта)' => dirname($DR, 2) . '/planner_data',
    'проекты в папке планировщика' => $PL . '/planner_data',
    'текстуры ЛДСП' => $PL . '/textures',
    'миниатюры' => $PL . '/thumbs',
];

function h($s) { return htmlspecialchars((string)$s, ENT_QUOTES, 'UTF-8'); }
function php_ok($code) { try { token_get_all($code, TOKEN_PARSE); return true; } catch (\Throwable $e) { return false; } }
function inval($p) { if (function_exists('opcache_invalidate')) { @opcache_invalidate($p, true); } }
function mb($n) { return $n >= 1048576 ? number_format($n / 1048576, 1, ',', ' ') . ' МБ' : max(1, (int)round($n / 1024)) . ' КБ'; }
function put_atomic($path, $data) {
    $d = dirname($path); if (!is_dir($d) && !@mkdir($d, 0755, true)) { throw new \RuntimeException('Не удалось создать папку ' . basename($d)); }
    $tmp = $d . '/.' . basename($path) . '.new';
    if (file_put_contents($tmp, $data, LOCK_EX) === false) { throw new \RuntimeException('Не удалось записать ' . basename($path)); }
    @chmod($tmp, 0644);
    if (!@rename($tmp, $path)) { @unlink($tmp); throw new \RuntimeException('Не удалось заменить ' . basename($path)); }
    inval($path);
}
/** Папка копий: ТОЛЬКО вне сайта (рядом с www). Если создать нельзя — null, установка не начнётся. */
function bk_root() {
    global $DR;
    $c = dirname($DR, 2) . '/wrl_backup';
    if (!is_dir($c)) { @mkdir($c, 0750, true); }
    if (is_dir($c) && is_writable($c) && strpos(realpath($c) . '/', realpath($DR) . '/') !== 0) { return $c; }
    return null;
}
function same_site() {
    $o = (string)($_SERVER['HTTP_ORIGIN'] ?? ''); $r = (string)($_SERVER['HTTP_REFERER'] ?? '');
    $src = $o !== '' ? $o : $r;
    if ($src === '') { return false; }
    $host = (string)parse_url($src, PHP_URL_HOST);
    $mine = (string)preg_replace('/:\d+$/', '', (string)($_SERVER['HTTP_HOST'] ?? ''));
    return $host !== '' && strcasecmp($host, $mine) === 0;
}
function target($rel) { return $rel === 'models.htaccess' ? 'models/.htaccess' : $rel; }
/** Файлы пакета: относительный путь => md5. Только разрешённые пути, без ссылок. */
function new_files() {
    global $NEW, $ALLOW;
    $out = [];
    if (!is_dir($NEW)) { return $out; }
    $it = new \RecursiveIteratorIterator(new \RecursiveDirectoryIterator($NEW, \FilesystemIterator::SKIP_DOTS));
    foreach ($it as $p) {
        if (!$p->isFile() || $p->isLink()) { continue; }
        $rel = substr($p->getPathname(), strlen($NEW) + 1);
        if (preg_match($ALLOW, $rel)) { $out[$rel] = md5_file($p->getPathname()); }
    }
    ksort($out);
    return $out;
}
/** Подпись папки (все файлы и их суммы): установка не должна её менять. */
function dir_sig($d) {
    if (!is_dir($d)) { return ['нет папки', 0]; }
    $h = hash_init('sha1'); $n = 0;
    $it = new \RecursiveIteratorIterator(new \RecursiveDirectoryIterator($d, \FilesystemIterator::SKIP_DOTS));
    $list = []; foreach ($it as $p) { if ($p->isFile() && $p->getFilename() !== '.htaccess') { $list[] = $p->getPathname(); } } sort($list);   // .htaccess папки моделей ставит сама установка
    foreach ($list as $p) { hash_update($h, substr($p, strlen($d)) . ':' . md5_file($p) . "\n"); $n++; }
    return [hash_final($h), $n];
}
function keep_sigs() { global $KEEP_DIRS; $o = []; foreach ($KEEP_DIRS as $k => $d) { $o[$k] = dir_sig($d); } return $o; }
function newer_txt($f, $live) {
    global $SNAP;
    $t = (int)@filemtime($live); $site = $t ? date('d.m.Y H:i', $t) : '?';
    if (!isset($SNAP[$f])) { return 'ИЗМЕНЁН на сайте (' . $site . '), а в моей копии этого файла нет. Замена сотрёт эти правки'; }
    $c = (int)$SNAP[$f]; $copy = $c ? date('d.m.Y H:i', $c) : '?';
    return ($c && $t > $c ? 'ИЗМЕНЁН на сайте ' . $site . ', позже моей копии от ' . $copy : 'ОТЛИЧАЕТСЯ от моей копии (на сайте ' . $site . ', в копии ' . $copy . ')') . '. Замена сотрёт эти правки';
}

/** Что будет сделано с каждым файлом. @return array [rows, blocked(string[]), diverged(string[])] */
function preflight() {
    global $PL, $NEW, $BASE;
    $rows = []; $block = []; $div = [];
    if (!is_dir($NEW)) { $block[] = 'Нет папки wrl_new рядом с установщиком. Загрузите её в папку manager/planner.'; return [$rows, $block, $div]; }
    if (bk_root() === null) { $block[] = 'Не получилось создать папку для копий wrl_backup рядом с папкой www. Копии в папках сайта не делаем, поэтому установка не начнётся. Напишите Claude.'; }
    if (!is_file($PL . '/index.html') || !is_file($PL . '/planner_api.php')) { $block[] = 'Установщик лежит не в папке планировщика (нет index.html и planner_api.php рядом). Его место: manager/planner/.'; }
    if (!is_writable($PL)) { $block[] = 'Нет прав записи в папку планировщика.'; }
    $nf = new_files();
    foreach (['index.html', 'models.php', 'wrl_api.php', 'wrl_upload.js', 'vendor/three/three.module.min.js'] as $must) { if (!isset($nf[$must])) { $block[] = 'В wrl_new не хватает файла ' . $must . '. Распакуйте архив заново.'; } }
    foreach ($nf as $rel => $hNew) {
        $t = target($rel); $live = $PL . '/' . $t; $inBase = isset($BASE[$t]);
        if (!is_file($live)) { $rows[] = [$t, 'новый файл', 'new']; continue; }
        $hl = md5_file($live);
        if ($hl === $hNew) { $rows[] = [$t, 'уже новая версия', 'ok']; }
        elseif ($inBase && in_array($hl, $BASE[$t], true)) { $rows[] = [$t, 'будет обновлён', 'upd']; }
        else { $rows[] = [$t, newer_txt($t, $live), 'warn']; $div[] = $t; }
    }
    $md = dirname($GLOBALS['DR'], 2) . '/planner_models';
    if (!is_file($md . '/index.json') && !is_file($PL . '/models/index.json')) { $rows[] = ['папка моделей', 'не найдена (нужен index.json): загрузка заработает, когда появится папка моделей, см. инструкцию планировщика', 'warn']; }
    return [$rows, $block, $div];
}

function backups() {
    $r = bk_root(); $out = [];
    if ($r === null) { return $out; }
    foreach ((array)glob($r . '/*/manifest.json') as $m) {
        $j = json_decode((string)file_get_contents($m), true);
        if (is_array($j) && isset($j['ts']) && preg_match('/^\d{8}_\d{6}(_\d+)?$/', basename(dirname($m)))) { $j['dir'] = dirname($m); $out[] = $j; }
    }
    usort($out, function ($a, $b) { return strcmp($b['ts'], $a['ts']); });
    return $out;
}
function rmtree($p) {
    if (is_link($p) || is_file($p)) { return @unlink($p); }
    if (!is_dir($p)) { return true; }
    foreach (scandir($p) as $x) { if ($x !== '.' && $x !== '..') { rmtree($p . '/' . $x); } }
    return @rmdir($p);
}
function rotate() { global $KEEP; foreach (array_slice(backups(), $KEEP) as $b) { rmtree($b['dir']); } }
function safe_rel($t) { return (bool)preg_match('~^(index\.html|models\.php|wrl_api\.php|wrl_[a-z]+\.js|models/\.htaccess|vendor/three/[A-Za-z0-9_/.-]+)$~', $t) && strpos($t, '..') === false; }
function do_restore($b) {
    global $PL;
    foreach ((array)($b['files'] ?? []) as $e) {
        $t = (string)$e['t']; if (!safe_rel($t)) { continue; } $live = $PL . '/' . $t;
        if (!empty($e['had'])) { $src = $b['dir'] . '/files/' . $t; if (is_file($src)) { put_atomic($live, (string)file_get_contents($src)); } }
        elseif (is_file($live)) { @unlink($live); inval($live); }
    }
    // пустые папки, созданные установкой (vendor/three/...)
    foreach (array_reverse((array)($b['dirs'] ?? [])) as $d) { $p = $PL . '/' . $d; if (preg_match('~^vendor(/three(/(addons(/[a-z]+)?|draco))?)?$~', (string)$d) && is_dir($p) && count(scandir($p)) === 2) { @rmdir($p); } }
}

function do_install($force) {
    global $PL, $NEW;
    list($rows, $block, $div) = preflight();
    if ($block) { return [false, 'Установка остановлена: ' . implode(' ', $block)]; }
    if ($div && !$force) { return [false, 'Установка остановлена: эти файлы на сайте изменены после моей копии: ' . implode(', ', $div) . '. Пришлите свежую копию папки manager/planner, я пересоберу. Заменять их можно, только если правки не нужны: тогда отметьте галочку и повторите.']; }
    $nf = new_files(); $todo = [];
    foreach ($nf as $rel => $hNew) { $t = target($rel); $live = $PL . '/' . $t; if (!is_file($live) || md5_file($live) !== $hNew) { $todo[$rel] = $t; } }
    if (!$todo) { return [true, 'Новая версия уже установлена, менять нечего.']; }
    foreach ($todo as $rel => $t) { if (substr($rel, -4) === '.php' && !php_ok((string)file_get_contents($NEW . '/' . $rel))) { return [false, "Файл $rel повреждён. Ничего не изменено."]; } }
    $sig0 = keep_sigs();
    $root = bk_root(); $ts = date('Ymd_His');
    for ($i = 2; is_dir($root . '/' . $ts); $i++) { $ts = date('Ymd_His') . '_' . $i; }
    $dir = $root . '/' . $ts;
    if (!@mkdir($dir . '/files', 0750, true)) { return [false, 'Не удалось создать папку для копии. Ничего не изменено.']; }
    $man = ['ts' => $ts, 'version' => 'wrl_v1', 'state' => 'installing', 'files' => [], 'dirs' => []];
    foreach ($todo as $rel => $t) {
        $live = $PL . '/' . $t; $had = is_file($live);
        if ($had) { $bd = dirname($dir . '/files/' . $t); if (!is_dir($bd)) { @mkdir($bd, 0750, true); } copy($live, $dir . '/files/' . $t); }
        $man['files'][] = ['t' => $t, 'had' => $had];
        for ($d = dirname($t); $d !== '.' && $d !== ''; $d = dirname($d)) { if (!is_dir($PL . '/' . $d) && !in_array($d, $man['dirs'], true)) { $man['dirs'][] = $d; } }
    }
    usort($man['dirs'], function ($a, $b) { return strlen($a) - strlen($b); });
    file_put_contents($dir . '/manifest.json', json_encode($man, JSON_UNESCAPED_UNICODE));
    try {
        foreach ($todo as $rel => $t) { if ($t !== 'index.html') { put_atomic($PL . '/' . $t, (string)file_get_contents($NEW . '/' . $rel)); } }
        if (in_array('index.html', $todo, true)) { put_atomic($PL . '/index.html', (string)file_get_contents($NEW . '/index.html')); }   /* index.html последним: он подключает новые файлы */
        foreach ($todo as $rel => $t) { if (md5_file($PL . '/' . $t) !== $nf[$rel]) { throw new \RuntimeException("Проверка файла $t не прошла"); } }
        if (keep_sigs() !== $sig0) { throw new \RuntimeException('изменились загруженные модели или проекты'); }
        $man['state'] = 'installed'; file_put_contents($dir . '/manifest.json', json_encode($man, JSON_UNESCAPED_UNICODE));
    } catch (\Throwable $e) {
        try { do_restore($man + ['dir' => $dir]); } catch (\Throwable $e2) { }
        $man['state'] = 'failed'; file_put_contents($dir . '/manifest.json', json_encode($man, JSON_UNESCAPED_UNICODE));
        return [false, 'Что-то пошло не так (' . $e->getMessage() . '). Всё возвращено как было.'];
    }
    rotate();
    return [true, 'Готово: приём моделей поставщика установлен. Обновите планировщик (Ctrl+F5). Обновлено и добавлено файлов: ' . count($todo) . '. Загруженные модели и проекты не тронуты (проверено). Копия прежних файлов лежит вне сайта, откатить можно кнопкой ниже.'];
}

$msg = ''; $ok = true;
if (($_SERVER['REQUEST_METHOD'] ?? '') === 'POST') {
    if (!check_bitrix_sessid() || !same_site()) { http_response_code(403); $msg = 'Страница устарела или запрос не с этого сайта. Обновите страницу (F5).'; $ok = false; }
    else {
        $a = (string)($_POST['a'] ?? '');
        if ($a === 'install') { list($ok, $msg) = do_install(!empty($_POST['force'])); }
        elseif ($a === 'rollback') {
            $bs = array_values(array_filter(backups(), function ($b) { return ($b['state'] ?? '') === 'installed'; }));
            if (!$bs) { $ok = false; $msg = 'Нет установки, которую можно откатить.'; }
            else {
                $sig0 = keep_sigs();
                try { do_restore($bs[0]); $m = $bs[0]; $m['state'] = 'rolled_back'; $d = $m['dir']; unset($m['dir']); file_put_contents($d . '/manifest.json', json_encode($m, JSON_UNESCAPED_UNICODE));
                    $msg = 'Откат выполнен: прежняя версия планировщика на месте. Загруженные модели и проекты не тронуты' . (keep_sigs() === $sig0 ? ' (проверено)' : '') . '. Обновите планировщик (Ctrl+F5).'; }
                catch (\Throwable $e) { $ok = false; $msg = 'Откат не удался: ' . $e->getMessage(); }
            }
        } elseif ($a === 'remove') {
            rmtree($NEW); $self = __FILE__; @unlink($self); inval($self);
            exit('<meta charset="utf-8"><p style="font:16px sans-serif;padding:24px">Установщик и папка wrl_new удалены. Откройте <a href="./">планировщик</a>.</p>');
        }
    }
}
list($rows, $block, $div) = preflight();
$bs = backups();
$last = null; foreach ($bs as $b) { if (($b['state'] ?? '') === 'installed') { $last = $b; break; } }
$sid = bitrix_sessid();
$allDone = $rows && !array_filter($rows, function ($r) { return in_array($r[2], ['upd', 'new'], true) || ($r[2] === 'warn' && $r[0] !== 'папка моделей'); });
$keep = keep_sigs();
?><!doctype html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Установка приёма моделей поставщика</title>
<style>
body{font:16px/1.5 Montserrat,Arial,sans-serif;background:#f6f0e8;color:#1f1d1a;margin:0;padding:16px}
.w{max-width:720px;margin:0 auto}
h1{font-size:22px;margin:8px 0 14px}
.c{background:#fff;border-radius:14px;padding:16px 18px;margin:0 0 14px;box-shadow:0 1px 3px rgba(0,0,0,.08)}
table{width:100%;border-collapse:collapse;font-size:14px}td{padding:6px 4px;border-bottom:1px solid #eee;vertical-align:top}
.ok{color:#2c6b46}.upd{color:#1f1d1a}.new{color:#2c6b46;font-weight:600}.warn{color:#be1e28;font-weight:600}
button{font:inherit;padding:12px 20px;border:0;border-radius:10px;background:#be1e28;color:#fff;cursor:pointer;min-height:44px}
button.g{background:#fff;color:#1f1d1a;border:1px solid #ccc}
.m{padding:12px 14px;border-radius:10px;margin:0 0 14px}.m.ok{background:#e8f2ec}.m.er{background:#fbeced;color:#a51a23}.m.big{border:2px solid #be1e28;font-size:16px}
.s{color:#57524b;font-size:14px}
label{display:block;margin:10px 0}
form{margin:0}
details summary{cursor:pointer;color:#57524b;font-size:14px}
</style></head><body><div class="w">
<h1>Установка: приём моделей поставщика (wrl_v1)</h1>
<p class="s">Сборка из копии сайта <?= h($SNAP_NAME) ?>. Ставится в папку планировщика, загруженные модели и проекты не трогает.</p>
<?php if ($msg !== ''): ?><div class="m <?= $ok ? 'ok' : 'er' ?>"><?= h($msg) ?></div><?php endif; ?>
<?php if ($div): ?><div class="m er big"><b>Стоп: на сайте есть файлы новее моей копии (<?= count($div) ?>).</b> Они отмечены красным ниже. Если установить, эти правки пропадут.
Лучше пришлите свежую копию папки manager/planner: я пересоберу установщик с вашими правками.</div><?php endif; ?>
<div class="c">
<b>Что будет установлено</b>
<?php $vend = array_filter($rows, function ($r) { return strpos($r[0], 'vendor/') === 0; }); $main = array_filter($rows, function ($r) { return strpos($r[0], 'vendor/') !== 0; }); ?>
<table>
<?php foreach ($main as $r): ?><tr><td><?= h($r[0]) ?></td><td class="<?= h($r[2]) ?>"><?= h($r[1]) ?></td></tr><?php endforeach; ?>
<?php if ($vend): $st = array_count_values(array_map(function ($r) { return $r[1]; }, $vend)); ?>
<tr><td>vendor/three/ (three.js 0.163, <?= count($vend) ?> файлов)</td><td class="<?= isset($st['уже новая версия']) && count($st) === 1 ? 'ok' : (array_filter($vend, function ($r) { return $r[2] === 'warn'; }) ? 'warn' : 'new') ?>"><?= h(implode(', ', array_map(function ($k, $v) { return $k . ': ' . $v; }, array_keys($st), $st))) ?></td></tr>
<?php endif; ?>
</table>
<?php foreach ($block as $b): ?><div class="m er"><?= h($b) ?></div><?php endforeach; ?>
<?php if ($allDone && !$block): ?><p class="ok"><b>Новая версия уже установлена.</b> Установщик можно удалить кнопкой внизу.</p><?php endif; ?>
</div>
<div class="c"><b>Не трогается (сверяется до и после установки)</b>
<table><?php foreach ($keep as $k => $sg): ?><tr><td><?= h($k) ?></td><td class="s"><?= $sg[0] === 'нет папки' ? 'нет такой папки' : 'файлов: ' . (int)$sg[1] ?></td></tr><?php endforeach; ?></table></div>
<?php if (!$block && !$allDone): ?>
<div class="c">
<form method="post"><input type="hidden" name="sessid" value="<?= h($sid) ?>"><input type="hidden" name="a" value="install">
<?php if ($div): ?><label class="warn"><input type="checkbox" name="force" value="1"> Правки в красных файлах мне не нужны: заменить их (копия сохранится вне сайта, можно откатить)</label><?php endif; ?>
<p>Файлы планировщика обновятся на месте. Копия заменяемых файлов сохраняется вне сайта (папка wrl_backup рядом с www), хранятся 3 последние установки.</p>
<button type="submit">Установить</button></form>
</div>
<?php endif; ?>
<div class="c"><b>Копии установок (вне сайта)</b>
<p class="s"><?= $bs ? 'Сохранено установок: ' . count($bs) . ' из 3. Старше трёх удаляются сами.' : 'Копий пока нет.' ?></p>
<?php if ($last): ?><p>Последняя установка: <?= h($last['ts']) ?>. Если что-то не так, вернём прежний планировщик.</p>
<form method="post" onsubmit="return confirm('Вернуть прежнюю версию планировщика?')"><input type="hidden" name="sessid" value="<?= h($sid) ?>"><input type="hidden" name="a" value="rollback"><button class="g" type="submit">Откатить последнюю установку</button></form><?php endif; ?>
</div>
<div class="c"><b>Когда всё проверено</b><p>Удалите установщик: он убирает сам себя и папку wrl_new. Копии вне сайта остаются; откатить после этого можно, загрузив установщик снова.</p>
<form method="post" onsubmit="return confirm('Удалить установщик?')"><input type="hidden" name="sessid" value="<?= h($sid) ?>"><input type="hidden" name="a" value="remove"><button class="g" type="submit">Удалить установщик</button></form></div>
</div></body></html>
