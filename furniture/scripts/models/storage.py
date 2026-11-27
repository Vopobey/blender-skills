"""Группа «Хранение» (кроме combo — он в cabinets.py), параметрически.

Фото-образцы: officecab (Тумба для оргтехники.webp — ниша сверху, 2 двери),
pedh (Тумба подвесная.webp — ящик + задняя монтажная панель), pedside (Тумба
приставная.webp — белый корпус, дубовая столешница, ниша, 3 ящика с деревянными
ручками), fridge (Тумба с фригобаром.webp — 2 графитовые двери, открытые полки в
центре, полка-ниша над дверями). Остальные — без фото, по пропорциям таблицы.

Правила (rules): шкафы/стеллажи — секции по ширине (как combo); тумбы — число
ящиков по высоте (repeat mode "cells"); стеллажи — число полок по высоте.
"""
import math

import common as C
from cabinets import bar_handle
from common import A, ax

EST = "оценка, уточнить"
T = 0.018          # ЛДСП корпуса
G = 0.0015         # половина зазора фасадов (3 мм)
SEC = {"sections": [{"maxW": 1.0, "n": 1}, {"maxW": 1.5, "n": 2}, {"maxW": 99, "n": 3}],
       "doorsPerSection": [{"maxSlotW": 0.6, "variant": "d1"}, {"maxSlotW": 99, "variant": "d2"}]}
ONE = {"sections": [{"maxW": 99, "n": 1}],
       "doorsPerSection": [{"maxSlotW": 0.55, "variant": "d1"}, {"maxSlotW": 99, "variant": "d2"}]}


def spec(name, size, mn, mx, defaults, photo=None, rules=None, fixed=False, cfg=None):
    return dict(name=name, group="Хранение", size=size, min=mn, max=mx, steps=None, fixed=fixed,
                estimate=None if fixed else {"min": EST, "max": EST}, defaults=defaults, photo=photo,
                rules=rules or {}, cfg=cfg or {})


L3 = lambda b, f=None, t=None: {"body": b, "top": t or b, "front": f or b}  # noqa: E731
WR = dict(SEC, note="секции по ширине: >1,0 м — 2, >1,5 м — 3; в ячейке <0,6 м одна дверь")

