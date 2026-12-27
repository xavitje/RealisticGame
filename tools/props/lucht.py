"""Night sky textures (round 2, 27-12): the real stars over the Netherlands and the real moon. Run once in any python with
numpy + Pillow; the results are in git. Sources, both public domain: Yale Bright Star Catalogue 5
(http://tdc-www.harvard.edu/catalogs/bsc5.dat.gz) and NASA SVS CGI Moon Kit (svs.gsfc.nasa.gov/4720, lroc_color_2k.jpg).
  python tools/props/lucht.py <folder with both downloads>"""
import gzip
import pathlib
import sys

import numpy as np
from PIL import Image

SRC = pathlib.Path(sys.argv[1])
OUT = pathlib.Path(__file__).resolve().parents[2] / "assets" / "props" / "lucht"
LAT, SIDEREAL = np.radians(52.4), np.radians(75.0)       # Orion in the south: a December night around midnight
W, H = 4096, 2048
MAG = 4.3                                                # what a city sky still shows


def stars():
    img = np.zeros((H, W), np.float32)
    n = 0
    for line in gzip.open(SRC / "bsc5.dat.gz", "rt", encoding="latin-1"):
        try:
            ra = (int(line[75:77]) + int(line[77:79]) / 60 + float(line[79:83]) / 3600) * np.pi / 12
            dec = np.radians(int(line[84:86]) + int(line[86:88]) / 60 + int(line[88:90]) / 3600) * (-1 if line[83] == "-" else 1)
            mag = float(line[102:107])
        except ValueError:
            continue                                     # a few entries are no stars and have no position
        if mag > MAG:
            continue
        ha = SIDEREAL - ra
        up = np.sin(dec) * np.sin(LAT) + np.cos(dec) * np.cos(LAT) * np.cos(ha)
        north = np.sin(dec) * np.cos(LAT) - np.cos(dec) * np.sin(LAT) * np.cos(ha)
        east = -np.cos(dec) * np.sin(ha)
        if up < 0.05:
            continue
        # the game: the sun rises at -X and stands at -Y at noon, so east = -X, north = +Y
        u = (np.arctan2(north, -east) / (2 * np.pi)) % 1 * W
        v = np.arccos(np.clip(up, -1, 1)) / np.pi * H
        flux = 10 ** (-0.4 * mag)
        wide = 1 / max(np.sin(np.arccos(up)), 0.05)      # keeps a star round near the zenith
        rx = int(np.ceil(4 * wide))
        ys, xs = np.mgrid[int(v) - 4:int(v) + 5, int(u) - rx:int(u) + rx + 1]
        ok = (ys >= 0) & (ys < H)
        blob = flux * np.exp(-(((xs + 0.5 - u) / wide) ** 2 + (ys + 0.5 - v) ** 2) / (2 * 0.8 ** 2))
        np.add.at(img, (ys[ok], xs[ok] % W), blob[ok])
        n += 1
    assert 200 < n < 600, n                              # half the sky down to 4.3
    # square root: 8 bits hold the faint stars too; the material squares it again
    Image.fromarray((np.sqrt(np.clip(img, 0, 1)) * 255).round().astype(np.uint8)).save(OUT / "T_Sterren.png")
    print("stars", n)


def moon():
    m = np.asarray(Image.open(SRC / "lroc_color_2k.jpg").convert("L"), np.float32) / 255
    h, w = m.shape
    s = 1024
    y, x = np.mgrid[0:s, 0:s]
    x, y = (x + 0.5) / s * 2 - 1, 1 - (y + 0.5) / s * 2
    r2 = x * x + y * y
    z = np.sqrt(np.clip(1 - r2, 0, 1))
    lon, lat = np.arctan2(x, z), np.arcsin(np.clip(y, -1, 1))
    c = m[np.clip(((0.5 - lat / np.pi) * h).astype(int), 0, h - 1), ((0.5 + lon / (2 * np.pi)) * w).astype(int) % w]
    c = np.where(r2 < 1, c / c[r2 < 0.9].max(), 0)
    Image.fromarray((c * 255).astype(np.uint8)).resize((256, 256), Image.LANCZOS).save(OUT / "T_Maan.png")


OUT.mkdir(parents=True, exist_ok=True)
stars()
moon()
