"""Stad v2 step 3 review: a street from huistypes.py (a 1970s row or the old town with an infill building), dressed
with aankleding.py props and imperfections, seen from the far pavement at eye height. For Rafi before Unreal.

Run: python tools/facade/aankleding_review.py -- [--types rijtjes_70,invul_modern] [--samples 64] [--res 1600x900]
Writes renders/stad/aankleding/<type>.png (+ .json).
"""
import math
import pathlib
import random
import sys

import bpy
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import aankleding as ak  # noqa: E402
import build_street as street  # noqa: E402
import gevel  # noqa: E402
import nieuwbouw as nb  # noqa: E402
import huistypes as ht  # noqa: E402
import street_props as sp  # noqa: E402

ROOT = HERE.parents[1]


def taken_x():
    """x of the street trees and lamp posts huistypes put on the near pavement (keep props clear of them)."""
    return [o.location.x for o in bpy.data.objects if o.name.startswith(("HT_lamp", "HT_boom")) and "_" not in o.name[3:]]


def free(x, taken, gap=1.3):
    return all(abs(x - t) > gap for t in taken)


def dress(t, G, x0, x1, coll, rng):
    """Near pavement: y from -G (garden/facade line) to -G-2.2 (kerb). Road surface z = -0.14."""
    taken = taken_x()
    yk = -G - 1.9                      # line of street furniture near the kerb
    out = []

    def spot(x):
        while not free(x, taken):
            x += 0.7
        taken.append(x)
        return x
    old = t == "invul_modern"
    # corner of the street (left end): street name, sign pole, electricity cabinet, underground containers
    xa = spot(x0 + 1.0)
    ak.straatnaambord("AK_naam", (xa, yk + 0.1, 0), 0.0, coll)
    xb = spot(x0 + 2.6)
    ak.verkeersbord("AK_bord", (xb, yk - 0.1, 0), 0.0, ["bord_c2.png"] if old else ["bord_e1.png", "bord_a1_30.png"],
                    coll, rng)
    xc = spot(x0 + 4.6)
    ak.stroomkast("AK_kast", (xc, -G - 0.45 if old else yk + 0.1, 0), 0.0, coll, rng)
    xd = spot(x0 + 7.5)
    for k, kind in enumerate(("rest", "papier")):
        ak.afvalcontainer(f"AK_cont{k}", (xd + k * 1.45, -G - 1.1, 0), math.pi / 2, kind, coll, rng)
    taken.append(xd + 1.45)
    # bikes: a rack mid-street, others against the facades / garden fences
    xr = spot(x0 + (x1 - x0) * 0.32)
    ak.fietsenrek("AK_rek", (xr, yk + 0.3, 0), 0.0, 5, coll, rng)
    taken += [xr + k for k in range(5)]
    m = sp.materials()
    for k in range(4 if old else 2):
        xbk = x0 + rng.uniform(0.15, 0.85) * (x1 - x0)
        if free(xbk, taken, 1.0):
            sp.bike(f"AK_fiets{k}", (xbk, -G - 0.35, 0), math.radians(rng.uniform(-6, 6)), rng.uniform(-14, -9),
                    rng.choice(((0.02, 0.02, 0.02), (0.25, 0.03, 0.02), (0.3, 0.3, 0.28))), m, coll, rng)
            taken.append(xbk)
    if old:                                            # Amsterdammertjes along the kerb, a planter and a bench
        x = x0 + 0.5
        while x < x1:
            if free(x, taken, 0.6):
                sp.bollard(f"AK_paal{x:.0f}", (x, -G - 2.05, 0), m, coll)
            x += 1.6
        ak.plantenbak("AK_bak", (spot(x0 + (x1 - x0) * 0.7), -G - 0.6, 0), 0.0, coll, rng, size=0.7)
        ak.bankje("AK_bank", (spot(x0 + (x1 - x0) * 0.8), -G - 0.4, 0), math.pi, coll, rng)
    elif t == "galerijflat_60":
        dress_flat(G, x0, x1, coll, rng, taken)
    else:                                              # bin day: klikos out at the kerb, a bench in a front garden
        nrs = iter((12, 14, 16, 18, 21, 23, 25))
        x = x0 + (x1 - x0) * 0.22
        for k in range(5):
            if free(x, taken, 0.5):
                ak.kliko(f"AK_kliko{k}", (x, yk + 0.35, 0), math.pi / 2 + rng.uniform(-0.25, 0.25),
                         rng.choice(("groen", "grijs", "grijs")), coll, rng, next(nrs))
            x += rng.uniform(0.7, 1.6)
        ak.bankje("AK_bank", (x0 + 8.0, -G + 1.6, 0), math.pi, coll, rng)
        ak.plantenbak("AK_bak", (x1 - 6.0, -G - 0.6, 0), 0.0, coll, rng, size=0.7)
    # works at the far end: Heras fence around a dug-up bit of pavement
    ak.bouwhek("AK_hek", (x1 - 3.0, yk - 0.1, 0), 0.0, 2, coll, rng)
    # imperfections: puddles and patches on the road, tiles lifted by tree roots
    for k in range(4):
        ak.plas(f"AK_plas{k}", (x0 + rng.uniform(0.1, 0.9) * (x1 - x0), -G - rng.choice((3.0, 3.3, 7.2, 7.5)), -0.138),
                rng.uniform(0.4, 1.2), rng.uniform(0.2, 0.45), coll, rng)
    for k in range(2):
        xl = x0 + rng.uniform(0.1, 0.8) * (x1 - x0)
        yl = -G - rng.uniform(3.0, 6.5)
        ak.lap(f"AK_lap{k}", (xl, yl, -0.14), (xl + rng.uniform(1.2, 3.0), yl + rng.uniform(0.8, 1.6), -0.134), coll)
    for o in [o for o in bpy.data.objects if o.name.startswith("HT_boom") and "_" not in o.name[3:]]:
        ak.scheve_tegels(f"AK_tegels{o.name}", o.location.x - 0.75, -G - 2.15, 5, 4, 0.0, coll, rng)
    return out


