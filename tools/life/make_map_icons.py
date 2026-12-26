"""Rafi 26-12: the map's icons (a basket for the supermarket, a pump for the petrol station, ...), drawn here: one sheet of
8 x 8 cells of 128 px, white on transparent, coloured by the HUD (ALabHUD::MapIcon). Cell numbers: CELLS below.
  python tools/life/make_map_icons.py   -> assets/props/map/kaart_iconen.png
Then: LAB_MAP_NAME=kaart_iconen python tools/unreal/run_ue.py ... --cmd tools/unreal/import_map.py  (T_KaartIconen)
"""
import math
import pathlib

from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "assets" / "props" / "map" / "kaart_iconen.png"
N, CELL, SS = 8, 128, 8            # drawn SS times larger, then shrunk: smooth edges
U = CELL * SS / 100.0              # one unit = 1 % of a cell


class Pen:
    """Shapes in 0..100 cell units; on=False cuts out."""

    def __init__(self):
        self.im = Image.new("L", (CELL * SS, CELL * SS), 0)
        self.d = ImageDraw.Draw(self.im)

    def poly(self, pts, on=True):
        self.d.polygon([(x * U, y * U) for x, y in pts], fill=255 if on else 0)

    def rect(self, x0, y0, x1, y1, r=0, on=True):
        self.d.rounded_rectangle([x0 * U, y0 * U, x1 * U, y1 * U], r * U, fill=255 if on else 0)

    def disc(self, x, y, r, on=True, ry=None):
        ry = ry or r
        self.d.ellipse([(x - r) * U, (y - ry) * U, (x + r) * U, (y + ry) * U], fill=255 if on else 0)

    def line(self, pts, w, on=True):
        self.d.line([(x * U, y * U) for x, y in pts], fill=255 if on else 0, width=int(w * U), joint="curve")
        for x, y in pts:
            self.disc(x, y, w / 2, on)

    def arc(self, x, y, r, a0, a1, w):
        self.line([(x + r * math.cos(math.radians(a0 + (a1 - a0) * i / 24)), y + r * math.sin(math.radians(a0 + (a1 - a0) * i / 24)))
                   for i in range(25)], w)


def basis(p):
    p.poly([(50, 14), (90, 50), (10, 50)])
    p.rect(20, 46, 80, 86, 3)
    p.rect(42, 58, 58, 88, 0, False)


def museum(p):
    p.poly([(50, 12), (90, 34), (10, 34)])
    for x in (18, 38, 55, 75):
        p.rect(x, 40, x + 8, 74)
    p.rect(12, 78, 88, 88, 2)


def politie(p):
    p.poly([(50, 10), (84, 22), (82, 54), (70, 76), (50, 90), (30, 76), (18, 54), (16, 22)])
    star = [(50 + (21 if i % 2 == 0 else 9) * math.sin(math.pi * i / 5), 47 - (21 if i % 2 == 0 else 9) * math.cos(math.pi * i / 5)) for i in range(10)]
    p.poly(star, False)


def mand(p):
    p.line([(30, 42), (44, 16)], 7)
    p.line([(70, 42), (56, 16)], 7)
    p.rect(8, 38, 92, 50, 4)
    p.poly([(15, 54), (85, 54), (76, 88), (24, 88)])
    for x in (34, 50, 66):
        p.rect(x - 3, 60, x + 3, 81, 3, False)


def pomp(p):
    p.rect(18, 12, 60, 86, 6)
    p.rect(26, 22, 52, 42, 3, False)
    p.rect(12, 82, 66, 90, 2)
    p.line([(60, 52), (70, 52), (70, 72), (76, 78), (83, 72), (83, 38), (70, 24)], 6)
    p.rect(76, 34, 90, 50, 3)


def shirt(p):
    p.poly([(34, 14), (66, 14), (94, 32), (82, 52), (72, 46), (72, 88), (28, 88), (28, 46), (18, 52), (6, 32)])
    p.disc(50, 13, 12, False)


def schaar(p):
    p.line([(30, 66), (74, 12)], 8)
    p.line([(70, 66), (26, 12)], 8)
    for x in (27, 73):
        p.disc(x, 76, 15)
        p.disc(x, 76, 7, False)
    p.disc(50, 41, 3, False)


def sleutel(p):          # a spanner
    p.line([(30, 74), (66, 36)], 15)
    p.disc(70, 30, 21)
    p.poly([(68, 34), (74, 4), (100, 0), (98, 26)], False)
    p.disc(27, 77, 14)
    p.disc(27, 77, 6, False)


