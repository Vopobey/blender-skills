"""Мягкая мебель: sofa2, sofa3, sofa4, armchair. Фото-образцов НЕТ — по общим
пропорциям из таблицы и устройству bSofa в планировщике (основание на ножках,
подлокотники, рама спинки, подушки сиденья и спинки).

Растягивание: подлокотники привязаны к краям; основание и рама спинки тянутся;
ПОДУШКИ НЕ ТЯНУТСЯ, А ДОБАВЛЯЮТСЯ: подушки — детали секции (frame=slot), их число
задаёт rules.sections по ширине. Кресло мягкое (armchair) — fixed: true.
"""
from mathutils import Vector

import common as C
from common import A, ax

EST = "оценка, уточнить"
ARM = 0.18           # ширина подлокотника
LEG_H = 0.08
SEAT_TOP = 0.45
RULES = {"sections": [{"maxW": 1.15, "n": 1}, {"maxW": 1.85, "n": 2}, {"maxW": 2.45, "n": 3},
                      {"maxW": 3.1, "n": 4}, {"maxW": 99, "n": 5}],
         "slot": {"x0": [ARM, -0.5], "x1": [-ARM, 0.5], "partitionT": 0.0},
         "note": "число подушек по ширине между подлокотниками (~0,62 м на подушку)"}
DEF = {"fabric": {"color": "#5b6670", "normal": "gen_fabric"}}


def spec(name, size, mn, mx, fixed=False):
    return dict(name=name, group="Сидения", size=size, min=mn, max=mx, steps=None, fixed=fixed,
                estimate=None if fixed else {"min": EST, "max": EST}, defaults=DEF, photo=None,
                rules=RULES, lo=True)


SPEC = {
    "sofa2": spec("Диван 2-местный", (1.6, 0.82, 0.85), {"w": 1.3, "d": 0.8, "h": 0.75}, {"w": 1.9, "d": 0.95, "h": 0.9}),
    "sofa3": spec("Диван 3-местный", (2.1, 0.82, 0.9), {"w": 1.8, "d": 0.8, "h": 0.75}, {"w": 2.45, "d": 0.95, "h": 0.9}),
    "sofa4": spec("Диван 4-местный", (2.8, 0.82, 0.95), {"w": 2.4, "d": 0.85, "h": 0.75}, {"w": 3.2, "d": 1.0, "h": 0.9}),
    "armchair": spec("Кресло мягкое", (0.82, 0.8, 0.82), None, None, fixed=True),
}
LO = {"on": False}


def soft(name, fit, mat, deform=None, edge=(0.3, 0.3, 0.3), n=(3, 3, 2), margin=0.05, props=None):
    """Мягкий блок по привязкам (координаты планировщика)."""
    lo = {a: C.evp(fit[a][0], a, props) for a in "xyz"}
    hi = {a: C.evp(fit[a][1], a, props) for a in "xyz"}
    size_b = (hi["x"] - lo["x"], hi["z"] - lo["z"], hi["y"] - lo["y"])
    ctr = C.V((lo["x"] + hi["x"]) / 2, (lo["y"] + hi["y"]) / 2, (lo["z"] + hi["z"]) / 2)
    o = C.soft_cushion(name, size_b, ctr, mat, deform=deform, edge=edge,
                       n=(1, 1, 1) if LO["on"] else n, levels=0 if LO["on"] else 2)
    o["fit"] = C.json.dumps(fit)
    o["m"] = margin
    for k, v in (props or {}).items():
        o[k] = C.json.dumps(v) if isinstance(v, (dict, list)) else v
    return o


def build(model_id):
    U = C.mat("mat_fabric", DEF["fabric"]["color"], normal=DEF["fabric"]["normal"], rough=0.85, nstrength=0.5)
    M = C.mat("mat_metal", "#1a1a1b", rough=0.45, metal=0.5)
    C.use_first_slot(RULES)
    S = {"frame": "slot"}
    BACK_T = 0.2
    # основание (между подлокотниками)
    soft("base", {"x": ax("x", "min", ARM - 0.01, "max", -ARM + 0.01), "y": ax("y", "min", LEG_H, "min", 0.31),
                  "z": ax("z", "min", 0.02, "max", -0.01)}, U, edge=(0.15, 0.2, 0.35), n=(2, 1, 1))

    # подлокотники: верх скруглён валиком наружу
    def arm_def(s):
        def f(v):
            x, y, z = v        # оси Blender: z вверх
            return Vector((0, 0, 0.015 * (1 - x * x) * max(0.0, z)))
        return f

    for lab, xr, s in (("L", "min", -1), ("R", "max", 1)):
        xs = sorted([0, -s * ARM])
        soft(f"arm_{lab}", {"x": [A(xr, xs[0], "x"), A(xr, xs[1], "x")], "y": ax("y", "min", LEG_H, "max", -0.2),
                            "z": ax("z", "min", 0, "max", 0)}, U, deform=arm_def(s), edge=(0.35, 0.12, 0.25),
             n=(1, 3, 2), margin=0.06)
    # рама спинки
    soft("back_frame", {"x": ax("x", "min", ARM - 0.01, "max", -ARM + 0.01), "y": ax("y", "min", 0.28, "max", 0),
                        "z": ax("z", "min", 0, "min", BACK_T)}, U, edge=(0.12, 0.35, 0.15), n=(2, 1, 2), margin=0.06)

    # подушки сиденья (секция)
    def seat_def(v):
        x, y, z = v
        return Vector((0, 0, 0.02 * (1 - x * x) * (1 - y * y) if z > 0 else 0))

    soft("seat_cushion", {"x": [[0.004, -0.5], [-0.004, 0.5]], "y": ax("y", "min", 0.30, "min", SEAT_TOP),
                          "z": ax("z", "min", BACK_T - 0.01, "max", -0.015)}, U, deform=seat_def,
         edge=(0.22, 0.22, 0.45), n=(2, 2, 1), props=S)

    # подушки спинки (секция): пухлые, слегка завалены назад
    def back_def(v):
        x, y, z = v
        dy = -0.035 * (1 - x * x) * (1 - z * z) if y < 0 else 0.0
        return Vector((0, dy + 0.03 * z, 0))

    soft("back_cushion", {"x": [[0.006, -0.5], [-0.006, 0.5]], "y": ax("y", "min", SEAT_TOP, "max", -0.03),
                          "z": ax("z", "min", BACK_T - 0.04, "min", BACK_T + 0.13)}, U, deform=back_def,
         edge=(0.25, 0.4, 0.3), n=(2, 1, 2), props=S)

    # ножки: одна геометрия, 4 экземпляра
    leg = None
    for i, (xr, xo, zr, zo) in enumerate([(xr, xo, zr, zo) for xr, xo in (("min", 0.06), ("max", -0.06))
                                         for zr, zo in (("min", 0.06), ("max", -0.06))]):
        pos = {"x": A(xr, xo, "x"), "y": A("min", 0, "y"), "z": A(zr, zo, "z")}
        if leg is None:
            leg = C.fixed_mesh("fix_leg_0", C.bm_cyl(0.018, LEG_H, (0, LEG_H / 2, 0), segs=12, r2=0.024, bevel=0.003),
                               [M], pos)
        else:
            C.instance(leg, f"fix_leg_{i}", pos)


def make_lo(model_id):
    """Облегчённая версия той же структуры (растягивается так же): мягкие детали без
    подразделения поверхности."""
    W, H, D = SPEC[model_id]["size"]
    C.reset(W, H, D)
    LO["on"] = True
    try:
        build(model_id)
    finally:
        LO["on"] = False
    C.finalize(model_id + "_lo")
    return C.tri_count()
