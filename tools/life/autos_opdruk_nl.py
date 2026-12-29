"""29-12: the American prints of the City Sample vehicles made Dutch and brand free (own invented names), number plates and police stripes.
  python tools/life/autos_opdruk_nl.py <folder with the exported UDIM tiles, with Graphic and the C of the bus> <out folder>
Writes every tile again (changed or not, so a UDIM import finds the whole set) plus kentekens.png (4 x 8 invented numbers, last row blue = taxi)
and politie_r/l.png. The results derive from Epic's textures: use them in Unreal, do not commit them."""
import pathlib
import random
import shutil
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

SRC, OUT = map(pathlib.Path, sys.argv[1:3])
OUT.mkdir(parents=True, exist_ok=True)
TEAL, BAND, CREAM, SAND, BLUE, AMBER = (4, 85, 85), (8, 98, 85), (225, 222, 208), (173, 159, 116), (0, 130, 205), (244, 184, 66)
BUS, TAXI, VAN = "T_vehBus_vehicle10_Graphic", "T_vehCar_vehicle12_Graphic", "T_vehVan_vehicle09_Graphic"
TRAILER, TRUCK = "T_vehTruck_trailer01_Graphic", "T_vehTruck_vehicle08_Graphic"


def font(px, italic=True):
    for f in (["arialbi.ttf", "LiberationSans-BoldItalic.ttf", "DejaVuSans-BoldOblique.ttf"] if italic else ["arialbd.ttf", "LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf"]):
        try:
            return ImageFont.truetype(f, px)
        except OSError:
            pass
    raise SystemExit("no bold font found")


