"""Группа «Столы» (15 типов), параметрически.

Фото-образцы: exec (Стол руководителя.jpg), bench2 (Стол 2хместный.jpg — опоры-рамы
«О» из профиля; по фото места стоят друг напротив друга, а в каталоге bench2 =
2,8×0,7 = два места В РЯД — делаем по каталогу, опоры как на фото),
bench4 (Стол 4х местный.jpg — светлые столешницы на тонком сером каркасе),
ergo (Стол эргономичный левый/правый.webp — крыло слева, правый = зеркало).
Остальные — без фото, по пропорциям таблицы и устройству процедурных функций
планировщика (bDesk, bCorner, bConf, …).
Пользователь сидит с переда (+z); царга — у заднего края.
"""
import math

import common as C
from common import A, ax

EST = "оценка, уточнить"


def spec(name, size, mn, mx, defaults, photo=None, rules=None, metal=None):
    return dict(name=name, group="Столы", size=size, min=mn, max=mx, steps=None,
                estimate={"min": EST, "max": EST}, defaults=defaults, photo=photo,
                rules=rules or {}, metal=metal)


D3 = lambda b, t=None, f=None: {"body": b, "top": t or b, "front": f or b}  # noqa: E731
BENCH_RULES = {"sections": [{"maxW": 2.0, "n": 1}, {"maxW": 3.4, "n": 2}, {"maxW": 99, "n": 3}],
               "slot": {"x0": [0, -0.5], "x1": [0, 0.5], "partitionT": 0.006},
               "note": "число мест по ширине (~1,4 м на место); опоры между местами — перегородки"}

SPEC = {
    "desk": spec("Стол письменный", (1.4, 0.75, 0.7), {"w": 1.0, "d": 0.6, "h": 0.72}, {"w": 1.8, "d": 0.8, "h": 0.78},
                 D3("dub_sonoma")),
    "desk160": spec("Стол офисный 160", (1.6, 0.75, 0.8), {"w": 1.4, "d": 0.7, "h": 0.72}, {"w": 1.8, "d": 0.9, "h": 0.78},
                    D3("bely")),
    "exec": spec("Стол руководителя", (1.8, 0.76, 0.9), {"w": 1.4, "d": 0.8, "h": 0.74}, {"w": 2.2, "d": 1.0, "h": 0.78},
                 D3("oreh_dallas", f="antracit"), photo="ref/types/Стол руководителя.jpg"),
    "corner": spec("Стол угловой", (1.6, 0.75, 1.6), {"w": 1.2, "d": 1.2, "h": 0.72}, {"w": 1.8, "d": 1.8, "h": 0.78},
                   D3("dub_kanon"), rules={"note": "крылья глубиной 0,7 м и радиус 0,25 м не меняются (knots)"}),
    "conf": spec("Стол переговорный", (2.4, 0.75, 1.1), {"w": 1.8, "d": 0.9, "h": 0.72}, {"w": 3.6, "d": 1.4, "h": 0.78},
                 D3("oreh_dallas", f="antracit")),
    "round": spec("Стол круглый", (1.0, 0.75, 1.0), {"w": 0.8, "d": 0.8, "h": 0.72}, {"w": 1.2, "d": 1.2, "h": 0.78},
                  {"top": "bely"}, rules={"square": True, "note": "диаметр = ширина (глубина = ширине)"},
                  metal="#c8c8cc"),
    "brief": spec("Брифинг-приставка", (1.2, 0.75, 0.7), {"w": 0.8, "d": 0.6, "h": 0.72}, {"w": 1.6, "d": 0.9, "h": 0.78},
                  D3("oreh_dallas"), rules={"note": "опора у дальнего торца (+x); ближний торец лежит на столе"}),
    "coffee": spec("Стол журнальный", (0.9, 0.45, 0.5), {"w": 0.6, "d": 0.4, "h": 0.4}, {"w": 1.2, "d": 0.7, "h": 0.5},
                   D3("venge_magiya"), metal="#2b2b2d"),
    "reception": spec("Стойка ресепшн", (1.8, 1.1, 0.7), {"w": 1.2, "d": 0.6, "h": 1.05}, {"w": 3.0, "d": 0.9, "h": 1.2},
                      D3("bely", f="dub_sonoma"),
                      rules={"note": "посетитель спереди (+z); рабочий уровень 0,73–0,755 м фиксирован"}),
    "ergo": spec("Стол эргономичный", (1.6, 0.75, 0.9), {"w": 1.2, "d": 0.8, "h": 0.72}, {"w": 1.8, "d": 1.0, "h": 0.78},
                 D3("dub_kanon"), photo="ref/types/Стол эргономичный левый.webp; …правый.webp",
                 rules={"flip": "mirrorX", "note": "модель = «левый»; «правый» — зеркально (it.flip / isFlip)"}),
    "fold": spec("Стол складной", (1.2, 0.75, 0.6), {"w": 1.0, "d": 0.5, "h": 0.72}, {"w": 1.8, "d": 0.8, "h": 0.76},
                 D3("bely"), metal="#c8c8cc"),
    "tshelf": spec("Стол со стеллажом", (1.8, 0.75, 0.7), {"w": 1.4, "d": 0.6, "h": 0.72}, {"w": 2.0, "d": 0.8, "h": 0.78},
                   D3("dub_sonoma"), rules={"note": "стеллаж справа, ширина 0,45 м фиксирована; полки по высоте"}),
    "gdesk": spec("Стол игровой", (1.4, 0.75, 0.75), {"w": 1.0, "d": 0.6, "h": 0.72}, {"w": 1.8, "d": 0.8, "h": 0.78},
                  {"top": "antracit"}, metal="#141416"),
    "bench2": spec("Стол на 2 места", (2.8, 0.75, 0.7), {"w": 1.2, "d": 0.6, "h": 0.72}, {"w": 4.2, "d": 0.8, "h": 0.78},
                   {"top": "dub_sonoma"}, photo="ref/types/Стол 2хместный.jpg", rules=BENCH_RULES, metal="#17181a"),
    "bench4": spec("Стол на 4 места", (2.8, 0.75, 1.4), {"w": 1.2, "d": 1.2, "h": 0.72}, {"w": 4.2, "d": 1.6, "h": 0.78},
                   {"top": "sosna_edmont"}, photo="ref/types/Стол 4х местный.jpg", rules=BENCH_RULES, metal="#3a3d42"),
}


