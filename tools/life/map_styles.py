"""Rafi 1-12: "kaart kan er beter uitzien ... realistischer": four map designs as mockups, drawn from the same district
data as tools/life/make_map.py. Each sheet: the whole map (as on M) and the minimap around the start.

  python tools/life/map_styles.py        -> renders/map_styles/<style>.png + overview.jpg
"""
import json
import math
import pathlib
import random

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = pathlib.Path(__file__).resolve().parents[2]
SC = json.loads((ROOT / "assets" / "street" / "grachtengordel_oost" / "scene.json").read_text(encoding="utf-8"))
INFO = json.loads((ROOT / "assets" / "props" / "map" / "wijk_map.json").read_text())
OUT = ROOT / "renders" / "map_styles"
PX = 2048
K = PX / INFO["size_m"]
START = (-12.6, 70.0)


def px(p):
    return ((p[0] - INFO["left_m"]) * K, (INFO["top_m"] - p[1]) * K)


def rings(poly):
    return poly if poly and isinstance(poly[0][0], (list, tuple)) else [poly]


def font(name, size):
    for n in (name, "arial.ttf"):
        try:
            return ImageFont.truetype(n, size)
        except OSError:
            pass
    return ImageFont.load_default()


def mask(draw_fn):
    m = Image.new("L", (PX, PX), 0)
    draw_fn(ImageDraw.Draw(m))
    return m


def noise(scale, seed, lo=0.0, hi=1.0):
    rng = np.random.default_rng(seed)
    n = rng.random((PX // scale + 2, PX // scale + 2)).astype(np.float32)
    img = Image.fromarray((n * 255).astype(np.uint8)).resize((PX, PX), Image.BICUBIC)
    a = np.asarray(img).astype(np.float32) / 255.0
    return lo + (hi - lo) * a


def fill(base, m, rgb, var=0.0, seed=0, scale=8):
    """Paint rgb where mask m is set, with some low-frequency variation (var: +- fraction)."""
    layer = np.zeros((PX, PX, 3), np.float32) + np.array(rgb, np.float32)
    if var:
        layer *= (1.0 + var * (noise(scale, seed) * 2 - 1))[..., None]
    layer = Image.fromarray(np.clip(layer, 0, 255).astype(np.uint8))
    base.paste(layer, (0, 0), m)


# ---- shared geometry masks
LAND = mask(lambda d: [d.polygon([px(p) for p in rings(poly)[0]], fill=255) for poly in SC["land"]])
WATER = mask(lambda d: [d.polygon([px(p) for p in rings(poly)[0]], fill=255) for poly in SC["water"]]
             + [d.polygon([px(p) for p in h], fill=255) for poly in SC["land"] for h in rings(poly)[1:]])
SIDE = mask(lambda d: [d.polygon([px(p) for p in rings(poly)[0]], fill=255) for poly in SC["sidewalks"]])
ROAD = mask(lambda d: [d.line([px(p) for p in r["line"]], fill=255, width=max(2, int(r.get("width", 5) * K)), joint="curve") for r in SC["roads"]])
BUILD = mask(lambda d: [d.polygon([px(p[:2]) for p in f], fill=255) for b in SC["buildings"] for f in (b.get("roof") or []) if len(f) > 2])
TREES = SC["trees"] + SC.get("added", {}).get("trees", [])


def per_building(colours, seed):
    """Every building its own roof colour from a palette (as seen from the air)."""
    img = Image.new("RGB", (PX, PX))
    d = ImageDraw.Draw(img)
    rng = random.Random(seed)
    for b in SC["buildings"]:
        c = rng.choice(colours)
        j = rng.uniform(0.85, 1.12)
        c = tuple(int(min(255, v * j)) for v in c)
        for f in b.get("roof") or []:
            if len(f) > 2:
                d.polygon([px(p[:2]) for p in f], fill=c)
    return img


def street_names(img, fnt, fill_rgb, stroke_rgb, stroke=2, upper=False, spacing_min=60):
    d = ImageDraw.Draw(img)
    longest = {}
    for r in SC["roads"]:
        n = r.get("name")
        if not n:
            continue
        L = sum(math.dist(a, b) for a, b in zip(r["line"], r["line"][1:]))
        if L > longest.get(n, (0, None))[0]:
            longest[n] = (L, r["line"])
    for n, (L, line) in longest.items():
        if L < spacing_min:
            continue
        half, run = L / 2, 0.0
        for a, b in zip(line, line[1:]):
            seg = math.dist(a, b)
            if run + seg >= half:
                t = (half - run) / seg
                mid, ang = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])), math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
                break
            run += seg
        ang = ((ang + 90) % 180) - 90
        text = n.upper() if upper else n
        tw = int(d.textlength(text, font=fnt)) + 12
        lab = Image.new("RGBA", (tw, fnt.size + 14), (0, 0, 0, 0))
        ImageDraw.Draw(lab).text((6, 4), text, font=fnt, fill=fill_rgb + (255,), stroke_width=stroke,
                                 stroke_fill=(stroke_rgb + (255,)) if stroke_rgb else None)
        lab = lab.rotate(ang, expand=True, resample=Image.BICUBIC)
        x, y = px(mid)
        img.paste(lab, (int(x - lab.width / 2), int(y - lab.height / 2)), lab)


