"""Лист скриншотов теста min/max: python scripts/variant_sheet.py <имя> id1 id2 ...
-> renders/variants/_<имя>_minmax.jpg (по 2 типа в ряд: min | max | min | max)."""
import os
import sys

from PIL import Image, ImageDraw

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
V = os.path.join(ROOT, "renders", "variants")


def main(name, ids, tags=("min", "max"), w=330, h=270):
    cells = [(i, t) for i in ids for t in tags if os.path.exists(os.path.join(V, f"{i}_{t}.png"))]
    cols = 4
    rows = (len(cells) + cols - 1) // cols
    c = Image.new("RGB", (cols * w, rows * (h + 4)), "white")
    d = ImageDraw.Draw(c)
    for k, (i, t) in enumerate(cells):
        im = Image.open(os.path.join(V, f"{i}_{t}.png")).convert("RGB").resize((w, h))
        x, y = (k % cols) * w, (k // cols) * (h + 4)
        c.paste(im, (x, y))
        d.text((x + 5, y + 4), f"{i} {t}", fill="black")
    out = os.path.join(V, f"_{name}_minmax.jpg")
    c.save(out, quality=85)
    print(out)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