# ------------------------------------------------------------------ общие узлы
def mats(model_id):
    s = SPEC[model_id]
    d = dict(s["defaults"])
    body = d.get("body", d.get("top"))
    M = C.ldsp_set(body=body, top=d.get("top", body), front=d.get("front", body),
                   metal=s.get("metal") or "#c8c8cc",
                   metal_finish="chrome" if (s.get("metal") or "#c8c8cc") == "#c8c8cc" else "powder")
    return M


def glides(M, pts, r=0.014, h=0.01, name="fix_glide", props=None):
    """pts: [(xref, xoff, zref, zoff)] — подпятники (одна геометрия, экземпляры)."""
    first = None
    for i, (xr, xo, zr, zo) in enumerate(pts):
        pos = {"x": A(xr, xo, "x"), "y": A("min", 0, "y"), "z": A(zr, zo, "z")}
        if first is None:
            first = C.fixed_mesh(f"{name}_0", C.bm_cyl(r, h, (0, h / 2, 0), segs=12, bevel=0.002),
                                 [M["plastic"]], pos, props=props)
        else:
            C.instance(first, f"{name}_{i}", pos, props=props)
    return first


def grommets(M, pos_list, name="fix_grommet", props=None):
    """Кабель-каналы: круглая крышка Ø60 на столешнице."""
    first = None
    for i, pos in enumerate(pos_list):
        if first is None:
            bm = C.bm_merge((C.bm_cyl(0.03, 0.003, (0, 0.0015, 0), segs=20, bevel=0.001), 0),
                            (C.bm_cyl(0.022, 0.002, (0, 0.003, 0), segs=20), 1))
            gm = C.mat("plastic_grey", "#c9ccd1", rough=0.5)
            first = C.fixed_mesh(f"{name}_0", bm, [M["plastic"], gm], pos, props=props)
        else:
            C.instance(first, f"{name}_{i}", pos, props=props)


def top_rect(M, t, bevel=0.003, x=("min", 0, "max", 0), z=("min", 0, "max", 0), name="top", props=None):
    return C.panel(name, {"x": ax("x", *x), "y": ax("y", "max", -t, "max", 0), "z": ax("z", *z)},
                   M["top"], M["edge"], bevel=bevel, props=props)


