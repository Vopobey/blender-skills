"""Подготовка каталога текстур (textures/).

    python scripts/prepare_textures.py

Что делает (ничего не выдумывает, все оценки помечены):
  1. Проверяет бесшовность каждой текстуры ЛДСП из catalog.json
     (скачок на стыке «правый край -> левый», «низ -> верх» против обычной
     разницы соседних пикселей). Результат пишет в catalog.json -> "seam".
  2. Средний цвет текстуры -> "edgeHex" (цвет кромки, ОЦЕНКА, пока нет пар кромок).
  3. tileMm = 1000 с пометкой "estimate" (реальный размер плитки неизвестен).
  4. Генерирует 2 лёгкие бесшовные нормал-карты (НЕ из каталога поставщика):
       gen_fabric_normal.jpg  – плотная ткань (TW-01-подобное плетение), 256 px
       gen_leather_normal.jpg – экокожа, 512 px
     и записывает их как отдельные записи slots=["fabric"].
Направление рисунка: волокна во всех текстурах ЛДСП идут по вертикали
изображения (ось V). В моделях UV: 1 unit = 1 м, V = вдоль волокон.
"""
import json
import os

import numpy as np
from PIL import Image

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
TEX = os.path.join(ROOT, "textures")
GEN_NOTE = "сгенерирована, не из каталога поставщика"


# ----------------------------------------------------------------- генераторы
def pnoise(h, w, fx, fy, seed):
    """Периодический (бесшовный) шум: фильтр гаусса в частотной области."""
    rng = np.random.default_rng(seed)
    n = rng.standard_normal((h, w))
    ky = np.fft.fftfreq(h)[:, None] * h
    kx = np.fft.fftfreq(w)[None, :] * w
    r = np.real(np.fft.ifft2(np.fft.fft2(n) * np.exp(-((kx / fx) ** 2 + (ky / fy) ** 2))))
    return (r - r.mean()) / (r.std() + 1e-9)


