"""Столы на пристенных опорах (корпусные). Сейчас: exec.
Фото-образец exec: ref/types/Стол руководителя.jpg — толстая столешница поверх
двух опор на всю глубину, графитовая царга (экран) со стороны посетителя, подпятники.
Пользователь сидит спереди (+z), царга — у заднего края (к посетителю).
"""
import common as C
from common import A, ax

EST = "оценка, уточнить"

SPEC = {
    "exec": dict(
        name="Стол руководителя", group="Столы", size=(1.8, 0.76, 0.9),
        min={"w": 1.4, "d": 0.8, "h": 0.74}, max={"w": 2.2, "d": 1.0, "h": 0.78}, steps=None,
        estimate={"min": EST, "max": EST},
        defaults={"body": "oreh_dallas", "top": "oreh_dallas", "front": "antracit"},
        photo="ref/types/Стол руководителя.jpg",
        rules={},
    ),
}

TOP_T = 0.036      # столешница
SIDE_T = 0.036     # опора
INSET = 0.006      # опоры утоплены под столешницей
GLIDE_H = 0.008
MODESTY_H = 0.50   # высота царги (фиксированная)
MODESTY_T = 0.018
MODESTY_BACK = 0.09  # отступ царги от заднего края


def build(model_id):
    M = C.ldsp_set(**SPEC[model_id]["defaults"])
    # столешница: тянется по x и z, толщина постоянная
    C.panel("top", {"x": ax("x", "min", 0, "max", 0),
                    "y": ax("y", "max", -TOP_T, "max", 0),
                    "z": ax("z", "min", 0, "max", 0)},
            M["top"], M["edge"], bevel=0.003, segs=2)
    # опоры: толщина постоянная, привязаны к краям
    for side, s in (("L", 1), ("R", -1)):
        ref = "min" if s == 1 else "max"
        xs = sorted([s * INSET, s * (INSET + SIDE_T)])
        C.panel(f"side_{side}", {"x": [A(ref, xs[0], "x"), A(ref, xs[1], "x")],
                                 "y": ax("y", "min", GLIDE_H, "max", -TOP_T),
                                 "z": ax("z", "min", INSET, "max", -INSET)},
                M["body"], M["edge"], bevel=0.002)
    # царга (фасад): между опорами, висит от столешницы, у заднего края
    C.panel("modesty", {"x": ax("x", "min", INSET + SIDE_T, "max", -(INSET + SIDE_T)),
                        "y": ax("y", "max", -TOP_T - MODESTY_H, "max", -TOP_T),
                        "z": ax("z", "min", MODESTY_BACK, "min", MODESTY_BACK + MODESTY_T)},
            M["front"], None, bevel=0.0015)
    # подпятники: одна геометрия, 4 экземпляра
    g = C.fixed_mesh("fix_glide_0", C.bm_cyl(0.014, GLIDE_H, (0, GLIDE_H / 2, 0), segs=12, bevel=0.002),
                     [M["plastic"]],
                     {"x": A("min", INSET + SIDE_T / 2, "x"), "y": A("min", 0, "y"), "z": A("min", 0.05, "z")})
    i = 1
    for xr, xo in (("min", INSET + SIDE_T / 2), ("max", -(INSET + SIDE_T / 2))):
        for zr, zo in (("min", 0.05), ("max", -0.05)):
            if (xr, zr) == ("min", "min"):
                continue
            C.instance(g, f"fix_glide_{i}", {"x": A(xr, xo, "x"), "y": A("min", 0, "y"), "z": A(zr, zo, "z")})
            i += 1