def text(im, box, s, colour, mirror=False, turn=False, italic=True):
    """s as large as fits in the middle of box."""
    x0, y0, x1, y1 = box
    f = font(200, italic)
    l, t, r, b = f.getbbox(s)
    k = min((x1 - x0) / (r - l), (y1 - y0) / (b - t))
    m = Image.new("L", (r - l, b - t))
    ImageDraw.Draw(m).text((-l, -t), s, fill=255, font=f)
    m = m.resize((max(1, int((r - l) * k)), max(1, int((b - t) * k))), Image.LANCZOS)
    m = m.transpose(Image.FLIP_LEFT_RIGHT) if mirror else m
    m = m.transpose(Image.ROTATE_180) if turn else m
    im.paste(Image.new("RGBA", m.size, (*colour, 255)), ((x0 + x1 - m.width) // 2, (y0 + y1 - m.height) // 2), m)


def clear(im, box):
    im.paste((0, 0, 0, 0), box)


def recolour(im, box, colour):
    """Every light (cream, sand) pixel in the box gets the colour under the letters."""
    a = np.array(im)
    p = a[box[1]:box[3], box[0]:box[2]]
    p[p[..., 0] > colour[0] + 8, :3] = colour      # the see-through part keeps its alpha
    return Image.fromarray(a)


tiles = {f.stem: Image.open(f).convert("RGBA") for f in SRC.glob("*Graphic*.png")}


def each(name):
    """The left (Graphic) and right (GraphicR) tile of one number, with whether it is the right one."""
    base, n = name.rsplit(".", 1)
    return [(k, k == f"{base}R.{n}") for k in (f"{base}.{n}", f"{base}R.{n}") if k in tiles]


for k, right in each(BUS + ".1011"):
    clear(tiles[k], (1178, 235, 1470, 358))
    clear(tiles[k], (60, 880, 990, 1003))
    text(tiles[k], (110, 905, 940, 985), "STADSVERVOER", BLUE, mirror=not right)
for k, _ in each(BUS + ".1016"):
    clear(tiles[k], (0, 0, 2048, 2048))
    text(tiles[k], (144, 1101, 910, 1195), "12 CENTRAAL", AMBER, italic=False)
    text(tiles[k], (230, 1375, 1891, 1581), "12 CENTRAAL", AMBER, italic=False)
for k, _ in each(BUS + ".1102"):
    clear(tiles[k], (1100, 840, 1285, 956))
    text(tiles[k], (1119, 855, 1265, 941), "12", AMBER, italic=False)

for k, _ in each(TRAILER + ".1002"):
    clear(tiles[k], (55, 435, 505, 570))      # the English LONG VEHICLE board

for n, box in ((1032, (1330, 1180, 1890, 1240)), (1062, (50, 135, 560, 195))):      # WATCH YOUR STEP under the doors
    for k, _ in each(f"{BUS}.{n}"):
        clear(tiles[k], box)
for k, _ in each(VAN + ".1032"):
    tiles[k] = recolour(tiles[k], (255, 1275, 590, 1427), TEAL)
    clear(tiles[k], (655, 1366, 1450, 1427))
    text(tiles[k], (300, 1290, 540, 1415), "LP", SAND)
    text(tiles[k], (665, 1376, 1425, 1420), "LOWLAND PAKKETDIENST", SAND)
for k, _ in each(VAN + ".1042"):
    tiles[k] = recolour(tiles[k], (1470, 1275, 1815, 1427), TEAL)
    clear(tiles[k], (600, 1366, 1395, 1427))
    text(tiles[k], (1515, 1290, 1755, 1415), "LP", SAND)
    text(tiles[k], (625, 1376, 1385, 1420), "LOWLAND PAKKETDIENST", SAND)
for k, _ in each(VAN + ".1002"):
    tiles[k] = recolour(tiles[k], (140, 845, 300, 922), TEAL)
    tiles[k] = recolour(tiles[k], (1250, 768, 1515, 888), TEAL)
    clear(tiles[k], (328, 892, 700, 924))
    text(tiles[k], (165, 854, 280, 918), "LP", SAND)
    text(tiles[k], (1290, 780, 1475, 878), "LP", SAND)
    text(tiles[k], (334, 899, 688, 921), "LOWLAND PAKKETDIENST", SAND)

for k in [k for k in tiles if k.startswith((TRAILER, TRUCK)) and k.split(".")[1] in "1011 1021 1041 1092 1102 1001 1142"]:
    tiles[k] = recolour(tiles[k], (0, 1440, 2048, 1830), BAND) if "trailer" not in k else recolour(tiles[k], (0, 1100, 2048, 1700), BAND)
text(tiles[TRAILER + ".1021"], (190, 1462, 940, 1535), "LOWLAND CARGO", CREAM)
text(tiles[TRAILER + "R.1041"], (60, 1566, 805, 1640), "LOWLAND CARGO", CREAM, mirror=True)
for r in ("", "R"):
    text(tiles[f"{TRAILER}{r}.1102"], (1200, 1440, 1744, 1512), "LOWLAND", CREAM)
    text(tiles[f"{TRAILER}{r}.1092"], (1234, 1452, 1714, 1498), "CARGO", CREAM)
    text(tiles[f"{TRUCK}{r}.1001"], (200, 1762, 740, 1800), "LOWLAND CARGO", CREAM, mirror=bool(r))

for k, _ in each(TAXI + ".1032"):
    d = ImageDraw.Draw(tiles[k])
    for box, turn in (((44, 474, 890, 838), False), ((44, 852, 892, 1212), True)):
        d.rectangle(box, fill=(18, 40, 78, 255))
        text(tiles[k], (box[0] + 60, box[1] + 60, box[2] - 60, box[3] - 60), "LOWLAND TAXI", (255, 200, 40), turn=turn)
for k, right in each(TAXI + ".1001"):      # no chequers, dollar fares or licence number: only a plain word on the doors
    clear(tiles[k], (0, 0, 2048, 2048))
    text(tiles[k], (880, 1690, 1290, 1860), "TAXI", (14, 26, 52), mirror=right, italic=False)
for k, _ in each(TAXI + ".1002"):
    clear(tiles[k], (0, 0, 2048, 2048))

for k, im in tiles.items():
    im.save(OUT / f"{k}.png")

# The bus has more English baked into its base colour: the destination signs, and advertisements of made-up shops inside.
def base(n, change):
    im = Image.open(BASE.format(n)).convert("RGBA")
    rgb = im.convert("RGB")
    change(rgb)
    rgb.putalpha(im.getchannel("A"))
    rgb.save(OUT / f"T_vehBus_vehicle10_C.{n}.png")


def signs(im):
    d = ImageDraw.Draw(im)
    d.rectangle((290, 890, 866, 1004), fill=(66, 66, 66))
    for panel, box in (((128, 1072, 932, 1224), (144, 1101, 910, 1195)), ((56, 1350, 1948, 1602), (230, 1375, 1891, 1581)), ((1228, 1024, 1758, 1210), (1250, 1064, 1730, 1156))):
        d.rectangle(panel, fill=(44, 40, 38))
        text(im, box, "12 CENTRAAL", (226, 140, 40), italic=False)


def adverts(im):
    for x0, y0, x1, y1 in ((560, 38, 1052, 162), (40, 318, 892, 454), (916, 318, 1540, 454), (40, 602, 892, 738), (914, 602, 1535, 738), (46, 886, 666, 1022), (918, 886, 1534, 1022),
                           (262, 1172, 880, 1308), (910, 1168, 1548, 1308), (156, 1456, 768, 1592), (918, 1456, 1540, 1594), (48, 1742, 892, 1876), (958, 1740, 1592, 1876)):
        im.paste(im.crop((x0, y1 + 4, x1, y1 + 4 + y1 - y0)), (x0, y0))      # the bare wall right under it


BASE = str(SRC / "T_vehBus_vehicle10_C.{}.png")
for f in SRC.glob("T_vehBus_vehicle10_C.*.png"):
    shutil.copy(f, OUT)
base(1016, signs)
base(1214, adverts)

# Plates: every number has a Q, which no real Dutch plate has. Atlas of 4 x 8, each 512 x 128, the plate fills it (52 x 13 cm of picture, 52 x 11 cm of plate).
rnd = random.Random(2912)
im = Image.new("RGB", (2048, 1024))
for i in range(32):
    taxi = i >= 28
    L = "BDFGHJKLNPRSTVXZ"
    a, b = "Q" + rnd.choice(L), rnd.choice(L) + rnd.choice(L)
    s = f"{a}-{rnd.randint(100, 999)}-{rnd.choice(L)}" if i % 3 == 0 else f"{rnd.choice(L)}-{rnd.randint(100, 999)}-{a}" if i % 3 == 1 else f"{rnd.randint(10, 99)}-{b}-{a}"
    p = Image.new("RGB", (512, 128), (110, 178, 225) if taxi else (246, 190, 0))
    d = ImageDraw.Draw(p)
    d.rectangle((0, 0, 50, 128), fill=(0, 45, 145))
    for n in range(12):
        x, y = 25 + 14 * np.cos(n * np.pi / 6), 40 + 14 * np.sin(n * np.pi / 6)
        d.ellipse((x - 2, y - 2, x + 2, y + 2), fill=(250, 215, 0))
    d.text((25, 95), "NL", fill=(255, 255, 255), font=font(28, False), anchor="mm")
    text(p, (72, 26, 494, 102), s, (12, 12, 12), italic=False)
    d.rectangle((0, 0, 511, 127), outline=(20, 20, 20), width=3)
    im.paste(p, (i % 4 * 512, i // 4 * 128))
im.save(OUT / "kentekens.png")

# Police: slanted blue and red stripes at the back, POLITIE on the doors, thinner stripes in front. _r: nose to the right, _l: nose to the left.
W, H = 2048, 512
STRIPES = [(30 + i * 118, 82 - i * 5) for i in range(6)] + [(1530 + i * 90, 46 - i * 9) for i in range(4)]
for side in "rl":
    im = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(im)
    for i, (x, w) in enumerate(STRIPES):
        d.polygon([(x, H), (x + w, H), (x + w + 220, 0), (x + 220, 0)], fill=(196, 18, 32, 255) if i % 2 else (12, 60, 160, 255))
    if side == "l":
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    text(im, (930, 170, 1500, 330) if side == "r" else (W - 1500, 170, W - 930, 330), "POLITIE", (12, 60, 160), italic=False)
    im.save(OUT / f"politie_{side}.png")
print(len(tiles), "tiles ->", OUT)
