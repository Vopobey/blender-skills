"""Panel-leg desks (стол на пристенных опорах): exec and – parametrically – desk,
desk160, brief, etc. Reference: ref/types/Стол руководителя.jpg

Construction (as on the photo): thick top overlapping two full-depth side
panels, graphite modesty panel set back from the visitor side, levelling glides.
User sits on the FRONT (-Y) side; the modesty panel faces the visitor (+Y).
"""
import common as C

PRESETS = {
    #        W     D     H     top_t  side_t modesty_h
    "exec": (1.80, 0.90, 0.76, 0.036, 0.036, 0.50),
}


def build(model_id, W=None, D=None, H=None, top_t=None, side_t=None, modesty_h=None):
    p = dict(zip(("W", "D", "H", "top_t", "side_t", "modesty_h"), PRESETS[model_id]))
    for k, v in dict(W=W, D=D, H=H, top_t=top_t, side_t=side_t, modesty_h=modesty_h).items():
        if v is not None:
            p[k] = v
    W, D, H, tt, st, mh = p["W"], p["D"], p["H"], p["top_t"], p["side_t"], p["modesty_h"]
    M = C.walnut_set()
    glide_h = 0.008

    # top: 2 mm PVC-edge radius, grain along width
    C.box("top", (W, D, tt), (0, 0, H - tt / 2), M["top"], bevel=0.003, segments=3, grain="x")
    # a thin shadow reveal under the top (the photo shows a stepped edge)
    C.box("top_reveal", (W - 0.012, D - 0.012, 0.004), (0, 0, H - tt - 0.002), M["top"],
          bevel=0.0005, segments=1, grain="x")

    side_h = H - tt - 0.004 - glide_h
    inset = 0.006
    for sx in (-1, 1):
        x = sx * (W / 2 - inset - st / 2)
        C.box(f"side_{sx}", (st, D - 2 * inset, side_h), (x, 0, glide_h + side_h / 2), M["body"],
              bevel=0.002, segments=2, grain="z")
        for sy in (-1, 1):
            C.cylinder(f"glide_{sx}_{sy}", 0.014, glide_h, (x, sy * (D / 2 - inset - 0.05), glide_h / 2),
                       M["plastic"], segs=16, bevel=0.002)

    # modesty panel (фасад), set back 90 mm from the visitor edge
    inner = W - 2 * (inset + st)
    mt = 0.018
    C.box("modesty", (inner, mt, mh), (0, D / 2 - 0.09 - mt / 2, H - tt - 0.004 - mh / 2),
          M["front"], bevel=0.0015, segments=2, grain="x")
