"""Миниатюры каталога из готовых моделей: planner/thumbs/<id>.webp (256 px, прозрачный фон, ≤15 КБ).

  python scripts/thumbs.py            # все типы из build.REGISTRY
  python scripts/thumbs.py exec chair # выборочно
Модель строится тем же кодом, что .glb (размер по умолчанию, секции и полки развёрнуты).
"""
import io
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "lib"), os.path.join(HERE, "models"), HERE]

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402
from PIL import Image  # noqa: E402

import build as B  # noqa: E402
import common as C  # noqa: E402

OUT = os.path.join(C.ROOT, "planner", "thumbs")


def render(mid, size=256):
    import importlib
    mod = importlib.import_module(B.REGISTRY[mid])
    spec = mod.SPEC[mid]
    W, H, D = spec["size"]
    C.reset(W, H, D)
    mod.build(mid)
    C.finalize(mid)
    C.expand_sections(spec.get("rules", {}))
    C.expand_repeats()
    C.setup_studio()
    s = bpy.context.scene
    s.cycles.samples = 24
    s.render.resolution_x = s.render.resolution_y = size * 2        # рендер x2 -> чёткое уменьшение
    for o in s.objects:                                             # без тени на полу: карточка чистая
        if o.get("helper") and o.type == "MESH" and o.is_shadow_catcher:
            o.hide_render = True
    mn, mx = C.bbox()
    coords = [c for x in (mn.x, mx.x) for y in (mn.y, mx.y) for z in (mn.z, mx.z) for c in C.V(x, y, z)]
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 60
    cam["helper"] = True
    C.link(cam)
    s.camera = cam
    a, e = math.radians(-32), math.radians(22)
    d = Vector((math.sin(a), -math.cos(a), 0)) * math.cos(e) + Vector((0, 0, math.sin(e)))
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()
    loc, _ = cam.camera_fit_coords(bpy.context.evaluated_depsgraph_get(), coords)
    ctr = (C.V(*mn) + C.V(*mx)) / 2
    cam.location = ctr + (Vector(loc) - ctr) * 1.08
    tmp = os.path.join(OUT, f"_{mid}.png")
    s.render.filepath = tmp
    bpy.ops.render.render(write_still=True)
    im = Image.open(tmp).convert("RGBA").resize((size, size), Image.LANCZOS)
    os.remove(tmp)
    out = os.path.join(OUT, f"{mid}.webp")
    for q in (80, 70, 60, 50):
        buf = io.BytesIO()
        im.save(buf, "WEBP", quality=q, method=6)
        if buf.tell() <= 15 * 1024:
            break
    open(out, "wb").write(buf.getvalue())
    return os.path.getsize(out)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    ids = sys.argv[1:] or list(B.REGISTRY)
    for mid in ids:
        kb = render(mid) / 1024
        print(f"{mid:10} {kb:5.1f} КБ")
