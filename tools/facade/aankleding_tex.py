"""Textures for aankleding.py (signs, street name, graffiti, stickers), drawn with PIL (not in Blender's Python).
Run once with a normal python3: python3 tools/facade/aankleding_tex.py -> assets/decals/aankleding/*.png (committed)."""
import pathlib
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

DECALS = pathlib.Path(__file__).resolve().parents[2] / "assets" / "decals" / "aankleding"


def textures():
    """Traffic signs (RVV 1990 shapes and colours), a street name sign (NEN 1772: dark blue letters on white with a
    blue border), graffiti tags and stickers. Drawn at 512-1024 px, written once into assets/decals/aankleding."""
    DECALS.mkdir(parents=True, exist_ok=True)
    bold = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    red, blue, navy = (200, 16, 30, 255), (0, 80, 160, 255), (12, 35, 90, 255)

    def font(sz):
        try:
            return ImageFont.truetype(bold, sz)
        except OSError:
            return ImageFont.load_default()

    def disc(fill, ring):
        im = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.ellipse((4, 4, 508, 508), fill=(235, 235, 235, 255))             # white rim of the reflective sheet
        d.ellipse((18, 18, 494, 494), fill=ring)
        d.ellipse((78, 78, 434, 434), fill=fill)
        return im, d
    im, d = disc(blue, red)                                                 # E1: no parking
    d.line((140, 140, 372, 372), fill=red, width=62)
    im.save(DECALS / "bord_e1.png")
    im, d = disc((245, 245, 245, 255), red)                                 # A1: 30 km/h
    d.text((256, 262), "30", font=font(210), fill=(10, 10, 10, 255), anchor="mm")
    im.save(DECALS / "bord_a1_30.png")
    im = Image.new("RGBA", (512, 512), (0, 0, 0, 0))                        # C2: no entry (one-way, wrong end)
    d = ImageDraw.Draw(im)
    d.ellipse((4, 4, 508, 508), fill=(235, 235, 235, 255))
    d.ellipse((18, 18, 494, 494), fill=red)
    d.rectangle((90, 210, 422, 302), fill=(245, 245, 245, 255))
    im.save(DECALS / "bord_c2.png")
    im = Image.new("RGBA", (1024, 256), (245, 245, 245, 255))               # street name
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((10, 10, 1014, 246), 24, outline=navy, width=18)
    d.text((512, 132), "Kerkstraat", font=font(130), fill=navy, anchor="mm")
    im.save(DECALS / "straatnaam.png")

    rng = random.Random(4)

    def tag(d, x, y, s, col, w):
        """A spray-painted tag: a few connected loops and slashes, like a fast signature."""
        pts = [(x, y)]
        for _ in range(rng.randint(7, 12)):
            x += rng.uniform(0.2, 0.9) * s
            y += rng.uniform(-1.0, 1.0) * s
            pts.append((x, y))
        d.line(pts, fill=col, width=w, joint="curve")
        for _ in range(3):
            cx, cy = rng.choice(pts)
            r = rng.uniform(0.3, 0.7) * s
            d.arc((cx - r, cy - r, cx + r, cy + r), rng.uniform(0, 180), rng.uniform(200, 360), fill=col, width=w)
        d.line((pts[0][0] - 0.2 * s, pts[0][1] + 1.3 * s, pts[-1][0] + 0.4 * s, pts[-1][1] + 0.9 * s), fill=col,
               width=max(3, w // 2))
    im = Image.new("RGBA", (1024, 512), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # a throw-up: fat bubble letters in silver with a black outline, then tags over and next to it
    bx = 330
    for k in range(4):
        w_, h_ = rng.uniform(90, 130), rng.uniform(170, 230)
        y_ = 260 + rng.uniform(-25, 25)
        box = (bx, y_ - h_ / 2, bx + w_, y_ + h_ / 2)
        d.rounded_rectangle(box, 45, fill=(20, 20, 22, 245))
        d.rounded_rectangle((box[0] + 14, box[1] + 14, box[2] - 14, box[3] - 14), 35, fill=(200, 202, 205, 240))
        if k % 2:
            d.ellipse((bx + w_ * 0.35, y_ - 20, bx + w_ * 0.65, y_ + 20), fill=(20, 20, 22, 245))
        bx += w_ * 0.82
    for col, (x, y, s, w) in zip(((15, 15, 18, 235), (175, 25, 120, 225), (25, 25, 30, 240), (230, 230, 225, 230),
                                  (20, 90, 170, 230)),
                                 ((40, 150, 85, 26), (700, 110, 75, 22), (120, 380, 70, 20), (720, 380, 80, 24),
                                  (380, 420, 55, 16))):
        tag(d, x, y, s, col, w)
    sp_ = im.filter(ImageFilter.GaussianBlur(2.2))                            # overspray halo under the sharp line
    sp_.putalpha(sp_.getchannel("A").point(lambda a: a * 0.45))
    Image.alpha_composite(sp_, im).save(DECALS / "graffiti.png")
    im = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))                       # stickers, half torn off, sun-faded
    d = ImageDraw.Draw(im)
    for _ in range(22):
        x, y = rng.uniform(40, 900), rng.uniform(40, 900)
        w, h = rng.uniform(60, 180), rng.uniform(40, 140)
        col = rng.choice(((230, 230, 220), (240, 200, 40), (30, 30, 30), (210, 60, 50), (60, 120, 190), (250, 250, 250)))
        fade = rng.uniform(0.55, 1.0)
        c = tuple(int(v * fade + 200 * (1 - fade)) for v in col) + (255,)
        if rng.random() < 0.3:
            d.ellipse((x, y, x + w, y + w), fill=c)
        else:
            d.rectangle((x, y, x + w, y + h), fill=c)
        ink = (20, 20, 20, 255) if sum(col) > 400 else (240, 240, 240, 255)
        for k in range(rng.randint(1, 3)):                                   # a few lines of 'text' (no words)
            yy = y + 12 + k * 18
            d.line((x + 10, yy, x + w * rng.uniform(0.4, 0.85), yy), fill=ink, width=7)
        if rng.random() < 0.5:                                               # torn: a white paper patch left over
            tx, ty = x + rng.uniform(0, w * 0.6), y + rng.uniform(0, h * 0.5)
            d.polygon([(tx, ty), (tx + w * 0.5, ty + 10), (tx + w * 0.3, ty + h * 0.5)], fill=(225, 222, 210, 255))
    im.save(DECALS / "stickers.png")

    for n in (12, 14, 16, 18, 21, 23, 25):                                  # house numbers painted on the klikos
        im = Image.new("RGBA", (512, 300), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((256, 150), str(n), font=font(200), fill=(235, 235, 230, 235), anchor="mm")
        im.save(DECALS / f"nr{n}.png")

    im = Image.new("RGBA", (512, 512), (0, 0, 0, 0))                      # bus stop flag: white bus on dark blue
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((6, 6, 506, 506), 30, fill=navy, outline=(240, 240, 240, 255), width=12)
    wh = (245, 245, 245, 255)
    d.rounded_rectangle((96, 120, 416, 360), 28, fill=wh)                   # bus body, front view
    d.rectangle((126, 150, 386, 250), fill=navy)                            # windscreen
    d.rectangle((150, 300, 200, 330), fill=navy)
    d.rectangle((312, 300, 362, 330), fill=navy)
    d.rectangle((120, 360, 175, 400), fill=wh)
    d.rectangle((337, 360, 392, 400), fill=wh)
    d.text((256, 455), "BUS", font=font(70), fill=wh, anchor="mm")
    im.save(DECALS / "bushalte.png")
    im = Image.new("RGBA", (512, 768), (235, 235, 230, 255))                # timetable sheet: grey columns, no words
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 512, 90), fill=navy)
    for c in range(3):
        for r in range(26):
            x, y = 30 + c * 160, 120 + r * 24
            d.line((x, y, x + rng.uniform(60, 130), y), fill=(60, 60, 60, 255), width=6)
    im.save(DECALS / "dienstregeling.png")
    im = Image.new("RGBA", (512, 1024), (0, 0, 0, 255))                     # bus shelter poster: a soft colour field
    px = im.load()
    for y in range(1024):
        for x in range(0, 512, 4):
            t_ = y / 1024
            col = (int(40 + 180 * t_), int(90 + 60 * (1 - t_)), int(160 - 100 * t_), 255)
            for k in range(4):
                px[x + k, y] = col
    d = ImageDraw.Draw(im)
    d.ellipse((120, 260, 400, 540), fill=(245, 225, 190, 255))
    d.rectangle((60, 760, 452, 800), fill=(250, 250, 250, 255))
    d.rectangle((60, 830, 330, 860), fill=(250, 250, 250, 255))
    im.save(DECALS / "poster.png")


if __name__ == "__main__":
    textures()
