"""Niveau 4: printed labels for the shed props (plain Python + Pillow + numpy). Own work, FAKE brands only.

Usage: python tools/room/make_labels.py
Writes assets/decals/:
  verf_<i>.png    paint-can wrap labels, 52 x 13 cm (whole circumference of a 2,5 l can), 20 px/mm... scaled to 2048 x 512.
                  Fake brand "Lowland Verf" (the studio's own name), product line, colour swatch, litres, pictograms
                  and small print. The colour band matches the paint inside. Faded/scuffed with age.
  potgrond.png    print of a 40 l potting-soil bag, laid out over the bag's length x circumference (2048 x 1024):
                  fake brand "Lowland Tuin", "POTGROND 40 L", a soil-and-sprout picture made of noise.
Font: Pillow's built-in Aileron (CC0), as in niveau 3. No real brand, logo or barcode.
"""
import pathlib
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "assets" / "decals"
# paint colours (sRGB 8-bit) of the cans in build_shed.py, in the same order
CANS = [("Muurverf", "Steenrood", (150, 40, 30)), ("Grondverf", "Gebroken wit", (232, 228, 214)),
        ("Hoogglans", "Brandweergroen", (40, 90, 60)), ("Beits", "Okergeel", (220, 160, 40)),
        ("Muurverf", "Gebroken wit", (232, 228, 214))]


def f(size):
    return ImageFont.load_default(size=size)


def wear(im, rng, amount):
    """Scuffs, a few drips of paint, faded ink: multiply by a noise mask; alpha kept."""
    a = np.asarray(im).astype(np.float32)
    h, w = a.shape[:2]
    n = Image.effect_noise((max(w // 96, 4), max(h // 96, 4)), 80).resize((w, h), Image.BICUBIC)
    n = np.asarray(n.filter(ImageFilter.GaussianBlur(h / 40))).astype(np.float32) / 255
    n = (n - n.min()) / (n.max() - n.min() + 1e-6)          # normalise (lesson 10)
    fade = 1.0 - amount * 0.45 * np.clip((n - 0.55) * 4, 0, 1)
    a[..., :3] = a[..., :3] * fade[..., None] + (1 - fade[..., None]) * 200   # faded = towards a dusty light grey
    return Image.fromarray(a.clip(0, 255).astype(np.uint8))


def can_label(i, kind, colour_name, rgb, rng):
    w, h = 2048, 512
    im = Image.new("RGBA", (w, h), (238, 236, 228, 255))
    d = ImageDraw.Draw(im)
    navy = (28, 40, 70, 255)
    for panel in (0, 1):           # two identical front panels around the can
        x0 = panel * w // 2
        d.rectangle((x0, 0, x0 + w // 2, 92), fill=navy)
        d.text((x0 + 40, 46), "LOWLAND VERF", font=f(64), fill=(238, 236, 228, 255), anchor="lm")
        d.text((x0 + 40, 150), kind, font=f(80), fill=navy, anchor="lm")
        d.text((x0 + 40, 230), "binnen & buiten  ·  zijdeglans", font=f(36), fill=(60, 60, 60, 255), anchor="lm")
        d.rounded_rectangle((x0 + 40, 280, x0 + 420, 430), radius=12, fill=(*rgb, 255), outline=(60, 60, 60, 255),
                            width=3)
        d.text((x0 + 450, 330), colour_name, font=f(40), fill=(40, 40, 40, 255), anchor="lm")
        d.text((x0 + 450, 395), "2,5 L", font=f(64), fill=navy, anchor="lm")
        for k in range(3):        # pictogram boxes (brush, roller, drying time): just simple shapes
            bx = x0 + 800 + k * 72
            d.rectangle((bx, 290, bx + 62, 352), outline=navy, width=4)
            d.ellipse((bx + 16, 306, bx + 46, 336), fill=navy) if k == 1 else d.line((bx + 12, 340, bx + 50, 302),
                                                                                      fill=navy, width=6)
        for r in range(4):        # small print (not real words, a grey texture of lines)
            y = 455 + r * 12
            d.line((x0 + 40, y, x0 + 40 + rng.randint(500, 900), y), fill=(120, 120, 120, 255), width=4)
    d.rectangle((0, h - 22, w, h), fill=(*rgb, 255))
    im = wear(im, rng, 0.6)
    im.save(OUT / f"verf_{i}.png")


def soil_bag(rng):
    w, h = 2048, 1024             # u along the bag, v around it (top face is the middle half of v)
    green = (24, 70, 40)
    im = Image.new("RGB", (w, h), green)
    d = ImageDraw.Draw(im)
    # soil picture: brown noise blob with a few green sprouts
    soil = (np.asarray(Image.effect_noise((900, 380), 90)).astype(np.float32) / 255)[..., None]
    soil = (np.array([70, 48, 30]) * (0.6 + 0.8 * soil)).clip(0, 255).astype(np.uint8)
    pic = Image.fromarray(soil).filter(ImageFilter.GaussianBlur(1.2))
    pd = ImageDraw.Draw(pic)
    for _ in range(9):
        x = rng.randint(60, 840)
        pd.line((x, 380, x + rng.randint(-20, 20), 230), fill=(80, 150, 60), width=8)
        pd.ellipse((x - 30, 210, x + 10, 240), fill=(90, 170, 70))
        pd.ellipse((x - 5, 200, x + 35, 232), fill=(90, 170, 70))
    im.paste(pic, (1000, 330))
    d.rectangle((0, 280, w, 300), fill=(230, 200, 60))
    d.text((120, 380), "LOWLAND TUIN", font=f(96), fill=(240, 240, 230))
    d.text((120, 500), "POTGROND", font=f(150), fill=(240, 240, 230))
    d.text((120, 680), "40 L  ·  universeel  ·  met voeding", font=f(52), fill=(230, 200, 60))
    for r in range(3):
        d.line((120, 790 + r * 22, 120 + rng.randint(500, 800), 790 + r * 22), fill=(150, 170, 150), width=6)
    im = wear(im.convert("RGBA"), rng, 0.4)
    im.save(OUT / "potgrond.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rng = random.Random(5)
    for i, (kind, name, rgb) in enumerate(CANS):
        can_label(i, kind, name, rgb, rng)
    soil_bag(rng)
    # self-check: files exist and have the expected size
    assert Image.open(OUT / "verf_0.png").size == (2048, 512)
    assert Image.open(OUT / "potgrond.png").size == (2048, 1024)
    print(f"[labels] {len(CANS)} paint-can labels + potting-soil print -> {OUT}")


if __name__ == "__main__":
    main()