SPEC = {
    "wardrobe": spec("Шкаф закрытый", (0.9, 2.0, 0.42), {"w": 0.4, "d": 0.35, "h": 1.2}, {"w": 1.2, "d": 0.6, "h": 2.2},
                     L3("dub_sonoma"), rules=WR),
    "wardrobe2": spec("Шкаф 2-секц. 180", (1.8, 2.0, 0.42), {"w": 1.2, "d": 0.35, "h": 1.2}, {"w": 2.4, "d": 0.6, "h": 2.2},
                      L3("oreh_dallas", "antracit"), rules=WR),
    "shelf": spec("Стеллаж открытый", (0.9, 2.0, 0.4), {"w": 0.4, "d": 0.3, "h": 0.8}, {"w": 1.8, "d": 0.5, "h": 2.2},
                  L3("dub_sonoma"), rules=dict(SEC, note="секции по ширине; полки по высоте с шагом 0,36 м")),
    "shelf2": spec("Стеллаж низкий", (1.2, 1.1, 0.4), {"w": 0.6, "d": 0.3, "h": 0.7}, {"w": 2.4, "d": 0.5, "h": 1.4},
                   L3("bely"), rules=dict(SEC, note="секции по ширине; полки по высоте с шагом 0,36 м")),
    "shelfc": spec("Стеллаж угловой", (0.9, 1.8, 0.9), {"w": 0.7, "d": 0.7, "h": 0.8}, {"w": 1.2, "d": 1.2, "h": 2.2},
                   L3("dub_kanon"), rules={"note": "Г-образный: крылья 0,35 м вдоль задней и левой стены; полки по высоте"}),
    "pedestal": spec("Тумба 3 ящика", (0.42, 0.6, 0.55), {"w": 0.35, "d": 0.45, "h": 0.5}, {"w": 0.5, "d": 0.6, "h": 0.75},
                     L3("dub_sonoma"), rules={"note": "число ящиков = round(высота яруса / 0,17)"}),
    "pedm": spec("Тумба мобильная", (0.42, 0.6, 0.55), {"w": 0.35, "d": 0.45, "h": 0.55}, {"w": 0.5, "d": 0.6, "h": 0.7},
                 L3("bely"), rules={"note": "на колёсах; число ящиков = round(высота яруса / 0,17)"}),
    "pedh": spec("Тумба подвесная", (0.42, 0.37, 0.5), {"w": 0.35, "d": 0.4, "h": 0.25}, {"w": 0.5, "d": 0.6, "h": 0.45},
                 L3("venge_magiya"), photo="ref/types/Тумба подвесная.webp",
                 rules={"note": "крепится под столешницу (подъём 0,355 м); ящик фиксированной высоты 0,17 м, монтажная панель сзади"}),
    "pedside": spec("Тумба приставная", (0.45, 0.75, 0.55), {"w": 0.4, "d": 0.45, "h": 0.65}, {"w": 0.5, "d": 0.6, "h": 0.8},
                    {"body": "bely", "front": "bely", "top": "dub_boford"}, photo="ref/types/Тумба приставная.webp",
                    rules={"note": "ниша 0,18 м сверху; число ящиков = round(высота яруса / 0,17); ручки цвета столешницы"}),
    "officecab": spec("Тумба для оргтехники", (0.8, 0.75, 0.55), {"w": 0.6, "d": 0.45, "h": 0.65}, {"w": 1.2, "d": 0.65, "h": 0.85},
                      L3("dub_sonoma"), photo="ref/types/Тумба для оргтехники.webp",
                      rules=dict(ONE, note="ниша 0,2 м сверху, ниже 2 двери (уже 0,55 м — одна)")),
    "fridge": spec("Тумба с фригобаром", (1.2, 0.62, 0.45), {"w": 1.0, "d": 0.4, "h": 0.55}, {"w": 1.6, "d": 0.55, "h": 0.75},
                   L3("oreh_dallas", "antracit"), photo="ref/types/Тумба с фригобаром.webp",
                   rules={"note": "двери по краям тянутся, центральные открытые полки шириной 0,4 м фиксированы"}),
    "serv": spec("Тумба сервисная", (0.8, 0.75, 0.45), {"w": 0.6, "d": 0.4, "h": 0.65}, {"w": 1.6, "d": 0.55, "h": 0.85},
                 L3("oreh_dallas", "antracit"), rules=dict(SEC, note="ящик сверху во всю ширину ячейки, ниже двери")),
    "credenza": spec("Греденция", (1.6, 0.8, 0.45), {"w": 1.2, "d": 0.4, "h": 0.7}, {"w": 2.4, "d": 0.55, "h": 0.9},
                     L3("oreh_dallas", "antracit"),
                     rules=dict(SEC, sections=[{"maxW": 1.0, "n": 1}, {"maxW": 1.9, "n": 2}, {"maxW": 99, "n": 3}],
                                note="на металлических опорах; секции по ширине")),
    "mezz": spec("Антресоль", (0.9, 0.4, 0.42), {"w": 0.4, "d": 0.35, "h": 0.3}, {"w": 1.8, "d": 0.6, "h": 0.6},
                 L3("dub_sonoma"), rules=dict(SEC, note="ставится на шкаф; секции по ширине; ручки снизу")),
    "addon": spec("Надставка", (0.9, 0.45, 0.35), {"w": 0.6, "d": 0.25, "h": 0.35}, {"w": 1.8, "d": 0.4, "h": 0.7},
                  L3("dub_sonoma"), rules=dict(SEC, note="открытая надставка на стол; полки по высоте")),
    "wallcab": spec("Шкаф навесной", (0.9, 0.7, 0.35), {"w": 0.4, "d": 0.3, "h": 0.5}, {"w": 1.8, "d": 0.45, "h": 0.9},
                    L3("bely"), rules=dict(SEC, note="навесной (подъём 1,4 м); ручки снизу")),
    "plank": spec("Полка", (0.9, 0.03, 0.25), {"w": 0.4, "d": 0.2, "h": 0.02}, {"w": 1.6, "d": 0.35, "h": 0.04},
                  {"top": "dub_sonoma"}, rules={"note": "настенная полка на скрытых кронштейнах (подъём 1,4 м), кронштейны не видны и не моделируются"}),
    "coat": spec("Вешалка стойка", (0.5, 1.75, 0.5), None, None, {}, fixed=True,
                 rules={"note": "размер фиксированный"}),
    "safe": spec("Сейф оружейный", (0.4, 1.4, 0.3), {"w": 0.3, "d": 0.25, "h": 1.0}, {"w": 0.6, "d": 0.45, "h": 1.6},
                 {}, rules={"note": "сварной металлический корпус, дверь с ригельной ручкой"}),
}


# ------------------------------------------------------------------ общие узлы
def mats(mid):
    d = SPEC[mid]["defaults"]
    b = d.get("body") or d.get("top") or "dub_sonoma"
    return C.ldsp_set(body=b, top=d.get("top", b), front=d.get("front", b))


def glides(M, pts, r=0.012, h=0.012, name="fix_glide"):
    first = None
    for i, (xr, xo, zr, zo) in enumerate(pts):
        pos = {"x": A(xr, xo, "x"), "y": A("min", 0, "y"), "z": A(zr, zo, "z")}
        if first is None:
            first = C.fixed_mesh(f"{name}_0", C.bm_cyl(r, h, (0, h / 2, 0), segs=12, bevel=0.002), [M["plastic"]], pos)
        else:
            C.instance(first, f"{name}_{i}", pos)