def mirrored(sc, name, xs, ys):
    """A new collection whose top-level objects end up turned 180 degrees about (xs/2, ys/2): built facing -y at y = 0,
    they then face +y at y = ys, x running back from xs (the other side of the street)."""
    c = bpy.data.collections.new(name)
    sc.collection.children.link(c)
    e = bs_link(bpy.data.objects.new(name + "_pivot", None), c)
    e.location, e.rotation_euler = (xs, ys, 0.0), (0.0, 0.0, math.pi)
    return c, e


def bs_link(o, c):
    c.objects.link(o)
    return o


def adopt(c, e):
    for o in c.objects:
        if o is not e and o.parent is None:
            o.parent = e


def extend(sc, t, L, G, a):
    """More street: a second stretch of the row (with its trees and lamps), and houses across the road, so the view
    along the street ends in buildings instead of open land."""
    mats = gevel.materials()
    coll = sc.collection
    rng = random.Random(a.seed + 31)
    pm = sp.materials()
    if t == "invul_modern":
        x = min(taken_x()) - 2.0
        x1 = max(taken_x()) + 2.0
        c, e = mirrored(sc, "AK_overkant", x1 + x, -10.5)
        xx = x
        while xx < x1:
            s_ = gevel.random_spec(rng, gable="lijst" if rng.random() < 0.4 else None)
            gevel.build(s_, x0=xx, lod=1, mats=mats, coll=c)
            xx += s_["width"]
        adopt(c, e)
        return x, x1
    reps = 2 if L < 40 else 1                          # a long block (the flat) is street enough on its own
    if reps == 2:
        nb.BUILD[t](L, random.Random(a.seed + 7), mats, coll)
    x = L + rng.uniform(4, 7) if reps == 2 else 2 * L
    k = 50
    while x < 2 * L:                                   # trees and lamps on the new stretch, same rhythm as huistypes
        if k % 2:
            sp.tree(f"HT_boom{k}", (x, -G - 1.6, 0.0), rng, pm, coll)
        else:
            sp.lamp_post(f"HT_lamp{k}", (x, -G - 1.9, 0.0), pm, coll)
        x += rng.uniform(11, 15)
        k += 1
    c, e = mirrored(sc, "AK_overkant", reps * L, -2 * G - 10.5)
    for k in range(reps):
        nb.BUILD[t](k * L, random.Random(a.seed + 40 + k), mats, c)
    adopt(c, e)
    return 0.0, reps * L