def leg_panel(M, name, xref, xoff, t, z0, z1, top_t, glide_h=0.01, mat=None):
    """Опора-панель: xoff — отступ внутренней грани? нет: ближней к краю грани от края изделия."""
    s = 1 if xref == "min" else -1
    xs = sorted([s * xoff, s * (xoff + t)])
    return C.panel(name, {"x": [A(xref, xs[0], "x"), A(xref, xs[1], "x")],
                          "y": ax("y", "min", glide_h, "max", -top_t),
                          "z": [A(*z0, "z"), A(*z1, "z")]}, mat or M["body"], M["edge"], bevel=0.0015)


def modesty(M, x0, x1, top_t, h, zback, t=0.018, name="modesty"):
    return C.panel(name, {"x": [A(*x0, "x"), A(*x1, "x")], "y": ax("y", "max", -top_t - h, "max", -top_t),
                          "z": ax("z", "min", zback, "min", zback + t)}, M["front"], None, bevel=0.0015)


# ------------------------------------------------------------------ типы
def b_exec(M):
    TOP_T, SIDE_T, INSET, GLIDE_H, MOD_H, MOD_T, MOD_BACK = 0.036, 0.036, 0.006, 0.008, 0.50, 0.018, 0.09
    C.panel("top", {"x": ax("x", "min", 0, "max", 0), "y": ax("y", "max", -TOP_T, "max", 0),
                    "z": ax("z", "min", 0, "max", 0)}, M["top"], M["edge"], bevel=0.003, segs=2)
    for side, s in (("L", 1), ("R", -1)):
        ref = "min" if s == 1 else "max"
        xs = sorted([s * INSET, s * (INSET + SIDE_T)])
        C.panel(f"side_{side}", {"x": [A(ref, xs[0], "x"), A(ref, xs[1], "x")],
                                 "y": ax("y", "min", GLIDE_H, "max", -TOP_T),
                                 "z": ax("z", "min", INSET, "max", -INSET)}, M["body"], M["edge"], bevel=0.002)
    C.panel("modesty", {"x": ax("x", "min", INSET + SIDE_T, "max", -(INSET + SIDE_T)),
                        "y": ax("y", "max", -TOP_T - MOD_H, "max", -TOP_T),
                        "z": ax("z", "min", MOD_BACK, "min", MOD_BACK + MOD_T)}, M["front"], None, bevel=0.0015)
    g = C.fixed_mesh("fix_glide_0", C.bm_cyl(0.014, GLIDE_H, (0, GLIDE_H / 2, 0), segs=12, bevel=0.002),
                     [M["plastic"]], {"x": A("min", INSET + SIDE_T / 2, "x"), "y": A("min", 0, "y"), "z": A("min", 0.05, "z")})
    i = 1
    for xr, xo in (("min", INSET + SIDE_T / 2), ("max", -(INSET + SIDE_T / 2))):
        for zr, zo in (("min", 0.05), ("max", -0.05)):
            if (xr, zr) != ("min", "min"):
                C.instance(g, f"fix_glide_{i}", {"x": A(xr, xo, "x"), "y": A("min", 0, "y"), "z": A(zr, zo, "z")})
                i += 1


def b_desk(M):
    t, st, ix = 0.025, 0.022, 0.03
    top_rect(M, t)
    leg_panel(M, "side_L", "min", ix, st, ("min", 0.03), ("max", -0.03), t)
    leg_panel(M, "side_R", "max", ix, st, ("min", 0.03), ("max", -0.03), t)
    modesty(M, ("min", ix + st), ("max", -ix - st), t, 0.32, 0.06)
    glides(M, [(r, s * (ix + st / 2), zr, zo) for r, s in (("min", 1), ("max", -1)) for zr, zo in (("min", 0.07), ("max", -0.07))])
    grommets(M, [{"x": A("max", -0.18, "x"), "y": A("max", 0, "y"), "z": A("min", 0.09, "z")}])


def b_brief(M):
    t, st = 0.028, 0.028
    top_rect(M, t)
    leg_panel(M, "side_R", "max", 0.06, st, ("min", 0.05), ("max", -0.05), t)
    # металлические кронштейны-опоры у ближнего торца (ложится на стол)
    br = C.fixed_mesh("fix_bracket_0", C.bm_box(0.2, 0.03, 0.03, (0.1, -0.015, 0), bevel=0.003), [M["metal"]],
                      {"x": A("min", 0, "x"), "y": A("max", -t, "y"), "z": [0, -0.3]})
    C.instance(br, "fix_bracket_1", {"x": A("min", 0, "x"), "y": A("max", -t, "y"), "z": [0, 0.3]})
    glides(M, [("max", -0.06 - st / 2, "min", 0.07), ("max", -0.06 - st / 2, "max", -0.07)])


