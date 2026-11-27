# Офисная мебель → .glb для планировщика

Всё генерируется скриптами Blender (воспроизводимо). Исходные фото-образцы
лежат вне git (`furniture_brief/`, добавлено в `.git/info/exclude`),
готовые `.glb` — в `out/` (тоже вне git: закрытая папка).

```
scripts/
  build.py              запуск: модели -> out/<id>.glb (+ renders/)
  lib/textures.py       генератор бесшовных PBR-текстур (numpy) -> textures/
  lib/common.py         общие функции: доски с фасками, мягкие формы, ручки,
                        материалы, UV в реальном масштабе, экспорт, студия рендера
  models/exec_desk.py   столы на пристенных опорах (exec, …)
  models/cabinets.py    корпусная мебель по секциям (combo, …)
  models/chairs.py      кресла на крестовине (chairx, …)
textures/               1–2K текстуры (дерево: орех/сонома/дуб/венге/серый дуб,
                        экокожа, ткань, пластик, ЛДСП-микрорельеф)
renders/                контрольные рендеры (3 ракурса)
out/                    <id>.glb + <id>.json (треугольники, габариты, материалы)
```

## Запуск

```bash
# в обычном Blender
blender -b -P scripts/build.py -- exec combo chairx --render
# или через Blender MCP (execute_blender_code):
#   import sys; sys.argv=['x','exec']; exec(open('<путь>/scripts/build.py').read())
# или Python с pip-пакетом bpy (так делались эталоны):
python scripts/build.py exec combo chairx --render
```

## Соглашения

* 1 unit = 1 м; начало координат — центр основания на полу; лицом к +Z (glTF), вверх +Y.
* Статичные части — один меш `<id>_body`; двери `door_*` (ось вращения = петля),
  ящики `drawer_*` — отдельные объекты. Корень — пустышка `<id>`.
* Материалы для перекраски: `mat_body` (корпус), `mat_front` (фасад), `mat_top`
  (столешница), `mat_metal`, `mat_plastic`, `mat_glass`, `mat_upholstery`.
* Габарит по таблице — по корпусу; ручки выступают на ~23 мм сверх глубины.
* Стол: пользователь сидит со стороны +Z (фронт), царга/экран — к посетителю.

## Статус

| id | фото-образец | статус |
|---|---|---|
| exec | Стол руководителя.jpg | эталон, на согласовании |
| combo | Шкаф комбинированный.webp | эталон, на согласовании |
| chairx | Кресло руководителя.jpg | эталон, на согласовании |

### Типы без фото-образца (будут сделаны по общим пропорциям — пришлите фото)

desk, desk160, corner, conf, round, brief, coffee, reception, fold, tshelf, gdesk,
sofa2, sofa3, sofa4, armchair, wardrobe, wardrobe2, shelf, shelf2, shelfc, cabinet,
pedestal, pedm, credenza, mezz, addon, wallcab, plank, serv, safe, coat,
bed, loft, screen, plant, pic, curt, lamp, rug, waterf, waterd,
а также группа «Препятствия» (radiator, convector, shield, ac, pwall, beam, block, step).

Есть фото: chairx, exec, combo, bench2, bench4, ergo (лев./прав.), visitor (ИЗО/Silvia),
chair (кресла Chairman), officecab, pedh, pedside, fridge, dscreen, bunk.
