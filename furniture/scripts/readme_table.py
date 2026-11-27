"""Таблица для README: тип → файл → КБ → треугольники → мин/макс (между маркерами
<!-- budget:start --> и <!-- budget:end --> в README.md).  python scripts/readme_table.py"""
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_budget as CB  # noqa: E402

ROOT = CB.ROOT
ORDER = ["Столы", "Сидения", "Хранение", "Кровати", "Препятствия"]


def fmt(d):
    return "—" if not d else f"{d['w']}×{d['d']}×{d['h']}"


def main():
    rows = []
    for p in glob.glob(os.path.join(CB.MODELS, "*.json")):
        if p.endswith("index.json"):
            continue
        m = json.load(open(p, encoding="utf-8"))
        glb = os.path.join(CB.MODELS, m["file"])
        t = CB.tris(CB.glb_json(glb), m)
        lo = m.get("lo")
        lo_s = ""
        if lo:
            lp = os.path.join(CB.MODELS, lo["file"])
            lo_s = f"{lo['file']} ({os.path.getsize(lp) / 1024:.0f} КБ, {CB.tris(CB.glb_json(lp), m)} тр.)"
        mm = "фикс. " + fmt(m["size"]) if m.get("fixed") else f"{fmt(m['min'])} … {fmt(m['max'])}"
        rows.append((ORDER.index(m["group"]) if m["group"] in ORDER else 9, m["group"], m["id"], m["name"], m["file"],
                     os.path.getsize(glb) / 1024, t, mm, lo_s, "есть" if m.get("photo") else "нет"))
    rows.sort()
    out = ["| группа | тип | название | файл | КБ | треуг. | мин … макс Ш×Г×В, м | дальний план | фото |",
           "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r[1]} | {r[2]} | {r[3]} | {r[4]} | {r[5]:.1f} | {r[6]} | {r[7]} | {r[8] or '—'} | {r[9]} |")
    total = sum(os.path.getsize(p) for p in glob.glob(os.path.join(CB.MODELS, "*.glb"))) / 2 ** 20
    out.append("")
    out.append(f"Всего: {len(rows)} типов, {len(glob.glob(os.path.join(CB.MODELS, '*.glb')))} файлов .glb, {total:.2f} МБ. "
               "Треугольники — сколько рисуется при размере по умолчанию (с секциями, полками, ящиками). "
               "min/max — оценка, уточнить.")
    rp = os.path.join(ROOT, "README.md")
    s = open(rp, encoding="utf-8").read()
    a, b = s.index("<!-- budget:start -->"), s.index("<!-- budget:end -->")
    s = s[:a] + "<!-- budget:start -->\n" + "\n".join(out) + "\n" + s[b:]
    open(rp, "w", encoding="utf-8").write(s)
    print("\n".join(out[-3:]))


if __name__ == "__main__":
    main()
