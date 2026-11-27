"""Сцена группы: все модели рядом + подписи + линейка 1 м -> renders/group_<имя>.png

  python scripts/group_scene.py Столы desk desk160 exec ...      [--cols 5] [--samples 48]
Каждая модель собирается тем же кодом, что и .glb (секции и полки развёрнуты как в
планировщике), сохраняется во временный .blend и подгружается в общую сцену.
"""
import math
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "lib"), os.path.join(HERE, "models"), HERE]

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import build as B  # noqa: E402
import common as C  # noqa: E402


def model_blend(mid, tmp):
    import importlib
    mod = importlib.import_module(B.REGISTRY[mid])
    spec = mod.SPEC[mid]
    W, H, D = spec["size"]
    C.reset(W, H, D)
    mod.build(mid)
    C.finalize(mid)
    C.expand_sections(spec.get("rules", {}))
    C.expand_repeats()
    objs = {o for o in bpy.context.scene.objects if o.type == "MESH" and not o.hide_render}
    p = os.path.join(tmp, mid + ".blend")
    bpy.data.libraries.write(p, objs, fake_user=True)
    return p, (W, H, D)


def main(title, ids, cols=5, samples=48, res=(2200, 1400)):
    tmp = tempfile.mkdtemp()
    parts = [(mid, *model_blend(mid, tmp)) for mid in ids]
    parts.sort(key=lambda p: p[2][1])          # низкие впереди, высокие сзади
    C.reset(1, 1, 1)
    gap = 0.6
    rows = [parts[i:i + cols] for i in range(0, len(parts), cols)]
    z_cursor = 0.0
    for row in rows:
        depth = max(p[2][2] for p in row)
        x = 0.0
        for mid, path, (W, H, D) in row:
            with bpy.data.libraries.load(path) as (src, dst):
                dst.objects = src.objects
            for o in dst.objects:
                if o is None:
                    continue
                C.link(o)
                if o.type == "MESH":       # корень-пустышка подгружается как родитель — его не двигаем
                    o.location += C.V(x + W / 2, 0, -(z_cursor + depth / 2))
            txt = bpy.data.curves.new(mid, "FONT")
            txt.body = mid
            txt.size = 0.12
            txt.align_x = "CENTER"
            t = bpy.data.objects.new("lbl_" + mid, txt)
            t.location = C.V(x + W / 2, 0.002, -(z_cursor + depth / 2) + depth / 2 + 0.18)
            t.data.materials.append(C.mat("label", "#222222"))
            t["helper"] = True
            C.link(t)
            x += W + gap
        z_cursor += depth + gap + 0.25
    # линейка 1 м (10 × 10 см, чёрно-белая)
    for i in range(10):
        bm = C.bm_box(0.1, 0.004, 0.03, (-0.9 + i * 0.1, 0.002, 0.5), bevel=0)
        o = C._obj(f"ruler{i}", bm, [C.mat("ruler_b" if i % 2 == 0 else "ruler_w", "#111111" if i % 2 == 0 else "#f2f2f2")])
        o["helper"] = True
    C.setup_studio()
    s = bpy.context.scene
    s.cycles.samples = samples
    s.render.resolution_x, s.render.resolution_y = res
    # камера: сверху-спереди на всю сетку
    mn, mx = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    for o in s.objects:
        if o.type in ("MESH", "FONT") and not o.get("helper") or o.name.startswith("ruler"):
            for v in o.bound_box:
                c = o.matrix_world @ Vector(v)
                mn, mx = Vector(map(min, mn, c)), Vector(map(max, mx, c))
    coords = [c for x in (mn.x, mx.x) for y in (mn.y, mx.y) for z in (mn.z, mx.z) for c in (x, y, z)]
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    C.link(cam)
    s.camera = cam
    d = Vector((-0.45, -1.0, 0.75)).normalized()
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()
    loc, scale = cam.camera_fit_coords(bpy.context.evaluated_depsgraph_get(), coords)
    cam.location = Vector(loc) + d * 20
    cam.data.ortho_scale = scale * 1.12
    cam.data.clip_end = 200
    out = os.path.join(C.RENDERS, f"group_{title}.png")
    s.render.filepath = out
    s.render.film_transparent = True
    bpy.ops.render.render(write_still=True)
    from PIL import Image
    im = Image.open(out).convert("RGBA")
    Image.alpha_composite(Image.new("RGBA", im.size, (244, 244, 242, 255)), im).convert("RGB").save(out)
    print("GROUP", out)


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    opts = {a.split("=")[0][2:]: int(a.split("=")[1]) for a in argv if a.startswith("--")}
    names = [a for a in argv if not a.startswith("--")]
    main(names[0], names[1:], cols=opts.get("cols", 5), samples=opts.get("samples", 48))
