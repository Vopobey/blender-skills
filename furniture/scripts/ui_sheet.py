"""Листы скриншотов интерфейса: python scripts/ui_sheet.py renders/ui/before -> _sheet_<ширина>.jpg"""
import glob
import os
import sys

from PIL import Image, ImageDraw, ImageFont

D = sys.argv[1]
F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)
for tag in ("pc", "tab", "p390", "p360"):
    fs = sorted(glob.glob(os.path.join(D, f"{tag}_*.png")))
    if not fs:
        continue
    ims = [Image.open(f).convert("RGB") for f in fs]
    cw = 640 if tag in ("pc", "tab") else 300
    cols = 3 if tag in ("pc", "tab") else 5
    th = [int(cw * im.height / im.width) for im in ims]
    rh = max(th) + 30
    rows = (len(ims) + cols - 1) // cols
    sh = Image.new("RGB", (cols * (cw + 8), rows * rh), "white")
    d = ImageDraw.Draw(sh)
    for i, (f, im) in enumerate(zip(fs, ims)):
        x, y = (i % cols) * (cw + 8), (i // cols) * rh
        sh.paste(im.resize((cw, th[i])), (x, y + 26))
        d.text((x + 4, y + 3), os.path.basename(f)[len(tag) + 1:-4], fill="black", font=F)
    out = os.path.join(D, f"_sheet_{tag}.jpg")
    sh.save(out, quality=82)
    print(out)
