# Лёгкие 3D-модели мебели (.glb) для планировщика felix39.ru

Модели строятся скриптами Blender по фото-образцам и размерам из `katalog_tipov.md`
(задание: `ZADANIE_dlya_Claude_Code.md`, пакет v4). Всё воспроизводимо из `scripts/`.

**Не в git (закрытые данные):** `models/*.glb`, `textures/` (ЛДСП поставщика),
`planner/` (код планировщика), фото-образцы (`../furniture_brief/`). В git — только
скрипты, `models/*.json`, рендеры, README, `glb_variants.js`, `test_variants.html`.

## Структура

```
scripts/
  build.py              сборка: models/<id>.glb + <id>.json (+ renders/)
  check_budget.py       таблица бюджета (КБ, треугольники, нормы/пределы)
  prepare_textures.py   проверка швов, edgeHex, tileMm-оценка, генерация нормалей ткани/экокожи
  test_variants.mjs     автотест растягивания и текстур (Playwright) -> renders/variants/
  lib/common.py         общие функции: плиты с фасками, привязки, мягкие формы, UV, экспорт, рендер
  models/desks.py       столы (exec, …)
  models/cabinets.py    шкафы с секциями (combo, …)
  models/chairs.py      кресла (chairx, …)
glb_variants.js         загрузка .glb, подгонка под размер, setMaterialTexture (для планировщика)
test_variants.html      тестовая страница: тип, ползунки Ш/Г/В, текстуры по слотам
models/                 <id>.glb (не в git), <id>.json (параметры, привязки)
textures/               13 ЛДСП + catalog.json + TODO.md + gen_*_normal.jpg (не в git)
renders/                рендеры 3 ракурсов, renders/variants/ — скриншоты теста min/max
```

## Запуск

```bash
# 1) текстуры (один раз)
python scripts/prepare_textures.py
# 2) модели: Blender как Python-модуль (pip install bpy==5.3.0) или обычный Blender
python scripts/build.py exec combo chairx --render
blender -b -P scripts/build.py -- exec combo chairx --render
#    через Blender MCP (execute_blender_code):
#    import sys; sys.argv=['build.py','exec']; exec(open(r'<путь>/scripts/build.py').read())
# 3) бюджет и тест
python scripts/check_budget.py
node scripts/test_variants.mjs [--three <node_modules/three, если CDN закрыт>]
```
Сжатие Draco: `npm i -g @gltf-transform/cli` (или `GLTF_TRANSFORM=<путь>`). Без него
`build.py` сохраняет несжатый файл и пишет предупреждение.

## Соглашения

* 1 unit = 1 м; начало координат — центр основания на полу; перед = +Z, вверх = +Y (glTF).
* Материалы-слоты (перекрашиваются): `mat_body`, `mat_front`, `mat_top`, `mat_edge`,
  `mat_metal`, `mat_fabric`, `mat_glass`. Прочие (`plastic_black`) — не перекрашиваются.
* Текстуры не вшиты в .glb; в материале только базовый цвет (= средний цвет текстуры по умолчанию).
* UV в метрах (1 unit = 1 м), V — вдоль волокон: корпус и фасады вертикально, столешница вдоль
  длинной стороны. `texture.repeat = 1000 / tileMm`.
* Кромка `mat_edge` следует за столешницей (`top`), если её нет — за корпусом. Торцы фасадов —
  цвета фасада. Пока нет пар кромок, цвет кромки = `edgeHex` (средний цвет, оценка).
* Стекло — обычный полупрозрачный материал (alpha blend), без transmission/sheen/subsurface.
* Одинаковые детали (подпятники, ножки, колёса) — одна геометрия, несколько узлов.

### Растягивание (раздел 3 задания)
В `extras` каждого узла .glb (и в `models/<id>.json → anchors`) записаны привязки
`[off, k]`: координата = `off + k × размер` (x — ширина W, y — высота H, z — глубина D;
k = −0.5/0/+0.5 — край/центр по ширине и глубине; k = 0/1 — пол/верх по высоте).
* растягиваемая деталь: `fit` — границы её габарита; вершины в пределах 12 мм от края
  сохраняют отступ (фаски постоянной ширины), середина тянется;
* `fix_*`: `pos` — точка привязки, размер не меняется (ручки, петли, подпятники, колёса);
* секции (`frame: "slot"`): шкаф шире 1,0 м — 2 секции, шире 1,5 м — 3 (`rules.sections`);
  в ячейке уже 0,6 м — одна дверь (`variant d1`), иначе две (`d2`); перегородки
  (`role: "partition"`) ставятся между ячейками;
* `repeat` — полки повторяются с шагом (число = round(высота яруса / шаг) − 1);
* кресла и стулья `fixed: true` — не растягиваются; дальний план — `<id>_lo.glb` (≤ 2 тыс. тр.).

## Бюджет (scripts/check_budget.py)

| тип | файл | КБ | треуг. | мин Ш×Г×В | макс Ш×Г×В |
|---|---|---|---|---|---|
| exec | exec.glb | 12.2 | 992 | 1.4×0.8×0.74* | 2.2×1.0×0.78* |
| combo | combo.glb | 62.8 | 3 760 | 0.4×0.35×1.2* | 1.8×0.6×2.2* |
| chairx | chairx.glb | 59.9 | 19 990 | фикс. 0.7×0.7×1.2 | — |
| chairx (дальний план) | chairx_lo.glb | 17.6 | 1 861 | — | — |

\* min/max — оценка, уточнить (шаги размеров не заданы).

## Фото-образцы

Есть фото: chairx, exec, combo, bench2, bench4, ergo (лев./прав.), visitor (ИЗО),
chair (Chairman 696, ткань TW-01), officecab, pedh, pedside, bunk, fridge.

**Без фото-образца (делаются по общим пропорциям из таблицы, пришлите фото):**
desk, desk160, corner, conf, round, brief, coffee, reception, fold, tshelf, gdesk,
sofa2, sofa3, sofa4, armchair, wardrobe, wardrobe2, shelf, shelf2, shelfc, pedestal, pedm,
credenza, mezz, addon, wallcab, plank, serv, safe, coat, bed, loft,
radiator, convector, shield, ac, pwall, beam, block, step, column, columnr, pipe.

Не делаются: группа «Разное» (по заданию), cabinet (скрыт в планировщике, заменён pedside).

## Закрытая выдача .glb (описание; защиту без подтверждения не меняю)

1. Положить `models/` вне web-root (например, `/var/www/private/models/`) или закрыть
   папку правилом сервера (`Require all denied` / `location /models/ { internal; }`).
2. Отдавать файлы скриптом-выдачей (например, `planner_api.php?model=<id>`), который:
   проверяет сессию менеджера и токен проекта; пропускает только имена `[a-z0-9_]+`
   (из каталога типов); отдаёт `model/gltf-binary` с `Cache-Control: private`.
   В nginx удобно через `X-Accel-Redirect` на `internal`-локацию.
3. В планировщике указать `PLANNER_CFG.model_base` на этот скрипт.
Текстуры ЛДСП поставщика — так же.