def hamer(p):
    p.poly([(20, 20), (62, 14), (84, 34), (80, 40), (62, 32), (62, 38), (20, 40)])
    p.rect(40, 36, 54, 90, 4)


def telefoon(p):
    p.rect(27, 8, 73, 92, 9)
    p.rect(33, 20, 67, 74, 2, False)
    p.disc(50, 83, 4, False)


def pand(p):             # the pawnbroker's three balls
    p.line([(20, 22), (80, 22)], 7)
    p.line([(50, 12), (50, 60)], 6)
    p.line([(24, 22), (24, 40)], 5)
    p.line([(76, 22), (76, 40)], 5)
    p.disc(24, 48, 14)
    p.disc(76, 48, 14)
    p.disc(50, 73, 16)


def bestek(p):
    for x in (22, 31, 40):
        p.line([(x, 14), (x, 36)], 5)
    p.poly([(19, 34), (43, 34), (38, 48), (24, 48)])
    p.line([(31, 44), (31, 86)], 8)
    p.poly([(66, 12), (78, 26), (78, 54), (62, 54), (62, 20)])
    p.line([(70, 50), (70, 86)], 8)


def friet(p):
    for x, y in ((28, 18), (39, 10), (50, 15), (61, 8), (72, 18)):
        p.rect(x - 4, y, x + 4, 56, 1)
    p.poly([(18, 44), (32, 50), (50, 52), (68, 50), (82, 44), (73, 90), (27, 90)])


def bier(p):
    p.rect(18, 30, 66, 88, 5)
    for x in (31, 42, 53):
        p.rect(x - 2.5, 46, x + 2.5, 78, 2, False)
    p.arc(66, 58, 17, -80, 80, 8)
    for x, y, r in ((24, 25, 11), (41, 19, 13), (59, 25, 11)):
        p.disc(x, y, r)


def parkeren(p):
    p.rect(28, 12, 43, 88, 2)
    p.disc(52, 36, 24)
    p.rect(35, 12, 52, 60)
    p.disc(51, 36, 10, False)
    p.rect(43, 26, 51, 46, 0, False)


def tas(p):
    p.arc(50, 34, 17, 180, 360, 7)
    p.poly([(16, 34), (84, 34), (90, 90), (10, 90)])
    p.disc(34, 46, 4, False)
    p.disc(66, 46, 4, False)


def bed(p):
    p.rect(8, 24, 17, 82, 3)
    p.rect(8, 56, 92, 70, 3)
    p.rect(83, 50, 92, 82, 3)
    p.disc(30, 44, 9)
    p.poly([(43, 53), (43, 36), (76, 36), (91, 53)])


def auto(p):
    p.poly([(24, 44), (34, 24), (66, 24), (76, 44)])
    p.rect(12, 42, 88, 70, 6)
    p.poly([(33, 43), (39, 31), (61, 31), (67, 43)], False)
    p.rect(17, 64, 31, 82, 3)
    p.rect(69, 64, 83, 82, 3)
    p.disc(25, 55, 5, False)
    p.disc(75, 55, 5, False)


def kerk(p):
    p.rect(46, 6, 54, 34)
    p.rect(38, 13, 62, 20)
    p.poly([(50, 28), (72, 48), (72, 90), (28, 90), (28, 48)])
    p.poly([(26, 60), (8, 70), (8, 90), (26, 90)])
    p.poly([(74, 60), (92, 70), (92, 90), (74, 90)])
    p.disc(50, 72, 8, False)
    p.rect(42, 72, 58, 91, 0, False)


def school(p):
    p.poly([(50, 18), (96, 40), (50, 62), (4, 40)])
    p.poly([(24, 55), (50, 68), (76, 55), (76, 73), (50, 85), (24, 73)])
    p.line([(88, 44), (88, 70)], 5)


def thee(p):
    p.poly([(14, 40), (72, 40), (68, 66), (56, 76), (30, 76), (18, 66)])
    p.arc(72, 53, 13, -90, 90, 7)
    p.rect(10, 81, 78, 88, 3)
    for x in (32, 50):
        p.line([(x, 32), (x + 4, 24), (x, 16), (x + 3, 9)], 5)


def anker(p):
    p.disc(50, 19, 12)
    p.disc(50, 19, 5, False)
    p.line([(50, 30), (50, 86)], 9)
    p.line([(32, 42), (68, 42)], 8)
    p.arc(50, 52, 34, 5, 175, 9)
    p.poly([(6, 62), (12, 42), (28, 58)])
    p.poly([(94, 62), (88, 42), (72, 58)])