def b_tshelf(M):
    t, st, ix, rw = 0.025, 0.022, 0.03, 0.45
    top_rect(M, t)
    leg_panel(M, "side_L", "min", ix, st, ("min", 0.03), ("max", -0.03), t)
    # стеллаж справа: торцевая и внутренняя стенки, дно, задняя стенка, полки
    C.panel("rack_side_R", {"x": ax("x", "max", -st, "max", 0), "y": ax("y", "min", 0.01, "max", -t),
                            "z": ax("z", "min", 0, "max", -0.01)}, M["body"], M["edge"], bevel=0.0015)
    C.panel("rack_side_in", {"x": ax("x", "max", -rw, "max", -rw + st), "y": ax("y", "min", 0.01, "max", -t),
                             "z": ax("z", "min", 0, "max", -0.01)}, M["body"], M["edge"], bevel=0.0015)
    xin = ax("x", "max", -rw + st, "max", -st)
    C.panel("rack_bottom", {"x": xin, "y": ax("y", "min", 0.05, "min", 0.05 + st), "z": ax("z", "min", 0.008, "max", -0.01)},
            M["body"], M["edge"], bevel=0.001)
    C.panel("rack_plinth", {"x": xin, "y": ax("y", "min", 0.01, "min", 0.05), "z": ax("z", "max", -0.03, "max", -0.012)},
            M["body"], None, bevel=0.001)
    C.panel("rack_back", {"x": xin, "y": ax("y", "min", 0.05, "max", -t), "z": ax("z", "min", 0, "min", 0.008)},
            M["body"], None, bevel=0.0005)
    y_from, y_to, pitch = 0.05 + st, 0.75 - t, 0.33
    L = y_to - y_from
    n = max(0, round(L / pitch) - 1)
    y1 = y_from + L / (n + 1) - st / 2
    C.panel("rack_shelf", {"x": xin, "y": ax("y", "min", y1, "min", y1 + st), "z": ax("z", "min", 0.008, "max", -0.012)},
            M["body"], M["edge"], bevel=0.001,
            props={"repeat": {"axis": "y", "from": A("min", y_from, "y"), "to": A("max", -t, "y"), "pitch": pitch, "t": st}})
    modesty(M, ("min", ix + st), ("max", -rw), t, 0.32, 0.06)
    glides(M, [("min", ix + st / 2, "min", 0.07), ("min", ix + st / 2, "max", -0.07),
               ("max", -0.016, "min", 0.07), ("max", -0.016, "max", -0.07),
               ("max", -rw + st / 2, "min", 0.07), ("max", -rw + st / 2, "max", -0.07)])


def b_corner(M):
    t, st, arm, r = 0.025, 0.022, 0.7, 0.25
    W, D = C.SIZE["x"], C.SIZE["z"]
    x0, x1, z0, z1 = -W / 2, W / 2, -D / 2, D / 2
    cx, cz = x1 - arm - r, z0 + arm + r
    outline = [(x0, z0), (x1, z0), (x1, z1), (x1 - arm, z1), (x1 - arm, cz)]
    for i in range(1, 8):          # вогнутое скругление внутреннего угла
        a = math.radians(-90 * i / 8)
        outline.append((cx + r * math.cos(a), cz + r * math.sin(a)))
    outline += [(cx, z0 + arm), (x0, z0 + arm)]
    C.slab("top", outline, C.SIZE["y"] - t, C.SIZE["y"],
           {"x": ax("x", "min", 0, "max", 0), "y": ax("y", "max", -t, "max", 0), "z": ax("z", "min", 0, "max", 0)},
           M["top"], M["edge"], bevel=0.003,
           props={"knots": {"x": C.knots("x", [("min", 0), ("max", -arm - r), ("max", -arm), ("max", 0)]),
                            "z": C.knots("z", [("min", 0), ("min", arm), ("min", arm + r), ("max", 0)])}})
    leg_panel(M, "side_L", "min", 0.04, st, ("min", 0.03), ("min", arm - 0.03), t)
    leg_panel(M, "side_R", "max", 0.04, st, ("min", 0.03), ("max", -0.03), t)
    modesty(M, ("min", 0.04 + st), ("max", -0.04 - st), t, 0.32, 0.06)
    glides(M, [("min", 0.04 + st / 2, "min", 0.07), ("min", 0.04 + st / 2, "min", arm - 0.07),
               ("max", -0.04 - st / 2, "min", 0.07), ("max", -0.04 - st / 2, "max", -0.07)])
    grommets(M, [{"x": A("max", -0.35, "x"), "y": A("max", 0, "y"), "z": A("min", 0.09, "z")}])