def carcass(M, top="over", over=0.01, top_t=0.022, base=("glides", 0.012), back=True, bottom=True):
    """Корпус: крышка, боковины, дно, задняя стенка, опоры.
    top: over — крышка с напуском over по бокам и спереди; flush — крышка заподлицо;
    base: glides | plinth (цоколь) | casters | legs | none."""
    kind, bh = base
    so = over if top == "over" else 0.0                 # боковины утоплены под крышкой
    zf = lambda o=0.0: A("max", -so + o, "z")           # noqa: E731  передняя плоскость корпуса
    C.panel("top", {"x": ax("x", "min", 0, "max", 0), "y": ax("y", "max", -top_t, "max", 0),
                    "z": ax("z", "min", 0, "max", 0)}, M["top"], M["edge"], bevel=0.003)
    y0 = bh if kind in ("glides", "casters", "legs") else 0.0
    for lab, xr, s in (("L", "min", 1), ("R", "max", -1)):
        xs = sorted([s * so, s * (so + T)])
        C.panel(f"side_{lab}", {"x": [A(xr, xs[0], "x"), A(xr, xs[1], "x")], "y": ax("y", "min", y0, "max", -top_t),
                                "z": [A("min", 0, "z"), zf()]}, M["body"], M["edge"], bevel=0.0015)
    xin = ax("x", "min", so + T, "max", -so - T)
    yb = (bh if kind == "plinth" else y0)
    if bottom:
        C.panel("bottom", {"x": xin, "y": ax("y", "min", yb, "min", yb + T), "z": [A("min", 0.006, "z"), zf()]},
                M["body"], M["edge"], bevel=0.001)
    if kind == "plinth":
        C.panel("plinth", {"x": xin, "y": ax("y", "min", 0.0, "min", bh), "z": [zf(-0.04), zf(-0.022)]},
                M["body"], None, bevel=0.001)
    if back:
        C.panel("back", {"x": xin, "y": ax("y", "min", yb, "max", -top_t), "z": ax("z", "min", 0, "min", 0.006)},
                M["body"], None, bevel=0.0005)
    xg = so + T / 2
    if kind == "glides":
        glides(M, [(xr, s * xg, zr, zo) for xr, s in (("min", 1), ("max", -1)) for zr, zo in (("min", 0.04), ("max", -so - 0.04))])
    elif kind == "casters":
        cas = None
        for i, (xr, s, zr, zo) in enumerate([(xr, s, zr, zo) for xr, s in (("min", 1), ("max", -1))
                                             for zr, zo in (("min", 0.05), ("max", -0.05))]):
            pos = {"x": A(xr, s * 0.05, "x"), "y": A("min", 0, "y"), "z": A(zr, zo, "z")}
            if cas is None:
                bm = C.bm_merge((C.bm_cyl(0.022, 0.018, (0, 0.022, 0), axis="x", segs=14, bevel=0.004), 0),
                                (C.bm_box(0.03, 0.025, 0.035, (0, 0.045, 0.006), bevel=0.005), 0),
                                (C.bm_cyl(0.02, 0.006, (0, bh - 0.003, 0), segs=12), 0))
                cas = C.fixed_mesh("fix_caster_0", bm, [M["plastic"]], pos)
            else:
                C.instance(cas, f"fix_caster_{i}", pos)
    elif kind == "legs":
        leg = None
        for i, (xr, s, zr, zo) in enumerate([(xr, s, zr, zo) for xr, s in (("min", 1), ("max", -1))
                                             for zr, zo in (("min", 0.05), ("max", -so - 0.05))]):
            pos = {"x": A(xr, s * 0.05, "x"), "y": A("min", 0, "y"), "z": A(zr, zo, "z")}
            if leg is None:
                leg = C.fixed_mesh("fix_leg_0", C.bm_cyl(0.016, bh, (0, bh / 2, 0), segs=14, r2=0.012, bevel=0.002),
                                   [M["metal"]], pos)
            else:
                C.instance(leg, f"fix_leg_{i}", pos)
    return dict(xin=xin, yb=yb + (T if bottom else 0), ytop=-top_t, zf=zf, so=so)


