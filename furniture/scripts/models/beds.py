"""Группа «Кровати»: bed, bunk, loft.
Фото-образец: bunk (Кровать 2хярусная.webp — чёрный металлический каркас из
квадратной трубы, решётчатые спинки, ограждение верхнего яруса, лестница).
bed и loft — без фото (bed — по пропорциям таблицы, loft — каркас как у bunk без
нижнего яруса). Длина кровати — по ширине W (ось x), изголовье у −x, лестница спереди (+z).
"""
import common as C
from common import A, ax

EST = "оценка, уточнить"


def spec(name, size, mn, mx, defaults, photo=None, note=""):
    return dict(name=name, group="Кровати", size=size, min=mn, max=mx, steps=None,
                estimate={"min": EST, "max": EST}, defaults=defaults, photo=photo, rules={"note": note})


SPEC = {
    "bed": spec("Кровать односпальная", (2.0, 0.8, 0.9), {"w": 1.9, "d": 0.8, "h": 0.7}, {"w": 2.1, "d": 1.0, "h": 1.0},
                {"body": "dub_sonoma", "top": "dub_sonoma", "front": "dub_sonoma",
                 "fabric": {"color": "#e9e7e1", "normal": "gen_fabric"}},
                note="изголовье у −x; высота = высота изголовья"),
    "bunk": spec("Кровать двухъярусная", (2.0, 1.75, 0.95), {"w": 1.9, "d": 0.85, "h": 1.6}, {"w": 2.1, "d": 1.0, "h": 1.9},
                 {"fabric": {"color": "#e4e1da", "normal": "gen_fabric"}}, photo="ref/types/Кровать 2хярусная.webp",
                 note="верхний ярус на 0,55 м ниже верха; лестница спереди у правого торца"),
    "loft": spec("Кровать-чердак", (2.0, 1.75, 0.95), {"w": 1.9, "d": 0.85, "h": 1.6}, {"w": 2.1, "d": 1.0, "h": 1.9},
                 {"fabric": {"color": "#e4e1da", "normal": "gen_fabric"}},
                 note="как bunk без нижнего яруса (место под стол)"),
}


def mattress(F, name, y0, t, ins=0.04, rel=False):
    """rel: высота отсчитывается от верха изделия (верхний ярус двигается с высотой)."""
    from sofas import soft
    H = C.SIZE["y"]
    y = [[y0 - H, 1.0], [y0 + t - H, 1.0]] if rel else [[y0, 0.0], [y0 + t, 0.0]]
    soft(name, {"x": ax("x", "min", ins, "max", -ins), "y": y, "z": ax("z", "min", ins, "max", -ins)},
         F, edge=(0.08, 0.15, 0.4), n=(2, 1, 1), margin=0.05)


def pillow(F, y0):
    from sofas import soft
    from mathutils import Vector

    soft("pillow", {"x": ax("x", "min", 0.08, "min", 0.42), "y": [[y0, 0.0], [y0 + 0.1, 0.0]],
                    "z": [[-0.27, 0.0], [0.27, 0.0]]}, F,
         deform=lambda v: Vector((0, 0, 0.02 * (1 - v[0] ** 2) * (1 - v[1] ** 2))), edge=(0.4, 0.4, 0.5), n=(2, 2, 1),
         margin=0.06)


def b_bed(mid):
    d = SPEC[mid]["defaults"]
    M = C.ldsp_set(body=d["body"], top=d["top"], front=d["front"])
    F = C.mat("mat_fabric", d["fabric"]["color"], normal=d["fabric"]["normal"], rough=0.9)
    t = 0.022
    for zr, s in (("min", 1), ("max", -1)):
        zs = sorted([0, s * t])
        C.panel(f"rail_{zr}", {"x": ax("x", "min", 0.04, "max", -0.03), "y": ax("y", "min", 0.14, "min", 0.34),
                               "z": [A(zr, zs[0], "z"), A(zr, zs[1], "z")]}, M["body"], M["edge"], bevel=0.002)
    C.panel("headboard", {"x": ax("x", "min", 0, "min", 0.04), "y": ax("y", "min", 0.0, "max", 0),
                          "z": ax("z", "min", 0, "max", 0)}, M["front"], M["edge"], bevel=0.003)
    C.panel("footboard", {"x": ax("x", "max", -0.03, "max", 0), "y": ax("y", "min", 0.0, "min", 0.5),
                          "z": ax("z", "min", 0, "max", 0)}, M["front"], M["edge"], bevel=0.003)
    C.panel("slats", {"x": ax("x", "min", 0.04, "max", -0.03), "y": ax("y", "min", 0.3, "min", 0.318),
                      "z": ax("z", "min", t, "max", -t)}, M["body"], None, bevel=0.001)
    mattress(F, "mattress", 0.318, 0.2)
    pillow(F, 0.518)
    leg = None
    for i, (xr, xo, zr, zo) in enumerate([(xr, xo, zr, zo) for xr, xo in (("min", 0.08), ("max", -0.07))
                                         for zr, zo in (("min", 0.05), ("max", -0.05))]):
        pos = {"x": A(xr, xo, "x"), "y": A("min", 0, "y"), "z": A(zr, zo, "z")}
        if leg is None:
            leg = C.fixed_mesh("fix_leg_0", C.bm_box(0.05, 0.14, 0.05, (0, 0.07, 0), bevel=0.004), [M["body"]], pos)
        else:
            C.instance(leg, f"fix_leg_{i}", pos)