def b_ergo(M):
    t, st, ww, cl = 0.025, 0.022, 0.55, 0.45
    W, D, H = C.SIZE["x"], C.SIZE["z"], C.SIZE["y"]
    zs = -D / 2 + 0.62 * D                 # передняя кромка узкой части
    xa, xb = -W / 2 + ww, -W / 2 + ww + cl
    outline = [(-W / 2, -D / 2), (W / 2, -D / 2), (W / 2, zs), (xb, zs)]
    for i in range(1, 12):
        u = i / 12
        sm = u * u * (3 - 2 * u)
        outline.append((xb - (xb - xa) * u, zs + (D / 2 - zs) * sm))
    outline += [(xa, D / 2), (-W / 2, D / 2)]
    C.slab("top", outline, H - t, H, {"x": ax("x", "min", 0, "max", 0), "y": ax("y", "max", -t, "max", 0),
                                      "z": ax("z", "min", 0, "max", 0)}, M["top"], M["edge"], bevel=0.003,
           props={"knots": {"x": C.knots("x", [("min", 0), ("min", ww), ("min", ww + cl), ("max", 0)])}})
    leg_panel(M, "side_L", "min", 0.03, st, ("min", 0.03), ("max", -0.03), t)
    leg_panel(M, "side_R", "max", 0.03, st, ("min", 0.03), (0.12, -0.03), t)
    modesty(M, ("min", 0.03 + st), ("max", -0.03 - st), t, 0.32, 0.06)
    glides(M, [("min", 0.03 + st / 2, "min", 0.07), ("min", 0.03 + st / 2, "max", -0.07),
               ("max", -0.03 - st / 2, "min", 0.07), ("max", -0.03 - st / 2, 0.12, -0.07)])
    grommets(M, [{"x": A("min", 0.15, "x"), "y": A("max", 0, "y"), "z": A("min", 0.09, "z")},
                 {"x": A("max", -0.15, "x"), "y": A("max", 0, "y"), "z": A("min", 0.09, "z")}])


def b_conf(M):
    t, r = 0.032, 0.06
    W, D, H = C.SIZE["x"], C.SIZE["z"], C.SIZE["y"]
    C.slab("top", C.rounded_outline(-W / 2, -D / 2, W / 2, D / 2, r), H - t, H,
           {"x": ax("x", "min", 0, "max", 0), "y": ax("y", "max", -t, "max", 0), "z": ax("z", "min", 0, "max", 0)},
           M["top"], M["edge"], bevel=0.003,
           props={"knots": {"x": C.knots("x", [("min", 0), ("min", r + 0.01), ("max", -r - 0.01), ("max", 0)]),
                            "z": C.knots("z", [("min", 0), ("min", r + 0.01), ("max", -r - 0.01), ("max", 0)])}})
    for s, lab in ((-0.3, "L"), (0.3, "R")):
        C.panel(f"leg_{lab}", {"x": [[-0.025, s], [0.025, s]], "y": ax("y", "min", 0.03, "max", -t),
                               "z": [[0, -0.31], [0, 0.31]]}, M["body"], M["edge"], bevel=0.002)
        C.bar(f"foot_{lab}", {"x": [[-0.03, s], [0.03, s]], "y": ax("y", "min", 0.0, "min", 0.03),
                              "z": [[0, -0.37], [0, 0.37]]}, M["plastic"], bevel=0.004)
    C.panel("beam", {"x": [[0.025, -0.3], [-0.025, 0.3]], "y": ax("y", "max", -t - 0.16, "max", -t),
                     "z": [[-0.01, 0], [0.01, 0]]}, M["front"], None, bevel=0.0015)
    grommets(M, [{"x": [0, s], "y": A("max", 0, "y"), "z": [0, 0]} for s in (-0.14, 0.14)])


