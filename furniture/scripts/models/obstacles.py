"""Группа «Препятствия» (11 типов): radiator, convector, shield, ac, pwall, beam, block,
step, column, columnr, pipe. Фото-образцов нет; по заданию — просто, чистая
геометрия с аккуратным материалом. Все растягиваются; цвет — mat_body (краска).
Подъём над полом (elev) задаёт планировщик: модель всегда от y = 0.
"""
import math

import common as C
from common import A, ax

EST = "оценка, уточнить"


def spec(name, size, mn, mx, color, rules=None):
    return dict(name=name, group="Препятствия", size=size, min=mn, max=mx, steps=None,
                estimate={"min": EST, "max": EST}, defaults={}, photo=None, rules=rules or {}, color=color)


SPEC = {
    "radiator": spec("Радиатор навесной", (1.0, 0.6, 0.09), {"w": 0.4, "d": 0.06, "h": 0.3}, {"w": 3.0, "d": 0.16, "h": 0.9}, "#f1f1ef",
                     {"note": "панельный радиатор; подъём 0,15 м задаёт планировщик"}),
    "convector": spec("Конвектор (пол)", (1.4, 0.28, 0.14), {"w": 0.6, "d": 0.1, "h": 0.15}, {"w": 3.0, "d": 0.25, "h": 0.4}, "#f1f1ef"),
    "shield": spec("Электрощит", (0.6, 0.8, 0.16), {"w": 0.3, "d": 0.1, "h": 0.3}, {"w": 1.0, "d": 0.3, "h": 1.4}, "#d2d6da"),
    "ac": spec("Кондиционер", (0.9, 0.3, 0.26), {"w": 0.7, "d": 0.18, "h": 0.25}, {"w": 1.2, "d": 0.3, "h": 0.35}, "#f4f4f2"),
    "pwall": spec("Перегородка (стена)", (2.0, 2.7, 0.1), {"w": 0.3, "d": 0.06, "h": 2.0}, {"w": 8.0, "d": 0.3, "h": 4.0}, "#e9e7e2"),
    "beam": spec("Балка / короб", (3.0, 0.35, 0.4), {"w": 0.3, "d": 0.1, "h": 0.1}, {"w": 10.0, "d": 1.0, "h": 1.0}, "#f2f2f0"),
    "block": spec("Свой объект (бокс)", (0.5, 0.5, 0.3), {"w": 0.05, "d": 0.05, "h": 0.05}, {"w": 5.0, "d": 5.0, "h": 4.0}, "#c9c7c2"),
    "step": spec("Подиум / ступень", (2.0, 0.15, 1.0), {"w": 0.3, "d": 0.25, "h": 0.05}, {"w": 8.0, "d": 6.0, "h": 0.6}, "#b9b7b2"),
    "column": spec("Колонна квадратная", (0.4, 2.7, 0.4), {"w": 0.2, "d": 0.2, "h": 2.0}, {"w": 1.2, "d": 1.2, "h": 6.0}, "#d8d6d1",
                   {"note": "высота обычно = высоте помещения (hRoom)"}),
    "columnr": spec("Колонна круглая", (0.4, 2.7, 0.4), {"w": 0.2, "d": 0.2, "h": 2.0}, {"w": 1.2, "d": 1.2, "h": 6.0}, "#d8d6d1",
                    {"square": True, "note": "диаметр = ширина; высота обычно = высоте помещения"}),
    "pipe": spec("Труба / стояк", (0.14, 2.7, 0.14), {"w": 0.03, "d": 0.03, "h": 1.0}, {"w": 0.4, "d": 0.4, "h": 6.0}, "#e4e4e1",
                 {"square": True, "note": "диаметр = ширина"}),
}


def full(name, M, y=("min", 0, "max", 0), bevel=0.004, inset=0.0, z=None, m=None):
    return C.bar(name, {"x": ax("x", "min", inset, "max", -inset), "y": ax("y", *y),
                        "z": z or ax("z", "min", inset, "max", -inset)}, M, bevel=bevel, margin=m)