def doors(M, K, y0, y1, handle="top", glass=False, tag="door", vh_y=1.0):
    """Двери секции (frame=slot) вариантов d2/d1 между якорями y0..y1 (A по высоте)."""
    S = {"frame": "slot"}
    sets = {"d2": [("L", (-0.5, G), (0.0, -G), -1), ("R", (0.0, G), (0.5, -G), 1)],
            "d1": [("S", (-0.5, G), (0.5, -G), -1)]}
    default = SPEC_RULES[0]
    for var, lst in sets.items():
        hide = var != default
        for lab, (k0, o0), (k1, o1), hinge in lst:
            P = dict(S, variant=var)
            mat = M["glass"] if glass else M["front"]
            th = 0.005 if glass else T
            objs = [C.panel(f"{tag}_{lab}_{var}", {"x": [[o0, k0], [o1, k1]], "y": [y0, y1], "z": [K["zf"](-th), K["zf"]()]},
                            mat, None, bevel=0.0012, props=P)]
            # ручка у свободного края: горизонтальная — центр в 115 мм от края, вертикальная — 40 мм
            hk, ho = (k1, o1 - 0.115) if hinge == -1 else (k0, o0 + 0.115)
            if handle == "vert":
                hk, ho = (k1, o1 - 0.04) if hinge == -1 else (k0, o0 + 0.04)
                bm = C.bm_merge((C.bm_box(0.012, 0.25, 0.010, (0, 0, 0.028), bevel=0.004), 0),
                                (C.bm_cyl(0.0045, 0.028, (0, -0.096, 0.014), axis="z", segs=10), 0),
                                (C.bm_cyl(0.0045, 0.028, (0, 0.096, 0.014), axis="z", segs=10), 0))
                objs.append(C.fixed_mesh(f"fix_{tag}_handle_{lab}_{var}", bm, [M["metal"]],
                                         {"x": [ho, hk], "y": A("min", vh_y, "y"), "z": K["zf"]()}, props=P))
            else:
                yy = [y1[0] - 0.05, y1[1]] if handle == "top" else [y0[0] + 0.05, y0[1]]
                objs.append(bar_handle(f"fix_{tag}_handle_{lab}_{var}", M, {"x": [ho, hk],
                                                                            "y": yy, "z": K["zf"]()}, length=0.16, cc=0.128, props=P))
            for o in objs:
                o.hide_render = hide


SPEC_RULES = ["d2"]   # вариант дверей по умолчанию (задаётся в build из раскладки)


def shelves(M, K, name, y_from, y_to, pitch, slot=True, zback=0.008, zfront=-0.02):
    """Полки с повтором по высоте между якорями y_from..y_to (геометрия = первая позиция)."""
    a, b = C.ev(y_from, "y"), C.ev(y_to, "y")
    n = max(0, round((b - a) / pitch) - 1)
    yc = a + (b - a) / (n + 1)
    x = [[0.001, -0.5], [-0.001, 0.5]] if slot else K["xin"]
    props = {"repeat": {"axis": "y", "from": y_from, "to": y_to, "pitch": pitch, "t": T}}
    if slot:
        props["frame"] = "slot"
    o = C.panel(name, {"x": x, "y": [[yc - T / 2, 0.0], [yc + T / 2, 0.0]], "z": [A("min", zback, "z"), K["zf"](zfront)]},
                M["body"], M["edge"], bevel=0.001, props=props)
    if n == 0:
        o.hide_render = True
    return o


def drawers(M, K, y_from, y_to, pitch=0.17, handle_mat=None, overlay=False, lock=False):
    """Ящики «ячейками»: фасад + ручка в нижней ячейке, планировщик повторяет."""
    r = {"axis": "y", "mode": "cells", "from": y_from, "to": y_to, "pitch": pitch, "gap": 2 * G, "min": 1}
    n, ch, a = C.cells(r)
    x = ax("x", "min", G, "max", -G) if overlay else [[K["xin"][0][0] + G, K["xin"][0][1]], [K["xin"][1][0] - G, K["xin"][1][1]]]
    zf0 = K["zf"](T if overlay else 0)
    C.panel("drawer_front", {"x": x, "y": [[a + G, 0.0], [a + ch - G, 0.0]], "z": [[zf0[0] - T, zf0[1]], zf0]},
            M["front"], None, bevel=0.0015, props={"repeat": r})
    cy = -0.055 if ch > 0.14 else -ch / 2
    rh = dict(r, cellY=cy)
    bar_handle("fix_drawer_handle", {"metal": handle_mat or M["metal"]}, {"x": [0.0, 0.0], "y": [a + ch + cy, 0.0],
                                                                         "z": zf0}, length=0.16, cc=0.128,
               props={"repeat": rh})
    if lock:
        C.fixed_mesh("fix_lock", C.bm_cyl(0.009, 0.006, (0, 0, 0.003), axis="z", segs=12), [M["plastic"]],
                     {"x": A("max", -0.04, "x"), "y": [y_to[0] - 0.03, y_to[1]], "z": zf0})


# ------------------------------------------------------------------ типы
def b_wardrobe(mid, M):
    R = SPEC[mid]["rules"]
    L = C.use_first_slot({**R, "slot": {"x0": [0.028, -0.5], "x1": [-0.028, 0.5], "partitionT": T}})
    SPEC_RULES[0] = L["variant"]
    K = carcass(M, top="over", base=("plinth", 0.07))
    C.panel("partition", {"x": [[-T / 2, 0.0], [T / 2, 0.0]], "y": [A("min", 0.07 + T, "y"), A("max", -0.022, "y")],
                          "z": [A("min", 0.006, "z"), K["zf"](-T - 0.003)]}, M["body"], M["edge"], bevel=0.001,
            props={"role": "partition"})
    doors(M, K, A("min", 0.073, "y"), A("max", -0.025, "y"), handle="vert", vh_y=1.0)
    return {**R, "slot": {"x0": [0.028, -0.5], "x1": [-0.028, 0.5], "partitionT": T}}


