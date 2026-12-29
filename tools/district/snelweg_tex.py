"""Textures for snelweg.py (PIL, run with a normal python, not Blender's):
  python tools/district/snelweg_tex.py -> assets/decals/snelweg/*.png
Dutch motorway signs in the ANWB style: white letters (Bahnschrift, a DIN face close to the ANWB letter) on blue with a
white border, route shields (A red, S-route dark), a roadside distance board, the round 100 sign with '6-19 h' plate,
matrix signs (rijstrooksignalering) as a dot matrix, green hectometre plates. Invented place names, no real routes.
"""
import pathlib

from PIL import Image, ImageDraw, ImageFont

OUT = pathlib.Path(__file__).resolve().parents[2] / "assets" / "decals" / "snelweg"
FONT = "C:/Windows/Fonts/bahnschrift.ttf"
BLUE, WHITE, RED, DARK, GREEN = (0, 72, 152, 255), (246, 246, 244, 255), (196, 22, 32, 255), (38, 40, 48, 255), \
    (0, 106, 62, 255)
KM0 = 31.0          # hectometering of Snelweg A at the knooppunt (km)


def font(sz, w="Bold"):
    f = ImageFont.truetype(FONT, sz)
    try:
        f.set_variation_by_name(w)
    except (OSError, ValueError):
        pass
    return f


def shield(d, x, y, txt, col, h=130):
    w = font(int(h * 0.72)).getlength(txt) + h * 0.55
    d.rounded_rectangle((x, y, x + w, y + h), int(h * 0.14), fill=col, outline=WHITE, width=max(4, h // 18))
    d.text((x + w / 2, y + h / 2 + 2), txt, font=font(int(h * 0.72)), fill=WHITE, anchor="mm")
    return x + w


def arrow_down(d, x, y, s):
    d.rectangle((x - s * 0.11, y - s, x + s * 0.11, y - s * 0.38), fill=WHITE)
    d.polygon([(x - s * 0.34, y - s * 0.42), (x + s * 0.34, y - s * 0.42), (x, y)], fill=WHITE)


def board(w, h):
    im = Image.new("RGBA", (w, h), BLUE)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((10, 10, w - 11, h - 11), 34, outline=WHITE, width=14)
    return im, d


def portal_signs():
    # 1800 x 900 px = 4.5 x 2.25 m, one per lane, over the city-bound carriageway
    im, d = board(1800, 900)
    x = shield(d, 80, 80, "S100", DARK)
    d.text((x + 40, 145), "Ring", font=font(150), fill=WHITE, anchor="lm")
    d.text((80, 360), "Haven", font=font(165), fill=WHITE, anchor="lm")
    d.text((80, 560), "Westpolder", font=font(165), fill=WHITE, anchor="lm")
    arrow_down(d, 1620, 840, 300)
    im.save(OUT / "portaal_ring.png")
    im, d = board(1800, 900)
    x = shield(d, 80, 80, "S102", DARK)
    d.text((80, 360), "Havenstad", font=font(165), fill=WHITE, anchor="lm")
    d.text((80, 560), "Centrum", font=font(165), fill=WHITE, anchor="lm")
    arrow_down(d, 1620, 840, 300)
    im.save(OUT / "portaal_centrum.png")
    # outbound: one sign over the carriageway, motorway shield + the next towns
    im, d = board(1800, 900)
    x = shield(d, 80, 80, "A", RED)
    d.text((80, 360), "Polderveen", font=font(165), fill=WHITE, anchor="lm")
    d.text((80, 560), "Oostmeer", font=font(165), fill=WHITE, anchor="lm")
    arrow_down(d, 1620, 840, 300)
    im.save(OUT / "portaal_uit.png")


def distance_board():
    """Roadside board after the knooppunt (3.2 x 1.6 m): towns with km, right-aligned numbers."""
    im, d = board(1280, 640)
    for k, (t, km) in enumerate((("Polderveen", 12), ("Oostmeer", 27), ("Dijkdorp", 41))):
        y = 140 + k * 175
        d.text((70, y), t, font=font(118), fill=WHITE, anchor="lm")
        d.text((1210, y), str(km), font=font(118), fill=WHITE, anchor="rm")
    im.save(OUT / "afstand.png")


def speed_signs():
    im = Image.new("RGBA", (800, 800), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((4, 4, 796, 796), fill=WHITE)
    d.ellipse((4, 4, 796, 796), outline=RED, width=86)
    d.text((400, 410), "100", font=font(330), fill=(20, 20, 20, 255), anchor="mm")
    im.save(OUT / "bord_100.png")
    im = Image.new("RGBA", (800, 300), WHITE)
    d = ImageDraw.Draw(im)
    d.rectangle((6, 6, 793, 293), outline=(20, 20, 20, 255), width=10)
    d.text((400, 155), "6-19 h", font=font(190), fill=(20, 20, 20, 255), anchor="mm")
    im.save(OUT / "bord_6_19.png")


def matrix(name, draw):
    """Rijstrooksignalering: draw the symbol at 1/8 scale in a 64 x 64 mask, then light one LED dot per cell on black."""
    mask = Image.new("L", (64, 64), 0)
    draw(ImageDraw.Draw(mask))
    col = Image.new("RGB", (64, 64), (0, 0, 0))
    draw(ImageDraw.Draw(col), colour=True)
    im = Image.new("RGBA", (512, 512), (8, 8, 9, 255))
    d = ImageDraw.Draw(im)
    for j in range(64):
        for i in range(64):
            on = mask.getpixel((i, j)) > 100
            c = col.getpixel((i, j)) if on else (26, 26, 28)
            d.ellipse((i * 8 + 1.5, j * 8 + 1.5, i * 8 + 6.5, j * 8 + 6.5), fill=(*c, 255))
    im.save(OUT / f"{name}.png")


def msi_speed(n):
    def draw(d, colour=False):
        d.ellipse((4, 4, 59, 59), outline=(255, 30, 20) if colour else 255, width=5)
        d.text((32, 33), str(n), font=font(25), fill=(255, 245, 235) if colour else 255, anchor="mm")
    return draw


def msi_arrow(d, colour=False):          # lane ends: diagonal white arrow to the left lane
    c = (255, 245, 235) if colour else 255
    d.line((44, 46, 22, 24), fill=c, width=5)
    d.polygon([(14, 16), (32, 18), (16, 34)], fill=c)


def hectometre():
    for km in range(int(KM0), int(KM0) + 5):
        for h in range(10):
            im = Image.new("RGBA", (256, 400), GREEN)
            d = ImageDraw.Draw(im)
            d.rectangle((6, 6, 250, 394), outline=WHITE, width=8)
            d.text((128, 115), str(km), font=font(140), fill=WHITE, anchor="mm")
            d.line((40, 205, 216, 205), fill=WHITE, width=8)
            d.text((128, 300), str(h), font=font(140), fill=WHITE, anchor="mm")
            im.save(OUT / f"hm_{km}_{h}.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    portal_signs()
    distance_board()
    speed_signs()
    matrix("msi_80", msi_speed(80))
    matrix("msi_pijl", msi_arrow)
    hectometre()
    print(f"[snelweg_tex] {len(list(OUT.glob('*.png')))} png in {OUT}")


if __name__ == "__main__":
    main()