def shadow(img, m, offset=(6, 6), blur=5, strength=0.45):
    s = m.filter(ImageFilter.GaussianBlur(blur))
    s = ImageChops.offset(s, *offset)
    s = ImageChops.subtract(s, m)
    dark = Image.new("RGB", (PX, PX), (0, 0, 0))
    img.paste(dark, (0, 0), s.point(lambda v: int(v * strength)))


def canopy(img, rgb, radius, seed, shade=True):
    """Tree crowns: soft round blobs with a darker shaded side and a cast shadow."""
    rng = random.Random(seed)
    sh = Image.new("L", (PX, PX), 0)
    cr = Image.new("L", (PX, PX), 0)
    ds, dc = ImageDraw.Draw(sh), ImageDraw.Draw(cr)
    for t in TREES:
        x, y = px(t[:2])
        r = radius * rng.uniform(0.8, 1.25)
        ds.ellipse([x - r + 5, y - r + 5, x + r + 5, y + r + 5], fill=150)
        dc.ellipse([x - r, y - r, x + r, y + r], fill=255)
    if shade:
        img.paste((0, 0, 0), (0, 0), sh.filter(ImageFilter.GaussianBlur(4)).point(lambda v: int(v * 0.5)))
    crown = np.zeros((PX, PX, 3), np.float32) + np.array(rgb, np.float32)
    crown *= (0.75 + 0.5 * noise(3, seed))[..., None]
    img.paste(Image.fromarray(np.clip(crown, 0, 255).astype(np.uint8)), (0, 0), cr.filter(ImageFilter.GaussianBlur(1.5)))


# ---------------------------------------------------------------------------------------------------- the four designs
def luchtfoto():
    """A: like an aerial photo / satellite view: varied roofs with shade, cobbled grey streets, dark canal water, crowns."""
    img = Image.new("RGB", (PX, PX), (58, 60, 56))
    fill(img, LAND, (120, 116, 106), 0.12, 1, 6)
    fill(img, SIDE, (150, 144, 132), 0.10, 2, 4)
    fill(img, ROAD, (98, 96, 92), 0.15, 3, 3)
    fill(img, WATER, (46, 62, 58), 0.10, 4, 30)
    roofs = per_building([(128, 72, 56), (96, 60, 52), (70, 70, 74), (110, 100, 92), (140, 90, 70), (84, 84, 80)], 5)
    shadow(img, BUILD, (7, 7), 6, 0.55)
    img.paste(roofs, (0, 0), BUILD)
    grain = (noise(1, 9) * 2 - 1) * 10
    a = np.asarray(img).astype(np.float32) + grain[..., None]
    img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    canopy(img, (66, 92, 48), 7, 6)
    street_names(img, font("arialbd.ttf", 19), (245, 242, 232), (20, 20, 20), 3)
    return img


def tactisch():
    """B: tactical/GPS (like the maps in modern action games): dark, clean, readable, one accent colour."""
    img = Image.new("RGB", (PX, PX), (16, 20, 24))
    fill(img, LAND, (30, 35, 40))
    fill(img, SIDE, (44, 50, 56))
    fill(img, ROAD, (78, 86, 94))
    fill(img, WATER, (18, 44, 58))
    edge = WATER.filter(ImageFilter.FIND_EDGES)
    img.paste((60, 130, 160), (0, 0), edge)
    fill(img, BUILD, (52, 58, 66))
    img.paste((84, 92, 102), (0, 0), BUILD.filter(ImageFilter.FIND_EDGES))
    d = ImageDraw.Draw(img)
    for t in TREES:
        x, y = px(t[:2])
        d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(46, 74, 52))
    # a faint 100 m grid
    for i in range(-600, 700, 100):
        x, _ = px((i, 0))
        _, y = px((0, i))
        d.line([(x, 0), (x, PX)], fill=(36, 44, 52), width=1)
        d.line([(0, y), (PX, y)], fill=(36, 44, 52), width=1)
    street_names(img, font("arialbd.ttf", 17), (190, 200, 210), (12, 14, 16), 3, upper=True)
    return img