def build(mid):
    sp = SPEC[mid]
    body = (C.mat("mat_body", sp["color"], rough=0.4, metal=0.3) if mid == "pipe"      # крашеный металл, окрашивается
            else C.mat("mat_body", sp["color"], rough=0.55))
    dark = C.mat("plastic_black", "#2a2b2d", rough=0.5)
    chrome = C.mat("mat_metal", "#c8c8cc", rough=0.25, metal=1.0)
    W, H, D = sp["size"]
    if mid == "radiator":
        full("body", body, bevel=0.01, m=0.03)
        C.bar("grille", {"x": ax("x", "min", 0.03, "max", -0.03), "y": ax("y", "max", -0.002, "max", 0.001),
                         "z": ax("z", "min", 0.012, "max", -0.012)}, dark, bevel=0.001)
        # вертикальные профили лицевой панели (рельеф каждые 50 мм) — одна деталь
        n = 19
        bms = [(C.bm_box(0.012, H - 0.06, 0.004, (-W / 2 + W * (i + 0.5) / n, H / 2, D / 2 + 0.0015), bevel=0.0015), 0)
               for i in range(n)]
        o = C._obj("ribs", C.bm_merge(*bms), [body])
        C.autofit(o, x=("min", "max"), y=("min", "max"), z=("max", "max"))
        o["m"] = 0.03
    elif mid == "convector":
        full("body", body, bevel=0.008, m=0.03)
        C.bar("grille", {"x": ax("x", "min", 0.03, "max", -0.03), "y": ax("y", "max", -0.002, "max", 0.001),
                         "z": ax("z", "min", 0.02, "max", -0.02)}, dark, bevel=0.001)
    elif mid == "shield":
        full("body", body, bevel=0.006, m=0.03)
        C.bar("door", {"x": ax("x", "min", 0.025, "max", -0.025), "y": ax("y", "min", 0.025, "max", -0.025),
                       "z": ax("z", "max", 0, "max", 0.006)}, C.mat("paint_light", "#e6e9ec", rough=0.5), bevel=0.004)
        C.fixed_mesh("fix_lock", C.bm_box(0.025, 0.09, 0.02, (0, 0, 0.01), bevel=0.004), [dark],
                     {"x": A("max", -0.06, "x"), "y": A("c", 0, "y"), "z": A("max", 0.006, "z")})
    elif mid == "ac":
        C.slab("body", C.rounded_outline(-W / 2, -D / 2, W / 2, D / 2, 0.04), 0.0, H,
               {"x": ax("x", "min", 0, "max", 0), "y": ax("y", "min", 0, "max", 0), "z": ax("z", "min", 0, "max", 0)},
               body, None, bevel=0.03, segs=3,
               props={"knots": {"x": C.knots("x", [("min", 0), ("min", 0.06), ("max", -0.06), ("max", 0)]),
                                "z": C.knots("z", [("min", 0), ("min", 0.06), ("max", -0.06), ("max", 0)])}})
        C.bar("louver", {"x": ax("x", "min", 0.05, "max", -0.05), "y": ax("y", "min", 0.025, "min", 0.06),
                         "z": ax("z", "max", -0.02, "max", 0.001)}, dark, bevel=0.003)
        C.fixed_mesh("fix_display", C.bm_box(0.05, 0.012, 0.004, (0, 0, 0.002), bevel=0.001),
                     [C.mat("led_blue", "#3aa0ff", emit="#2a8cff")], {"x": A("max", -0.12, "x"), "y": A("max", -0.08, "y"), "z": A("max", 0, "z")})
    elif mid == "pwall":
        full("wall", body, bevel=0.004, m=0.02)
        for zr, s in (("min", -1), ("max", 1)):
            zz = sorted([0, s * 0.012])
            C.bar(f"skirt_{zr}", {"x": ax("x", "min", 0, "max", 0), "y": ax("y", "min", 0, "min", 0.08),
                                  "z": [A(zr, zz[0], "z"), A(zr, zz[1], "z")]}, dark, bevel=0.002)
    elif mid in ("beam", "block"):
        full("box", body, bevel=0.004, m=0.02)
    elif mid == "step":
        full("base", body, y=("min", 0, "max", -0.012), bevel=0.003, m=0.02)
        C.bar("cover", {"x": ax("x", "min", 0, "max", 0), "y": ax("y", "max", -0.012, "max", 0),
                        "z": ax("z", "min", 0, "max", 0)}, C.mat("mat_fabric", "#7b7f86", normal="gen_fabric", rough=0.9), bevel=0.003)
        C.bar("nosing", {"x": ax("x", "min", 0, "max", 0), "y": ax("y", "max", -0.03, "max", 0.001),
                         "z": ax("z", "max", -0.025, "max", 0.001)}, chrome, bevel=0.002)
    elif mid == "column":
        full("column", body, bevel=0.004, m=0.02)
        for zr in ("skirt",):
            C.bar("skirt", {"x": ax("x", "min", -0.008, "max", 0.008), "y": ax("y", "min", 0, "min", 0.08),
                            "z": ax("z", "min", -0.008, "max", 0.008)}, C.mat("paint_white", "#f4f4f2", rough=0.5), bevel=0.002)
    elif mid in ("columnr", "pipe"):
        r = W / 2
        C.cyl_fit("shaft", r, {"x": [[0, 0], [0, 0]], "y": ax("y", "min", 0, "max", 0), "z": [[0, 0], [0, 0]]},
                  body, segs=40 if mid == "columnr" else 24)
        o = [x for x in __import__("bpy").context.scene.objects if x.name == "shaft"][0]
        # радиус тянется вместе с шириной (fit по x/z — край–край)
        o["fit"] = C.json.dumps({"x": ax("x", "min", 0, "max", 0), "y": ax("y", "min", 0, "max", 0),
                                 "z": ax("z", "min", 0, "max", 0)})
        o["m"] = 0.0001
        if mid == "columnr":
            C.cyl_fit("skirt", r + 0.01, {"x": [[0, 0], [0, 0]], "y": ax("y", "min", 0, "min", 0.08), "z": [[0, 0], [0, 0]]},
                      C.mat("paint_white", "#f4f4f2", rough=0.5), segs=40)
            s = [x for x in __import__("bpy").context.scene.objects if x.name == "skirt"][0]
            s["fit"] = C.json.dumps({"x": ax("x", "min", -0.01, "max", 0.01), "y": ax("y", "min", 0, "min", 0.08),
                                     "z": ax("z", "min", -0.01, "max", 0.01)})
            s["m"] = 0.0001
        else:
            for i, (ref, off) in enumerate((("min", 0.25), ("c", 0), ("max", -0.25))):
                C.cyl_fit(f"clamp{i}", r + 0.012, {"x": [[0, 0], [0, 0]], "y": [A(ref, off - 0.015, "y"), A(ref, off + 0.015, "y")],
                                                    "z": [[0, 0], [0, 0]]}, dark, segs=24)
                c = [x for x in __import__("bpy").context.scene.objects if x.name == f"clamp{i}"][0]
                c["fit"] = C.json.dumps({"x": ax("x", "min", -0.012, "max", 0.012),
                                         "y": [A(ref, off - 0.015, "y"), A(ref, off + 0.015, "y")],
                                         "z": ax("z", "min", -0.012, "max", 0.012)})
                c["m"] = 0.0001