def b_round(M):
    t = 0.025
    W, H = C.SIZE["x"], C.SIZE["y"]
    n = 48
    circle = [(W / 2 * math.cos(2 * math.pi * i / n), W / 2 * math.sin(2 * math.pi * i / n)) for i in range(n)]
    C.slab("top", circle, H - t, H, {"x": ax("x", "min", 0, "max", 0), "y": ax("y", "max", -t, "max", 0),
                                     "z": ax("z", "min", 0, "max", 0)}, M["top"], M["edge"], bevel=0.003)
    C.cyl_fit("column", 0.045, {"x": [[0, 0], [0, 0]], "y": ax("y", "min", 0.025, "max", -t - 0.03),
                                "z": [[0, 0], [0, 0]]}, M["metal"], segs=24)
    C.fixed_mesh("fix_flange", C.bm_cyl(0.09, 0.03, (0, -0.015, 0), segs=24, r2=0.05, bevel=0.003), [M["plastic"]],
                 {"x": [0, 0], "y": A("max", -t, "y"), "z": [0, 0]})
    C.fixed_mesh("fix_base", C.bm_cyl(0.26, 0.025, (0, 0.0125, 0), segs=40, bevel=0.006), [M["plastic"]],
                 {"x": [0, 0], "y": A("min", 0, "y"), "z": [0, 0]})


def b_coffee(M):
    t, ins = 0.03, 0.06
    top_rect(M, t, bevel=0.004)
    C.panel("shelf", {"x": ax("x", "min", ins, "max", -ins), "y": ax("y", "min", 0.12, "min", 0.138),
                      "z": ax("z", "min", ins, "max", -ins)}, M["body"], M["edge"], bevel=0.0015)
    for xr, xs in (("min", 1), ("max", -1)):
        for zr, zs in (("min", 1), ("max", -1)):
            C.cyl_fit(f"leg_{xr}_{zr}", 0.014, {"x": [A(xr, xs * ins, "x")] * 2, "y": ax("y", "min", 0, "max", -t),
                                                "z": [A(zr, zs * ins, "z")] * 2}, M["metal"], segs=14)
    for zr, zs in (("min", 1), ("max", -1)):
        C.bar(f"rail_{zr}", {"x": ax("x", "min", ins, "max", -ins), "y": ax("y", "max", -t - 0.02, "max", -t),
                             "z": [A(zr, zs * ins - 0.008, "z"), A(zr, zs * ins + 0.008, "z")]}, M["metal"], bevel=0.002)


def b_reception(M):
    st, ct = 0.025, 0.03
    C.bar("plinth", {"x": ax("x", "min", 0.03, "max", -0.03), "y": ax("y", "min", 0, "min", 0.06),
                     "z": ax("z", "min", 0.05, "max", -0.07)}, M["plastic"], bevel=0.002)
    for lab, xr, s in (("L", "min", 1), ("R", "max", -1)):
        xs = sorted([0, s * st])
        C.panel(f"side_{lab}", {"x": [A(xr, xs[0], "x"), A(xr, xs[1], "x")], "y": ax("y", "min", 0, "max", -ct),
                                "z": ax("z", "min", 0, "max", -0.02)}, M["body"], M["edge"], bevel=0.002)
    C.panel("front", {"x": ax("x", "min", st, "max", -st), "y": ax("y", "min", 0.06, "max", -ct),
                      "z": ax("z", "max", -0.045, "max", -0.02)}, M["front"], None, bevel=0.0015)
    C.panel("counter", {"x": ax("x", "min", 0, "max", 0), "y": ax("y", "max", -ct, "max", 0),
                        "z": ax("z", "max", -0.30, "max", 0)}, M["top"], M["edge"], bevel=0.003)
    C.panel("worktop", {"x": ax("x", "min", st, "max", -st), "y": ax("y", "min", 0.73, "min", 0.755),
                        "z": ax("z", "min", 0, "max", -0.045)}, M["top"], M["edge"], bevel=0.002)
    C.bar("accent", {"x": ax("x", "min", st + 0.02, "max", -st - 0.02), "y": ax("y", "min", 0.16, "min", 0.175),
                     "z": ax("z", "max", -0.02, "max", -0.012)}, M["metal"], bevel=0.002)


