"""Review renders of the bedrijfshallen (hallen.py) for Rafi, before anything goes to Unreal: per hall type a view
from the far pavement and one from the air (roof, sides, yard), plus overzicht.png.

Run: blender -b --factory-startup -P tools/facade/haltypes.py -- [--types distributiehal,...] [--samples 64]
     [--res 1600x900] [--out renders/stad/haltypes]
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
import hallen  # noqa: E402
import huistypes  # noqa: E402

ROOT = HERE.parents[1]
TYPES = dict(distributiehal=hallen.distributiehal, bedrijfsunits=hallen.bedrijfsunits, groothandel=hallen.groothandel)
NL = dict(distributiehal="Distributiehal met docks en kantoor", bedrijfsunits="Bedrijfsverzamelgebouw (units)",
          groothandel="Groothandel / bouwmarkt")
YARD = dict(distributiehal=34.0, bedrijfsunits=16.0, groothandel=22.0)     # m from the facade to the street
# the car models are not in git (Rafi's local assets): this checkout's, else the main checkout's
ASSETS = next((r / "assets" for r in (ROOT, pathlib.Path("D:/RealisticGame")) if (r / "assets" / "life" / "cars" / "busje" / "full.fbx").exists()),
              ROOT / "assets")
CARS = ASSETS / "life" / "cars"


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--types", default=",".join(TYPES))
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--res", default="1600x900")
    ap.add_argument("--seed", type=int, default=4)
    ap.add_argument("--out", default=str(ROOT / "renders" / "stad" / "haltypes"))
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    ap.add_argument("--views", default="straat,lucht")
    return ap.parse_args(argv)


def build(t, a):
    sc = street.setup(a)
    coll = sc.collection
    rng = random.Random(a.seed)
    objs, W, H, brand = TYPES[t](0.0, rng, coll)
    G = YARD[t]
    # Dutch trees, real models: linden along the street, a row of Italian poplars as the windbreak behind the
    # terrain (the classic edge of a Dutch bedrijventerrein), black poplars at the corners
    trees = ASSETS / "models" / "sketchfab"
    trng = random.Random(a.seed + 9)
    linde = [trees / f"linde_{i}" / f"linde_{i}.glb" for i in (1, 2) if (trees / f"linde_{i}" / f"linde_{i}.glb").exists()]
    cam_x = W * 0.25 - 14.0         # the street view's camera: no tree right in front of the lens
    street_tree = (lambda n, p: [] if abs(p[0] - cam_x) < 9.0 else hallen.tree_model(trng.choice(linde), p, coll, 11.0, trng))         if linde else None
    huistypes.street_scene(-12.0, W + 12.0, G, coll, random.Random(a.seed + 5), tree=street_tree)
    # the grass to the horizon (under the road, -0.2 m): the 400 m plane's edge showed as a dark band from the air
    bs = street.bs
    bs.slab("HT_verte", (-3000.0, -3000.0, -0.32), (3000.0, 3000.0, -0.30), bpy.data.materials["HT_gras"], coll=coll)
    pop = trees / "italiaanse_populier_1" / "italiaanse_populier_1.glb"
    if pop.exists():
        x = -30.0
        while x < W + 40.0:
            hallen.tree_model(pop, (x + trng.uniform(-0.5, 0.5), 76.0, 0.0), coll, 22.0, trng)
            x += 6.5
    zw = trees / "zwarte_populier_1" / "zwarte_populier_1.glb"
    if zw.exists():
        for p in ((-24.0, 30.0), (W + 22.0, 45.0)):
            hallen.tree_model(zw, (*p, 0.0), coll, 20.0, trng)
    hallen.yard(f"Y{t}", -12.0, W + 12.0, -G, 70.0, coll, rng, gate_x=W * 0.55)
    # life on the yard: a van at a roller door, cars on the bays, a container, pallets
    vans = [p for p in (CARS / "busje" / "full.fbx", CARS / "audi_q8" / "full.fbx", CARS / "volvo_s90" / "full.fbx") if p.exists()]
    if vans:
        hallen.import_model(vans[0], (W * 0.62, -7.5, 0.0), math.radians(90), coll, paint=(0.75, 0.75, 0.73))
    for k, p in enumerate(vans[1:3]):
        hallen.import_model(p, (6.0 + 2.8 * k if t != "distributiehal" else 20.0 + 2.8 * k, -G + 4.5, 0.0), math.radians(-90 + 4 * k), coll,
                            paint=rng.choice(((0.02, 0.02, 0.025), (0.25, 0.27, 0.30), (0.08, 0.12, 0.25), (0.45, 0.05, 0.04))))
    if t != "bedrijfsunits":
        hallen.container(f"C{t}", (W + 4.0, -14.0, 0.0), rng, coll, yaw=math.radians(90))
    pal = ASSETS / "museum_props" / "pallets.glb"
    if pal.exists() and pal.stat().st_size > 1000:
        hallen.import_model(pal, (W * 0.85, -3.5, 0.0), 0.0, coll)
    return sc, W, H, G


def main():
    a = parse()
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    resx, resy = (int(v) for v in a.res.split("x"))
    done = []
    for t in a.types.split(","):
        sc, W, H, G = build(t, a)
        sc.render.resolution_x, sc.render.resolution_y = resx, resy
        for v in a.views.split(","):
            name = f"{t}_{v}"
            if v == "straat":       # eye height from the far pavement, the hall's front and one side in view
                street.camera(sc, name, (W * 0.25 - 14.0, -(G + 9.5), 1.7), (W * 0.42, 0.0, min(H * 0.42, 5.0)), 22)
            else:                   # from the air: roof, two facades, the yard and fence
                street.camera(sc, name, (-25.0, -(G + 50.0), 30.0), (W * 0.45, 10.0, 4.0), 32)
            street.render(sc, name, out, np.random.default_rng(7), a.look, dict(type=t, name=NL[t], width=W, height=H))
            done.append(name)
    sheet(out, done)


def sheet(out, names):
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return
    ims = [(n, Image.open(out / f"{n}.png").convert("RGB")) for n in names if (out / f"{n}.png").exists()]
    if not ims:
        return
    w, h = ims[0][1].size
    rows = (len(ims) + 1) // 2
    pg = Image.new("RGB", (w, rows * (h // 2 + 40)), "white")
    d = ImageDraw.Draw(pg)
    for i, (n, im) in enumerate(ims):
        x, y = (i % 2) * w // 2, (i // 2) * (h // 2 + 40)
        pg.paste(im.resize((w // 2, h // 2)), (x, y + 40))
        d.text((x + 10, y + 10), f"{NL[n.rsplit('_', 1)[0]]} ({n.rsplit('_', 1)[1]})", fill="black")
    pg.save(out / "overzicht.png")


if __name__ == "__main__":
    main()
