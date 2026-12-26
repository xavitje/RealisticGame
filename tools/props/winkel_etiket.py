"""Labels, wall photos and price cards of the supermarket (PIL, plain Python). Before: winkel_foto.py. Then: winkelpakken.py.
  python tools/props/winkel_etiket.py     -> assets/props/winkel_art/{etiket,wand,prijs}_*.jpg"""
import math
import pathlib
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from winkel_waren import FOTOWAND, PRIJS, WAREN

ART = pathlib.Path(__file__).resolve().parents[2] / "assets" / "props" / "winkel_art"
FONTS = "C:/Windows/Fonts/"
BRAND = ("COOPBL.TTF", "ROCKEB.TTF", "GILSANUB.TTF", "BRUSHSCI.TTF", "ARLRDBD.TTF")


def font(name, size):
    return ImageFont.truetype(FONTS + name, max(8, int(size)))


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def grad(w, h, a, b):
    g = Image.linear_gradient("L").resize((w, h))
    return Image.composite(Image.new("RGB", (w, h), rgb(b)), Image.new("RGB", (w, h), rgb(a)), g)


def fit(d, text, name, w, h):
    s = int(h)
    while s > 8 and d.textbbox((0, 0), text, font=font(name, s))[2] > w:
        s = int(s * 0.94)
    return font(name, s)


def photo(name, w, h):
    im = Image.open(ART / f"foto_{name}.png").convert("RGBA")
    im = im.crop(im.getbbox())
    k = min(w / im.width, h / im.height)
    return im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)