def b_fold(M):
    t, r = 0.025, 0.014
    top_rect(M, t)
    for zr, zs in (("min", 1), ("max", -1)):
        C.bar(f"rail_{zr}", {"x": ax("x", "min", 0.05, "max", -0.05), "y": ax("y", "max", -t - 0.03, "max", -t),
                             "z": [A(zr, zs * 0.1 - 0.015, "z"), A(zr, zs * 0.1 + 0.015, "z")]}, M["metal"], bevel=0.003)
    W, D, H = C.SIZE["x"], C.SIZE["z"], C.SIZE["y"]
    for lab, xr, s in (("L", "min", 1), ("R", "max", -1)):
        x = -W / 2 + 0.1 if s == 1 else W / 2 - 0.1
        for k, (za, zb) in enumerate(((D / 2 - 0.12, -D / 2 + 0.12), (-D / 2 + 0.12, D / 2 - 0.12))):
            o = C.frame_sweep(f"x_{lab}{k}", [(x, 0.03, za), (x, H - t - 0.03, zb)], C.circle_profile(r, 10),
                              M["metal"], fit={}, margin=r + 0.004)
            C.autofit(o, x=(xr, xr), y=("min", "max"), z=("min", "max"))
        C.bar(f"foot_{lab}", {"x": [A(xr, s * 0.1 - 0.015, "x"), A(xr, s * 0.1 + 0.015, "x")],
                              "y": ax("y", "min", 0.025, "min", 0.055), "z": ax("z", "min", 0.08, "max", -0.08)},
              M["metal"], bevel=0.004)
    cas = None
    for i, (xr, s, zr, zo) in enumerate([(xr, s, zr, zo) for xr, s in (("min", 1), ("max", -1))
                                         for zr, zo in (("min", 0.1), ("max", -0.1))]):
        pos = {"x": A(xr, s * 0.1, "x"), "y": A("min", 0, "y"), "z": A(zr, zo, "z")}
        if cas is None:
            bm = C.bm_merge((C.bm_cyl(0.025, 0.02, (0, 0.025, 0), axis="x", segs=14, bevel=0.004), 0),
                            (C.bm_box(0.026, 0.02, 0.03, (0, 0.04, 0), bevel=0.004), 0))
            cas = C.fixed_mesh("fix_caster_0", bm, [M["plastic"]], pos)
        else:
            C.instance(cas, f"fix_caster_{i}", pos)


def b_gdesk(M):
    t, r = 0.03, 0.03
    W, D, H = C.SIZE["x"], C.SIZE["z"], C.SIZE["y"]
    C.slab("top", C.rounded_outline(-W / 2, -D / 2, W / 2, D / 2, r), H - t, H,
           {"x": ax("x", "min", 0, "max", 0), "y": ax("y", "max", -t, "max", 0), "z": ax("z", "min", 0, "max", 0)},
           M["top"], M["edge"], bevel=0.004,
           props={"knots": {"x": C.knots("x", [("min", 0), ("min", r + 0.01), ("max", -r - 0.01), ("max", 0)]),
                            "z": C.knots("z", [("min", 0), ("min", r + 0.01), ("max", -r - 0.01), ("max", 0)])}})
    led = C.mat("led_red", "#ff2a3a", rough=0.4, emit="#ff1020")
    C.bar("led", {"x": ax("x", "min", 0.03, "max", -0.03), "y": ax("y", "max", -t - 0.006, "max", -t),
                  "z": ax("z", "max", -0.012, "max", -0.004)}, led, bevel=0.001)
    for lab, xr, s in (("L", "min", 1), ("R", "max", -1)):
        xs = sorted([s * 0.04, s * 0.1])
        X = [A(xr, xs[0], "x"), A(xr, xs[1], "x")]
        for zr, zo in (("min", 0.1), ("max", -0.1)):
            C.bar(f"post_{lab}_{zr}", {"x": X, "y": ax("y", "min", 0.04, "max", -t - 0.04),
                                       "z": [A(zr, zo - 0.03, "z"), A(zr, zo + 0.03, "z")]}, M["metal"], bevel=0.004, margin=0.03)
        C.bar(f"foot_{lab}", {"x": X, "y": ax("y", "min", 0, "min", 0.04), "z": ax("z", "min", 0.03, "max", -0.03)},
              M["metal"], bevel=0.004, margin=0.03)
        C.bar(f"head_{lab}", {"x": X, "y": ax("y", "max", -t - 0.04, "max", -t), "z": ax("z", "min", 0.05, "max", -0.05)},
              M["metal"], bevel=0.004, margin=0.03)
    C.bar("beam", {"x": ax("x", "min", 0.1, "max", -0.1), "y": ax("y", "max", -t - 0.09, "max", -t - 0.04),
                   "z": ax("z", "min", 0.08, "min", 0.11)}, M["metal"], bevel=0.003, margin=0.02)


