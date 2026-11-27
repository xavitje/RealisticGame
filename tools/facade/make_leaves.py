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
    """One fallen leaf (512 px = 12 cm), as it really lies in a canal in late autumn: elm or plane-tree (lobed) shape,
    green to yellow to brown with a darker rim, veins, brown rot spots and black tar spots, holes eaten by insects,
    a torn edge. Eight variants (n = 0..7)."""
    rng = random.Random(100 + n)
    S = 512
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    mask = Image.new("L", (S, S), 0)          # the leaf outline: veins must not stick out of it
    md = ImageDraw.Draw(mask)
    base = [(95, 110, 40), (165, 150, 45), (150, 105, 40), (115, 75, 35), (175, 120, 40), (95, 65, 35), (135, 125, 45),
            (105, 85, 40)][n % 8]
    if n % 3 == 2:      # plane-tree leaf: five pointed lobes
        cx, cy, R = S / 2, S / 2 + 20, S * 0.42
        pts = []
        for i in range(60):
            a = -math.pi / 2 + 2 * math.pi * i / 60
            lobe = 0.55 + 0.45 * abs(math.cos(2.5 * (a + math.pi / 2))) ** 3
            r = R * lobe * (0.6 if math.sin(a) > 0.7 else 1.0) * rng.uniform(0.96, 1.04)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        d.polygon(pts, fill=base + (255,))
        md.polygon(pts, fill=255)
        md.line([(cx, cy), (cx, cy + R * 0.7)], fill=255, width=7)
        for k in range(5):
            a = -math.pi / 2 + (k - 2) * 0.9
            d.line([(cx, cy), (cx + R * 0.8 * math.cos(a), cy + R * 0.8 * math.sin(a))],
                   fill=tuple(int(c * 1.15) for c in base) + (255,), width=4)
        d.line([(cx, cy), (cx, cy + R * 0.7)], fill=(80, 60, 35, 255), width=7)
    else:               # elm: oval with a drawn-out tip, lop-sided base, double-serrated edge, 12-16 vein pairs
        L, W = S * 0.86, S * rng.uniform(0.40, 0.48)
        x0, cy = 40, S / 2
        top, bot = [], []
        for i in range(121):
            t = i / 120
            w = math.sin(math.pi * min(t * 1.15, 1.0)) ** 0.9 * (1 - 0.35 * max(t - 0.75, 0) / 0.25) * W / 2
            saw = 1.0 - 0.06 * (i % 3 == 0) - 0.03 * (i % 6 == 0)
            top.append((x0 + t * L, cy - w * saw * (1.08 if t < 0.15 else 1.0)))
            bot.append((x0 + t * L, cy + w * saw * (0.85 if t < 0.15 else 1.0)))
        d.polygon(top + bot[::-1], fill=base + (255,))
        md.polygon(top + bot[::-1], fill=255)
        md.line([(10, cy), (x0 + 4, cy)], fill=255, width=8)
        vein = tuple(int(c * 0.8) for c in base) + (255,)
        d.line([(x0, cy), (x0 + L * 0.95, cy)], fill=vein, width=5)
        k = rng.randint(12, 16)
        for i in range(1, k):
            t = i / k
            for sgn in (-1, 1):
                d.line([(x0 + t * L, cy), (x0 + (t + 0.07) * L, cy + sgn * W * 0.42 * math.sin(math.pi * t))], fill=vein, width=2)
        d.line([(10, cy), (x0 + 4, cy)], fill=(70, 55, 40, 255), width=8)
    a = np.asarray(im).astype(np.float32)
    a[..., 3] *= np.asarray(mask) > 0
    inside = a[..., 3] > 0
    yy, xx = np.mgrid[0:S, 0:S]
    noise = Image.effect_noise((S // 32, S // 32), 90).resize((S, S), Image.BICUBIC).filter(ImageFilter.GaussianBlur(12))
    noise = np.asarray(noise).astype(np.float32) / 255
    noise = (noise - noise.min()) / (noise.max() - noise.min() + 1e-6)
    a[..., :3] *= (0.7 + 0.5 * noise)[..., None]                                     # blotchy, not grainy
    edge = np.asarray(Image.fromarray(inside.astype(np.uint8) * 255).filter(ImageFilter.MinFilter(25))) == 0
    a[edge & inside, :3] *= 0.6                                                      # dry brown rim
    for _ in range(rng.randint(3, 12)):                                              # rot and tar spots
        x, y, r = rng.uniform(60, S - 60), rng.uniform(60, S - 60), rng.uniform(5, 30)
        f = np.exp(-((xx - x) ** 2 + (yy - y) ** 2) / (2 * r * r))                  # soft-edged spot
        k = 0.85 if rng.random() < 0.3 else 0.45
        a[..., :3] *= (1 - k * f * inside)[..., None]
    for _ in range(rng.randint(0, 5)):                                               # insect holes and a torn edge
        x, y, r = rng.uniform(60, S - 60), rng.uniform(60, S - 60), rng.uniform(4, 16)
        a[(xx - x) ** 2 + (yy - y) ** 2 < r * r, 3] = 0
    if rng.random() < 0.5:
        x, y = rng.uniform(0, S), rng.choice((0, S))
        a[(xx - x) ** 2 + (yy - y) ** 2 < rng.uniform(40, 110) ** 2, 3] = 0
    a = detail(a, n)
    Image.fromarray(a.clip(0, 255).astype(np.uint8)).save(out)


def detail(a, n):
    """Niveau 7 (Rafi: "the leaves have no texture, just one colour"): 1024 px and the fine structure a real leaf has
    up close - the net of small veins between the side veins, a mottled shift between yellow, red-brown and olive,
    leaf-surface grain and tiny dark specks of fungus."""
    S = 1024
    a = np.asarray(Image.fromarray(a.clip(0, 255).astype(np.uint8)).resize((S, S), Image.LANCZOS)).astype(np.float32)
    inside = (a[..., 3] > 8).astype(np.float32)
    r = np.random.default_rng(200 + n)
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    C = 13.0                                              # vein net: borders of a jittered Voronoi grid (~5 mm cells)
    g = int(S // C) + 2
    jit = r.random((g, g, 2)).astype(np.float32)
    cx, cy = (xx // C).astype(int), (yy // C).astype(int)
    d1 = np.full((S, S), 1e9, np.float32)
    d2 = d1.copy()
    for oy in (-1, 0, 1):
        for ox in (-1, 0, 1):
            nx, ny = np.clip(cx + ox, 0, g - 1), np.clip(cy + oy, 0, g - 1)
            d = np.hypot(xx - (nx + jit[ny, nx, 0]) * C, yy - (ny + jit[ny, nx, 1]) * C)
            d2 = np.where(d < d1, d1, np.minimum(d2, d))
            d1 = np.minimum(d1, d)
    net = np.exp(-((d2 - d1) / 1.4) ** 2)
    a[..., :3] *= (1 - 0.10 * net * inside)[..., None]

    def smooth(scale, seed):
        im = Image.fromarray((np.random.default_rng(seed).random((S // scale, S // scale)) * 255).astype(np.uint8))
        v = np.asarray(im.resize((S, S), Image.BICUBIC).filter(ImageFilter.GaussianBlur(scale / 2))).astype(np.float32)
        return (v - v.min()) / (v.max() - v.min() + 1e-6)
    m = smooth(64, 300 + n) - 0.5                         # colour drift over the leaf: yellower here, redder there
    hue = np.array((0.55, 0.15, -0.45), np.float32) * (1 if n % 2 else -1)
    a[..., :3] *= 1 + 0.5 * m[..., None] * hue
    a[..., :3] *= (0.8 + 0.4 * smooth(16, 400 + n))[..., None]                       # blotches, ~1-2 cm
    grain = np.asarray(Image.fromarray((r.random((S, S)) * 255).astype(np.uint8)).filter(
        ImageFilter.GaussianBlur(0.8))).astype(np.float32) / 255 - 0.5
    a[..., :3] *= (1 + 0.35 * grain)[..., None]                                     # surface grain
    specks = np.asarray(Image.fromarray(((r.random((S, S)) < 0.0008) * 255).astype(np.uint8)).filter(
        ImageFilter.GaussianBlur(1.2))).astype(np.float32) / 255
    a[..., :3] *= (1 - np.clip(specks * 6, 0, 0.7))[..., None]                      # fungus specks
    return a


def main():
    for n in range(8):
        fallen(n, OUT.with_name(f"leaf_fallen_{n}.png"))
    card(11, OUT)
    # three more twigs (different shape, slightly yellower or bluer greens) so neighbouring cards never repeat
    for n, (seed, hue) in enumerate(((23, 1.0), (37, 1.12), (51, 0.9))):
        card(seed, OUT.with_name(f"leaves_elm_{n}.png"), hue)


if __name__ == "__main__":
    main()
