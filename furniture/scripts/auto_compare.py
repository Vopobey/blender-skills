"""Листы «до / после» автоподбора: python scripts/auto_compare.py renders/auto/before renders/auto/after renders/auto/compare
Для каждой комнаты: строки — сценарии; колонки — до 3D, до план, после 3D, после план; под строкой — главные цифры."""
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

B, A, OUT = sys.argv[1:4]
os.makedirs(OUT, exist_ok=True)
F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 16)
FB = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 20)
MB = {(r["room"], r["scen"]): r for r in json.load(open(os.path.join(B, "_metrics.json"), encoding="utf-8"))["rows"]}
MA = {(r["room"], r["scen"]): r for r in json.load(open(os.path.join(A, "_metrics.json"), encoding="utf-8"))["rows"]}
KEYS = [("overlaps", "пересеч."), ("narrow", "узко"), ("doorBlocked", "дверь"), ("winBlocked", "окно"), ("chairNoDesk", "кресло без стола"),
        ("storeOffWall", "шкаф не у стены"), ("deskUnaligned", "стол вне ряда"), ("lightNotSide", "свет не сбоку"), ("execBackToDoor", "рук. спиной к двери"),
        ("visitorExecSide", "посетитель со стороны рук."), ("screenOnFloor", "экран на полу"), ("loungeScattered", "отдых врозь"), ("rugNotUnder", "ковёр не под")]


def crop(im):
    g = im.convert("L").point(lambda v: 255 if v < 232 else 0)
    bb = g.getbbox() or (0, 0, im.width, im.height)
    return im.crop((max(0, bb[0] - 8), max(0, bb[1] - 8), min(im.width, bb[2] + 8), min(im.height, bb[3] + 8)))


def line(r):
    s = [f"{r['placed']}/{r['total']}"] + [f"{n} {r[k]}" for k, n in KEYS if r.get(k)]
    return " · ".join(s) if len(s) > 1 else s[0] + " · нарушений нет"


rooms = []
for k in MB:
    if k[0] not in rooms:
        rooms.append(k[0])
for R in rooms:
    keys = [k for k in MB if k[0] == R]
    cw, ch = 470, 330
    W = cw * 4 + 40
    sh = Image.new("RGB", (W, 60 + len(keys) * (ch + 70)), "white")
    d = ImageDraw.Draw(sh)
    d.text((10, 10), f"{R}: {MB[keys[0]]['roomName']}", fill="black", font=FB)
    d.text((10 + cw // 2, 38), "ДО", fill=(150, 40, 40), font=FB)
    d.text((cw * 2 + 40 + cw // 2, 38), "ПОСЛЕ", fill=(30, 110, 60), font=FB)
    for i, k in enumerate(keys):
        y = 66 + i * (ch + 70)
        d.text((10, y), MB[k]["scenName"], fill="black", font=FB)
        for j, (D, v) in enumerate([(B, "3d"), (B, "plan"), (A, "3d"), (A, "plan")]):
            p = os.path.join(D, f"{R}_{k[1]}_{v}.png")
            if not os.path.exists(p):
                continue
            im = crop(Image.open(p).convert("RGB"))
            im.thumbnail((cw - 10, ch - 10))
            x = j * cw + (40 if j >= 2 else 0)
            sh.paste(im, (x + (cw - im.width) // 2, y + 28 + (ch - 10 - im.height) // 2))
        d.text((10, y + ch + 28), "до: " + line(MB[k]) + f" · {MB[k]['ms']} мс", fill=(150, 40, 40), font=F)
        if k in MA:
            d.text((cw * 2 + 40, y + ch + 28), "после: " + line(MA[k]) + f" · {MA[k]['ms']} мс", fill=(30, 110, 60), font=F)
        d.line((cw * 2 + 20, y + 20, cw * 2 + 20, y + ch + 50), fill=(200, 200, 200), width=2)
    sh.save(os.path.join(OUT, f"compare_{R}.jpg"), quality=78)
print("ok", len(rooms))