def b_shelf(mid, M):
    R = SPEC[mid]["rules"]
    slot = {"x0": [0.028, -0.5], "x1": [-0.028, 0.5], "partitionT": T}
    C.use_first_slot({**R, "slot": slot})
    K = carcass(M, top="over", base=("plinth", 0.06))
    C.panel("partition", {"x": [[-T / 2, 0.0], [T / 2, 0.0]], "y": [A("min", 0.06 + T, "y"), A("max", -0.022, "y")],
                          "z": [A("min", 0.006, "z"), K["zf"]()]}, M["body"], M["edge"], bevel=0.001,
            props={"role": "partition"})
    shelves(M, K, "shelf", A("min", 0.06 + T, "y"), A("max", -0.022, "y"), 0.36, zfront=-0.005)
    return {**R, "slot": slot}


def b_shelfc(mid, M):
    wing, t = 0.35, 0.022
    W, D, H = C.SIZE["x"], C.SIZE["z"], C.SIZE["y"]
    outline = [(-W / 2, -D / 2), (W / 2, -D / 2), (W / 2, -D / 2 + wing), (-W / 2 + wing, -D / 2 + wing),
               (-W / 2 + wing, D / 2), (-W / 2, D / 2)]
    kn = {"x": C.knots("x", [("min", 0), ("min", wing), ("max", 0)]), "z": C.knots("z", [("min", 0), ("min", wing), ("max", 0)])}
    C.slab("top", outline, H - t, H, {"x": ax("x", "min", 0, "max", 0), "y": ax("y", "max", -t, "max", 0),
                                      "z": ax("z", "min", 0, "max", 0)}, M["top"], M["edge"], bevel=0.002, props={"knots": kn})
    C.slab("bottom", outline, 0.05, 0.05 + T, {"x": ax("x", "min", 0, "max", 0), "y": ax("y", "min", 0.05, "min", 0.05 + T),
                                                "z": ax("z", "min", 0, "max", 0)}, M["body"], M["edge"], bevel=0.0015,
           props={"knots": kn})
    yf, yt = 0.05 + T, H - t
    n = max(0, round((yt - yf) / 0.36) - 1)
    y1 = yf + (yt - yf) / (n + 1) - T / 2
    bt = 0.016           # полки — внутри задних стенок
    inner = [(-W / 2 + bt, -D / 2 + bt), (W / 2 - T, -D / 2 + bt), (W / 2 - T, -D / 2 + wing), (-W / 2 + wing, -D / 2 + wing),
             (-W / 2 + wing, D / 2 - T), (-W / 2 + bt, D / 2 - T)]
    kn_in = {"x": C.knots("x", [("min", bt), ("min", wing), ("max", -T)], edge=0.0),
             "z": C.knots("z", [("min", bt), ("min", wing), ("max", -T)], edge=0.0)}
    C.slab("shelf", inner, y1, y1 + T, {"x": ax("x", "min", bt, "max", -T), "y": [[y1, 0.0], [y1 + T, 0.0]],
                                           "z": ax("z", "min", bt, "max", -T)}, M["body"], M["edge"], bevel=0.0015,
           props={"knots": kn_in, "repeat": {"axis": "y", "from": A("min", yf, "y"), "to": A("max", -t, "y"), "pitch": 0.36, "t": T}})
    # стойки: торцы крыльев + угол, задние стенки
    C.panel("end_x", {"x": ax("x", "max", -T, "max", 0), "y": ax("y", "min", 0, "max", -t),
                      "z": ax("z", "min", 0, "min", wing)}, M["body"], M["edge"], bevel=0.0015)
    C.panel("end_z", {"x": ax("x", "min", 0, "min", wing), "y": ax("y", "min", 0, "max", -t),
                      "z": ax("z", "max", -T, "max", 0)}, M["body"], M["edge"], bevel=0.0015)
    C.panel("back_x", {"x": ax("x", "min", 0, "max", -T), "y": ax("y", "min", 0.05 + T, "max", -t),
                       "z": ax("z", "min", 0, "min", 0.016)}, M["body"], M["edge"], bevel=0.001)
    C.panel("back_z", {"x": ax("x", "min", 0, "min", 0.016), "y": ax("y", "min", 0.05 + T, "max", -t),
                       "z": ax("z", "min", 0.016, "max", -T)}, M["body"], M["edge"], bevel=0.001)
    C.panel("post", {"x": ax("x", "min", wing - T, "min", wing), "y": ax("y", "min", 0.05 + T, "max", -t),
                     "z": ax("z", "min", wing - T, "min", wing)}, M["body"], M["edge"], bevel=0.001)
    return {}


def b_ped(mid, M, base=("glides", 0.012), niche=0.0, top="flush", lock=False, handle_mat=None):
    K = carcass(M, top=top, base=base, over=0.012 if top == "over" else 0.0, top_t=0.022 if top == "over" else 0.018)
    y_to = A("max", -0.022 - niche if top == "over" else -0.018 - niche, "y")
    if niche:
        C.panel("niche_shelf", {"x": K["xin"], "y": [[y_to[0] - 0.0, 1.0], [y_to[0] + T, 1.0]],
                                "z": [A("min", 0.006, "z"), K["zf"]()]}, M["body"], M["edge"], bevel=0.001)
    drawers(M, K, A("min", K["yb"] - T + 0.003, "y"), y_to, handle_mat=handle_mat, overlay=False, lock=lock)
    return {}


