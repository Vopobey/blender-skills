"""Кресла и стулья (фиксированный размер, fixed: true): chairx, chair (Chairman 696), visitor (ИЗО).
Фото-образец chairx: ref/types/Кресло руководителя.jpg — пышное двухслойное
сиденье, высокая спинка с отдельным валиком-подголовником и поясничной
поддержкой, чёрные пластиковые петли-подлокотники с мягкими накладками,
пластиковая 5-лучевая крестовина, сдвоенные колёса, кожух газлифта, механизм
качания с рычагом.
Геометрия строится в осях Blender (Z вверх, ПЕРЕД = -Y, т.е. +z планировщика).
Ножка и колесо — по одной геометрии, 5 экземпляров (общая mesh в glTF).
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

import common as C

SPEC = {
    "chairx": dict(
        name="Кресло руководителя", group="Сидения", size=(0.7, 1.2, 0.7), fixed=True,
        min=None, max=None, steps=None,
        defaults={"fabric": {"color": "#623a24", "normal": "gen_leather"}},
        photo="ref/types/Кресло руководителя.jpg", lo=True,
        rules={"note": "кресло не растягивается; дальний план — chairx_lo.glb"},
        P=dict(base_r=0.315, seat_w=0.56, seat_d=0.53, seat_top=0.565,
               back_w=0.55, back_h=0.56, back_t=0.15, recline=9, head_h=0.19,
               arm_x=0.305, arm_top=0.685),
    ),
    "chair": dict(
        name="Кресло офисное", group="Сидения", size=(0.6, 1.05, 0.6), fixed=True,
        min=None, max=None, steps=None,
        defaults={"fabric": {"color": "#1d1d1f", "normal": "gen_fabric"}},
        photo="ref/chairs/Chairman_696.jpg (ткань TW-01, сетка)", lo=True,
        rules={"note": "кресло не растягивается; дальний план — chair_lo.glb"},
        P=dict(base_r=0.265, seat_w=0.48, seat_d=0.47, seat_top=0.50),
    ),
    "visitor": dict(
        name="Стул посетителя", group="Сидения", size=(0.46, 0.85, 0.52), fixed=True,
        min=None, max=None, steps=None,
        defaults={"fabric": {"color": "#1d1d1f", "normal": "gen_fabric"}},
        photo="ref/types/Стул ИЗО.jpg", lo=True,
        rules={"note": "стул не растягивается; дальний план — visitor_lo.glb"},
        P={},
    ),
}


# ------------------------------------------------------------------ примитивы (оси Blender)
def bx(name, size, center, mat, bevel=0.002, segs=2):
    o = C._obj(name, C._panel_bm(size, Vector(center), bevel, segs), [mat])
    C.smooth_by_angle(o)
    return o


def cy(name, r, h, center, mat, axis="Z", segs=16, bevel=0.0, r2=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r,
                          radius2=r if r2 is None else r2, depth=h)
    if bevel > 0:
        caps = [e for e in bm.edges if len(e.link_faces) == 2 and
                abs(e.link_faces[0].normal.dot(e.link_faces[1].normal)) < 0.5]
        bmesh.ops.bevel(bm, geom=caps, offset=bevel, segments=2, profile=0.5, affect="EDGES", clamp_overlap=True)
    rot = {"Z": Matrix(), "X": Matrix.Rotation(math.pi / 2, 4, "Y"), "Y": Matrix.Rotation(math.pi / 2, 4, "X")}[axis]
    bmesh.ops.transform(bm, matrix=Matrix.Translation(center) @ rot, verts=bm.verts)
    o = C._obj(name, bm, [mat])
    C.smooth_by_angle(o, 50)
    return o


def loft(name, stations, mat):
    verts, faces = [], []
    m = len(stations[0][3])
    for c, s, u, prof in stations:
        c, s, u = Vector(c), Vector(s).normalized(), Vector(u).normalized()
        verts += [c + s * a + u * b for (a, b) in prof]
    for i in range(len(stations) - 1):
        a, b = i * m, (i + 1) * m
        for j in range(m):
            faces.append([a + j, b + j, b + (j + 1) % m, a + (j + 1) % m])
    faces.append(list(range(m)))
    faces.append([(len(stations) - 1) * m + j for j in range(m)][::-1])
    return C.mesh_from(name, verts, faces, mat)


def arm_profile(w, h, n=8):
    pts = [(math.cos(math.pi * i / n) * w / 2, -h * 0.15 + math.sin(math.pi * i / n) * h * 0.85) for i in range(n + 1)]
    pts += [(-w / 2 * 0.92, -h * 0.27), (w / 2 * 0.92, -h * 0.27)]
    return pts


# ------------------------------------------------------------------ узлы
def star_base(P, M):
    R = P["base_r"]
    cy("fix_hub", 0.056, 0.085, Vector((0, 0, 0.115)), M["plastic"], segs=24, bevel=0.008, r2=0.046)
    # ножка 0 смотрит вперёд (-Y), остальные — экземпляры с поворотом
    d, side = Vector((0, -1, 0)), Vector((1, 0, 0))
    st = []
    N = 7
    for i in range(N):
        t = i / (N - 1)
        r = 0.035 + (R - 0.035) * t
        st.append((d * r + Vector((0, 0, 0.118 - 0.028 * t ** 1.4)), side, (0, 0, 1),
                   arm_profile(0.074 - 0.030 * t, 0.056 - 0.018 * t)))
    leg = loft("fix_leg_0", st, M["plastic"])
    boss = cy("_boss", 0.019, 0.034, d * R + Vector((0, 0, 0.083)), M["plastic"], segs=16, bevel=0.004)
    leg = C.join([leg, boss], "fix_leg_0")
    cas = caster(d * R, d, M)
    for o in (leg, cas):
        o["pos"] = '{"x":[0,0],"y":[0,0],"z":[0,0]}'
    for k in range(1, 5):
        C.instance(leg, f"fix_leg_{k}", {"x": [0, 0], "y": [0, 0], "z": [0, 0]}, rot_y_deg=72 * k)
        C.instance(cas, f"fix_caster_{k}", {"x": [0, 0], "y": [0, 0], "z": [0, 0]}, rot_y_deg=72 * k)


def caster(tip, d, M):
    side = Vector((-d.y, d.x, 0))
    wr, ww = 0.025, 0.016
    axle = tip + d * 0.016 + Vector((0, 0, wr))
    parts = [cy("_stem", 0.006, 0.02, Vector((tip.x, tip.y, 0.064)), M["metal"], segs=8),
             bx("_hood", (0.016, 0.050, 0.036), axle + Vector((0, 0, 0.012)) - d * 0.006, M["plastic"], bevel=0.007, segs=2)]
    for s in (-1, 1):
        c = axle + side * s * (0.008 + ww / 2 + 0.001)
        parts.append(cy(f"_w{s}", wr, ww, c, M["plastic"], axis="X", segs=12, bevel=0.005))
        parts.append(cy(f"_cap{s}", 0.010, 0.002, c + side * s * (ww / 2 + 0.0005), M["metal"], axis="X", segs=10))
    return C.join(parts, "fix_caster_0")


def gas_and_mech(M, z0):
    parts = [cy("_gc", 0.027, 0.17, Vector((0, 0, 0.24)), M["plastic"], segs=20, bevel=0.003, r2=0.024),
             cy("_gr", 0.03, 0.012, Vector((0, 0, 0.16)), M["plastic"], segs=20, bevel=0.003),
             cy("_rod", 0.014, z0 - 0.35, Vector((0, 0, (0.31 + z0 - 0.04) / 2)), M["metal"], segs=16),
             bx("_mech", (0.19, 0.25, 0.045), (0, 0, z0 - 0.04), M["plastic"], bevel=0.008),
             bx("_plate", (0.27, 0.30, 0.008), (0, 0, z0 - 0.012), M["plastic"], bevel=0.003),
             cy("_knob", 0.022, 0.035, Vector((0, -0.10, z0 - 0.08)), M["plastic"], segs=16, bevel=0.005),
             C.sweep("_lever", [(-0.09, -0.05, z0 - 0.045), (-0.17, -0.06, z0 - 0.05), (-0.235, -0.07, z0 - 0.075)],
                     C.circle_profile(0.0045, 8), M["metal"]),
             C.soft_cushion("_paddle", (0.024, 0.05, 0.016), (-0.25, -0.075, z0 - 0.085), M["plastic"],
                            n=(1, 1, 1), edge=(0.4, 0.4, 0.4), levels=1)]
    return parts


def seat(P, U):
    w, d, top = P["seat_w"], P["seat_d"], P["seat_top"]
    yc, z0 = -0.03, top - 0.135

    def puff(v):
        x, y, z = v
        dz = 0.0
        if z > 0:
            dz += 0.034 * (1 - x * x) * (1 - y * y) - 0.022 * max(0.0, -y) ** 3 - 0.008 * x ** 4
        return Vector((0.006 * x * (1 - abs(z)), 0, dz))

    a = C.soft_cushion("_seat_base", (w, d, 0.075), (0, yc, z0 + 0.0375), U, edge=(0.18, 0.18, 0.35), n=(3, 3, 1))
    b = C.soft_cushion("_seat", (w - 0.02, d - 0.02, 0.085), (0, yc - 0.012, top - 0.0525), U, deform=puff,
                       edge=(0.3, 0.3, 0.45), n=(4, 4, 1))
    return [a, b], z0


def back(P, M, U, pivot):
    bw, bh, bt = P["back_w"], P["back_h"], P["back_t"]
    R = Matrix.Translation(pivot) @ Matrix.Rotation(-math.radians(P["recline"]), 4, "X") @ Matrix.Translation(-Vector(pivot))

    def back_def(v):
        x, y, z = v
        if y < 0:
            dy = (-0.040 * (1 - x * x) * (1 - z * z) - 0.035 * math.exp(-((z + 0.45) / 0.3) ** 2) * (1 - x * x)
                  - 0.015 * x ** 4 * (1 - z * z))
        else:
            dy = 0.022 * (1 - x * x) * (1 - z * z)
        return Vector((-0.035 * x * max(0.0, -z) ** 1.5, dy, -0.03 * x ** 4 * max(0.0, z) ** 2))

    def head_def(v):
        x, y, z = v
        dy = -0.040 * (1 - x * x) * (1 - z * z) if y < 0 else 0.015 * (1 - x * x)
        return Vector((0, dy, 0.02 * (1 - x * x) * max(0, z)))

    z_c = pivot[2] + 0.02 + bh / 2
    y_c = pivot[1] - bt / 2 + 0.02
    parts = [C.soft_cushion("_back", (bw, bt, bh), (0, y_c, z_c), U, deform=back_def, edge=(0.3, 0.4, 0.2), n=(4, 2, 3)),
             C.soft_cushion("_head", (bw - 0.02, bt + 0.03, P["head_h"]), (0, y_c - 0.02, z_c + bh / 2 + P["head_h"] / 2 - 0.035),
                            U, deform=head_def, edge=(0.4, 0.45, 0.5), n=(3, 2, 1)),
             bx("_bracket", (0.07, 0.03, 0.22), (0, pivot[1] + 0.04, pivot[2] - 0.02), M["plastic"], bevel=0.008)]
    for o in parts:
        o.data.transform(R)
    return parts


def armrests(P, M, U, z0):
    out = []
    ax_, top = P["arm_x"], P["arm_top"]
    for s, lab in ((-1, "R"), (1, "L")):
        x = s * ax_
        y0, y1, za, zb, r = -0.19, 0.11, z0 + 0.02, top - 0.045, 0.075
        path = []
        for (cy_, cz), a0 in (((y1 - r, zb - r), 0), ((y0 + r, zb - r), 90), ((y0 + r, za + r), 180), ((y1 - r, za + r), 270)):
            for i in range(6):
                a = math.radians(a0 + 90 * i / 5)
                path.append((x, cy_ + r * math.cos(a), cz + r * math.sin(a)))
        out.append(C.sweep(f"_loop{lab}", path, C.rounded_rect_profile(0.026, 0.034, 0.011, 2), M["plastic"], closed=True))
        out.append(bx(f"_mount{lab}", (0.13, 0.11, 0.018), (s * (ax_ - 0.06), y1 - 0.08, za - 0.005), M["plastic"], bevel=0.005))

        def pad_def(v):
            xx, yy, zz = v
            return Vector((0, 0, (0.010 * (1 - xx * xx) if zz > 0 else 0) - 0.018 * max(0.0, -yy) ** 4))

        out.append(C.soft_cushion(f"_pad{lab}", (0.095, 0.37, 0.058), (x - s * 0.006, -0.05, top - 0.029), U,
                                  deform=pad_def, edge=(0.45, 0.25, 0.45), n=(2, 3, 1)))
    return out


def materials(model_id):
    f = SPEC[model_id]["defaults"]["fabric"]
    rough = 0.42 if f["normal"] == "gen_leather" else 0.85
    return dict(fabric=C.mat("mat_fabric", f["color"], normal=f["normal"], rough=rough, nstrength=0.35),
                plastic=C.mat("plastic_black", "#1b1b1c", rough=0.5),
                metal=C.mat("mat_metal", "#c8c8cc", rough=0.25, metal=1.0))


def smooth_path(pts, sub=4):
    """Сглаживание ломаной сплайном Catmull-Rom (концы сохраняются)."""
    P = [Vector(p) for p in pts]
    P = [P[0]] + P + [P[-1]]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(sub):
            t = k / sub
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t +
                              (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(P[-2])
    return [tuple(v) for v in out]


def bent_panel(name, mat, w_bot, w_top, z0, z1, y0, bend, t, levels=1, n=(6, 1, 5)):
    """Изогнутая тонкая панель (сетка спинки): вогнута к сидящему (края вперёд, -Y)."""
    def deform(v):
        x, y, z = v
        k = (z + 1) / 2                        # 0 низ .. 1 верх
        w = w_bot + (w_top - w_bot) * k
        return Vector((x * (w - w_top) / 2, -bend * x * x, 0))
    return C.soft_cushion(name, (w_top, t, z1 - z0), (0, y0, (z0 + z1) / 2), mat, deform=deform,
                          edge=(0.15, 0.4, 0.12), n=n, levels=levels)


def panel_path(w_bot, w_top, z0, z1, y0, bend, inset=0.0, r=0.04, seg=4, dy=0.0):
    """Контур изогнутой панели (для рамки и узоров) в осях Blender."""
    pts = []
    zb, zt = z0 + inset, z1 - inset
    wb, wt = w_bot / 2 - inset, w_top / 2 - inset
    corners = [((wt - r, zt - r), 0), ((-wt + r, zt - r), 90), ((-wb + r, zb + r), 180), ((wb - r, zb + r), 270)]
    for (cx, cz), a0 in corners:
        for i in range(seg + 1):
            a = math.radians(a0 + 90 * i / seg)
            x, z = cx + r * math.cos(a), cz + r * math.sin(a)
            u = x / (w_top / 2)
            pts.append((x, y0 - bend * u * u + dy, z))
    return pts


def build_chair696(P, M, U):
    """Chairman 696: сетчатая спинка в пластиковой рамке, петли-подлокотники."""
    star_base(P, M)
    top = P["seat_top"]
    z0 = top - 0.075
    net = C.mat("mesh_net", "#121214", rough=0.7, alpha=0.6, normal="gen_fabric", nstrength=0.6)
    parts = gas_and_mech(M, z0)
    parts.append(bx("_shell", (0.46, 0.44, 0.02), (0, -0.01, z0 + 0.01), M["plastic"], bevel=0.008))

    def puff(v):
        x, y, z = v
        return Vector((0, 0, (0.016 * (1 - x * x) * (1 - y * y) - 0.012 * max(0.0, -y) ** 3) if z > 0 else 0))

    parts.append(C.soft_cushion("_seat", (P["seat_w"], P["seat_d"], 0.065), (0, -0.015, top - 0.0325), U,
                                deform=puff, edge=(0.25, 0.25, 0.45), n=(4, 4, 1)))
    wb, wt, bz0, bz1, by, bend = 0.40, 0.45, 0.585, 1.035, 0.205, 0.05
    back = [bent_panel("_net", net, wb, wt, bz0, bz1, by, bend, 0.008)]
    back.append(C.sweep("_frame", panel_path(wb, wt, bz0, bz1, by, bend, r=0.05),
                        C.rounded_rect_profile(0.03, 0.026, 0.008, 2), M["plastic"], closed=True))
    for k, (iw, ih) in enumerate(((0.17, 0.11), (0.09, 0.055))):   # «D»-узор поясничной поддержки
        zc = bz0 + 0.13
        back.append(C.sweep(f"_lumbar{k}", panel_path(iw, iw, zc - ih / 2, zc + ih / 2, by, bend * (iw / wt) ** 2,
                                                       r=0.025, dy=-0.006),
                            C.rounded_rect_profile(0.012, 0.007, 0.003, 1), M["plastic"], closed=True))
    back.append(C.sweep("_spine", [(0, by + 0.012, bz0 + 0.06), (0, by + 0.03, bz0 - 0.02), (0, 0.17, z0 - 0.02),
                                   (0, 0.07, z0 - 0.035)], C.rounded_rect_profile(0.05, 0.016, 0.006, 2), M["plastic"]))
    pivot = Vector((0, by, z0))
    R = Matrix.Translation(pivot) @ Matrix.Rotation(-math.radians(7), 4, "X") @ Matrix.Translation(-pivot)
    for o in back:
        o.data.transform(R)
    for s in (-1, 1):
        path = [(s * 0.215, 0.17, 0.665), (s * 0.235, 0.05, 0.675), (s * 0.245, -0.10, 0.67), (s * 0.25, -0.17, 0.645),
                (s * 0.25, -0.19, 0.6), (s * 0.24, -0.17, 0.53), (s * 0.225, -0.10, z0 + 0.01), (s * 0.16, -0.02, z0 - 0.005)]
        back.append(C.sweep(f"_arm{s}", smooth_path(path, 4), C.rounded_rect_profile(0.045, 0.022, 0.009, 2), M["plastic"]))
    return parts + back


def build_iso(P, M, U):
    """Стул ИЗО: каркас из трубы, мягкие сиденье и спинка с пластиковыми накладками."""
    fm = M["frame"]
    r = 0.0115
    parts = []
    for s in (-1, 1):
        x = s * 0.215
        parts.append(C.sweep(f"_ta{s}", [(x, -0.245, 0.012), (x, -0.225, 0.39), (x, -0.215, 0.415), (x, -0.19, 0.425),
                                         (x, 0.13, 0.425)], C.circle_profile(r, 10), fm))
        parts.append(C.sweep(f"_tb{s}", [(x, 0.255, 0.012), (x, 0.205, 0.40), (x, 0.195, 0.45), (x, 0.205, 0.55),
                                         (x, 0.225, 0.66)], C.circle_profile(r, 10), fm))
        for y, z in ((-0.245, 0.006), (0.255, 0.006)):
            parts.append(cy(f"_cap{s}{y}", 0.013, 0.012, Vector((x, y, z)), M["plastic"], segs=12, bevel=0.003))
    for y in (-0.15, 0.12):
        parts.append(cy(f"_cross{y}", r * 0.9, 0.43, Vector((0, y, 0.418)), fm, axis="X", segs=10))
    parts.append(bx("_seat_shell", (0.44, 0.40, 0.012), (0, -0.02, 0.437), M["plastic"], bevel=0.005))

    def puff(v):
        x, y, z = v
        return Vector((0, 0, (0.012 * (1 - x * x) * (1 - y * y) - 0.01 * max(0.0, -y) ** 3) if z > 0 else 0))

    parts.append(C.soft_cushion("_seat", (0.46, 0.42, 0.05), (0, -0.02, 0.468), U, deform=puff,
                                edge=(0.3, 0.3, 0.5), n=(3, 3, 1)))

    def bdef(v):
        x, y, z = v
        return Vector((0, -0.025 * x * x + (-0.008 * (1 - x * x) * (1 - z * z) if y < 0 else 0), 0))

    back = [C.soft_cushion("_back", (0.44, 0.045, 0.27), (0, 0.21, 0.705), U, deform=bdef, edge=(0.3, 0.5, 0.35), n=(3, 1, 2)),
            C.soft_cushion("_back_shell", (0.42, 0.012, 0.25), (0, 0.237, 0.705), M["plastic"],
                           deform=lambda v: Vector((0, -0.025 * v[0] * v[0], 0)), edge=(0.2, 0.4, 0.2), n=(3, 1, 2), levels=1)]
    pivot = Vector((0, 0.2, 0.45))
    R = Matrix.Translation(pivot) @ Matrix.Rotation(-math.radians(8), 4, "X") @ Matrix.Translation(-pivot)
    for o in back:
        o.data.transform(R)
    return parts + back


def build(model_id):
    if model_id in ("chair", "visitor"):
        P = SPEC[model_id]["P"]
        if model_id == "visitor":           # каркас ИЗО — чёрный порошковый (слот mat_metal)
            C.mat("mat_metal", "#141416", rough=0.5, metal=0.4)
        M = materials(model_id)
        M["frame"] = M["metal"]
        parts = build_chair696(P, M, M["fabric"]) if model_id == "chair" else build_iso(P, M, M["fabric"])
        body = C.join(parts, "fix_body")
        body["pos"] = '{"x":[0,0],"y":[0,0],"z":[0,0]}'
        return
    P = SPEC[model_id]["P"]
    M = materials(model_id)
    U = M["fabric"]
    star_base(P, M)
    soft, z0 = seat(P, U)
    hard = gas_and_mech(M, z0)
    pivot = (0, P["seat_d"] / 2 - 0.07, z0 + 0.02)
    parts = soft + hard + back(P, M, U, pivot) + armrests(P, M, U, z0)
    body = C.join(parts, "fix_body")
    body["pos"] = '{"x":[0,0],"y":[0,0],"z":[0,0]}'


def make_lo(model_id, target=1900):
    """Облегчённая версия: та же модель, всё в один меш, Decimate до ~2 тыс. тр."""
    W, H, D = SPEC[model_id]["size"]
    C.reset(W, H, D)
    build(model_id)
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    for o in objs:   # разорвать общие mesh экземпляров
        if o.data.users > 1:
            o.data = o.data.copy()
        o.data.transform(o.matrix_world)
        o.matrix_world = Matrix()
    lo = C.join(objs, "fix_body_lo")
    tris = C.tri_count([lo])
    m = lo.modifiers.new("dec", "DECIMATE")
    m.ratio = min(1.0, target / tris)
    C.apply_mods(lo)
    C.smooth_by_angle(lo, 50)
    lo["pos"] = '{"x":[0,0],"y":[0,0],"z":[0,0]}'
    C.finalize(model_id + "_lo")
    return C.tri_count([lo])
