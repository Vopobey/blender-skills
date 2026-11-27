"""Сборка моделей -> models/<id>.glb + models/<id>.json (+ renders/).

  python scripts/build.py exec combo chairx --render       # bpy как Python-модуль
  blender -b -P scripts/build.py -- exec --render           # обычный Blender
  # Blender MCP (execute_blender_code):
  #   import sys; sys.argv = ['build.py', 'exec']; exec(open(r'<путь>/scripts/build.py').read())

Сжатие: нужен gltf-transform в PATH (npm i -g @gltf-transform/cli) или
переменная окружения GLTF_TRANSFORM с путём к нему.
"""
import importlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.join(HERE, "lib"), os.path.join(HERE, "models")):
    if p not in sys.path:
        sys.path.insert(0, p)

import common as C  # noqa: E402

# id -> модуль (параметрические семейства держат несколько id)
REGISTRY = {
    "exec": "desks",
    "combo": "cabinets",
    "chairx": "chairs",
}


def _scene_parts():
    import bpy
    parts = []
    for o in bpy.context.scene.objects:
        if o.type != "MESH" or o.get("helper"):
            continue
        d = {"name": o.name}
        for k in ("fit", "pos", "repeat", "frame", "variant", "role", "rotY"):
            if k in o.keys():
                v = o[k]
                d[k] = json.loads(v) if isinstance(v, str) and v[:1] in "[{" else v
        d["materials"] = [m.name for m in o.data.materials]
        parts.append(d)
    return parts


def build(model_id, render=False, samples=64, res=1000):
    t0 = time.time()
    mod = importlib.import_module(REGISTRY[model_id])
    importlib.reload(C)
    importlib.reload(mod)
    spec = mod.SPEC[model_id]
    W, H, D = spec["size"]
    C.reset(W, H, D)
    mod.build(model_id)
    C.finalize(model_id)
    tris = C.tri_count()
    mn, mx = C.bbox()
    info = {
        "id": model_id,
        "name": spec["name"],
        "group": spec["group"],
        "file": f"{model_id}.glb",
        "size": {"w": W, "d": D, "h": H},
        "bbox": {"min": [round(v, 4) for v in mn], "max": [round(v, 4) for v in mx]},
        "fixed": spec.get("fixed", False),
        "min": spec.get("min"), "max": spec.get("max"), "steps": spec.get("steps"),
        "estimate": spec.get("estimate"),
        "rules": spec.get("rules", {}),
        "defaults": spec.get("defaults", {}),
        "slots": sorted({m.name for m in __import__("bpy").data.materials if m.users and m.name.startswith("mat_")}),
        "photo": spec.get("photo"),
        "anchors": _scene_parts(),
        "tris": tris,
    }
    path = C.export_glb(model_id)
    info["kb"] = round(os.path.getsize(path) / 1024, 1)
    if spec.get("lo"):
        lo_tris = mod.make_lo(model_id)
        lo_path = C.export_glb(model_id + "_lo")
        info["lo"] = {"file": f"{model_id}_lo.glb", "tris": lo_tris,
                      "kb": round(os.path.getsize(lo_path) / 1024, 1)}
        # вернуть полную модель для рендера
        C.reset(W, H, D)
        mod.build(model_id)
        C.finalize(model_id)
    if render:
        C.expand_repeats()
        C.setup_studio()
        info["renders"] = [os.path.relpath(p, C.ROOT) for p in C.render_views(model_id, samples=samples, res=res)]
    with open(os.path.join(C.MODELS, f"{model_id}.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    print(f"DONE {model_id}: {info['kb']} КБ, {tris} тр., {round(time.time() - t0)} c")
    return info


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    for mid in [a for a in argv if not a.startswith("--")]:
        build(mid, render="--render" in argv)