def dress_flat(G, x0, x1, coll, rng, taken):
    """A main street along a 1960s gallery flat: bus stop, tram line, LED lamps on the far side, scaffolding over two
    units, a site cabin on the green, and the galleries lived on (washing, dishes, bikes, plants, aircos)."""
    B, F0, F, units, n = 7.2, 2.6, 2.8, 7, 4
    xb = x0 + 30.0
    ak.bushokje("AK_abri", (xb, -G - 2.05, 0), 0.0, coll, rng)
    taken += [xb - 2, xb, xb + 2, xb + 3]
    x = x0 + 16.0                                      # none right in front of the camera
    k = 0
    while x < x1 + 20:
        ak.led_lamp(f"AK_led{k}", (x, -G - 9.0, 0), math.pi / 2, coll)
        x += 22.0
        k += 1
    ak.bovenleiding("AK_tram", x0 + 14, x1 + 40, -G - 2.0, -G - 8.9, coll)
    ak.steiger("AK_steiger", x0 + 2 * B, x0 + 4 * B, F0 + n * F, coll, rng, y0=-1.85)
    ak.bouwkeet("AK_keet", (x0 + 33.0, -G + 0.05, 0), 0.0, coll, rng)
    m = sp.materials()
    for u in range(units):
        if 2 <= u < 4:
            continue
        ox = x0 + u * B
        for f in range(n):
            z = F0 + f * F
            r = rng.random()
            if r < 0.25:
                ak.wasrek(f"AK_was{u}{f}", (ox + 3.0, -0.75, z), 0.0, coll, rng)
                bpy.data.objects[f"AK_was{u}{f}"].scale.z = 1.5          # the tall kind: washing shows over the rail
            elif r < 0.45:
                sp.bike(f"AK_gfiets{u}{f}", (ox + 3.0, -0.35, z), math.radians(rng.uniform(-4, 4)), -10,
                        rng.choice(((0.02, 0.02, 0.02), (0.3, 0.05, 0.03))), m, coll, rng)
            elif r < 0.6:
                ak.plantenbak(f"AK_gbak{u}{f}", (ox + 3.2, -0.6, z), 0.0, coll, rng, size=0.45)
            if rng.random() < 0.3:
                ak.schotel(f"AK_schotel{u}{f}", (ox + 5.6, -1.62, z + 1.0), 0.0, coll)
            if rng.random() < 0.2:
                ak.airco(f"AK_airco{u}{f}", (ox + 3.0, 0.0, z + 0.15), 0.0, coll)
    ak.dichtgetimmerd("AK_dicht", x0 + 5 * B + 2.4, 1.3, x0 + 5 * B + 4.4, 2.2, coll)
    ak.afvalcontainer("AK_cont2", (x0 + 45.0, -G - 1.1, 0), math.pi / 2, "plastic", coll, rng)


def main():
    a = ht.parse()
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    types = a.types if "--types" in argv else "rijtjes_70,invul_modern"
    out = pathlib.Path(ROOT / "renders" / "stad" / "aankleding")
    out.mkdir(parents=True, exist_ok=True)
    resx, resy = (int(v) for v in a.res.split("x"))
    for t in types.split(","):
        sc, L, H, G, far, hz = ht.build(t, a)
        x0, x1 = extend(sc, t, L, G, a)
        xs = taken_x()
        dress(t, G, x0, x1, sc.collection, random.Random(a.seed + 21))
        sc.render.resolution_x, sc.render.resolution_y = resx, resy
        # standing on the far pavement, looking along the near side at a shallow angle (a passer-by's view)
        street.camera(sc, "ak_" + t, (x0 - 3.0, -G - 9.6, 1.65), (x0 + (x1 - x0) * 0.45, -G - 0.5, 1.2), 26)
        street.render(sc, t, out, np.random.default_rng(7), a.look, dict(type=t, props=len(bpy.data.objects),
                                                                       street_items=len(xs)))
        if t == "galerijflat_60":                      # second view: the galleries and the scaffolding, from across
            street.camera(sc, "ak_gevel", (x0 + 30.0, -G - 9.8, 1.65), (x0 + 36.0, 0.0, 6.0), 22)
            street.render(sc, t + "_gevel", out, np.random.default_rng(7), a.look, dict(type=t, view="gevel"))


if __name__ == "__main__":
    main()
