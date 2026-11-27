"""Swivel office chairs (кресла на крестовине), parametric.
Reference for 'chairx': ref/types/Кресло руководителя.jpg (Chairman HOME-505 type):
  plush two-layer seat, tall back with separate headrest roll and lumbar,
  black plastic loop armrests with padded armpads, 5-star plastic base,
  twin-wheel casters, telescopic gas-lift cover, tilt mechanism with paddle lever.
Front of the chair = -Y (glTF +Z).
"""
import math

from mathutils import Matrix, Vector

import common as C

PRESETS = {
    "chairx": dict(
        upholstery=("leather", "brown"),
        base_r=0.315,          # hub -> caster axis
        seat_w=0.56, seat_d=0.53, seat_top=0.565,
        back_w=0.55, back_h=0.56, back_t=0.15, recline=13,
        head=True, head_h=0.19,
        arm_x=0.305, arm_top=0.685,
        total_h=1.20,
    ),
}


# ------------------------------------------------------------------ helpers
def loft(name, stations, material, cap=True, tag="body"):
    """stations: list of (center, side_vec, up_vec, profile[(u,v)...])"""
    verts, faces = [], []
    m = len(stations[0][3])
    for c, s, u, prof in stations:
        c, s, u = Vector(c), Vector(s).normalized(), Vector(u).normalized()
        for (a, b) in prof:
            verts.append(c + s * a + u * b)
    for i in range(len(stations) - 1):
        a, b = i * m, (i + 1) * m
        for j in range(m):
            faces.append([a + j, b + j, b + (j + 1) % m, a + (j + 1) % m])
    if cap:
        faces.append(list(range(m)))
        faces.append([(len(stations) - 1) * m + j for j in range(m)][::-1])
    o = C.mesh_obj(name, verts, faces, material, tag=tag)
    C.smooth_by_angle(o, 60)
    return o


def arm_profile(w, h):
    """Leg cross-section: domed top, flat-ish bottom (local u = side, v = up)."""
    pts = []
    n = 10
    for i in range(n + 1):           # dome from right to left over the top
        a = math.pi * i / n
        pts.append((math.cos(a) * w / 2, -h * 0.15 + math.sin(a) * h * 0.85))
    pts.append((-w / 2 * 0.92, -h * 0.15 - h * 0.12))
    pts.append((w / 2 * 0.92, -h * 0.15 - h * 0.12))
    # make orientation consistent (counter-clockwise)
    return pts


def star_base(P, M):
    R = P["base_r"]
    # hub
    C.cylinder("hub", 0.056, 0.085, (0, 0, 0.115), M["plastic"], segs=32, bevel=0.008, r2=0.046)
    for k in range(5):
        a = math.radians(-90 + 72 * k)
        d = Vector((math.cos(a), math.sin(a), 0))
        side = Vector((-d.y, d.x, 0))
        st = []
        N = 7
        for i in range(N):
            t = i / (N - 1)
            r = 0.035 + (R - 0.035) * t
            z = 0.118 - 0.028 * (t ** 1.4)       # leg dips towards the tip
            w = 0.074 - 0.030 * t
            h = 0.056 - 0.018 * t
            st.append(((d * r + Vector((0, 0, z))), side, (0, 0, 1), arm_profile(w, h)))
        loft(f"leg{k}", st, M["plastic"])
        tip = d * R
        # caster socket boss
        C.cylinder(f"boss{k}", 0.019, 0.034, (tip.x, tip.y, 0.083), M["plastic"], segs=20, bevel=0.004)
        caster(f"caster{k}", tip, d, M)


