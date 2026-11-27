"""Корпусные шкафы с секциями. Сейчас: combo.
Фото-образец combo: ref/types/Шкаф комбинированный.webp — корпус орех, крышка с
напуском 10 мм, вверху тонированное стекло с круглыми стеклянными петлями и
ручками внизу стекла, внизу 2 графитовые двери с ручками-рейлингами, подпятники.

Секции (rules.sections): шкаф шире 1,0 м -> 2 секции, шире 1,5 м -> 3.
Секция = ячейка между боковинами/перегородками. Детали секции (frame="slot")
привязаны к ячейке; variant d2 = 2 двери в ячейке, d1 = 1 дверь (ячейка < 0,6 м).
Полки повторяются по высоте с шагом (repeat).
"""
import common as C
from common import A, ax

EST = "оценка, уточнить"

SPEC = {
    "combo": dict(
        name="Шкаф комбинированный", group="Хранение", size=(0.9, 2.0, 0.42),
        min={"w": 0.4, "d": 0.35, "h": 1.2}, max={"w": 1.8, "d": 0.6, "h": 2.2}, steps=None,
        estimate={"min": EST, "max": EST},
        defaults={"body": "oreh_dallas", "top": "oreh_dallas", "front": "antracit"},
        photo="ref/types/Шкаф комбинированный.webp",
        rules={
            "sections": [{"maxW": 1.0, "n": 1}, {"maxW": 1.5, "n": 2}, {"maxW": 99, "n": 3}],
            "doorsPerSection": [{"maxSlotW": 0.6, "variant": "d1"}, {"maxSlotW": 99, "variant": "d2"}],
            "slot": {"x0": [0.032, -0.5], "x1": [-0.032, 0.5], "partitionT": 0.022},
            "lowerFixedH": 0.80,
            "note": "Нижний ярус фиксированной высоты, стеклянный ярус меняется с высотой; "
                    "число полок = round(высота яруса / шаг) - 1.",
        },
    ),
}

T = 0.022          # ЛДСП корпуса
TOP_T = 0.025
OVER = 0.010       # напуск крышки
GLIDE_H = 0.012
DOOR_T = 0.018
GLASS_T = 0.005
G = 0.0015         # половина зазора 3 мм
LOW_Y0, LOW_Y1 = 0.030, 0.830          # нижние двери
DIV_Y0 = 0.832                          # фиксированная полка-разделитель
GL_Y0 = DIV_Y0 + T + 0.003              # стеклянные двери от
FRONT = -OVER                           # передняя плоскость корпуса (от max z)


def slot_fit(k0, o0, k1, o1):
    return [[o0, k0], [o1, k1]]


def bar_handle(name, M, pos, length=0.22, cc=0.192, props=None):
    """Рейлинг на 2 стойках; геометрия вокруг точки на фасаде, выступает вперёд (+z)."""
    off = 0.028
    bm = C.bm_merge((C.bm_box(length, 0.012, 0.010, (0, 0, off), bevel=0.004, segs=2), 0),
                    (C.bm_cyl(0.0045, off, (-cc / 2, 0, off / 2), axis="z", segs=10), 0),
                    (C.bm_cyl(0.0045, off, (cc / 2, 0, off / 2), axis="z", segs=10), 0))
    return C.fixed_mesh(name, bm, [M["metal"]], pos, props=props)


def glass_hinge(name, M, pos, props=None):
    bm = C.bm_merge((C.bm_cyl(0.0125, 0.006, (0, 0, 0.003), axis="z", segs=16, bevel=0.002), 0),
                    (C.bm_box(0.022, 0.03, 0.012, (0, 0, -0.011), bevel=0.002), 0))
    return C.fixed_mesh(name, bm, [M["metal"]], pos, props=props)


