"""Tileable PBR texture generator (numpy + PIL).

All textures are periodic (generated in the frequency domain), so they repeat
seamlessly across large panels. Run standalone:

    python scripts/lib/textures.py            # writes into ../../textures/

Each entry of TEXTURES describes the physical size (metres) one tile covers;
lib/common.py uses the same numbers to scale UVs, so texel density is real.
"""
import os
import sys
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "..", "textures"))

# physical tile size in metres (u, v) – shared with common.py
TILE = {
    "wood": (2.0, 1.0),      # 2048x1024 albedo: ~1 mm per pixel
    "leather": (0.25, 0.25),
    "fabric": (0.12, 0.12),
    "plastic": (0.15, 0.15),
    "board": (0.30, 0.30),   # smooth laminate / ЛДСП micro texture
}


def pnoise(h, w, fx, fy, seed):
    """Periodic gaussian-filtered noise. fx/fy = cutoff in cycles per tile."""
    rng = np.random.default_rng(seed)
    n = rng.standard_normal((h, w))
    ky = np.fft.fftfreq(h)[:, None] * h
    kx = np.fft.fftfreq(w)[None, :] * w
    filt = np.exp(-((kx / fx) ** 2 + (ky / fy) ** 2))
    r = np.real(np.fft.ifft2(np.fft.fft2(n) * filt))
    return (r - r.mean()) / (r.std() + 1e-9)


def normal_from_height(h, strength):
    """OpenGL / glTF convention (+Y up). Row 0 of the image = top (v=1)."""
    du = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5
    dv = -(np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5
    n = np.dstack([-du * strength, -dv * strength, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return ((n * 0.5 + 0.5) * 255).clip(0, 255).astype(np.uint8)


def save(arr, name, quality=88):
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, name)
    img = Image.fromarray(arr if arr.ndim == 3 else arr.astype(np.uint8))
    if name.endswith(".jpg"):
        img.save(p, quality=quality, subsampling=0 if "normal" in name else 2)
    else:
        img.save(p)
    print("wrote", p, img.size)


def srgb(c):
    return np.array(c, dtype=np.float32) / 255.0


# ------------------------------------------------------------------ wood
WOODS = {
    #            light            dark            streak amount, seed
    "walnut":  ((128, 76, 48),   (58, 32, 19),   1.0, 11),   # орех
    "sonoma":  ((206, 172, 130), (150, 112, 74), 0.7, 12),   # дуб сонома
    "oaklight":((222, 204, 176), (176, 152, 118), 0.6, 13),  # дуб светлый / беленый
    "wenge":   ((70, 52, 42),    (28, 20, 17),   0.9, 14),   # венге
    "grey_oak":((150, 138, 128), (96, 86, 78),   0.7, 15),   # дуб серый / трюфель
}


def wood(name, w=2048, h=1024):
    light, dark, amt, seed = WOODS[name]
    light, dark = srgb(light), srgb(dark)
    # grain runs along u (x). Low frequency along u, high across v.
    warp = pnoise(h, w, 1.5, 4, seed) * 0.014 + pnoise(h, w, 4, 14, seed + 1) * 0.004
    v = (np.arange(h)[:, None] / h) + warp
    # cathedral-ish growth rings, integer count -> periodic
    ring = 0.5 + 0.5 * np.sin(2 * np.pi * v * 46 + pnoise(h, w, 1.5, 3, seed + 2) * 2.5)
    ring = ring ** 3
    bands = pnoise(h, w, 3, 40, seed + 3)            # colour bands
    fibers = pnoise(h, w, 6, 380, seed + 4)          # fine longitudinal fibres
    streaks = np.clip(pnoise(h, w, 3, 160, seed + 7) - 0.6, 0, None)  # dark straight streaks
    pores = pnoise(h, w, 260, 480, seed + 5)
    pores = np.clip(-pores - 1.4, 0, None)           # sparse dark pore dashes
    t = 0.5 + amt * (0.20 * bands + 0.20 * ring + 0.22 * streaks - 0.16) + 0.07 * fibers + 0.25 * pores
    t = np.clip(t, 0, 1)[..., None]
    col = light * (1 - t) + dark * t
    col *= (1 + 0.04 * pnoise(h, w, 2, 2, seed + 6))[..., None]   # large mottling
    save((col.clip(0, 1) * 255).astype(np.uint8), f"wood_{name}_albedo.jpg", 86)


def wood_normal(w=1024, h=512, seed=21):
    fibers = pnoise(h, w, 5, 190, seed)
    pores = np.clip(-pnoise(h, w, 130, 240, seed + 1) - 1.2, 0, None)
    hgt = 0.35 * fibers - 1.6 * pores
    save(normal_from_height(hgt, 0.9), "wood_normal.jpg", 90)


# ------------------------------------------------------------------ leather (экокожа)
def leather(size=1024, seed=31):
    # creased cell network: ridged noise at two scales
    a = -np.abs(pnoise(size, size, 70, 70, seed))
    b = -np.abs(pnoise(size, size, 150, 150, seed + 1))
    c = pnoise(size, size, 300, 300, seed + 2)
    hgt = 1.0 * a + 0.45 * b + 0.05 * c
    save(normal_from_height(hgt, 1.6), "leather_normal.jpg", 68)


def leather_albedo(color, name, size=1024, seed=31):
    """Colour-specific leather albedo: base colour * creases/mottling."""
    a = -np.abs(pnoise(size, size, 70, 70, seed))
    mott = 1 + 0.035 * pnoise(size, size, 4, 4, seed + 3) + 0.10 * a / 2.5
    col = srgb(color)[None, None, :] * mott[..., None]
    save((col.clip(0, 1) * 255).astype(np.uint8), f"leather_{name}_albedo.jpg", 88)


# ------------------------------------------------------------------ fabric (рогожка / велюр)
def fabric(size=1024, seed=41):
    yy, xx = np.mgrid[0:size, 0:size] / size
    n = 96  # threads per tile
    warp = np.sin(2 * np.pi * xx * n) * np.sign(np.sin(2 * np.pi * yy * n / 2))
    weft = np.sin(2 * np.pi * yy * n) * np.sign(np.sin(2 * np.pi * xx * n / 2))
    hgt = 0.5 * (warp + weft) + 0.35 * pnoise(size, size, 200, 200, seed)
    save(normal_from_height(hgt, 1.2), "fabric_normal.jpg", 78)


# ------------------------------------------------------------------ plastic & board micro texture
def micro(size=512, seed=51):
    save(normal_from_height(pnoise(size, size, 120, 120, seed), 0.6), "plastic_normal.jpg", 80)
    save(normal_from_height(pnoise(size, size, 90, 90, seed + 1) * 0.6, 0.35), "board_normal.jpg", 90)


def build_all():
    for k in WOODS:
        wood(k)
    wood_normal()
    leather()
    for name, c in {"brown": (98, 58, 36), "black": (30, 30, 32), "beige": (214, 200, 176)}.items():
        leather_albedo(c, name)
    fabric()
    micro()


if __name__ == "__main__":
    build_all()