def caster(name, tip, d, M):
    """Twin-wheel caster, wheels trailing outward along d."""
    side = Vector((-d.y, d.x, 0))
    wr, ww = 0.025, 0.016
    axle = tip + d * 0.016 + Vector((0, 0, wr))
    C.cylinder(name + "_stem", 0.006, 0.02, (tip.x, tip.y, 0.064), M["metal"], segs=10)
    # housing (hood over the wheels)
    hood = C.box(name + "_hood", (0.016, 0.050, 0.036), (0, 0, 0), M["plastic"], bevel=0.007, segments=3)
    rot = Matrix.Rotation(math.atan2(d.y, d.x) - math.pi / 2, 4, "Z")
    hood.data.transform(Matrix.Translation(axle + Vector((0, 0, 0.012)) - d * 0.006) @ rot)
    for s in (-1, 1):
        c = axle + side * s * (0.008 + ww / 2 + 0.001)
        w = C.cylinder(name + f"_w{s}", wr, ww, (0, 0, 0), M["plastic"], axis="X", segs=16, bevel=0.005)
        w.data.transform(Matrix.Translation(c) @ Matrix.Rotation(math.atan2(d.y, d.x) - math.pi / 2, 4, "Z"))
        # little hub cap
        cap = C.cylinder(name + f"_cap{s}", 0.010, 0.002, (0, 0, 0), M["metal"], axis="X", segs=12)
        cap.data.transform(Matrix.Translation(c + side * s * (ww / 2 + 0.0005)) @
                           Matrix.Rotation(math.atan2(d.y, d.x) - math.pi / 2, 4, "Z"))


def gas_and_mech(P, M, seat_z0):
    C.cylinder("gas_cover", 0.027, 0.17, (0, 0, 0.155 + 0.085), M["plastic"], segs=28, bevel=0.003, r2=0.024)
    C.cylinder("gas_ring", 0.03, 0.012, (0, 0, 0.16), M["plastic"], segs=28, bevel=0.003)
    C.cylinder("gas_rod", 0.014, seat_z0 - 0.04 - 0.31, (0, 0, (0.31 + seat_z0 - 0.04) / 2), M["metal"], segs=20)
    # tilt mechanism
    C.box("mech", (0.19, 0.25, 0.045), (0, 0.0, seat_z0 - 0.04), M["plastic"], bevel=0.008, segments=2)
    C.box("mech_plate", (0.27, 0.30, 0.008), (0, 0.0, seat_z0 - 0.012), M["plastic"], bevel=0.003)
    # tension knob below the mechanism (front)
    C.cylinder("knob", 0.022, 0.035, (0, -0.10, seat_z0 - 0.08), M["plastic"], segs=20, bevel=0.005)
    # height lever on the user's right (-X), with paddle
    path = [(-0.09, -0.05, seat_z0 - 0.045), (-0.17, -0.06, seat_z0 - 0.05), (-0.235, -0.07, seat_z0 - 0.075)]
    C.sweep("lever", path, C.circle_profile(0.0045, 10), M["metal"])
    C.soft_cushion("lever_paddle", (0.024, 0.05, 0.016), (-0.25, -0.075, seat_z0 - 0.085), M["plastic"],
                   n=(2, 2, 2), edge=(0.4, 0.4, 0.4), levels=1)


def seat(P, M, U):
    w, d, top = P["seat_w"], P["seat_d"], P["seat_top"]
    yc = -0.03
    # lower padded pan (wraps the shell)
    z0 = top - 0.135
    C.soft_cushion("seat_base", (w, d, 0.075), (0, yc, z0 + 0.0375), U,
                   edge=(0.18, 0.18, 0.35), n=(3, 3, 1), levels=2)

    # plush top cushion: domed, front edge rolls down (waterfall)
    def puff(v):
        x, y, z = v
        dz = 0.0
        if z > 0:
            dz += 0.034 * (1 - x * x) * (1 - y * y)          # dome
            dz -= 0.022 * max(0.0, -y) ** 3                  # front roll
            dz -= 0.008 * (x ** 4)                           # soft side shoulders
        return Vector((0.006 * x * (1 - abs(z)), 0, dz))

    C.soft_cushion("seat_cushion", (w - 0.02, d - 0.02, 0.085), (0, yc - 0.012, top - 0.0525), U,
                   deform=puff, edge=(0.3, 0.3, 0.45), n=(4, 4, 1), levels=2)
    return z0


