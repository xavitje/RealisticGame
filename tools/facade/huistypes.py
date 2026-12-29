"""Stad v2 review renders: one street view per new house type (nieuwbouw.py), for Rafi before anything goes to Unreal.

Run: blender -b --factory-startup -P tools/facade/huistypes.py -- [--types rijtjes_70,...] [--samples 64]
     [--res 1600x900] [--out renders/stad/huistypes]
     (or with the bpy module: python tools/facade/huistypes.py -- ...)
Writes OUT/<type>.png (+ .json) and OUT/overzicht.png (all types on one sheet).
Street: the row with its fronts in y = 0 facing -y, front gardens (if the type has them), a pavement, a kerb, a 6 m
asphalt street and the far pavement; lamp posts and young street trees; same sky, sun and photo grade as niveau 5.
"""
import argparse
import math
import pathlib
import random
import sys

import bpy
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_street as street  # noqa: E402
import gevel  # noqa: E402
import nieuwbouw as nb  # noqa: E402
import street_props  # noqa: E402
from build_street import bs  # noqa: E402

ROOT = HERE.parents[1]
# per type: garden depth in front of the facades (m), camera distance factor, camera height
VIEW = dict(rijtjes_70=(4.0, 1.0, 1.7), tweekap=(5.0, 1.0, 1.7), vinex_rij=(2.5, 1.0, 1.7), galerijflat_60=(4.0, 1.25, 1.7),
            appartement_modern=(0.0, 1.7, 1.7), invul_modern=(0.0, 1.6, 1.7))


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--types", default=",".join(nb.BUILD))
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--res", default="1600x900")
    ap.add_argument("--seed", type=int, default=3)
    ap.add_argument("--out", default=str(ROOT / "renders" / "stad" / "huistypes"))
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    return ap.parse_args(argv)


def street_scene(x0, x1, G, coll, rng, tree=None):
    """Pavement, kerb, asphalt, far pavement, grass beyond; lamps and young trees along the kerb (tree(name, pos):
    another tree than the procedural elm)."""
    tiles = bs.lib("stoeptegels", "HT_stoep", dirt=0.45)
    asph = bs.lib("asfalt", "HT_asfalt", dirt=0.35)
    kerb = bs.lib("beton", "HT_band", color=(0.55, 0.54, 0.52), dirt=0.5)
    grass = bs.lib("gras", "HT_gras")
    y = -G
    out = [bs.slab("HT_stoep", (x0 - 60, y - 2.2, -0.02), (x1 + 60, y, 0.0), tiles, coll=coll),
           bs.slab("HT_band", (x0 - 60, y - 2.35, -0.15), (x1 + 60, y - 2.2, 0.0), kerb, coll=coll),
           bs.slab("HT_weg", (x0 - 60, y - 8.35, -0.20), (x1 + 60, y - 2.35, -0.14), asph, coll=coll),
           bs.slab("HT_band2", (x0 - 60, y - 8.5, -0.15), (x1 + 60, y - 8.35, 0.0), kerb, coll=coll),
           bs.slab("HT_stoep2", (x0 - 60, y - 10.5, -0.02), (x1 + 60, y - 8.5, 0.0), tiles, coll=coll),
           bs.slab("HT_berm", (x0 - 400, y - 400, -0.05), (x1 + 400, y - 10.5, -0.01), grass, coll=coll),
           bs.slab("HT_achter", (x0 - 400, 0.5, -0.05), (x1 + 400, 400, -0.01), grass, coll=coll)]
    if G > 0:   # garden strip under the rows beyond the built length
        out.append(bs.slab("HT_tuinrest", (x0 - 60, y, -0.03), (x1 + 60, 0.0, -0.01), grass, coll=coll))
    pm = street_props.materials()
    x, k = x0 + rng.uniform(2, 5), 0
    while x < x1:
        out += street_props.lamp_post(f"HT_lamp{k}", (x, y - 1.9, 0.0), pm, coll) if k % 2 == 0 else \
            (tree or (lambda n, p: street_props.tree(n, p, rng, pm, coll)))(f"HT_boom{k}", (x, y - 1.6, 0.0))
        if rng.random() < 0.3:
            out += street_props.bike(f"HT_fiets{k}", (x + 1.0, y - 1.2, 0.0), math.radians(rng.uniform(-10, 10)),
                                     rng.uniform(6, 12), rng.choice(((0.02, 0.02, 0.02), (0.25, 0.03, 0.02))), pm, coll, rng)
        x += rng.uniform(11, 15)
        k += 1
    return out


def build(t, a):
    sc = street.setup(a)
    mats = gevel.materials()
    coll = sc.collection
    rng = random.Random(a.seed)
    objs, L = nb.BUILD[t](0.0, rng, mats, coll)
    x0, x1 = 0.0, L
    if t == "invul_modern":       # between canal houses, as it would stand in the old town
        srng = random.Random(a.seed + 11)
        xl, xr = 0.0, L
        for _ in range(3):
            s = gevel.random_spec(srng, gable="lijst" if srng.random() < 0.4 else None)
            xl -= s["width"]
            gevel.build(s, x0=xl, lod=1, mats=mats, coll=coll)
            s = gevel.random_spec(srng)
            gevel.build(s, x0=xr, lod=1, mats=mats, coll=coll)
            xr += s["width"]
        x0, x1 = xl, xr
    G, far, hz = VIEW[t]
    street_scene(x0, x1, G, coll, random.Random(a.seed + 5))
    H = max(o.matrix_world.translation.z + max(v[2] for v in o.bound_box) for o in objs if o.type == "MESH")
    return sc, L, H, G, far, hz


def main():
    a = parse()
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    resx, resy = (int(v) for v in a.res.split("x"))
    done = []
    for t in a.types.split(","):
        sc, L, H, G, far, hz = build(t, a)
        sc.render.resolution_x, sc.render.resolution_y = resx, resy
        # from the far pavement, a little to the side, the whole row and its roof in view (24 mm)
        d = (G + 9.5) * far
        cx = L * 0.55
        tgt_z = min(H * 0.42, 7.0)
        street.camera(sc, t, (cx - L * 0.30 - 4.0, -d, hz), (cx, 0.0, tgt_z), 20 if H > 14 else 24)
        street.render(sc, t, out, np.random.default_rng(7), a.look, dict(type=t, name=nb.NL[t], length=round(L, 1),
                                                                        height=round(H, 1)))
        done.append(t)
    sheet(out, done)


def sheet(out, types):
    """All renders on one page with their names (PIL is not in Blender: use Blender's own image API)."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return
    ims = [Image.open(out / f"{t}.png").convert("RGB") for t in types if (out / f"{t}.png").exists()]
    if not ims:
        return
    w, h = ims[0].size
    cols = 2
    rows = (len(ims) + 1) // 2
    pg = Image.new("RGB", (cols * w // 2, rows * (h // 2 + 40)), "white")
    d = ImageDraw.Draw(pg)
    for i, (t, im) in enumerate(zip(types, ims)):
        x, y = (i % cols) * w // 2, (i // cols) * (h // 2 + 40)
        pg.paste(im.resize((w // 2, h // 2)), (x, y + 40))
        d.text((x + 10, y + 10), nb.NL[t], fill="black")
    pg.save(out / "overzicht.png")


if __name__ == "__main__":
    main()