def b_pedh(mid, M):
    # монтажная панель сзади на всю высоту + короб с одним ящиком внизу (по фото)
    bh = 0.17
    C.panel("mount", {"x": ax("x", "min", 0, "max", 0), "y": ax("y", "min", 0, "max", 0), "z": ax("z", "min", 0, "min", T)},
            M["body"], M["edge"], bevel=0.0015)
    for lab, xr, s in (("L", "min", 1), ("R", "max", -1)):
        xs = sorted([0, s * T])
        C.panel(f"side_{lab}", {"x": [A(xr, xs[0], "x"), A(xr, xs[1], "x")], "y": ax("y", "min", 0, "min", bh),
                                "z": ax("z", "min", T, "max", -T)}, M["body"], M["edge"], bevel=0.0015)
    C.panel("box_top", {"x": ax("x", "min", 0, "max", 0), "y": ax("y", "min", bh, "min", bh + T),
                        "z": ax("z", "min", T, "max", 0)}, M["body"], M["edge"], bevel=0.0015)
    C.panel("box_bottom", {"x": ax("x", "min", T, "max", -T), "y": ax("y", "min", 0, "min", T),
                           "z": ax("z", "min", T, "max", -T)}, M["body"], M["edge"], bevel=0.001)
    C.panel("drawer_front", {"x": ax("x", "min", 0, "max", 0), "y": ax("y", "min", 0, "min", bh - 0.003),
                             "z": ax("z", "max", -T, "max", 0)}, M["front"], None, bevel=0.0015)
    # дугообразная ручка (по фото)
    pts = [(-0.064 + 0.128 * i / 10, 0, 0.022 * math.sin(math.pi * i / 10) + 0.006) for i in range(11)]
    o = C.sweep("fix_handle", [C.V(*p) for p in pts], C.rounded_rect_profile(0.012, 0.007, 0.003, 1), M["metal"])
    o["pos"] = C.json.dumps({"x": [0, 0], "y": A("min", bh / 2, "y"), "z": A("max", 0, "z")})
    o.location = C.V(0, bh / 2, C.SIZE["z"] / 2)
    o.name = "fix_handle"
    return {}


def b_officecab(mid, M):
    R = SPEC[mid]["rules"]
    slot = {"x0": [0.028, -0.5], "x1": [-0.028, 0.5], "partitionT": 0}
    L = C.use_first_slot({**R, "slot": slot})
    SPEC_RULES[0] = L["variant"]
    K = carcass(M, top="over", over=0.01, base=("glides", 0.012))
    yn = -0.022 - 0.20
    C.panel("niche_shelf", {"x": K["xin"], "y": [[yn - T, 1.0], [yn, 1.0]], "z": [A("min", 0.006, "z"), K["zf"]()]},
            M["body"], M["edge"], bevel=0.001)
    doors(M, K, A("min", 0.012 + 0.003, "y"), [yn - T - 0.002, 1.0], handle="top")
    return {**R, "slot": slot}


def b_fridge(mid, M):
    K = carcass(M, top="over", over=0.01, base=("plinth", 0.05))
    mid_w = 0.40
    yb, yt = 0.05 + T, -0.022
    shelf_y = [yt - 0.11 - T, 1.0]
    C.panel("top_shelf", {"x": K["xin"], "y": [shelf_y, [shelf_y[0] + T, 1.0]], "z": [A("min", 0.006, "z"), K["zf"]()]},
            M["body"], M["edge"], bevel=0.001)
    for lab, s in (("L", -1), ("R", 1)):
        xs = sorted([s * mid_w / 2, s * (mid_w / 2 + T)])
        C.panel(f"divider_{lab}", {"x": [[xs[0], 0.0], [xs[1], 0.0]], "y": [A("min", yb, "y"), shelf_y],
                                   "z": [A("min", 0.006, "z"), K["zf"](-0.02)]}, M["body"], M["edge"], bevel=0.001)
    # центральные открытые полки фиксированной ширины (повтор по высоте)
    a, b = yb, C.ev(shelf_y, "y")
    n = max(0, round((b - a) / 0.15) - 1)
    yc = a + (b - a) / (n + 1)
    C.panel("mid_shelf", {"x": [[-mid_w / 2, 0.0], [mid_w / 2, 0.0]], "y": [[yc - T / 2, 0.0], [yc + T / 2, 0.0]],
                          "z": [A("min", 0.008, "z"), K["zf"](-0.02)]}, M["body"], M["edge"], bevel=0.001,
            props={"repeat": {"axis": "y", "from": A("min", yb, "y"), "to": shelf_y, "pitch": 0.15, "t": T}})
    for lab, s, inner, outer in (("L", -1, -mid_w / 2 - T, "min"), ("R", 1, mid_w / 2 + T, "max")):
        ox = K["xin"][0] if s == -1 else K["xin"][1]
        x = [[ox[0] + G, ox[1]], [inner - G, 0.0]] if s == -1 else [[inner + G, 0.0], [ox[0] - G, ox[1]]]
        C.panel(f"door_{lab}", {"x": x, "y": [A("min", yb - T + 0.003, "y"), [shelf_y[0] - 0.003, 1.0]],
                                "z": [K["zf"](-T), K["zf"]()]}, M["front"], None, bevel=0.0015)
        hx = [inner - G - 0.04 - 0.08, 0.0] if s == -1 else [inner + G + 0.04 + 0.08, 0.0]
        bar_handle(f"fix_handle_{lab}", M, {"x": hx, "y": [shelf_y[0] - 0.05, 1.0], "z": K["zf"]()}, length=0.16, cc=0.128)
    return {}