def back(P, M, U, pivot):
    bw, bh, bt = P["back_w"], P["back_h"], P["back_t"]
    rec = math.radians(P["recline"])
    R = Matrix.Translation(pivot) @ Matrix.Rotation(-rec, 4, "X") @ Matrix.Translation(-Vector(pivot))

    def back_def(v):
        x, y, z = v
        dy = 0.0
        if y < 0:  # front face (towards the sitter)
            dy -= 0.040 * (1 - x * x) * (1 - z * z)                 # pillow
            dy -= 0.035 * math.exp(-((z + 0.45) / 0.3) ** 2) * (1 - x * x)   # lumbar
            dy -= 0.015 * x ** 4 * (1 - z * z)                      # side wings
        else:
            dy += 0.022 * (1 - x * x) * (1 - z * z)
        # narrower at the waist, rounded shoulders
        dx = -0.035 * x * max(0.0, -z) ** 1.5
        dz = -0.03 * (x ** 4) * max(0.0, z) ** 2
        return Vector((dx, dy, dz))

    z_c = pivot[2] + 0.02 + bh / 2
    y_c = pivot[1] - bt / 2 + 0.02
    b = C.soft_cushion("back_main", (bw, bt, bh), (0, y_c, z_c), U, deform=back_def,
                       edge=(0.3, 0.4, 0.2), n=(4, 2, 4), levels=2)
    b.data.transform(R)
    # rear panel seam (a thin welt around the back) gives the "two-piece" look
    if P.get("head"):
        hh = P["head_h"]

        def head_def(v):
            x, y, z = v
            dy = -0.040 * (1 - x * x) * (1 - z * z) if y < 0 else 0.015 * (1 - x * x)
            return Vector((0, dy, 0.02 * (1 - x * x) * max(0, z)))

        hz = z_c + bh / 2 + hh / 2 - 0.035
        h = C.soft_cushion("headrest", (bw - 0.02, bt + 0.03, hh), (0, y_c - 0.02, hz), U,
                           deform=head_def, edge=(0.4, 0.45, 0.5), n=(4, 2, 1), levels=2)
        h.data.transform(R)
    # metal back bracket connecting back to mechanism (hidden mostly)
    br = C.box("back_bracket", (0.07, 0.03, 0.22), (0, pivot[1] + 0.04, pivot[2] - 0.02), M["plastic"],
               bevel=0.008, segments=2)
    br.data.transform(R)


def armrests(P, M, U, seat_z0):
    ax, top = P["arm_x"], P["arm_top"]
    for s, lab in ((-1, "R"), (1, "L")):
        x = s * ax
        # loop frame (rounded-rectangle ring in the YZ plane)
        y0, y1 = -0.19, 0.11
        z0, z1 = seat_z0 + 0.02, top - 0.045
        r = 0.075
        path = []
        corners = [((y1 - r, z1 - r), 0), ((y0 + r, z1 - r), 90), ((y0 + r, z0 + r), 180), ((y1 - r, z0 + r), 270)]
        for (cy, cz), a0 in corners:
            for i in range(7):
                a = math.radians(a0 + 90 * i / 6)
                path.append((x, cy + r * math.cos(a), cz + r * math.sin(a)))
        C.sweep(f"arm_loop{lab}", path, C.rounded_rect_profile(0.026, 0.034, 0.011, 2), M["plastic"], closed=True)
        # mounting plate into the seat shell
        C.box(f"arm_mount{lab}", (0.13, 0.11, 0.018), (s * (ax - 0.06), y1 - 0.08, z0 - 0.005), M["plastic"],
              bevel=0.005)

        # padded armpad, front end rolls down
        def pad_def(v):
            xx, yy, zz = v
            dz = 0.010 * (1 - xx * xx) if zz > 0 else 0
            dz -= 0.018 * max(0.0, -yy) ** 4
            return Vector((0, 0, dz))

        C.soft_cushion(f"armpad{lab}", (0.095, 0.37, 0.058), (x - s * 0.006, -0.05, top - 0.029), U,
                       deform=pad_def, edge=(0.45, 0.25, 0.45), n=(2, 3, 1), levels=2)


def build(model_id, **over):
    P = dict(PRESETS[model_id])
    P.update(over)
    kind, color = P["upholstery"]
    U = C.mat("mat_upholstery", "leather", color=color) if kind == "leather" else \
        C.mat("mat_upholstery", "fabric", color=color)
    M = dict(plastic=C.mat("mat_plastic", "plastic"),
             metal=C.mat("mat_metal", "metal", color=(0.8, 0.8, 0.82), rough=0.22))
    star_base(P, M)
    seat_z0 = seat(P, M, U)
    gas_and_mech(P, M, seat_z0)
    pivot = (0, P["seat_d"] / 2 - 0.05, seat_z0 + 0.02)
    back(P, M, U, pivot)
    armrests(P, M, U, seat_z0)
