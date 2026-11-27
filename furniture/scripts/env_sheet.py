"""Листы теста окружения: renders/env/_<стиль>.jpg (3×3 покрытия) + _eye.jpg.
python scripts/env_sheet.py"""
import json
import os

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
E = os.path.join(ROOT, "renders", "env")
cat = json.load(open(os.path.join(ROOT, "textures", "env", "env_catalog.json"), encoding="utf-8"))
names = {f["id"]: f["name"] for f in cat["floors"]}
for tag, title in (("natural", "Естественный"), ("volume", "Объёмный"), ("soft", "Мягкий")):
    ims = [(f["id"], os.path.join(E, f"{f['id']}_{tag}.png")) for f in cat["floors"]]
    ims = [(k, p) for k, p in ims if os.path.exists(p)]
    if not ims:
        continue
    w0, h0 = Image.open(ims[0][1]).size
    box = (int(w0 * 0.06), int(h0 * 0.1), int(w0 * 0.97), int(h0 * 0.82))       # без панелей интерфейса
    cw, chh = 620, int(620 * (box[3] - box[1]) / (box[2] - box[0]))
    sheet = Image.new("RGB", (3 * cw, 3 * (chh + 26)), "white")
    d = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15)
    except OSError:
        font = None
    for i, (k, p) in enumerate(ims):
        im = Image.open(p).convert("RGB").crop(box).resize((cw, chh))
        x, y = (i % 3) * cw, (i // 3) * (chh + 26)
        sheet.paste(im, (x, y + 24))
        d.text((x + 6, y + 4), f"{k}: {names[k]} — свет «{title}»", fill="black", font=font)
    sheet.save(os.path.join(E, f"_{tag}.jpg"), quality=86)
    print(os.path.join(E, f"_{tag}.jpg"))
