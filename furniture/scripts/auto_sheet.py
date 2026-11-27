"""Листы диагностики автоподбора: python scripts/auto_sheet.py renders/auto/before
-> _room_<R>.jpg (строки — сценарии: 3D | план | метрики) и _table.md (таблица метрик)."""
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

D = sys.argv[1]
F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 17)
FB = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 20)
M = json.load(open(os.path.join(D, "_metrics.json"), encoding="utf-8"))["rows"]
COLS = [("overlaps", "пересеч."), ("narrow", "узко"), ("doorBlocked", "дверь"), ("winBlocked", "окно"),
        ("notParallel", "не∥стене"), ("chairNoDesk", "кресло без стола"), ("storeOffWall", "шкаф не у стены"),
        ("deskUnaligned", "стол вне ряда"), ("lightNotSide", "свет не сбоку"), ("execBackToDoor", "рук. спиной к двери"),
        ("visitorFar", "посетитель далеко"), ("visitorExecSide", "посетитель со стороны рук."), ("screenOnFloor", "экран на полу"), ("loungeScattered", "отдых врозь"), ("rugNotUnder", "ковёр не под")]


def crop(im):
    # обрезаем пустой фон вокруг комнаты
    g = im.convert("L").point(lambda v: 255 if v < 232 else 0)
    bb = g.getbbox() or (0, 0, im.width, im.height)
    pad = 12
    return im.crop((max(0, bb[0] - pad), max(0, bb[1] - pad), min(im.width, bb[2] + pad), min(im.height, bb[3] + pad)))


rooms = []
for r in M:
    if r["room"] not in rooms:
        rooms.append(r["room"])
for R in rooms:
    rs = [r for r in M if r["room"] == R]
    cw, ch, tw = 620, 440, 380
    sh = Image.new("RGB", (cw * 2 + tw + 30, 50 + len(rs) * (ch + 14)), "white")
    d = ImageDraw.Draw(sh)
    d.text((10, 12), f"{R}: {rs[0]['roomName']}", fill="black", font=FB)
    for k, r in enumerate(rs):
        y = 50 + k * (ch + 14)
        for j, v in enumerate(("3d", "plan")):
            p = os.path.join(D, f"{R}_{r['scen']}_{v}.png")
            if os.path.exists(p):
                im = crop(Image.open(p).convert("RGB"))
                im.thumbnail((cw - 8, ch))
                sh.paste(im, (j * cw + (cw - im.width) // 2, y + (ch - im.height) // 2))
        x = cw * 2 + 20
        d.text((x, y), r["scenName"], fill="black", font=FB)
        lines = [f"расставлено {r['placed']} из {r['total']}  ·  {r['ms']} мс"]
        if r["fail"]:
            lines.append("не поместилось: " + str(len(r["fail"])))
        if r.get("tight"):
            lines.append(f"сужены проходы у {r['tight']}")
        for key, name in COLS:
            if r.get(key):
                lines.append(f"{name}: {r[key]}")
        for i, t in enumerate(lines):
            d.text((x, y + 32 + i * 22), t, fill=(180, 30, 30) if i and ":" in t else (40, 40, 40), font=F)
    sh.save(os.path.join(D, f"_room_{R}.jpg"), quality=80)

# таблица
hdr = "| Комната | Сценарий | Расставлено | мс | " + " | ".join(n for _, n in COLS) + " |"
out = [hdr, "|" + "---|" * (4 + len(COLS))]
tot = {k: 0 for k, _ in COLS}
for r in M:
    out.append(f"| {r['room']} {r['roomName']} | {r['scenName']} | {r['placed']}/{r['total']} | {r['ms']} | " + " | ".join(str(r.get(k, 0) or "") for k, _ in COLS) + " |")
    for k, _ in COLS:
        tot[k] += r.get(k, 0) or 0
fails = sum(len(r["fail"]) for r in M)
out.append(f"| **Итого** | {len(M)} прогонов | не поместилось {fails} | макс {max(r['ms'] for r in M)} | " + " | ".join(str(tot[k]) for k, _ in COLS) + " |")
open(os.path.join(D, "_table.md"), "w", encoding="utf-8").write("\n".join(out) + "\n")
print("\n".join(out))
