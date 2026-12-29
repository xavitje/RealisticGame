"""Textures for ring_models.py (PIL, run with a normal python3, not Blender's):
  python3 tools/city/ring_tex.py -> assets/decals/ring/*.png (committed)
Blue overhead direction signs in the Dutch style (white text on blue, route shields: S-route white on dark grey-blue,
motorway red), green hectometre plates with white numbers. Invented place names, no real routes."""
import pathlib

from PIL import Image, ImageDraw, ImageFont

OUT = pathlib.Path(__file__).resolve().parents[2] / "assets" / "decals" / "ring"
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
BLUE, WHITE, RED = (0, 70, 150, 255), (245, 245, 245, 255), (200, 20, 30, 255)


def font(sz):
    return ImageFont.truetype(BOLD, sz)


def arrow_down(d, x, y, s):
    d.rectangle((x - s * 0.12, y - s, x + s * 0.12, y - s * 0.3), fill=WHITE)
    d.polygon([(x - s * 0.35, y - s * 0.35), (x + s * 0.35, y - s * 0.35), (x, y)], fill=WHITE)


def sign(name, lines, shield, shield_col, arrow=True):
    """1600 x 800 px = 4.0 x 2.0 m: a white border, a route shield top left, two lines of place names, an arrow."""
    im = Image.new("RGBA", (1600, 800), BLUE)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((12, 12, 1588, 788), 40, outline=WHITE, width=16)
    d.rounded_rectangle((70, 80, 370, 230), 20, fill=shield_col, outline=WHITE, width=8)
    d.text((220, 157), shield, font=font(100), fill=WHITE, anchor="mm")
    for k, t in enumerate(lines):
        d.text((420, 150 + k * 190), t, font=font(118), fill=WHITE, anchor="lm")
    if arrow:
        arrow_down(d, 1450, 720, 260)
    im.save(OUT / f"{name}.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    sign("bord_centrum", ["Centrum", "Haven"], "S102", (40, 40, 50, 255))
    sign("bord_knooppunt", ["Knp. Havenstad", "Polderveen"], "A", RED)
    for n in range(10):                                   # hectometre plates 4,0 .. 4,9 (km along the ring)
        im = Image.new("RGBA", (256, 400), (0, 110, 60, 255))
        d = ImageDraw.Draw(im)
        d.rectangle((6, 6, 250, 394), outline=WHITE, width=8)
        d.text((128, 120), "4", font=font(130), fill=WHITE, anchor="mm")
        d.text((128, 290), str(n), font=font(130), fill=WHITE, anchor="mm")
        im.save(OUT / f"hm_{n}.png")


if __name__ == "__main__":
    main()
