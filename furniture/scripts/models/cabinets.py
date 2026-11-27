"""Parametric case furniture (корпусная мебель): carcass + inset doors/shelves.
Reference for 'combo': ref/types/Шкаф комбинированный.webp
  walnut carcass, top overhanging 10 mm, smoked-glass doors with chrome glass
  hinges in the upper section, graphite doors below, bar handles, glides.

A cabinet is described by a list of vertical SECTIONS (bottom -> top):
  ("doors", height, {"kind": "board"|"glass", "shelves": n, "handle": "top"|"bottom"})
  ("open",  height, {"shelves": n})
  ("drawers", height, {"count": n})
"""
import math

from mathutils import Matrix, Vector

import common as C

PRESETS = {
    "combo": dict(W=0.90, D=0.42, H=2.00,
                  sections=[("doors", 0.80, {"kind": "board", "shelves": 1, "handle": "top"}),
                            ("doors", None, {"kind": "glass", "shelves": 2, "handle": "bottom"})]),
}

SIDE_T = 0.022   # ЛДСП 22 mm
TOP_T = 0.025
DOOR_T = 0.018
GAP = 0.003
GLIDE_H = 0.012
OVERHANG = 0.010


def bar_handle(name, center, length, M, tag, axis="x", cc=None):
    """Satin bar handle on posts, sticking out to -Y from 'center' (door face)."""
    x, y, z = center
    cc = cc or (length - 0.06)
    rod_off = 0.028
    if axis == "x":
        C.box(name + "_rod", (length, 0.010, 0.012), (x, y - rod_off, z), M["metal"],
              bevel=0.004, segments=3, tag=tag)
        for s in (-1, 1):
            C.cylinder(name + f"_post{s}", 0.0045, rod_off, (x + s * cc / 2, y - rod_off / 2, z),
                       M["metal"], axis="Y", segs=12, tag=tag)
    else:
        C.box(name + "_rod", (0.012, 0.010, length), (x, y - rod_off, z), M["metal"],
              bevel=0.004, segments=3, tag=tag)
        for s in (-1, 1):
            C.cylinder(name + f"_post{s}", 0.0045, rod_off, (x, y - rod_off / 2, z + s * cc / 2),
                       M["metal"], axis="Y", segs=12, tag=tag)


def glass_hinge(name, x, y, z, side, M, tag):
    """Round chrome glass-door hinge cap (front disc + clamp)."""
    C.cylinder(name + "_cap", 0.0125, 0.006, (x, y - 0.003, z), M["metal"], axis="Y", segs=20,
               bevel=0.002, tag=tag)
    C.box(name + "_clamp", (0.022, 0.012, 0.03), (x - side * 0.004, y + 0.011, z), M["metal"],
          bevel=0.002, tag=tag)