def stadsplan():
    """C: a printed city map (like a real Amsterdam plattegrond): cream paper, buildings in warm grey blocks with a fine
    outline, light blue water, white streets with names, green tree dots."""
    img = Image.new("RGB", (PX, PX), (236, 230, 214))
    fill(img, LAND, (232, 226, 208), 0.03, 11, 40)
    fill(img, SIDE, (246, 242, 232))
    fill(img, ROAD, (255, 255, 252))
    img.paste((190, 184, 168), (0, 0), ROAD.filter(ImageFilter.FIND_EDGES))
    fill(img, WATER, (164, 200, 222))
    img.paste((120, 160, 190), (0, 0), WATER.filter(ImageFilter.FIND_EDGES))
    fill(img, BUILD, (206, 192, 172))
    img.paste((150, 132, 114), (0, 0), BUILD.filter(ImageFilter.FIND_EDGES))
    d = ImageDraw.Draw(img)
    for t in TREES:
        x, y = px(t[:2])
        d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=(140, 176, 110), outline=(110, 146, 84))
    street_names(img, font("georgia.ttf", 20), (60, 52, 44), (255, 255, 252), 3)
    paper = (noise(2, 13) * 2 - 1) * 5
    a = np.asarray(img).astype(np.float32) + paper[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def oude_kaart():
    """D: an old Amsterdam map (17th-century style engraving): yellowed paper, ink outlines, hatched blocks, italic names."""
    img = Image.new("RGB", (PX, PX), (222, 204, 164))
    stain = noise(60, 21)
    a = np.asarray(img).astype(np.float32) * (0.88 + 0.16 * stain)[..., None]
    img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    fill(img, WATER, (176, 180, 150), 0.05, 22, 20)
    # water lines along the banks, as engravers drew them
    for k in (1, 2, 3):
        ring = WATER.filter(ImageFilter.MinFilter(1 + 4 * k)).filter(ImageFilter.FIND_EDGES)
        img.paste((120, 118, 96), (0, 0), ring.point(lambda v: 110 if v > 0 else 0))
    hatch = Image.new("L", (PX, PX), 0)
    dh = ImageDraw.Draw(hatch)
    for i in range(-PX, PX, 7):
        dh.line([(i, 0), (i + PX, PX)], fill=255, width=1)
    blocks = Image.new("RGB", (PX, PX), (196, 150, 110))
    blocks.paste((110, 70, 48), (0, 0), hatch)
    img.paste(blocks, (0, 0), BUILD)
    img.paste((60, 40, 30), (0, 0), BUILD.filter(ImageFilter.FIND_EDGES))
    img.paste((90, 70, 50), (0, 0), ROAD.filter(ImageFilter.FIND_EDGES).point(lambda v: 120 if v else 0))
    d = ImageDraw.Draw(img)
    for t in TREES:
        x, y = px(t[:2])
        d.ellipse([x - 4, y - 4, x + 4, y + 4], outline=(70, 80, 40), width=2)
    street_names(img, font("georgiai.ttf", 22), (60, 36, 24), None, 0)
    return img


def sheet(name, title, img):
    """The whole map (as on M) next to the minimap around the start, with the player arrow drawn in."""
    W, H = 1600, 860
    s = Image.new("RGB", (W, H), (14, 14, 16))
    d = ImageDraw.Draw(s)
    full = img.resize((800, 800), Image.LANCZOS)
    s.paste(full, (30, 40))
    sx, sy = px(START)
    span = 150 * K
    mini = img.crop((int(sx - span / 2), int(sy - span / 2), int(sx + span / 2), int(sy + span / 2))).resize((420, 420), Image.LANCZOS)
    md = ImageDraw.Draw(mini)
    c = 210
    md.polygon([(c, c + 16), (c - 10, c - 10), (c + 10, c - 10)], fill=(255, 255, 255), outline=(0, 0, 0))
    md.rectangle([300, 120, 312, 132], fill=(255, 210, 40), outline=(0, 0, 0))
    md.text((285, 96), "Sanne", fill=(255, 210, 40), font=font("arialbd.ttf", 16), stroke_width=2, stroke_fill=(0, 0, 0))
    s.paste(mini, (870, 40))
    fx, fy = 30 + sx / PX * 800, 40 + sy / PX * 800
    d.polygon([(fx, fy + 9), (fx - 6, fy - 6), (fx + 6, fy - 6)], fill=(255, 255, 255), outline=(0, 0, 0))
    d.text((870, 480), title, fill=(240, 240, 240), font=font("arialbd.ttf", 30))
    d.text((870, 530), "links: hele kaart (M)   rechts: minimap linksboven", fill=(170, 170, 170), font=font("arial.ttf", 20))
    OUT.mkdir(parents=True, exist_ok=True)
    s.save(OUT / f"{name}.png")
    return s


if __name__ == "__main__":
    designs = [("A_luchtfoto", "A  Luchtfoto", luchtfoto), ("B_tactisch", "B  Tactisch (donker)", tactisch),
               ("C_stadsplan", "C  Stadsplattegrond", stadsplan), ("D_oude_kaart", "D  Oude Amsterdamse kaart", oude_kaart)]
    sheets = []
    for name, title, fn in designs:
        img = fn()
        img.save(OUT / f"{name}_map.png") if OUT.exists() else None
        sheets.append(sheet(name, title, img))
        print("[map]", name)
