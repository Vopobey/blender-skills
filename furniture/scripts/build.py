"""Build furniture models -> out/<id>.glb (+ optional renders).

Usage (any of):
  blender -b -P scripts/build.py -- exec combo chairx --render
  python  scripts/build.py exec --render          # with `pip install bpy`
  # via Blender MCP: exec(open('<repo>/furniture/scripts/build.py').read())
  #                  then build('exec', render=True)

Each model lives in scripts/models/<id>.py (or a parametric family module) and
exposes build(model_id) -> None which creates geometry in the current scene.
"""
import importlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "lib"))
sys.path.insert(0, os.path.join(HERE, "models"))

import common as C  # noqa: E402

# id -> module name (families map several ids to one parametric module)
REGISTRY = {
    "exec": "exec_desk",
    "combo": "cabinets",
    "chairx": "chairs",
}


def build(model_id, render=False, samples=96, res=1100):
    t = time.time()
    C.reset()
    C._MATS.clear()
    mod = importlib.import_module(REGISTRY[model_id])
    importlib.reload(mod)
    mod.build(model_id)
    C.finalize(model_id)
    info = C.report(model_id)
    path = C.export_glb(model_id)
    info["glb_kb"] = round(os.path.getsize(path) / 1024)
    if render:
        C.setup_studio()
        info["renders"] = C.render_views(model_id, samples=samples, res=res)
    info["seconds"] = round(time.time() - t, 1)
    os.makedirs(os.path.join(C.ROOT, "out"), exist_ok=True)
    with open(os.path.join(C.ROOT, "out", f"{model_id}.json"), "w") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    print("DONE", json.dumps(info, ensure_ascii=False))
    return info


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    render = "--render" in argv
    ids = [a for a in argv if not a.startswith("--")]
    for mid in ids:
        build(mid, render=render)