def b_serv(mid, M, legs=False):
    R = SPEC[mid]["rules"]
    slot = {"x0": [0.028, -0.5], "x1": [-0.028, 0.5], "partitionT": T}
    L = C.use_first_slot({**R, "slot": slot})
    SPEC_RULES[0] = L["variant"]
    base = ("legs", 0.12) if legs else ("plinth", 0.06)
    K = carcass(M, top="over", base=base)
    yb = (0.12 if legs else 0.06) + T
    C.panel("partition", {"x": [[-T / 2, 0.0], [T / 2, 0.0]], "y": [A("min", yb, "y"), A("max", -0.022, "y")],
                          "z": [A("min", 0.006, "z"), K["zf"](-T - 0.003)]}, M["body"], M["edge"], bevel=0.001,
            props={"role": "partition"})
    if not legs:      # сервисная: ящик сверху во всю ячейку
        dy = -0.022 - 0.15
        C.panel("drawer_front", {"x": [[G, -0.5], [-G, 0.5]], "y": [[dy + G, 1.0], [-0.022 - G - 0.001, 1.0]],
                                 "z": [K["zf"](-T), K["zf"]()]}, M["front"], None, bevel=0.0015, props={"frame": "slot"})
        bar_handle("fix_drawer_handle", M, {"x": [0, 0], "y": [(dy - 0.022) / 2, 1.0], "z": K["zf"]()},
                   length=0.16, cc=0.128, props={"frame": "slot"})
        doors(M, K, A("min", yb - T + 0.003, "y"), [dy - G, 1.0], handle="top")
    else:
        doors(M, K, A("min", yb - T + 0.003, "y"), A("max", -0.025, "y"), handle="top")
    return {**R, "slot": slot}


def b_upper(mid, M, open_=False):
    R = SPEC[mid]["rules"]
    slot = {"x0": [0.018, -0.5], "x1": [-0.018, 0.5], "partitionT": T}
    L = C.use_first_slot({**R, "slot": slot})
    SPEC_RULES[0] = L["variant"]
    K = carcass(M, top="flush", top_t=T, base=("none", 0))
    C.panel("partition", {"x": [[-T / 2, 0.0], [T / 2, 0.0]], "y": [A("min", T, "y"), A("max", -T, "y")],
                          "z": [A("min", 0.006, "z"), K["zf"](-T - 0.003 if not open_ else 0)]}, M["body"], M["edge"],
            bevel=0.001, props={"role": "partition"})
    if open_:
        shelves(M, K, "shelf", A("min", T, "y"), A("max", -T, "y"), 0.2, zfront=-0.005)
    else:
        doors(M, K, A("min", T + G, "y"), A("max", -T - G, "y"), handle="bottom")
    return {**R, "slot": slot}


def b_plank(mid, M):
    C.panel("board", {"x": ax("x", "min", 0, "max", 0), "y": ax("y", "min", 0, "max", 0), "z": ax("z", "min", 0, "max", 0)},
            M["top"], M["edge"], bevel=0.002)
    # кронштейны скрытые (входят в торец полки) — не моделируются
    return {}


def b_coat(mid, M):
    import bpy
    mt = C.mat("mat_metal", "#1c1c1e", rough=0.45, metal=0.5)
    parts = [C.fixed_mesh("fix_base", C.bm_cyl(0.24, 0.02, (0, 0.01, 0), segs=40, bevel=0.006), [mt], {"x": [0, 0], "y": [0, 0], "z": [0, 0]}),
             C.fixed_mesh("fix_pole", C.bm_cyl(0.016, 1.68, (0, 0.86, 0), segs=16), [mt], {"x": [0, 0], "y": [0, 0], "z": [0, 0]}),
             C.fixed_mesh("fix_cap", C.bm_cyl(0.022, 0.03, (0, 1.715, 0), segs=16, bevel=0.008), [mt], {"x": [0, 0], "y": [0, 0], "z": [0, 0]})]
    for lvl, (y, n, L) in enumerate(((1.62, 6, 0.235), (1.45, 4, 0.16))):
        for i in range(n):
            a = 2 * math.pi * (i + 0.5 * lvl) / n
            d = (math.cos(a), math.sin(a))
            pts = []
            for k in range(9):
                t = k / 8
                r = L * t
                pts.append(C.V(d[0] * r, y + 0.06 * t * t + (0.02 if t > 0.9 else 0), d[1] * r))
            o = C.sweep(f"_hook{lvl}{i}", pts, C.circle_profile(0.007, 8), mt)
            ball = C._obj(f"_ball{lvl}{i}", C.bm_cyl(0.014, 0.024, (d[0] * L, y + 0.075, d[1] * L), segs=12, bevel=0.01), [mt])
            parts += [o, ball]
    body = C.join(parts, "fix_body")
    body["pos"] = '{"x":[0,0],"y":[0,0],"z":[0,0]}'
    return {}


