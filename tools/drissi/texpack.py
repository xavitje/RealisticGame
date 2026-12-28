"""Pack CC0 material scans (ambientCG) into one small map per material: R = colour detail (mean .5), G = roughness, B = height.
Used by mats.py (box projection in metres) and later by the Unreal material. python texpack.py <folder with the unpacked sets>"""
import glob, os, sys
import numpy as np
from PIL import Image
SETS = dict(leer="Leather037", leer_grof="Leather026", carbon="Fabric004", geborsteld="Metal009", rubber="Rubber004", plastic="Plastic018A", tapijt="Carpet012", stof="Fabric030", mesh="Fabric061", alcantara="Carpet016")
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tex")
for n, s in SETS.items():
    g = lambda k: np.asarray(Image.open(glob.glob(f"{sys.argv[1]}/{s}/*_{k}.jpg")[0]).convert("L"), float) / 255
    c, r, h = g("Color"), g("Roughness"), g("Displacement")
    c = np.clip(c / c.mean() * .5, 0, 1)
    h = (h - np.percentile(h, .5)) / (np.percentile(h, 99.5) - np.percentile(h, .5) + 1e-6)
    r = np.clip(.5 + (r - r.mean()), 0, 1)                         # variation around .5; the level is set per material
    Image.fromarray((np.clip(np.stack([c, r, h], -1), 0, 1) * 255).astype("uint8")).save(f"{out}/{n}.png")
    print(n, s, "colour std %.3f rough std %.3f" % (c.std(), r.std()))