def paste(im, ph, x, y):
    """With a soft shadow; x, y = the middle."""
    x, y = int(x - ph.width / 2), int(y - ph.height / 2)
    sh = Image.new("L", im.size, 0)
    sh.paste(ph.getchannel("A").point(lambda v: v * 0.55), (x + ph.width // 40, y + ph.height // 22))
    im.paste((0, 0, 0), (0, 0), sh.filter(ImageFilter.GaussianBlur(ph.width / 45)))
    im.paste(ph, (x, y), ph)


def words(d, x, y, text, f, fill, edge=None, anchor="mm"):
    d.text((x, y), text, font=f, fill=fill, anchor=anchor, stroke_width=max(1, f.size // 14) if edge else 0, stroke_fill=edge)


def front(w, h, k, spec):
    _, _, brand, sub, a, b, col, ph, _ = spec
    rng = random.Random(brand + sub)
    im = grad(w, h, a, b)
    # rays or waves behind the photo
    over = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(over)
    if k % 2:
        for i in range(0, 24, 2):
            t0, t1 = i * math.pi / 12, (i + 1) * math.pi / 12
            d.polygon([(w / 2, h * 0.62)] + [(w / 2 + 2 * h * math.cos(t), h * 0.62 + 2 * h * math.sin(t)) for t in (t0, t1)], fill=38)
    else:
        for i in range(3):
            y = h * (0.70 + 0.09 * i)
            d.polygon([(0, h)] + [(x, y + h * 0.035 * math.sin(x / w * 5 + i)) for x in range(0, w + 8, 8)] + [(w, h)], fill=30 + 25 * i)
    im.paste((255, 255, 255), (0, 0), over)
    d = ImageDraw.Draw(im)
    f = fit(d, brand, BRAND[k % len(BRAND)], w * 0.86, h * 0.20)
    dark = tuple(int(v * 0.35) for v in rgb(b))
    y = h * 0.17
    if sum(rgb(col)) > 500:
        words(d, w / 2, y, brand, f, col, dark)
    else:
        words(d, w / 2, y, brand, f, col, (255, 255, 255))
    g = fit(d, sub, "GILB____.TTF", w * 0.80, h * 0.065)
    ribbon = d.textbbox((w / 2, h * 0.325), sub, font=g, anchor="mm")
    d.rounded_rectangle((ribbon[0] - w * 0.04, ribbon[1] - h * 0.014, ribbon[2] + w * 0.04, ribbon[3] + h * 0.014), h * 0.02, fill=col)
    words(d, w / 2, h * 0.325, sub, g, dark if sum(rgb(col)) > 500 else (255, 255, 255))
    if ph:
        paste(im, photo(ph, w * 0.86, h * 0.46), w / 2, h * 0.635)
    else:                                            # drops or clouds
        d = ImageDraw.Draw(im)
        for _ in range(26):
            x, y, r = rng.uniform(0.1, 0.9) * w, rng.uniform(0.45, 0.85) * h, rng.uniform(0.02, 0.07) * w
            d.ellipse((x - r, y - r, x + r, y + r), fill=tuple(int(v * 0.6 + 100) for v in rgb(a)), outline=(255, 255, 255), width=max(1, int(r / 8)))
    d = ImageDraw.Draw(im)
    words(d, w * 0.07, h * 0.945, f"e {rng.choice((250, 330, 400, 500, 750))} g", font("GILB____.TTF", h * 0.035), "white", None, "lm")
    r = min(w, h) * 0.085
    cx, cy = w - r * 1.35, h - r * 1.35
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=rgb(col), outline="white", width=max(2, int(r / 9)))
    words(d, cx, cy, "NIEUW" if k % 3 == 0 else "100%", fit(d, "NIEUW", "GILB____.TTF", r * 1.5, r), dark if sum(rgb(col)) > 500 else "white")
    return im


def side(w, h, spec, rng):
    _, _, brand, sub, a, b, col, _, _ = spec
    im = grad(w, h, a, b)
    d = ImageDraw.Draw(im)
    words(d, w / 2, h * 0.08, brand, fit(d, brand, "GILB____.TTF", w * 0.84, h * 0.07), "white" if sum(rgb(a)) < 480 else rgb(col))
    d.rectangle((w * 0.08, h * 0.16, w * 0.92, h * 0.62), fill="white")
    y = h * 0.18
    f = font("arial.ttf", h * 0.021)
    d.text((w * 0.12, y), "Voedingswaarde", font=font("arialbd.ttf", min(h * 0.026, w * 0.10)), fill="black")
    for t in ("Energie", "Vetten", "Koolhydraten", "Suikers", "Vezels", "Eiwitten", "Zout"):
        y += h * 0.045
        d.line((w * 0.12, y, w * 0.88, y), fill="black", width=max(1, int(h / 700)))
        d.text((w * 0.12, y + h * 0.008), t, font=f, fill="black")
        d.text((w * 0.88, y + h * 0.008), f"{rng.uniform(0.1, 40):.1f}", font=f, fill="black", anchor="ra")
    d.rectangle((w * 0.12, h * 0.76, w * 0.88, h * 0.94), fill="white")
    x = w * 0.18
    while x < w * 0.80:
        q = rng.choice((1, 1, 2, 3)) * w * 0.012
        d.rectangle((x, h * 0.78, x + q, h * 0.90), fill="black")
        x += q + rng.choice((1, 2)) * w * 0.012
    return im


def main():
    for k, (n, spec) in enumerate(WAREN.items()):
        kind, (w, dp, h) = spec[:2]
        rng = random.Random(n)
        if kind in ("box", "bag"):
            H = 1024
            fw, sw = int(H * w / h), int(H * dp / h) if kind == "box" else 0
            im = Image.new("RGB", (fw + sw, H))
            im.paste(front(fw, H, k, spec), (0, 0))
            if sw:
                im.paste(side(sw, H, spec, rng), (fw, 0))
        else:                                         # round: front, back text, front
            hl = {"bottle": 0.36, "jar": 0.62, "tub": 0.98}[kind] * h
            H = 640
            tot = int(H * math.pi * w / hl)
            fw = int(tot * 0.37)
            im = grad(tot, H, spec[4], spec[5])
            im.paste(front(fw, H, k, spec), (0, 0))
            im.paste(front(fw, H, k, spec), (tot // 2, 0))
            im.paste(side(tot // 2 - fw, H, spec, rng), (fw, 0))
        im.resize((1024, 1024), Image.LANCZOS).save(ART / f"etiket_{n}.jpg", quality=90)
    for n, (phs, text, bg) in FOTOWAND.items():
        w, h = 2048, 1024
        im = grad(w, h, bg, "#0b0b0b")
        glow = Image.radial_gradient("L").resize((w, h))
        im = Image.composite(im, ImageChops.add(im, Image.new("RGB", (w, h), rgb(bg))), glow)
        for i, p in enumerate(phs):
            paste(im, photo(p, w * 0.36, h * 0.62), w * (0.19 + 0.31 * i), h * (0.60 + 0.04 * (i % 2)))
        d = ImageDraw.Draw(im)
        words(d, w / 2, h * 0.15, text, fit(d, text, "segoescb.ttf", w * 0.8, h * 0.17), "#fff4dc")
        im.save(ART / f"wand_{n}.jpg", quality=90)
    for n, (p, text, price) in PRIJS.items():
        w, h = 768, 1024
        im = grad(w, h, "#ffd400", "#ffb800")
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, w, h * 0.17), fill="#c4161c")
        words(d, w / 2, h * 0.088, "ACTIE", font("GILSANUB.TTF", h * 0.12), "white")
        paste(im, photo(p, w * 0.8, h * 0.36), w / 2, h * 0.38)
        d = ImageDraw.Draw(im)
        words(d, w / 2, h * 0.63, text, fit(d, text, "GILB____.TTF", w * 0.88, h * 0.09), "#1a1a1a")
        words(d, w / 2, h * 0.82, price, fit(d, price, "GILSANUB.TTF", w * 0.9, h * 0.26), "#c4161c", "white")
        im.save(ART / f"prijs_{n}.jpg", quality=90)


if __name__ == "__main__":
    main()
