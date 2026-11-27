"""Niveau 5: leaf-cluster card for the canal trees (plain Python + Pillow + numpy). Own work.

Usage: python tools/facade/make_leaves.py
Writes assets/decals/leaves_elm.png: 1024 x 1024 RGBA, one card = a 0.6 x 0.6 m twig with ~70 elm leaves (6-10 cm, oval with
a pointed tip, toothed look by a darker rim, a vein), varied greens, some yellowing; alpha = leaf shape. Cards like this are
how games make foliage: hundreds of them per tree instead of tens of thousands of single leaves.
"""
import math
import pathlib
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "assets" / "decals" / "leaves_elm.png"   # variants: leaves_elm_<n>.png
PX = 1024
M = PX / 0.6          # pixels per meter


def leaf(d, cx, cy, length, ang, col, rng):
    w = length * rng.uniform(0.48, 0.6)
    pts = []
    for i in range(24):
        t = i / 23
        r = math.sin(math.pi * t) ** 0.8 * w / 2 * (1.0 + 0.15 * (1 - t))   # wider near the base, pointed tip
        pts.append((t * length, r))
    poly = [(x, y) for x, y in pts] + [(x, -y * rng.uniform(0.85, 1.0)) for x, y in reversed(pts)]
    ca, sa = math.cos(ang), math.sin(ang)
    poly = [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in poly]
    d.polygon(poly, fill=col)
    rim = tuple(int(c * 0.75) for c in col[:3]) + (255,)
    d.line(poly + poly[:1], fill=rim, width=2)
    d.line([(cx, cy), (cx + length * 0.92 * ca, cy + length * 0.92 * sa)], fill=tuple(int(c * 1.15) for c in col[:3]) +
           (255,), width=2)


def card(seed, out, hue=1.0):
    rng = random.Random(seed)
    im = Image.new("RGBA", (PX, PX), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # twig: a main stem with side twigs
    stem = [(PX * 0.5, PX * 0.98)]
    for i in range(1, 8):
        x, y = stem[-1]
        stem.append((x + rng.uniform(-40, 40), y - PX * 0.12))
    d.line(stem, fill=(70, 55, 40, 255), width=7)
    tips = []
    for x, y in stem[1:]:
        for side in (-1, 1):
            if rng.random() < 0.8:
                ang = math.radians(-90 + side * rng.uniform(30, 65))
                L = rng.uniform(120, 260)
                ex, ey = x + L * math.cos(ang), y + L * math.sin(ang)
                d.line([(x, y), (ex, ey)], fill=(80, 62, 45, 255), width=4)
                tips.append(((x, y), (ex, ey)))
    greens = [tuple(int(c * f) for c, f in zip(g, (hue, 1.0, 1.0))) for g in
              [(52, 88, 30), (66, 104, 36), (44, 76, 28), (78, 112, 42), (60, 96, 34), (96, 118, 40)]]
    for (x0, y0), (x1, y1) in tips:
        for k in range(rng.randint(5, 8)):
            t = rng.uniform(0.15, 1.0)
            cx, cy = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            base = math.atan2(y1 - y0, x1 - x0)
            ang = base + rng.choice((-1, 1)) * rng.uniform(0.5, 1.3)
            col = rng.choice(greens)
            v = rng.uniform(0.8, 1.15)
            col = tuple(min(255, int(c * v)) for c in col) + (255,)
            leaf(d, cx, cy, rng.uniform(0.06, 0.10) * M, ang, col, rng)
    im = im.filter(ImageFilter.SMOOTH)
    a = np.asarray(im).copy()
    a[..., 3] = np.where(a[..., 3] > 100, 255, 0)     # hard alpha: crisp leaf edges, no grey fringes
    out.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(a).save(out)
    cover = (a[..., 3] > 0).mean()
    assert 0.15 < cover < 0.8, cover
    print(f"[leaves] {out.name}: {cover:.0%} covered")


def fallen(n, out):
    """One fallen elm leaf (256 px = 10 cm): green, yellow or brown, for leaves floating on the canal."""
    rng = random.Random(100 + n)
    im = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    col = [(70, 100, 35), (150, 140, 40), (120, 80, 30), (90, 60, 30)][n % 4]
    leaf(d, 30, 128, 200, rng.uniform(-0.1, 0.1), col + (255,), rng)
    d.line([(10, 128), (32, 128)], fill=(70, 55, 40, 255), width=4)      # stalk
    im.save(out)


def main():
    for n in range(4):
        fallen(n, OUT.with_name(f"leaf_fallen_{n}.png"))
    card(11, OUT)
    # three more twigs (different shape, slightly yellower or bluer greens) so neighbouring cards never repeat
    for n, (seed, hue) in enumerate(((23, 1.0), (37, 1.12), (51, 0.9))):
        card(seed, OUT.with_name(f"leaves_elm_{n}.png"), hue)


if __name__ == "__main__":
    main()
