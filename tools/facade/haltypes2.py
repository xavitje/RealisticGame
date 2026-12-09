"""Review renders, ronde 2 (09-12): the four new hall types of hallen2.py, the existing three in new colours, each on a
fully dressed plot (hallen2.kavel). Per type a street view and an aerial view, plus plot close-ups; overzicht.jpg.

Run: blender -b --factory-startup -P tools/facade/haltypes2.py -- [--types kantoorkop,...] [--samples 64]
     [--res 1600x900] [--out renders/stad/haltypes_v2] [--views straat,lucht,kavel]
"""
import argparse
import math
import pathlib
import random
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
if "--sheet" not in sys.argv:
    import bpy
    import numpy as np
    import build_street as street  # noqa: E402
    import hallen  # noqa: E402
    import hallen2  # noqa: E402
    import huistypes  # noqa: E402
NL = dict(kantoorkop="Hal met kantoorkop (bedrijfsvilla)", oudehal="Oudere hal (jaren 70-80, golfplaat)",
          autobedrijf="Autobedrijf / garage met showroom", bouwbedrijf="Bouwbedrijf / aannemer met opslagterrein",
          distributiehal="Distributiehal (nieuwe kleuren)", bedrijfsunits="Bedrijfsverzamelgebouw (nieuwe kleuren)",
          groothandel="Groothandel (nieuwe kleuren)")

ROOT = HERE.parents[1]
SIZE = dict(kantoorkop=(48.0, 40.0), oudehal=(24.0, 40.0), autobedrijf=(44.0, 34.0), bouwbedrijf=(30.0, 24.0),
            distributiehal=(60.0, 40.0), bedrijfsunits=(50.0, 22.0), groothandel=(46.0, 34.0))
G = dict(kantoorkop=34.0, oudehal=20.0, autobedrijf=30.0, bouwbedrijf=20.0, distributiehal=34.0, bedrijfsunits=18.0,
         groothandel=24.0)
RECOLOUR = dict(distributiehal=("witgrijs", "blauw"), bedrijfsunits=("antraciet", "oranje"), groothandel=("donkergroen", "geel"))


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--types", default="kantoorkop,oudehal,autobedrijf,bouwbedrijf,distributiehal,bedrijfsunits,groothandel")
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--res", default="1600x900")
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--out", default=str(ROOT / "renders" / "stad" / "haltypes_v2"))
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    ap.add_argument("--views", default="straat,lucht")
    return ap.parse_args(argv)