def build(model_id, **over):
    P = dict(PRESETS[model_id])
    P.update(over)
    W, D, H = P["W"], P["D"], P["H"]
    M = C.walnut_set()

    cw = W - 2 * OVERHANG          # carcass width
    cd = D - OVERHANG              # carcass depth
    yf = -D / 2 + OVERHANG         # carcass front plane (-Y)
    yb = yf + cd                   # back plane
    z0 = GLIDE_H
    ztop = H - TOP_T
    inner_w = cw - 2 * SIDE_T
    xl, xr = -inner_w / 2, inner_w / 2

    # --- carcass
    C.box("top", (W, D, TOP_T), (0, 0, H - TOP_T / 2), M["top"], bevel=0.003, segments=3, grain="x")
    for s in (-1, 1):
        C.box(f"side{s}", (SIDE_T, cd, ztop - z0), (s * (cw / 2 - SIDE_T / 2), yf + cd / 2, (z0 + ztop) / 2),
              M["body"], bevel=0.0015, grain="z")
        for fy in (yf + 0.04, yb - 0.04):
            C.cylinder(f"glide{s}{fy:.2f}", 0.011, GLIDE_H, (s * (cw / 2 - SIDE_T / 2), fy, GLIDE_H / 2),
                       M["plastic"], segs=16, bevel=0.002)
    # bottom panel (behind the doors), plinth 30 mm recessed under the doors
    zb = z0 + 0.022
    C.box("bottom", (inner_w, cd - 0.02, SIDE_T), (0, yf + 0.02 + (cd - 0.02) / 2, zb + SIDE_T / 2),
          M["body"], bevel=0.001, grain="x")
    C.box("plinth", (inner_w, SIDE_T, zb - z0 + 0.002), (0, yf + DOOR_T + 0.03, (z0 + zb) / 2),
          M["body"], bevel=0.001, grain="x")
    # back panel (ЛДСП 16 mm, walnut — visible through glass)
    C.box("back", (inner_w, 0.016, ztop - zb), (0, yb - 0.008, (zb + ztop) / 2), M["body"],
          bevel=0.0008, grain="z")

    # --- sections
    secs = P["sections"]
    fixed = sum(h for _, h, _ in secs if h)
    avail = ztop - zb
    free = [i for i, (_, h, _) in enumerate(secs) if not h]
    rest = (avail - fixed) / max(1, len(free))
    z = zb
    door_front = yf               # inset doors flush with the carcass front
    shelf_d = cd - DOOR_T - 0.016 - 0.006
    shelf_y = yf + DOOR_T + 0.003 + shelf_d / 2
    for si, (kind, h, opt) in enumerate(secs):
        h = h or rest
        zs, ze = z, z + h
        # fixed divider shelf between sections (except the very top)
        if si < len(secs) - 1:
            C.box(f"div{si}", (inner_w, shelf_d, SIDE_T), (0, shelf_y, ze),
                  M["body"], bevel=0.001, grain="x")
        n = opt.get("shelves", 0)
        for k in range(n):
            zz = zs + SIDE_T + (h - SIDE_T) * (k + 1) / (n + 1)
            C.box(f"shelf{si}_{k}", (inner_w - 0.002, shelf_d, SIDE_T), (0, shelf_y, zz),
                  M["body"], bevel=0.001, grain="x")
        if kind == "doors":
            glass = opt.get("kind") == "glass"
            # door vertical extent: from section start (or bottom cover) to section end
            dz0 = (z0 + 0.018 if si == 0 else zs + GAP / 2 + SIDE_T / 2)
            dz1 = (ztop - GAP if si == len(secs) - 1 else ze + SIDE_T / 2 - GAP / 2)
            dh = dz1 - dz0
            dw = (inner_w - 3 * GAP) / 2
            for side, label in ((-1, "L"), (1, "R")):
                cx = side * (GAP / 2 + dw / 2)
                hinge_x = side * (inner_w / 2 - GAP)
                tag = f"door_{'glass_' if glass else ''}{label}{si}"
                if glass:
                    gt = 0.005
                    o = C.box(tag + "_panel", (dw, gt, dh), (cx, door_front + 0.004 + gt / 2, dz0 + dh / 2),
                              M["glass"], bevel=0.0012, segments=2, tag=tag)
                    face_y = door_front + 0.004
                    for hz in (dz1 - 0.07, dz0 + 0.07):
                        glass_hinge(tag + f"_h{hz:.2f}", hinge_x - side * 0.03, face_y, hz, side, M, tag)
                else:
                    o = C.box(tag + "_panel", (dw, DOOR_T, dh), (cx, door_front + DOOR_T / 2, dz0 + dh / 2),
                              M["front"], bevel=0.0015, segments=2, tag=tag, grain="z")
                    face_y = door_front
                o["pivot"] = (hinge_x, door_front + DOOR_T, dz0)
                # handle: horizontal bar near the meeting edge
                hl = 0.22
                hx = cx - side * (dw / 2 - 0.035 - hl / 2)
                hz = dz1 - 0.06 if opt.get("handle") == "top" else dz0 + 0.045
                bar_handle(tag + "_handle", (hx, face_y, hz), hl, M, tag, cc=0.192)
        z = ze
