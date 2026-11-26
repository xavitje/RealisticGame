"""Niveau 3: decal textures (plain Python + Pillow + numpy). Own work, no external images.

Usage: python tools/aging/make_decals.py
Writes assets/decals/:
  label_lowland.png   12 x 8 cm fruit-crate label, 100 px/cm, RGBA. FAKE brand ("Lowland Fruit", the studio's own
                      name), fake barcode (random bars, not a valid EAN). Font: Pillow's built-in Aileron Regular (CC0).
  crack_<i>.png       2 x 2 m asphalt crack masks, 1 mm/px: R = crack (1 = open), G = soft halo (dirt/weeds), B = 0.
                      Random walk with branches; every crack has its own direction, so no two decals look alike.
"""
import math
import pathlib
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "assets" / "decals"
N_CRACKS = 6
CRACK_PX = 2048            # 2 m at ~1 mm/px


def label():
    w, h = 1200, 800
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=28, fill=(244, 241, 232, 255))
    green, ink = (40, 96, 52, 255), (30, 30, 30, 255)
    d.rounded_rectangle((26, 26, w - 27, h - 27), radius=20, outline=green, width=8)
    d.rectangle((26, 26, w - 27, 200), fill=green)
    f = lambda s: ImageFont.load_default(size=s)  # noqa: E731  Aileron Regular (CC0)
    d.text((w // 2, 112), "LOWLAND FRUIT", font=f(104), fill=(244, 241, 232, 255), anchor="mm")
    rows = [("Product", "Appels - Elstar"), ("Klasse", "I"), ("Herkomst", "Nederland"), ("Netto", "12 kg"),
            ("Partij", "0417-B")]
    for i, (k, v) in enumerate(rows):
        y = 250 + i * 62
        d.text((70, y), k, font=f(44), fill=ink)
        d.text((330, y), v, font=f(48), fill=ink)
    rng = random.Random(3)  # fake barcode: random bar widths, digits are not a valid code
    x = 820
    while x < 1120:
        bw = rng.choice((3, 3, 5, 8))
        if rng.random() < 0.55:
            d.rectangle((x, 300, x + bw, 560), fill=ink)
        x += bw + rng.choice((3, 4, 6))
    d.text((970, 600), "".join(str(rng.randrange(10)) for _ in range(12)), font=f(30), fill=ink, anchor="mm")
    d.text((w // 2, 720), "Bewaren tussen 1 en 4 graden", font=f(36), fill=green, anchor="mm")
    im.save(OUT / "label_lowland.png")
    print("ok label_lowland.png")


def crack(seed):
    rng = random.Random(seed)
    s = CRACK_PX
    im = Image.new("L", (s, s), 0)
    d = ImageDraw.Draw(im)

    def walk(x, y, ang, length, width, depth):
        steps, wander = int(length / 6), 0.0
        for _ in range(steps):
            # main direction with a slow, mean-reverting wander (no loops), an occasional kink, and per-step
            # jaggedness that does not accumulate (the crack runs around stones in the aggregate)
            wander = 0.92 * wander + rng.gauss(0, 0.06)
            if rng.random() < 0.012:
                ang += rng.gauss(0, 0.45)
            a = ang + wander + rng.gauss(0, 0.35)
            nx, ny = x + 6 * math.cos(a), y + 6 * math.sin(a)
            d.line((x, y, nx, ny), fill=255, width=max(1, round(width)))
            x, y = nx, ny
            width = max(1.0, width * rng.uniform(0.985, 1.005))
            if not (40 < x < s - 40 and 40 < y < s - 40):
                return
            if depth < 2 and rng.random() < 0.018:      # side branch, thinner, splits off at 25-70 degrees
                walk(x, y, ang + rng.choice((-1, 1)) * rng.uniform(0.45, 1.2), length * rng.uniform(0.2, 0.45),
                     width * 0.6, depth + 1)

    ang = rng.uniform(0, 2 * math.pi)
    cx, cy = s / 2 - 0.4 * s * math.cos(ang), s / 2 - 0.4 * s * math.sin(ang)
    walk(cx, cy, ang, s * rng.uniform(0.7, 0.95), rng.uniform(5, 11), 0)
    core = np.asarray(im, dtype=np.float32) / 255
    halo = np.asarray(im.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(14)), dtype=np.float32) / 255
    halo = np.clip(halo * 2.2, 0, 1)
    rgb = np.stack([core, halo, np.zeros_like(core)], axis=-1)
    Image.fromarray((rgb * 255).astype(np.uint8)).save(OUT / f"crack_{seed}.png")
    cover = core.mean() * 100
    assert 0.05 < cover < 6, f"crack_{seed}: {cover:.2f}% open, expected a thin crack"
    print(f"ok crack_{seed}.png ({cover:.2f}% open)")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    label()
    for i in range(N_CRACKS):
        crack(i)