def build(t, a, nr):
    sc = street.setup(a)
    coll = sc.collection
    rng = random.Random(a.seed + nr)
    W, D = SIZE[t]
    if t in hallen2.TYPES:
        objs, W, H, brand, info = hallen2.TYPES[t](0.0, rng, coll, W=W, D=D)
    else:            # an approved type in a new colour: swap the cladding and accent after building
        fn = dict(distributiehal=hallen.distributiehal, bedrijfsunits=hallen.bedrijfsunits, groothandel=hallen.groothandel)[t]
        kw = dict(W=W, D=D) if t != "bedrijfsunits" else dict(n=5, UW=W / 5, D=D)
        objs, W, H, brand = fn(0.0, rng, coll, **kw)
        cn, bn = RECOLOUR[t]
        clad, acc = hallen2.matt(f"RC_clad_{t}", hallen2.CLAD[cn]), hallen.coated(f"RC_acc_{t}", hallen2.BRAND[bn])
        for o in objs:
            for sl in getattr(o, "material_slots", []):
                if sl.material and sl.material.name.startswith("HL_clad"):
                    sl.material = clad
                elif sl.material and sl.material.name.startswith(("HL_acc", "HL_letters")):
                    sl.material = acc
        brand = brand or hallen.BRANDS[2]
        docks = []
        if t == "distributiehal":
            docks = []          # its docks are on the front (approved type): no lorries placed by kavel
        info = dict(front=-10.0 if t == "distributiehal" else 0.0, docks=docks, name=brand, accent=hallen2.BRAND[bn])
    g = G[t]
    trees = hallen2.ASSETS / "models" / "sketchfab"
    trng = random.Random(a.seed + 9)
    linde = [trees / f"linde_{i}" / f"linde_{i}.glb" for i in (1, 2) if (trees / f"linde_{i}" / f"linde_{i}.glb").exists()]
    cam_x = W * 0.25 - 14.0
    street_tree = (lambda n, p: [] if abs(p[0] - cam_x) < 9.0 else hallen.tree_model(trng.choice(linde), p, coll, 11.0, trng)) if linde else None
    huistypes.street_scene(-40.0, W + 40.0, g, coll, random.Random(a.seed + 5), tree=street_tree)
    bs = street.bs
    bs.slab("HT_verte", (-3000.0, -3000.0, -0.32), (3000.0, 3000.0, -0.30), bpy.data.materials["HT_gras"], coll=coll)
    pop = trees / "italiaanse_populier_1" / "italiaanse_populier_1.glb"
    if pop.exists():          # the windbreak beyond the ditch
        x = -40.0
        while x < W + 50.0:
            hallen.tree_model(pop, (x + trng.uniform(-0.5, 0.5), D + 26.0, 0.0), coll, 22.0, trng)
            x += 6.5
    hallen2.kavel(t, W, D, g, info, coll, rng, 12 + 2 * nr)
    hallen2.type_extras(t, W, D, g, info, coll, rng)
    if t != "bouwbedrijf" and t != "autobedrijf":
        hallen.container(f"C{t}", (W + 6.5, D * 0.7, 0.0), rng, coll, yaw=math.radians(90))
    return sc, W, H, g, D, info


def main():
    a = parse()
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    resx, resy = (int(v) for v in a.res.split("x"))
    done = []
    for nr, t in enumerate(a.types.split(",")):
        sc, W, H, g, D, info = build(t, a, nr)
        sc.render.resolution_x, sc.render.resolution_y = resx, resy
        fy = info.get("front", 0.0)
        for v in a.views.split(","):
            name = f"{t}_{v}"
            if v == "straat":         # eye height from the far pavement
                street.camera(sc, name, (W * 0.25 - 14.0, -(g + 9.5), 1.7), (W * 0.42, fy, min(H * 0.42, 5.0)), 22)
            elif v == "lucht":
                street.camera(sc, name, (-30.0, -(g + 55.0), 34.0), (W * 0.45, D * 0.35, 2.0), 30)
            elif v == "kavel":        # the drive and the side of the plot from the pavement, the yard behind the fence
                street.camera(sc, name, (W + 14.0, -(g + 6.0), 1.7), (W - 6.0, fy + 8.0, 2.2), 24)
            elif v == "erf":          # the yard from the side strip: docks, lorries, bins, masts
                street.camera(sc, name, (W + 10.5, fy - 2.0, 2.2), (W - 2.0, D * 0.8, 2.0), 20)
            street.render(sc, name, out, np.random.default_rng(7), a.look, dict(type=t, name=NL[t], width=W, height=H))
            done.append(name)
    sheet(out, done)


def sheet(out, names):
    try:
        from PIL import Image, ImageDraw
    except ImportError:          # Blender's Python has no PIL: python tools/facade/haltypes2.py --sheet <out> afterwards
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
        t, v = n.rsplit("_", 1)
        d.text((x + 10, y + 10), f"{NL[t]} ({v})", fill="black")
    pg.save(out / "overzicht.jpg", quality=88)


if __name__ == "__main__":
    if "--sheet" in sys.argv:      # plain python: the contact sheet of what is rendered in that folder
        o = pathlib.Path(sys.argv[sys.argv.index("--sheet") + 1])
        sheet(o, sorted(f.stem for f in o.glob("*_*.png")))
    else:
        main()