def zeilboot(p):
    p.poly([(54, 8), (86, 62), (54, 62)])
    p.poly([(46, 20), (46, 62), (18, 62)])
    p.poly([(8, 70), (92, 70), (78, 90), (24, 90)])


def vuurtoren(p):
    p.poly([(40, 36), (60, 36), (68, 90), (32, 90)])
    p.poly([(37, 58), (64, 50), (65, 58), (36, 67)], False)
    p.rect(34, 30, 66, 37, 2)
    p.rect(42, 17, 58, 31)
    p.poly([(38, 17), (50, 6), (62, 17)])
    p.poly([(30, 22), (4, 12), (4, 34)])
    p.poly([(70, 22), (96, 12), (96, 34)])


def schijf(p):           # behind every place: a round badge
    p.disc(50, 50, 48)


def speld(p):            # the waypoint
    p.disc(50, 36, 30)
    p.poly([(24, 50), (76, 50), (50, 96)])
    p.disc(50, 36, 12, False)


def gebouwen(p):
    p.rect(10, 38, 44, 90, 2)
    p.rect(48, 12, 90, 90, 2)
    for y in (48, 62, 76):
        for x in (18, 31):
            p.rect(x, y, x + 6, y + 7, 0, False)
    for y in (22, 37, 52, 67):
        for x in (56, 67, 78):
            p.rect(x, y, x + 6, y + 8, 0, False)


def straat(p):
    p.poly([(34, 10), (66, 10), (94, 90), (6, 90)])
    for y0, y1, w in ((14, 28, 2.5), (38, 56, 3.5), (67, 90, 5)):
        p.rect(50 - w, y0, 50 + w, y1, 0, False)


def stoep(p):            # paving slabs in a running bond
    for r, y in enumerate((12, 38, 64)):
        for x in ((10, 51), (-11, 30, 71), (10, 51))[r]:
            p.rect(max(10, x), y, min(90, x + 38), y + 23, 2)


def water(p):
    for y in (28, 50, 72):
        p.line([(8 + 84 * i / 40, y + 7 * math.sin(2 * math.pi * i / 20)) for i in range(41)], 9)


def park(p):             # a bench under a tree
    p.disc(36, 32, 24)
    p.rect(32, 50, 40, 88)
    p.rect(52, 62, 92, 69, 2)
    p.rect(52, 74, 92, 80, 2)
    p.rect(56, 78, 61, 90)
    p.rect(83, 78, 88, 90)


def boom(p):
    p.disc(50, 32, 24)
    p.disc(32, 46, 19)
    p.disc(68, 46, 19)
    p.rect(45, 50, 55, 92)


def speler(p):
    p.disc(50, 28, 18)
    p.disc(50, 88, 34, True, 38)
    p.rect(0, 90, 100, 100, 0, False)


def geld(p):             # a banknote and coins: how much money you have
    p.rect(6, 22, 94, 66, 5)
    p.disc(50, 44, 14, False)
    p.disc(50, 44, 8)
    p.disc(19, 44, 4, False)
    p.disc(81, 44, 4, False)
    p.rect(14, 71, 86, 77, 2)
    p.rect(22, 82, 78, 88, 2)


# the order is ALabHUD's: MapPlaces[].Icon and the cells named in DrawMap / DrawHUD
CELLS = [basis, museum, politie, mand, pomp, shirt, schaar, sleutel, hamer, telefoon, pand, bestek, friet, bier, parkeren, tas,
         bed, auto, kerk, school, thee, anker, zeilboot, vuurtoren, schijf, speld, gebouwen, straat, stoep, water, park, boom, speler, geld]


def main():
    alpha = Image.new("L", (N * CELL, N * CELL), 0)
    for i, f in enumerate(CELLS):
        p = Pen()
        f(p)
        inner = CELL - 8                                       # a margin, or the smaller mips bleed into each other
        alpha.paste(p.im.resize((inner, inner), Image.LANCZOS), (i % N * CELL + 4, i // N * CELL + 4))
    im = Image.new("RGBA", alpha.size, (255, 255, 255, 0))
    im.putalpha(alpha)
    assert all(alpha.crop((i % N * CELL, i // N * CELL, (i % N + 1) * CELL, (i // N + 1) * CELL)).getbbox() for i in range(len(CELLS)))
    im.save(OUT)
    print(OUT, len(CELLS), "icons")


if __name__ == "__main__":
    main()