def b_bench(M, rows):
    t, pw = 0.025, 0.045
    R = SPEC_RULES = BENCH_RULES
    C.use_first_slot(R)
    S = {"frame": "slot"}
    gap = 0.003
    zr_list = [("min", 0, "max", 0)] if rows == 1 else [("min", 0, "c", -gap), ("c", gap, "max", 0)]
    for i, z in enumerate(zr_list):
        C.panel(f"top_{i}", {"x": [[gap, -0.5], [-gap, 0.5]], "y": ax("y", "max", -t, "max", 0), "z": ax("z", *z)},
                M["top"], M["edge"], bevel=0.002, props=S)
    gz = [A("min", 0.2, "z")] if rows == 1 else [A("c", -0.12, "z"), A("c", 0.12, "z")]
    grommets(M, [{"x": [s, 0], "y": A("max", 0, "y"), "z": z} for z in gz for s in (-0.1, 0.1)], props=S)

    def legs(prefix, X, props=None):
        """Опора: в 1 ряд — рама «О» (2 стойки + верх + низ), в 2 ряда — стойки и связи."""
        if rows == 1:
            for zr, s in (("min", 1), ("max", -1)):
                zz = sorted([s * 0.05, s * (0.05 + pw)])
                C.bar(f"{prefix}_post_{zr}", {"x": X, "y": ax("y", "min", 0, "max", -t),
                                              "z": [A(zr, zz[0], "z"), A(zr, zz[1], "z")]}, M["metal"], bevel=0.003,
                      margin=0.03, props=props)
            for lab, y in (("top", ("max", -t - pw, "max", -t)), ("foot", ("min", 0, "min", pw))):
                C.bar(f"{prefix}_{lab}", {"x": X, "y": ax("y", *y), "z": ax("z", "min", 0.05 + pw, "max", -0.05 - pw)},
                      M["metal"], bevel=0.003, margin=0.03, props=props)
        else:
            for zr, s in (("min", 1), ("max", -1)):
                zz = sorted([s * 0.03, s * 0.07])
                C.bar(f"{prefix}_post_{zr}", {"x": X, "y": ax("y", "min", 0.008, "max", -t),
                                              "z": [A(zr, zz[0], "z"), A(zr, zz[1], "z")]}, M["metal"], bevel=0.003,
                      margin=0.02, props=props)
            C.bar(f"{prefix}_rail", {"x": X, "y": ax("y", "max", -t - 0.03, "max", -t), "z": ax("z", "min", 0.07, "max", -0.07)},
                  M["metal"], bevel=0.002, margin=0.02, props=props)

    for lab, xr, s in (("L", "min", 1), ("R", "max", -1)):
        xs = sorted([s * 0.04, s * 0.08])
        legs(f"end{lab}", [A(xr, xs[0], "x"), A(xr, xs[1], "x")])
    legs("mid", [[-0.02, 0.0], [0.02, 0.0]], props={"role": "partition"})
    if rows == 2:
        for zr, zo in (("min", 0.03), ("c", -0.0125), ("max", -0.07)):
            C.bar(f"rail_x_{zr}", {"x": ax("x", "min", 0.08, "max", -0.08), "y": ax("y", "max", -t - 0.03, "max", -t),
                                   "z": [A(zr, zo, "z"), A(zr, zo + 0.025 if zr != "max" else zo + 0.04, "z")]},
                  M["metal"], bevel=0.002, margin=0.02)
        g = None
        pts = [("min", 0.06, "min", 0.05), ("min", 0.06, "max", -0.05), ("max", -0.06, "min", 0.05), ("max", -0.06, "max", -0.05)]
        glides(M, pts, r=0.02, h=0.008)
        glides(M, [("c", 0, "min", 0.05), ("c", 0, "max", -0.05)], r=0.02, h=0.008, name="fix_glide_mid",
               props={"role": "partition"})


BUILDERS = {"exec": b_exec, "desk": b_desk, "desk160": b_desk, "brief": b_brief, "tshelf": b_tshelf,
            "corner": b_corner, "ergo": b_ergo, "conf": b_conf, "round": b_round, "coffee": b_coffee,
            "reception": b_reception, "fold": b_fold, "gdesk": b_gdesk,
            "bench2": lambda M: b_bench(M, 1), "bench4": lambda M: b_bench(M, 2)}


def build(model_id):
    BUILDERS[model_id](mats(model_id))
