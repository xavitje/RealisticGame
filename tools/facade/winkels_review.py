"""Review renders of the shop types (winkels.py, stadsaudit 09-12) before anything goes into the tiles or Unreal.

A made-up street, 14 m between the fronts: the first half of the types on one side, the rest opposite, every house a
random gevel spec with a winkelpui of its type. Renders (Cycles) to renders/stad/audit2/winkels/:
  lineup_<k>.jpg  straight across the street, 3-4 shops per picture (all types)
  straat_a.jpg, straat_b.jpg  two eye-level views along the street
  blender -b --factory-startup -P tools/facade/winkels_review.py -- [--samples 96] [--views ...]
"""
import argparse
import math
import pathlib
import random
import sys

import bpy
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "facade"))
sys.path.insert(0, str(ROOT / "tools" / "lookdev"))
import build_street as st  # noqa: E402
import gevel  # noqa: E402
import winkels  # noqa: E402
from build_shed import lib, slab  # noqa: E402

OUT = ROOT / "renders" / "stad" / "audit2" / "winkels"
KINDS = list(winkels.TYPES)
GAP = 14.0          # front to front
PAVE_W = 3.0


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=96)
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--views", default="")
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    ap.add_argument("--plain", action="store_true", help="ordinary houses (facade variety), no shops; out: gevels/")
    return ap.parse_args(argv)


def house(kind, x, side, rng, mats, coll):
    """One shop house; side 0 at y = 0 facing -y, side 1 at y = -GAP facing +y. Returns (x0, x1) of its front."""
    s = gevel.random_spec(rng, gable=rng.choice(("lijst", "lijst", "hals", "trap", "klok") if kind in winkels.TYPES
                                                 else gevel.GABLES))
    s["width"] = max(s["width"], 5.6)
    s["bays"] = 3 if s["width"] < 7.4 else 4
    s["win_w"] = math.floor(min(1.2, (s["width"] - (s["bays"] + 1) * gevel.PIER_MIN) / s["bays"]) * 100) / 100
    s.update(age=rng.uniform(0.4, 0.8), dirt=rng.uniform(0.4, 0.7), wear=rng.uniform(0.2, 0.5))
    if kind in winkels.TYPES:
        winkels.apply(s, kind)
    else:
        s.update(shop=False)
    objs = gevel.build(s, x0=0.0, lod=0, mats=mats, coll=coll)
    piv = next(o for o in bpy.data.objects if o.name == f"House_H{s['seed']}_L0")
    W = s["width"]
    if side == 0:
        piv.location = (x, 0.0, 0.0)
    else:
        piv.location = (x + W, -GAP, 0.0)
        piv.rotation_euler.z = math.pi
    del objs
    return x, x + W


def ground(x1, coll):
    tiles = lib("stoeptegels", "WR_tegels", dirt=0.45, wear=0.3)
    asphalt = lib("klinkers_oud", "WR_klinkers", dirt=0.6, wear=0.5)
    kerb = lib("beton", "WR_band", color=(0.55, 0.55, 0.53), dirt=0.5, wear=0.4)
    slab("WR_stoep_a", (-20, -PAVE_W, 0), (x1 + 20, 0.3, 0.12), tiles, coll=coll)
    slab("WR_stoep_b", (-20, -GAP - 0.3, 0), (x1 + 20, -GAP + PAVE_W, 0.12), tiles, coll=coll)
    slab("WR_weg", (-20, -GAP + PAVE_W, -0.05), (x1 + 20, -PAVE_W, 0.0), asphalt, coll=coll)
    for y in (-PAVE_W, -GAP + PAVE_W):
        slab(f"WR_band{y}", (-20, y - 0.09, 0), (x1 + 20, y + 0.09, 0.13), kerb, coll=coll)


def main():
    global OUT, KINDS
    a = parse()
    if a.plain:
        OUT, KINDS = OUT.parent / "gevels", [f"huis{i}" for i in range(16)]
    OUT.mkdir(parents=True, exist_ok=True)
    sc = st.setup(a)
    coll = sc.collection
    mats = gevel.materials()
    rng = random.Random(42)
    half = (len(KINDS) + 1) // 2
    fronts = {}
    x = 0.0
    for k in KINDS[:half]:
        fronts[k] = (0,) + house(k, x, 0, rng, mats, coll)
        x = fronts[k][2]
    xa = x
    x = 0.0
    for k in KINDS[half:]:
        fronts[k] = (1,) + house(k, x, 1, rng, mats, coll)
        x = fronts[k][2]
    ground(max(xa, x), coll)
    rx, ry = (int(v) for v in a.res.split("x"))
    sc.render.resolution_x, sc.render.resolution_y = rx, ry
    views = {}
    tz, fl = (1.7, 12) if a.plain else (3.4, 19)     # plain houses: the whole front up to the gable top
    for side, ks in ((0, KINDS[:half]), (1, KINDS[half:])):
        for j in range(0, len(ks), 3):
            grp = ks[j:j + 3]
            x0, x1 = fronts[grp[0]][1], fronts[grp[-1]][2]
            cx = (x0 + x1) / 2
            if side == 0:
                views[f"lineup_{len(views)}"] = ((cx, -GAP + 1.6, 1.7), (cx, 0.0, tz), fl)
            else:
                cxx = cx
                views[f"lineup_{len(views)}"] = ((cxx, -1.6, 1.7), (cxx, -GAP, tz), fl)
    views["straat_a"] = ((4.0, -4.2, 1.65), (30.0, -2.0, 2.6), 30)
    views["straat_b"] = ((max(xa, x) - 6.0, -GAP + 4.5, 1.7), (max(xa, x) - 40.0, -GAP + 1.0, 2.4), 28)
    want = a.views.split(",") if a.views else list(views)
    for v in want:
        loc, tgt, f = views[v]
        st.camera(sc, v, loc, tgt, f)
        if a.plain and v.startswith("lineup"):     # level camera, lens shifted up: the fronts stay upright
            sc.camera.data.shift_y = 0.18
        st.render(sc, v, OUT, np.random.default_rng(7), a.look, dict(view=v))
    print("[winkels] fronts:", {k: (s, round(a_, 1), round(b_, 1)) for k, (s, a_, b_) in fronts.items()}, flush=True)


if __name__ == "__main__":
    main()