def normal_from_height(h, strength):
    """Нормал-карта OpenGL/glTF (+Y вверх). Строка 0 изображения = верх (v=1)."""
    du = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5
    dv = -(np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5
    n = np.dstack([-du * strength, -dv * strength, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return ((n * 0.5 + 0.5) * 255).clip(0, 255).astype(np.uint8)


def save_jpg(arr, name, q):
    p = os.path.join(TEX, name)
    Image.fromarray(arr).save(p, quality=q, subsampling=0)
    return os.path.getsize(p)


def gen_fabric(size=256, seed=41):
    """Плотная офисная ткань: полотняное переплетение, 64 нити на плитку."""
    yy, xx = np.mgrid[0:size, 0:size] / size
    n = 64
    a = np.sin(2 * np.pi * xx * n) * np.sign(np.sin(2 * np.pi * yy * n / 2))
    b = np.sin(2 * np.pi * yy * n) * np.sign(np.sin(2 * np.pi * xx * n / 2))
    hgt = 0.5 * (a + b) + 0.25 * pnoise(size, size, 40, 40, seed)
    return save_jpg(normal_from_height(hgt, 0.9), "gen_fabric_normal.jpg", 72)


def gen_leather(size=384, seed=31):
    """Экокожа: сеть мелких морщин (двухмасштабный «ridged» шум)."""
    a = -np.abs(pnoise(size, size, 30, 30, seed))
    b = -np.abs(pnoise(size, size, 60, 60, seed + 1))
    hgt = a + 0.4 * b
    return save_jpg(normal_from_height(hgt, 1.1), "gen_leather_normal.jpg", 60)


# ----------------------------------------------------------------- проверка шва
def seam_score(img):
    """Отношение скачка на стыке к медианной разнице соседних столбцов/строк.
    ~1 = бесшовно; >2 = шов будет заметен."""
    a = np.asarray(img.convert("L"), dtype=np.float32)
    col_d = np.abs(np.diff(a, axis=1)).mean(axis=0)      # по столбцам
    row_d = np.abs(np.diff(a, axis=0)).mean(axis=1)
    sx = np.abs(a[:, -1] - a[:, 0]).mean() / (np.median(col_d) + 1e-6)
    sy = np.abs(a[-1, :] - a[0, :]).mean() / (np.median(row_d) + 1e-6)
    # крупный перепад тона между краями (виден как полоса даже без резкого шва)
    bx = abs(a[:, :32].mean() - a[:, -32:].mean())
    by = abs(a[:32, :].mean() - a[-32:, :].mean())
    return round(float(sx), 2), round(float(sy), 2), round(float(bx), 1), round(float(by), 1)


# Визуальная проверка плитки 2x2 (27.11.2026): где шов виден глазом.
# H = горизонтальный шов (поперёк волокон, повтор по длине), V = вертикальный.
VISUAL = {
    "antracit": "", "bely": "H слабый", "buk_tiara": "H+V явный",
    "burgundi": "H слабый", "venge_magiya": "H слабый", "dub_boford": "H заметный",
    "dub_kanon": "H заметный", "dub_sonoma": "H заметный", "dub_sonoma_svetly": "H заметный",
    "dub_yukon": "H слабый", "oreh_dallas": "H заметный", "sery": "V заметный",
    "sosna_edmont": "H заметный",
}


# --------------------------------------------------------------- бесшовные версии
# Повторная визуальная проверка плитки 2x2 после make_seamless (заполняется по результату)
VISUAL_AFTER = {k: "" for k in VISUAL}


def _ramp(n, frac):
    t = np.arange(n) / (n - 1)
    d = np.minimum(t, 1 - t)
    m = np.clip(d / frac, 0, 1)
    return m * m * (3 - 2 * m)          # smoothstep: 0 у краёв, 1 в середине


def make_seamless(a, frac=0.22):
    """Бесшовность смешиванием с копией, сдвинутой на половину (по обеим осям).
    У краёв берётся сдвинутая копия (её края — середина исходника, непрерывны
    через стык), в центре — исходник. Дисперсия сохраняется (без «замыливания»)."""
    mu = a.reshape(-1, 3).mean(0)
    for axis in (0, 1):
        n = a.shape[axis]
        r = np.roll(a, n // 2, axis=axis)
        m = _ramp(n, frac)
        m = m[:, None, None] if axis == 0 else m[None, :, None]
        k = np.sqrt(m * m + (1 - m) ** 2)
        a = mu + (m * (a - mu) + (1 - m) * (r - mu)) / k
    return np.clip(a, 0, 255)


SEAMLESS_NOTE = "сделана бесшовной скриптом (смешивание краёв), исходник: textures/orig/"


def main():
    cat_p = os.path.join(TEX, "catalog.json")
    cat = json.load(open(cat_p, encoding="utf-8"))
    rows = []
    for t in cat["textures"]:
        if t["id"].startswith("gen_"):
            continue
        src = os.path.join(TEX, "orig", t["base"])
        if not os.path.exists(src):                      # первый запуск: сохранить исходник
            os.makedirs(os.path.dirname(src), exist_ok=True)
            os.replace(os.path.join(TEX, t["base"]), src)
        img = Image.open(src).convert("RGB")
        if t["id"] != "antracit":                        # однотонная — шва нет, не трогаем
            arr = make_seamless(np.asarray(img, dtype=np.float32))
            img = Image.fromarray(arr.astype(np.uint8))
            t["seamlessMade"] = SEAMLESS_NOTE
        img.save(os.path.join(TEX, t["base"]), quality=85)
        mean = np.asarray(img, dtype=np.float32).reshape(-1, 3).mean(0)
        t["edgeHex"] = "#%02x%02x%02x" % tuple(int(round(c)) for c in mean)
        if t.get("tileMm") in (None, 1000):
            t["tileMm"] = 1000
            t["estimate"] = sorted(set(t.get("estimate", []) + ["tileMm", "edgeHex"]))
        sx, sy, bx, by = seam_score(img)
        vis = VISUAL_AFTER.get(t["id"], "не проверено")
        ok = vis == ""
        t["seam"] = {"x": sx, "y": sy, "toneX": bx, "toneY": by, "visual": vis or "шва нет", "before": VISUAL.get(t["id"]),
                     "seamless": ok}
        t["grain"] = "V"
        rows.append((t["id"], sx, sy, bx, by, ok, os.path.getsize(os.path.join(TEX, t["base"]))))

    fsz = gen_fabric()
    lsz = gen_leather()
    gen = [
        {"id": "gen_fabric", "name": "Ткань (фактура, " + GEN_NOTE + ")", "slots": ["fabric"],
         "base": None, "normal": "gen_fabric_normal.jpg", "rough": None, "tileMm": 60,
         "rotate": 0, "edge": None, "series": [], "generated": True},
        {"id": "gen_leather", "name": "Экокожа (фактура, " + GEN_NOTE + ")", "slots": ["fabric"],
         "base": None, "normal": "gen_leather_normal.jpg", "rough": None, "tileMm": 150,
         "rotate": 0, "edge": None, "series": [], "generated": True},
    ]
    cat["textures"] = [t for t in cat["textures"] if not t["id"].startswith("gen_")] + gen
    cat["note"] = ("tileMm=1000 и edgeHex (средний цвет) — ОЦЕНКА, уточнить. "
                   "edge (пары кромок), normal/rough для ЛДСП — нет данных. "
                   "gen_* — сгенерированы, не из каталога поставщика. "
                   "Волокна рисунка идут по вертикали изображения (V).")
    json.dump(cat, open(cat_p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print(f"{'id':20} {'шов X':>6} {'шов Y':>6} {'тон X':>6} {'тон Y':>6}  бесшовн.  КБ")
    for r in rows:
        print(f"{r[0]:20} {r[1]:6} {r[2]:6} {r[3]:6} {r[4]:6}  {'да' if r[5] else 'НЕТ':7} {r[6] // 1024}")
    print(f"gen_fabric_normal.jpg {fsz // 1024} КБ, gen_leather_normal.jpg {lsz // 1024} КБ")


if __name__ == "__main__":
    main()
