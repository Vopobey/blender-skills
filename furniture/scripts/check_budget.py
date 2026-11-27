"""Проверка бюджета моделей: python scripts/check_budget.py [--md]

Читает models/*.glb (Draco-счётчики берутся из accessors), считает треугольники
с учётом экземпляров, секций, перегородок и повторов (полки, ящики) — сколько
реально рисуется при размере по умолчанию, по тем же правилам, что glb_variants.js; размер файла, сравнивает с
нормой и жёстким пределом из ZADANIE (раздел 1). Код выхода 1, если превышен
жёсткий предел.
"""
import glob
import json
import os
import struct
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
MODELS = os.path.join(ROOT, "models")
TEX = os.path.join(ROOT, "textures")

# группа -> (норма тр., предел тр.); КБ: норма 400 (кресла/диваны 700 по согласованию), предел 1024
TRIS = {"Столы": (8000, 12000), "Хранение": (8000, 12000), "Сидения": (20000, 30000),
        "Кровати": (6000, 10000), "Препятствия": (6000, 10000)}
KB = {"Сидения": (700, 1024)}
LO = (2000, 2000)


def glb_json(path):
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]
    return json.loads(b[20:20 + n])


def _ev(a, size):
    return a[0] + a[1] * size


def copies(ex, meta):
    """Сколько раз узел реально рисуется при размере по умолчанию (как glb_variants.js)."""
    if not meta:
        return 1
    S = {"x": meta["size"]["w"], "y": meta["size"]["h"], "z": meta["size"]["d"]}
    R = meta.get("rules") or {}
    n_sec, var = 1, None
    if R.get("sections") and R.get("slot"):
        n_sec = next((s["n"] for s in R["sections"] if S["x"] <= s["maxW"]), R["sections"][-1]["n"])
        x0, x1 = _ev(R["slot"]["x0"], S["x"]), _ev(R["slot"]["x1"], S["x"])
        w = (x1 - x0 - (n_sec - 1) * R["slot"].get("partitionT", 0)) / n_sec
        var = next((v["variant"] for v in R.get("doorsPerSection", []) if w <= v["maxSlotW"]), None)
    k = 1
    if ex.get("role") == "partition":
        k = n_sec - 1
    elif ex.get("frame") == "slot":
        if ex.get("variant") and ex["variant"] != var:
            return 0
        k = n_sec
    r = ex.get("repeat")
    if isinstance(r, str):
        r = json.loads(r)
    if r:
        L = _ev(r["to"], S["y"]) - _ev(r["from"], S["y"])
        k *= max(r.get("min", 1), round(L / r["pitch"])) if r.get("mode") == "cells" else max(0, round(L / r["pitch"]) - 1)
    return k


def tris(g, meta=None):
    per_mesh = []
    for m in g.get("meshes", []):
        t = 0
        for p in m["primitives"]:
            if p.get("mode", 4) != 4:
                continue
            acc = g["accessors"][p["indices"]] if "indices" in p else g["accessors"][p["attributes"]["POSITION"]]
            t += acc["count"] // 3
        per_mesh.append(t)
    total = 0
    for nd in g.get("nodes", []):
        if "mesh" not in nd:
            continue
        total += per_mesh[nd["mesh"]] * copies(nd.get("extras", {}), meta)
    return total


def main(md=False):
    rows, bad = [], False
    for path in sorted(glob.glob(os.path.join(MODELS, "*.glb"))):
        name = os.path.basename(path)[:-4]
        if name.startswith("_"):
            continue
        base = name[:-3] if name.endswith("_lo") else name
        meta = json.load(open(os.path.join(MODELS, base + ".json"), encoding="utf-8")) if os.path.exists(
            os.path.join(MODELS, base + ".json")) else {}
        grp = meta.get("group", "?")
        kb = os.path.getsize(path) / 1024
        t = tris(glb_json(path), meta)
        tn, th = LO if name.endswith("_lo") else TRIS.get(grp, (8000, 12000))
        kn, kh = KB.get(grp, (400, 1024))
        if kb > kh or t > th:
            st, bad = "ПРЕВЫШЕН ПРЕДЕЛ", True
        elif kb > kn or t > tn:
            st = "выше нормы"
        else:
            st = "ok"
        rows.append((name, grp, round(kb, 1), t, f"≤{kn}/{kh}", f"≤{tn}/{th}", st))
    tex_mb = sum(os.path.getsize(p) for p in glob.glob(os.path.join(TEX, "*.*"))
                 if not p.endswith((".md", ".json")) and "sheet" not in p) / 2 ** 20
    mod_mb = sum(r[2] for r in rows) / 1024
    hdr = ("тип", "группа", "КБ", "треуг.", "КБ норма/предел", "тр. норма/предел", "статус")
    if md:
        print("| " + " | ".join(hdr) + " |")
        print("|" + "---|" * len(hdr))
        for r in rows:
            print("| " + " | ".join(str(c) for c in r) + " |")
    else:
        print(f"{hdr[0]:14} {hdr[1]:12} {hdr[2]:>7} {hdr[3]:>7}  {hdr[4]:16} {hdr[5]:18} {hdr[6]}")
        for r in rows:
            print(f"{r[0]:14} {r[1]:12} {r[2]:7} {r[3]:7}  {r[4]:16} {r[5]:18} {r[6]}")
    print(f"\nВсего моделей: {len(rows)}, {mod_mb:.2f} МБ (норма ≤25, предел 40). "
          f"Текстуры: {tex_mb:.2f} МБ (норма ≤15, предел 25).")
    bad |= check_env()
    return 1 if bad else 0


def check_env():
    """Текстуры окружения (textures/env): base ≤250 КБ, normal ≤150 КБ, нормаль стен ≤256 px,
    все вместе ≤6 МБ."""
    from PIL import Image
    env = os.path.join(TEX, "env")
    if not os.path.isdir(env):
        print("\nТекстуры окружения: нет папки textures/env")
        return False
    bad = False
    print("\nТекстуры окружения (textures/env):")
    print(f"{'файл':34} {'КБ':>6} {'px':>9}  лимит   статус")
    total = 0
    for f in sorted(os.listdir(env)):
        if not f.endswith((".jpg", ".webp", ".png")):
            continue
        p = os.path.join(env, f)
        kb = os.path.getsize(p) / 1024
        total += kb
        w, h = Image.open(p).size
        lim = 150 if "normal" in f else 250
        px_ok = not (f.startswith("wall_") and max(w, h) > 256)
        st = "ok" if kb <= lim and px_ok else "ПРЕВЫШЕН"
        bad |= st != "ok"
        print(f"{f:34} {kb:6.1f} {w:>4}×{h:<4}  ≤{lim:<4}  {st}")
    st = "ok" if total <= 6 * 1024 else "ПРЕВЫШЕН"
    bad |= st != "ok"
    print(f"Всего окружение: {total / 1024:.2f} МБ (предел 6 МБ) — {st}")
    return bad


if __name__ == "__main__":
    sys.exit(main("--md" in sys.argv))