def b_bunk(mid, lower=True):
    d = SPEC[mid]["defaults"]
    fm = C.mat("mat_metal", "#141416", rough=0.5, metal=0.4)
    F = C.mat("mat_fabric", d["fabric"]["color"], normal=d["fabric"]["normal"], rough=0.9)
    p = 0.04
    # стойки (квадратная труба 40×40)
    for xr, xo in (("min", 0), ("max", -p)):
        for zr, zo in (("min", 0), ("max", -p)):
            C.bar(f"post_{xr}_{zr}", {"x": [A(xr, xo, "x"), A(xr, xo + p, "x")], "y": ax("y", "min", 0, "max", 0),
                                      "z": [A(zr, zo, "z"), A(zr, zo + p, "z")]}, fm, bevel=0.003, margin=0.02)

    def deck(tag, y, rel=False):
        Hh = C.SIZE["y"]
        Y = (lambda a, b: [[a - Hh, 1.0], [b - Hh, 1.0]]) if rel else (lambda a, b: [[a, 0.0], [b, 0.0]])
        for zr, zo in (("min", 0.005), ("max", -0.035)):
            C.bar(f"{tag}_rail_{zr}", {"x": ax("x", "min", p, "max", -p), "y": Y(y - 0.05, y),
                                       "z": [A(zr, zo, "z"), A(zr, zo + 0.03, "z")]}, fm, bevel=0.002, margin=0.015)
        for xr, xo in (("min", 0.005), ("max", -0.035)):
            C.bar(f"{tag}_end_{xr}", {"x": [A(xr, xo, "x"), A(xr, xo + 0.03, "x")], "y": Y(y - 0.05, y),
                                      "z": ax("z", "min", p, "max", -p)}, fm, bevel=0.002, margin=0.015)
        C.panel(f"{tag}_slats", {"x": ax("x", "min", p, "max", -p), "y": Y(y - 0.012, y),
                                 "z": ax("z", "min", 0.035, "max", -0.035)}, fm, None, bevel=0.001)

    def end_bars(tag, y0, y1, xr, xo, n=8):
        """Решётка спинки из прутков 12 мм (одна деталь)."""
        bms = []
        D = C.SIZE["z"]
        for i in range(n):
            z = -D / 2 + p + (D - 2 * p) * (i + 0.5) / n
            bms.append((C.bm_box(0.012, y1 - y0, 0.012, (C.ev(A(xr, xo, "x"), "x"), (y0 + y1) / 2, z), bevel=0.0), 0))
        bms.append((C.bm_box(0.025, 0.025, D - 2 * p, (C.ev(A(xr, xo, "x"), "x"), y1, 0), bevel=0.002), 0))
        o = C._obj(f"{tag}", C.bm_merge(*bms), [fm])
        C.autofit(o, x=(xr, xr), y=("min", "min"), z=("min", "max"))
        o["m"] = 0.03
        return o

    H = C.SIZE["y"]
    yU = max(0.95, H - 0.55)
    if lower:
        deck("low", 0.30)
        mattress(F, "mattress_low", 0.30, 0.16)
        end_bars("headbars_low", 0.32, 0.62, "min", 0.02)
        end_bars("footbars_low", 0.32, 0.62, "max", -0.02)
    deck("up", yU, rel=True)
    mattress(F, "mattress_up", yU, 0.16, rel=True)
    # ограждение верхнего яруса: торцы (решётка до верха стоек) + длинные стороны
    for tag, xr, xo in (("headbars_up", "min", 0.02), ("footbars_up", "max", -0.02)):
        o = end_bars(tag, yU, H - 0.03, xr, xo)
        o["fit"] = C.json.dumps({**C.json.loads(o["fit"]), "y": [[yU - H, 1.0], [-0.0175, 1.0]]})
    gy = yU + 0.40
    for zr, zo in (("min", 0.008),):
        C.bar("guard_back", {"x": ax("x", "min", p, "max", -p), "y": [[gy - H, 1.0], [gy - H + 0.025, 1.0]],
                             "z": [A(zr, zo, "z"), A(zr, zo + 0.025, "z")]}, fm, bevel=0.002, margin=0.015)
        C.bar("guard_back_mid", {"x": ax("x", "min", p, "max", -p), "y": [[yU + 0.2 - H, 1.0], [yU + 0.22 - H, 1.0]],
                                 "z": [A(zr, zo, "z"), A(zr, zo + 0.02, "z")]}, fm, bevel=0.002, margin=0.015)
    C.bar("guard_front", {"x": ax("x", "min", p, "max", -0.72), "y": [[gy - H, 1.0], [gy - H + 0.025, 1.0]],
                          "z": ax("z", "max", -0.033, "max", -0.008)}, fm, bevel=0.002, margin=0.015)
    # лестница спереди у правого торца: тетивы + ступени (одна деталь, тянется по высоте)
    bms = []
    W, D = C.SIZE["x"], C.SIZE["z"]
    lx = W / 2 - 0.42
    z = D / 2 - 0.02
    for s in (-1, 1):
        bms.append((C.bm_box(0.025, yU + 0.4, 0.03, (lx + s * 0.18, (yU + 0.4) / 2, z), bevel=0.002), 0))
    n = max(4, int(yU / 0.27))
    for i in range(n):
        bms.append((C.bm_box(0.36, 0.025, 0.03, (lx, 0.25 + (yU - 0.2) * i / (n - 1), z), bevel=0.002), 0))
    o = C._obj("ladder", C.bm_merge(*bms), [fm])
    C.autofit(o, x=("max", "max"), y=("min", "max"), z=("max", "max"))
    o["fit"] = C.json.dumps({**C.json.loads(o["fit"]), "y": [[0, 0.0], [yU + 0.4 - H, 1.0]]})
    o["m"] = 0.03


BUILD = {"bed": b_bed, "bunk": b_bunk, "loft": lambda m: b_bunk(m, lower=False)}


def build(mid):
    BUILD[mid](mid)