def b_safe(mid, M):
    body = C.mat("mat_body", "#4b5148", rough=0.45, metal=0.5)
    dark = C.mat("plastic_black", "#151516", rough=0.5)
    ch = C.mat("mat_metal", "#c8c8cc", rough=0.25, metal=1.0)
    w = 0.004
    for lab, xr, s in (("L", "min", 1), ("R", "max", -1)):
        xs = sorted([0, s * 0.012])
        C.panel(f"side_{lab}", {"x": [A(xr, xs[0], "x"), A(xr, xs[1], "x")], "y": ax("y", "min", 0, "max", 0),
                                "z": ax("z", "min", 0, "max", -0.012)}, body, None, bevel=0.003)
    for lab, y in (("top", ("max", -0.012, "max", 0)), ("bottom", ("min", 0, "min", 0.012))):
        C.panel(lab, {"x": ax("x", "min", 0.012, "max", -0.012), "y": ax("y", *y), "z": ax("z", "min", 0, "max", -0.012)},
                body, None, bevel=0.002)
    C.panel("back", {"x": ax("x", "min", 0.012, "max", -0.012), "y": ax("y", "min", 0.012, "max", -0.012),
                     "z": ax("z", "min", 0, "min", 0.012)}, body, None, bevel=0.002)
    C.panel("door", {"x": ax("x", "min", 0.014, "max", -0.014), "y": ax("y", "min", 0.014, "max", -0.014),
                     "z": ax("z", "max", -0.012, "max", 0)}, body, None, bevel=0.004)
    hy = A("min", 0.8, "y")
    hdl = C.bm_merge((C.bm_cyl(0.022, 0.008, (0, 0, 0.004), axis="z", segs=20, bevel=0.003), 0),
                     (C.bm_cyl(0.006, 0.016, (0, 0, 0.014), axis="z", segs=10), 1),
                     (C.bm_box(0.12, 0.016, 0.01, (0, 0, 0.025), bevel=0.004), 1))
    C.fixed_mesh("fix_handle", hdl, [dark, ch], {"x": A("max", -0.09, "x"), "y": hy, "z": A("max", 0, "z")})
    C.fixed_mesh("fix_lock", C.bm_merge((C.bm_box(0.05, 0.07, 0.006, (0, 0, 0.003), bevel=0.002), 0),
                                        (C.bm_cyl(0.008, 0.004, (0, 0.012, 0.008), axis="z", segs=12), 1)),
                 [dark, ch], {"x": A("max", -0.09, "x"), "y": [hy[0] + 0.12, hy[1]], "z": A("max", 0, "z")})
    hg = C.fixed_mesh("fix_hinge_0", C.bm_cyl(0.009, 0.08, (0, 0, 0), segs=12, bevel=0.002), [dark],
                      {"x": A("min", 0.012, "x"), "y": A("min", 0.15, "y"), "z": A("max", 0.0, "z")})
    C.instance(hg, "fix_hinge_1", {"x": A("min", 0.012, "x"), "y": A("max", -0.15, "y"), "z": A("max", 0.0, "z")})
    return {}


BUILD = {
    "wardrobe": b_wardrobe, "wardrobe2": b_wardrobe, "shelf": b_shelf, "shelf2": b_shelf, "shelfc": b_shelfc,
    "pedestal": lambda m, M: b_ped(m, M, base=("glides", 0.012), top="flush"),
    "pedm": lambda m, M: b_ped(m, M, base=("casters", 0.07), top="flush", lock=True),
    "pedh": b_pedh,
    "pedside": lambda m, M: b_ped(m, M, base=("glides", 0.015), niche=0.18, top="over", lock=True, handle_mat=M["top"]),
    "officecab": b_officecab, "fridge": b_fridge, "serv": b_serv,
    "credenza": lambda m, M: b_serv(m, M, legs=True),
    "mezz": b_upper, "wallcab": b_upper, "addon": lambda m, M: b_upper(m, M, open_=True),
    "plank": b_plank, "coat": b_coat, "safe": b_safe,
}


def build(mid):
    M = mats(mid) if mid not in ("coat", "safe") else {"metal": None}
    rules = BUILD[mid](mid, M)
    if rules:
        SPEC[mid]["rules"] = rules      # в json попадает полная раскладка секций (slot)
