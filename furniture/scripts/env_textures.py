"""Текстуры окружения (пол, стены, потолок, двери) — собственная процедурная генерация
(numpy, периодический шум в частотной области => все карты бесшовные). Никаких
внешних библиотек текстур.

    python scripts/env_textures.py        -> textures/env/*.jpg + textures/env/env_catalog.json

Для каждого покрытия пола: base 1024 px (+ base_512 для слабых устройств),
normal 512 px, roughness/metalness, tileMm — реальный размер плитки текстуры
(планировщик ставит texture.repeat = размер_комнаты_м * 1000 / tileMm).
Цвета подобраны в тёплой нейтральной гамме, как ЛДСП из textures/catalog.json.
"""
import json
import os

import numpy as np
from PIL import Image

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = os.path.join(ROOT, "textures", "env")
GEN = "сгенерирована скриптом scripts/env_textures.py (собственная процедурная генерация)"


# ------------------------------------------------------------------ базовые функции
def pnoise(h, w, fx, fy, seed):
    rng = np.random.default_rng(seed)
    n = rng.standard_normal((h, w))
    ky = np.fft.fftfreq(h)[:, None] * h
    kx = np.fft.fftfreq(w)[None, :] * w
    r = np.real(np.fft.ifft2(np.fft.fft2(n) * np.exp(-((kx / fx) ** 2 + (ky / fy) ** 2))))
    return (r - r.mean()) / (r.std() + 1e-9)