def build(model_id):
    import bpy
    M = C.ldsp_set(**SPEC[model_id]["defaults"])
    zf = lambda o: A("max", FRONT + o, "z")  # noqa: E731  (от передней плоскости корпуса)

    # ---------------- корпус (frame = model)
    C.panel("top", {"x": ax("x", "min", 0, "max", 0), "y": ax("y", "max", -TOP_T, "max", 0),
                    "z": ax("z", "min", 0, "max", 0)}, M["top"], M["edge"], bevel=0.003)
    for nm, x0, x1 in (("side_L", ("min", OVER), ("min", OVER + T)),
                       ("side_R", ("max", -OVER - T), ("max", -OVER))):
        C.panel(nm, {"x": [A(*x0, "x"), A(*x1, "x")], "y": ax("y", "min", GLIDE_H, "max", -TOP_T),
                     "z": [A("min", 0, "z"), zf(0)]}, M["body"], M["edge"], bevel=0.0015)
    xin = ax("x", "min", OVER + T, "max", -OVER - T)
    C.panel("bottom", {"x": xin, "y": ax("y", "min", GLIDE_H + 0.02, "min", GLIDE_H + 0.02 + T),
                       "z": [A("min", 0.016, "z"), zf(-DOOR_T - 0.003)]}, M["body"], M["edge"], bevel=0.001)
    C.panel("back", {"x": xin, "y": ax("y", "min", GLIDE_H + 0.02, "max", -TOP_T),
                     "z": ax("z", "min", 0, "min", 0.016)}, M["body"], None, bevel=0.0008)
    # перегородка между секциями: клонируется планировщиком на границы ячеек
    p = C.panel("partition", {"x": [[-T / 2, 0.0], [T / 2, 0.0]], "y": ax("y", "min", GLIDE_H + 0.02 + T, "max", -TOP_T),
                              "z": [A("min", 0.016, "z"), zf(-DOOR_T - 0.003)]},
                M["body"], M["edge"], bevel=0.001, props={"role": "partition"})
    p.hide_render = True
    # подпятники
    gl = C.fixed_mesh("fix_glide_0", C.bm_cyl(0.011, GLIDE_H, (0, GLIDE_H / 2, 0), segs=12, bevel=0.002),
                      [M["plastic"]], {"x": A("min", OVER + T / 2, "x"), "y": A("min", 0, "y"), "z": A("min", 0.04, "z")})
    i = 1
    for xr, xo in (("min", OVER + T / 2), ("max", -OVER - T / 2)):
        for zr, zo in (("min", 0.04), ("max", FRONT - 0.04)):
            if (xr, zr) != ("min", "min"):
                C.instance(gl, f"fix_glide_{i}", {"x": A(xr, xo, "x"), "y": A("min", 0, "y"), "z": A(zr, zo, "z")})
                i += 1

    # ---------------- секция (frame = slot): x = центр ячейки + k * ширина ячейки + off
    S = {"frame": "slot"}
    C.SLOT.update(c=0.0, w=C.SIZE["x"] - 2 * (OVER + T))     # по умолчанию 1 секция
    shelf_z = [A("min", 0.016, "z"), zf(-DOOR_T - 0.02)]
    C.panel("div", {"x": slot_fit(-0.5, 0, 0.5, 0), "y": ax("y", "min", DIV_Y0, "min", DIV_Y0 + T), "z": shelf_z},
            M["body"], M["edge"], bevel=0.001, props=S)
    # полки (повтор по высоте); геометрия = первая позиция
    low_len = DIV_Y0 - (GLIDE_H + 0.02 + T)
    y0 = GLIDE_H + 0.02 + T + low_len / 2 - T / 2
    C.panel("shelf_low", {"x": slot_fit(-0.5, 0.001, 0.5, -0.001), "y": ax("y", "min", y0, "min", y0 + T), "z": shelf_z},
            M["body"], M["edge"], bevel=0.001,
            props=dict(S, repeat={"axis": "y", "from": A("min", GLIDE_H + 0.02 + T, "y"),
                                  "to": A("min", DIV_Y0, "y"), "pitch": 0.39, "t": T}))
    H = C.SIZE["y"]
    gl_from, gl_to = DIV_Y0 + T, H - TOP_T
    pitch = 0.36
    n = max(0, round((gl_to - gl_from) / pitch) - 1)
    y1 = gl_from + (gl_to - gl_from) / (n + 1) - T / 2
    C.panel("shelf_glass", {"x": slot_fit(-0.5, 0.001, 0.5, -0.001), "y": ax("y", "min", y1, "min", y1 + T), "z": shelf_z},
            M["body"], M["edge"], bevel=0.001,
            props=dict(S, repeat={"axis": "y", "from": A("min", gl_from, "y"),
                                  "to": A("max", -TOP_T, "y"), "pitch": pitch, "t": T}))

    # двери: варианты d2 (две) и d1 (одна, петли слева)
    doors = {"d2": [("L", (-0.5, G), (0.0, -G), -1), ("R", (0.0, G), (0.5, -G), 1)],
             "d1": [("S", (-0.5, G), (0.5, -G), -1)]}
    for var, lst in doors.items():
        hide = var != "d2"
        for lab, (k0, o0), (k1, o1), hinge in lst:
            P = dict(S, variant=var)
            objs = []
            objs.append(C.panel(f"door_{lab}_{var}", {"x": slot_fit(k0, o0, k1, o1), "y": ax("y", "min", LOW_Y0, "min", LOW_Y1),
                                                     "z": [zf(-DOOR_T), zf(0)]}, M["front"], None, bevel=0.0015, props=P))
            objs.append(C.panel(f"glass_{lab}_{var}", {"x": slot_fit(k0, o0, k1, o1), "y": ax("y", "min", GL_Y0, "max", -TOP_T - 0.003),
                                                      "z": [zf(-GLASS_T), zf(0)]}, M["glass"], None, bevel=0.001, props=P))
            # ручка — у свободного (не петлевого) края двери, 35 мм от края до торца ручки
            hk, ho = ((k1, o1 - 0.035 - 0.11) if hinge == -1 else (k0, o0 + 0.035 + 0.11))
            objs.append(bar_handle(f"fix_handle_{lab}_{var}", M,
                                   {"x": [ho, hk], "y": A("min", LOW_Y1 - 0.06, "y"), "z": zf(0)}, props=P))
            objs.append(bar_handle(f"fix_handle_glass_{lab}_{var}", M,
                                   {"x": [ho, hk], "y": A("min", GL_Y0 + 0.045, "y"), "z": zf(0)}, props=P))
            # стеклянные петли — у петлевого края, 70 мм от верха и низа стекла
            hx = [o0 + 0.03, k0] if hinge == -1 else [o1 - 0.03, k1]
            for tag, yy in (("t", A("max", -TOP_T - 0.003 - 0.07, "y")), ("b", A("min", GL_Y0 + 0.07, "y"))):
                objs.append(glass_hinge(f"fix_hinge_{tag}_{lab}_{var}", M, {"x": hx, "y": yy, "z": zf(0)}, props=P))
            for o in objs:
                o.hide_render = hide