def normal_from_height(h, strength):
    du = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5
    dv = -(np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5
    n = np.dstack([-du * strength, -dv * strength, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return ((n * 0.5 + 0.5) * 255).clip(0, 255).astype(np.uint8)


def rgb(c):
    return np.array(c, np.float32) / 255.0


def save(arr, name, q=82, size=None, normal=False):
    os.makedirs(OUT, exist_ok=True)
    a = arr if arr.dtype == np.uint8 else (np.clip(arr, 0, 1) * 255).astype(np.uint8)
    im = Image.fromarray(a)
    if size and im.size[0] != size:
        im = im.resize((size, size), Image.LANCZOS)
    p = os.path.join(OUT, name)
    im.save(p, quality=q, subsampling=0 if normal else 2, optimize=True)
    return os.path.getsize(p)


def down(h, n):
    """Уменьшение карты высот (среднее) до n×n — для нормалей 512 px."""
    k = h.shape[0] // n
    return h.reshape(n, k, n, k).mean(axis=(1, 3))


# ------------------------------------------------------------------ древесина
def wood_field(H, W, light, dark, seed, figure=1.0):
    """Периодическое поле древесины, волокна вдоль оси x. Возвращает (rgb, высоту)."""
    warp = pnoise(H, W, 1.5, 4, seed) * 0.05 + pnoise(H, W, 3, 10, seed + 9) * 0.012
    v = np.arange(H)[:, None] / H + warp
    ring = (0.5 + 0.5 * np.sin(2 * np.pi * v * 14 + pnoise(H, W, 1.5, 3, seed + 1) * 3.0)) ** 4
    bands = pnoise(H, W, 3, 30, seed + 2)
    streak = np.clip(pnoise(H, W, 3, 140, seed + 3) - 0.5, 0, None)
    fib = pnoise(H, W, 5, 300, seed + 4)
    pores = np.clip(-pnoise(H, W, 220, 420, seed + 5) - 1.4, 0, None)
    t = np.clip(0.5 + figure * (0.16 * bands + 0.3 * ring + 0.1 * streak - 0.17) + 0.035 * fib + 0.2 * pores, 0, 1)
    col = light[None, None] * (1 - t[..., None]) + dark[None, None] * t[..., None]
    hgt = 0.25 * fib - 1.2 * pores
    return col, hgt


def planks(tile_mm, pw_mm, light, dark, seed, n=1024, figure=1.0, tone=0.07, halves=0.35):
    """Ламинат/доска: ряды досок шириной pw_mm, длина доски = плитке (или половине),
    стыки со случайным сдвигом (периодично). Волокна вдоль доски (ось x)."""
    rng = np.random.default_rng(seed)
    rows = int(round(tile_mm / pw_mm))
    px = n / rows
    FW = n // 2                     # поле шириной в период выборки (xs*0.5) -> бесшовно по x
    F, FH = wood_field(512, FW, light, dark, seed, figure)
    col = np.zeros((n, n, 3), np.float32)
    hgt = np.zeros((n, n), np.float32)
    seam = np.zeros((n, n), np.float32)
    xs = np.arange(n)
    for r in range(rows):
        y0, y1 = int(round(r * px)), int(round((r + 1) * px))
        off = rng.integers(0, n)
        cuts = [off, off + n // 2] if rng.random() < halves else [off]
        cuts = sorted(c % n for c in cuts)
        seg_id = np.searchsorted(cuts, xs, side="right") % len(cuts)
        for k in range(len(cuts)):
            m = seg_id == k
            sx, sy = rng.integers(0, FW), rng.integers(0, 512 - (y1 - y0))
            ys = np.arange(y0, y1)
            src_x = (xs[m] // 2 + sx) % FW      # длинное волокно, период = n
            block = F[sy:sy + (y1 - y0)][:, src_x]
            hb = FH[sy:sy + (y1 - y0)][:, src_x]
            g = 1 + (rng.random() - 0.5) * 2 * tone
            col[y0:y1][:, m] = block * g
            hgt[y0:y1][:, m] = hb
        # швы: продольный (низ ряда) и торцевые стыки
        seam[y0, :] = 1
        if y0 + 1 < n:
            seam[y0 + 1, :] = 0.5
        for c in cuts:
            seam[y0:y1, c % n] = 1
            seam[y0:y1, (c + 1) % n] = 0.5
    return col, hgt, seam


def herringbone(W_mm, k, light, dark, seed, n=1024, tone=0.08):
    """Ёлочка: доски L = k·W под 45°. Решётка t1=(W,W), t2=(L,−L) (в осях досок);
    в повернутых на 45° осях период √2·W × √2·L, плитка = √2·L (k периодов)."""
    rng = np.random.default_rng(seed)
    L = k * W_mm
    tile = np.sqrt(2) * L
    F, FH = wood_field(256, 2048, light, dark, seed)
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) * (tile / n)
    u = (xx - yy) / np.sqrt(2)          # обратно в оси досок
    v = (xx + yy) / np.sqrt(2)
    t1, t2 = np.array([W_mm, W_mm]), np.array([L, -L])
    M = np.linalg.inv(np.stack([t1, t2], 1))
    a = M[0, 0] * u + M[0, 1] * v
    b = M[1, 0] * u + M[1, 1] * v
    col = np.zeros((n, n, 3), np.float32)
    hgt = np.zeros((n, n), np.float32)
    seam = np.ones((n, n), np.float32)
    done = np.zeros((n, n), bool)
    ids = {}
    for da in range(-(k + 2), 3):          # у вертикальной доски сдвиг по t1 до k/2+1 периодов
        for db in range(-2, 3):
            ia, ib = np.floor(a) + da, np.floor(b) + db
            lu = u - ia * t1[0] - ib * t2[0]
            lv = v - ia * t1[1] - ib * t2[1]
            for kind in (0, 1):
                if kind == 0:   # горизонтальная доска [0,L]×[0,W]
                    m = (lu >= 0) & (lu < L) & (lv >= 0) & (lv < W_mm) & ~done
                    along, across = lu, lv
                else:            # вертикальная [L,L+W]×[W−L,W]
                    m = (lu >= L) & (lu < L + W_mm) & (lv >= W_mm - L) & (lv < W_mm) & ~done
                    along, across = lv - (W_mm - L), lu - L
                if not m.any():
                    continue
                # индекс доски по модулю периода плитки -> бесшовно
                key = ((ia[m] % k).astype(int) * 2 + kind)
                for kk in np.unique(key):
                    if kk not in ids:
                        ids[kk] = (rng.integers(0, 2048), rng.integers(0, 256 - 64), 1 + (rng.random() - 0.5) * 2 * tone)
                sel = np.where(m)
                kv = key
                sx = np.array([ids[q][0] for q in kv])
                sy = np.array([ids[q][1] for q in kv])
                g = np.array([ids[q][2] for q in kv])
                ax = ((along[m] / L) * 2048 * 0.4 + sx).astype(int) % 2048
                ay = ((across[m] / W_mm) * 60 + sy).astype(int) % 256
                col[sel] = F[ay, ax] * g[:, None]
                hgt[sel] = FH[ay, ax]
                ed = np.minimum.reduce([along[m], L - along[m], across[m], W_mm - across[m]])
                seam[sel] = np.clip(1 - ed / (tile / n * 1.4), 0, 1)
                done |= m
    return col, hgt, seam, tile


def floor_wood(name, col, hgt, seam, seam_dark=0.45, nstr=2.2):
    c = col * (1 - seam_dark * seam[..., None])
    h = hgt * 0.4 - 3.0 * seam
    return c, down(h, 512), nstr


# ------------------------------------------------------------------ камень, бетон, текстиль
def tiles(tile_mm, cnt, grout_mm, base, var, grout, seed, n=1024, speck=0.05):
    """Плитка cnt×cnt в текстуре; швы grout_mm."""
    rng = np.random.default_rng(seed)
    px = n / cnt
    gp = grout_mm / tile_mm * px
    yy, xx = np.mgrid[0:n, 0:n]
    fx, fy = (xx % px), (yy % px)
    d = np.minimum.reduce([fx, px - fx, fy, px - fy])
    g = np.clip(1 - (d - gp / 2) / 1.2, 0, 1)
    cloud = pnoise(n, n, 8, 8, seed) * 0.2 + pnoise(n, n, 40, 40, seed + 1) * 0.35 + pnoise(n, n, 140, 140, seed + 3) * 0.2
    sp = np.clip(pnoise(n, n, 300, 300, seed + 2) - 1.6, 0, None)
    tid = (yy // px).astype(int) * cnt + (xx // px).astype(int)
    jitter = rng.normal(0, 1, cnt * cnt)[tid] * 0.5
    t = cloud * var + jitter * var * 0.6 - sp * speck
    col = base[None, None] * (1 + t[..., None])
    col = col * (1 - g[..., None]) + grout[None, None] * g[..., None]
    h = 0.15 * cloud - 2.5 * g
    return col, down(h, 512)


def concrete(base, seed, n=1024):
    c1 = pnoise(n, n, 3, 3, seed)
    c2 = pnoise(n, n, 18, 18, seed + 1)
    c3 = pnoise(n, n, 120, 120, seed + 2)
    pores = np.clip(-pnoise(n, n, 260, 260, seed + 3) - 1.9, 0, None)
    t = 0.05 * c1 + 0.035 * c2 + 0.015 * c3 - 0.25 * pores
    col = base[None, None] * (1 + t[..., None])
    h = 0.3 * c3 - 2 * pores
    return col, down(h, 512)


def carpet(base, seed, n=1024, cnt=2):
    """Ковровая плитка 500×500, укладка «паркетом» (через одну повёрнута на 90°)."""
    px = n // cnt
    yy, xx = np.mgrid[0:n, 0:n]
    rot = ((yy // px) + (xx // px)) % 2 == 1
    a = pnoise(n, n, 20, 260, seed)          # строчки вдоль x
    b = pnoise(n, n, 260, 20, seed + 1)      # строчки вдоль y
    stripe = np.where(rot, b, a)
    loops = pnoise(n, n, 380, 380, seed + 2)
    mott = pnoise(n, n, 5, 5, seed + 3)
    t = 0.05 * stripe + 0.07 * loops + 0.03 * mott
    col = base[None, None] * (1 + t[..., None])
    h = 0.6 * pnoise(n, n, 160, 160, seed + 4) + 0.4 * stripe       # нормаль мягче (вес файла)
    return col, down(h, 512)


def pvc(base, seed, n=1024):
    """ПВХ/линолеум офисный: однородная основа с мелкой разноцветной крошкой."""
    rng = np.random.default_rng(seed)
    col = np.repeat(np.repeat(base[None, None], n, 0), n, 1).copy()
    col *= (1 + 0.012 * pnoise(n, n, 6, 6, seed) + 0.01 * pnoise(n, n, 60, 60, seed + 5))[..., None]
    for i, tint in enumerate(([0.82, 0.8, 0.77], [1.12, 1.1, 1.06], [0.95, 0.9, 0.82])):
        m = pnoise(n, n, 160, 160, seed + 10 + i) > 2.0
        col[m] *= np.array(tint, np.float32)
    h = 0.2 * pnoise(n, n, 200, 200, seed + 20)
    return col, down(h, 512)


# ------------------------------------------------------------------ стены, потолок, двери
def paint_normal():
    h = pnoise(256, 256, 40, 40, 71) * 0.6 + pnoise(256, 256, 90, 90, 72) * 0.4
    return save(normal_from_height(h, 0.35), "wall_paint_normal.jpg", 80, normal=True)


def armstrong():
    """Подвесной потолок Армстронг 600×600: 2×2 плиты, Т-профиль 15 мм, «червоточины»."""
    n = 512
    px = n // 2
    yy, xx = np.mgrid[0:n, 0:n]
    fx, fy = xx % px, yy % px
    d = np.minimum.reduce([fx, px - fx, fy, px - fy])
    prof = 15 / 600 * px / 2
    grid = (d < prof).astype(np.float32)
    shade = np.clip(1 - (d - prof) / 3.0, 0, 1) * (d >= prof)          # тень у профиля
    pits = np.clip(-pnoise(n, n, 120, 120, 81) - 1.5, 0, None) + np.clip(-pnoise(n, n, 60, 200, 82) - 2.0, 0, None)
    tile = 0.95 - 0.12 * pits - 0.05 * shade
    col = np.dstack([tile * 0.99, tile * 0.99, tile * 0.975])
    col[grid > 0] = [0.93, 0.93, 0.92]
    s1 = save(col, "ceil_armstrong.jpg", 82)
    h = -1.5 * shade - 0.8 * pits + 0.6 * grid
    s2 = save(normal_from_height(h, 1.2), "ceil_armstrong_normal.jpg", 80, normal=True)
    return s1, s2


def door_panel():
    """Нормал-карта полотна с двумя филёнками (на всё полотно, не плитка). 256×640."""
    W, H = 256, 640
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    h = np.zeros((H, W), np.float32)
    for y0, y1 in ((60, 300), (340, 580)):
        x0, x1 = 48, W - 48
        d = np.minimum.reduce([xx - x0, x1 - xx, yy - y0, y1 - yy])
        inside = d > 0
        bev = np.clip(d / 10.0, 0, 1)
        h += np.where(inside, -1.0 + bev * 0.6, 0)
    return save(normal_from_height(h * 3, 1.0), "door_panel_normal.jpg", 85, normal=True)


# ------------------------------------------------------------------ каталог полов
FLOORS = [
    # key, name, kind, params, tileMm, rough
    ("oak", "Ламинат «Дуб натуральный» 1351×193", "planks", dict(tile=1351, pw=193, light=(206, 172, 128), dark=(158, 118, 80), seed=101), 1351, 0.48),
    ("birch", "Ламинат светлый «Дуб беленый» 1200×150", "planks", dict(tile=1200, pw=150, light=(228, 214, 190), dark=(196, 178, 152), seed=102, figure=0.7), 1200, 0.5),
    ("walnut", "Доска «Орех» широкая 1800×225", "planks", dict(tile=1800, pw=225, light=(126, 86, 58), dark=(70, 44, 29), seed=103), 1800, 0.42),
    ("herring", "Паркет ёлочка дуб 600×100", "herring", dict(W=100, k=6, light=(200, 160, 110), dark=(150, 108, 68), seed=104), None, 0.4),
    ("tile", "Керамогранит светлый 600×600", "tiles", dict(tile=600, cnt=2, grout=2.5, base=(214, 211, 204), var=0.04, grout_c=(178, 175, 170), seed=105), 1200, 0.32),
    ("tile_dark", "Керамогранит графит 600×600", "tiles", dict(tile=600, cnt=2, grout=2.5, base=(78, 78, 80), var=0.07, grout_c=(52, 52, 54), seed=106), 1200, 0.38),
    ("grey", "Микроцемент серый", "concrete", dict(base=(168, 166, 160), seed=107), 2000, 0.72),
    ("carpet", "Ковролин офисный серый (плитка 500×500)", "carpet", dict(base=(108, 110, 114), seed=108), 1000, 0.95),
    ("pvc", "ПВХ / линолеум офисный", "pvc", dict(base=(190, 186, 176), seed=109), 1000, 0.55),
]


# Светлота пола (L*, CIELAB) подобрана так, чтобы пол отличался от декоров палитры мебели
# (венге 10, антрацит 25, орех 31, серый 61, дуб сонома светлый 71, белый 93) не меньше чем на ~10:
# иначе мебель «сливается» с полом. Свободные полосы: 41–51 и 80–83.
TARGET_L = {"oak": 51, "birch": 82, "walnut": 43, "herring": 48, "tile": 82,
            "tile_dark": 42, "grey": 50, "carpet": 46, "pvc": 49}


def lstar(col):
    c = np.clip(col, 0, 1)
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    Y = c[..., 0] * 0.2126 + c[..., 1] * 0.7152 + c[..., 2] * 0.0722
    f = np.where(Y > 0.008856, np.cbrt(Y), 7.787 * Y + 16 / 116)
    return float((116 * f - 16).mean())


def tone_to(col, L):
    """Сдвиг светлоты к цели L*: темнее — умножением, светлее — «к белому» (рисунок и швы сохраняются)."""
    L0 = lstar(col)
    if abs(L0 - L) < 0.3:
        return col
    dark = L < L0
    lo, hi = 0.0, 1.0
    for _ in range(30):
        k = (lo + hi) / 2
        c = col * k if dark else 1 - (1 - col) * k
        brighter = lstar(c) > L
        if dark:
            hi, lo = (k, lo) if brighter else (hi, k)
        else:
            lo, hi = (k, hi) if brighter else (lo, k)
    return c


def main():
    os.makedirs(OUT, exist_ok=True)
    cat = {"note": "Все текстуры окружения " + GEN + ". tileMm — реальный размер плитки текстуры.",
           "floors": [], "wall": {}, "ceiling": {}, "door": {}}
    for key, name, kind, P, tile_mm, rough in FLOORS:
        nstr = 1.0
        if kind == "planks":
            col, hgt, seam = planks(P["tile"], P["pw"], rgb(P["light"]), rgb(P["dark"]), P["seed"], figure=P.get("figure", 1.0))
            col, h, nstr = floor_wood(key, col, hgt, seam)
            nscale = 0.5
        elif kind == "herring":
            col, hgt, seam, tile_mm = herringbone(P["W"], P["k"], rgb(P["light"]), rgb(P["dark"]), P["seed"])
            tile_mm = round(float(tile_mm), 1)
            col, h, nstr = floor_wood(key, col, hgt, seam)
            nscale = 0.5
        elif kind == "tiles":
            col, h = tiles(P["tile"], P["cnt"], P["grout"], rgb(P["base"]), P["var"], rgb(P["grout_c"]), P["seed"])
            nstr, nscale = 2.5, 0.6
        elif kind == "concrete":
            col, h = concrete(rgb(P["base"]), P["seed"])
            nstr, nscale = 1.0, 0.35
        elif kind == "carpet":
            col, h = carpet(rgb(P["base"]), P["seed"])
            nstr, nscale = 1.6, 0.7
        else:
            col, h = pvc(rgb(P["base"]), P["seed"])
            nstr, nscale = 0.8, 0.25
        col = tone_to(col, TARGET_L[key])
        b = save(col, f"floor_{key}.jpg", 80)
        b5 = save(col, f"floor_{key}_512.jpg", 80, size=512)
        nm = save(normal_from_height(h, nstr), f"floor_{key}_normal.jpg", 58 if key == "carpet" else 78, normal=True)
        mean = (np.clip(col, 0, 1).reshape(-1, 3).mean(0) * 255).astype(int)
        cat["floors"].append({"id": key, "name": name, "base": f"floor_{key}.jpg", "base512": f"floor_{key}_512.jpg",
                              "normal": f"floor_{key}_normal.jpg", "normalScale": nscale, "rough": rough, "metal": 0.0,
                              "tileMm": tile_mm, "avgHex": "#%02x%02x%02x" % tuple(mean), "generated": True,
                              "kb": {"base": b // 1024, "base512": b5 // 1024, "normal": nm // 1024}})
        print(f"{key:10} base {b // 1024:4} КБ  512 {b5 // 1024:3} КБ  normal {nm // 1024:3} КБ  tile {tile_mm} мм")
    w = paint_normal()
    cat["wall"] = {"normal": "wall_paint_normal.jpg", "tileMm": 400, "normalScale": 0.08, "rough": 0.88,
                   "presets": [["#f2f1ed", "Белый"], ["#dcdcd9", "Светло-серый"], ["#e3d6c3", "Бежевый"],
                               ["#4a4d52", "Графит"], ["#2f4157", "Глубокий синий"], ["#6f8a72", "Зелёный"]],
                   "kb": w // 1024}
    s1, s2 = armstrong()
    cat["ceiling"] = {"armstrong": {"base": "ceil_armstrong.jpg", "normal": "ceil_armstrong_normal.jpg", "tileMm": 1200,
                                    "rough": 0.95, "kb": [s1 // 1024, s2 // 1024]},
                      "smooth": {"color": "#f7f7f5", "rough": 0.95}}
    d = door_panel()
    cat["door"] = {"normal": "door_panel_normal.jpg", "leafColor": "#ece8e1", "rough": 0.45, "kb": d // 1024}
    json.dump(cat, open(os.path.join(OUT, "env_catalog.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    tot = sum(os.path.getsize(os.path.join(OUT, f)) for f in os.listdir(OUT))
    print(f"стены {w // 1024} КБ, потолок {s1 // 1024}+{s2 // 1024} КБ, дверь {d // 1024} КБ; всего {tot / 2 ** 20:.2f} МБ")


if __name__ == "__main__":
    main()
