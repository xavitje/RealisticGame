"""Stad v2 step 6: street dressing (tools/facade/aankleding.py, approved 02-12) placed in the city tiles by
build_tile.py, plus the post-war/modern rows (tools/facade/nieuwbouw.py) on their front lines.

Every front and row has a local frame like the facade builders: x along the front a -> b, the facade in y = 0 facing
-y (the street), z up. An empty ('pivot') carries that frame; props built at their own origin (aankleding.group) are
hung under it, so the same numbers as in the review renders (aankleding_review.py) place them here.
Densities per front/row are chances, seeded per tile (a tile is the same every rebuild).
"""
import math
import pathlib
import sys

import bpy

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "facade"))
import aankleding as ak  # noqa: E402
import nieuwbouw as nb  # noqa: E402
import street_props as sp  # noqa: E402

OLD = ("oude_stad", "stadshart", "grachten_west", "gordel", "haven")
BIKE_COLS = ((0.02, 0.02, 0.02),) * 4 + ((0.25, 0.03, 0.02), (0.05, 0.10, 0.20), (0.55, 0.50, 0.40))
SIGNS = (["bord_c2.png"], ["bord_e1.png"], ["bord_a1_30.png"], ["bord_e1.png", "bord_a1_30.png"])


def pivot(name, a, b, coll):
    p = bpy.data.objects.new(name, None)
    coll.objects.link(p)
    p.location = (a[0], a[1], 0.0)
    p.rotation_euler.z = math.atan2(b[1] - a[1], b[0] - a[0])
    return p


def prop(objs):
    """Tag dressing objects: build_tile exports them as tile_<k>_props, a mesh with its own (max 60) materials, so the
    props do not push the houses' colours together in the merge (Nanite: 64 sections per mesh)."""
    for o in objs:
        o["prop"] = True
    return objs


def hang(objs, piv):
    """Parent the top ancestors of objs (or the objs themselves) to the pivot, keeping their local transforms."""
    for o in objs:
        top = o
        while top.parent is not None and top.parent is not piv:
            top = top.parent
        if top.parent is None and top is not piv:
            top.parent = piv
    return objs


def row(name, r, gmats, coll, rng):
    """One nieuwbouw row on its front line, with its own dressing (bins in the front gardens, washing and dishes on
    the galleries)."""
    t, n = r["type"], r["n"]
    kw = dict(n=n) if t in ("rijtjes_70", "vinex_rij") else dict(units=n) if t == "galerijflat_60" else \
        dict(bays=n) if t == "appartement_modern" else {}
    objs, L = nb.BUILD[t](0.0, rng, gmats, coll, **kw)
    piv = pivot(name, r["a"], r["b"], coll)
    hang(objs, piv)
    W, G = nb_unit(t), r["garden"]
    out = []
    m = sp.materials()
    if t in ("rijtjes_70", "vinex_rij", "tweekap"):
        houses = 2 if t == "tweekap" else n
        for i in range(houses):
            ox = (3.2 + i * 6.6) if t == "tweekap" else i * W
            if rng.random() < 0.5:                       # bins by the front door, numbered
                for j in range(rng.choice((1, 2))):
                    out += ak.kliko(f"{name}_kliko{i}_{j}", (ox + W - 0.5 - j * 0.65, -min(G, 4.0) + 0.5, 0.0),
                                    math.pi / 2 + rng.uniform(-0.3, 0.3), rng.choice(("groen", "grijs", "grijs")), coll,
                                    rng, number=rng.choice((12, 14, 16, 18, 21, 23, 25)))
            if rng.random() < 0.18:
                out += sp.bike(f"{name}_fiets{i}", (ox + 1.6, -0.5, 0.0), math.radians(rng.uniform(-6, 6)), 6,
                               rng.choice(BIKE_COLS), m, coll, rng)
            if rng.random() < 0.1:
                out += ak.bankje(f"{name}_bank{i}", (ox + W * 0.6, -G * 0.55, 0.0), math.pi, coll, rng)
    if t == "galerijflat_60":
        B, F0, F = 7.2, 2.6, 2.8
        for u in range(n):
            ox = u * B
            for f in range(4):
                z = F0 + f * F
                x = rng.random()
                if x < 0.2:
                    out += ak.wasrek(f"{name}_was{u}{f}", (ox + 3.0, -0.75, z), 0.0, coll, rng)
                elif x < 0.35:
                    out += sp.bike(f"{name}_gfiets{u}{f}", (ox + 3.0, -0.35, z), math.radians(rng.uniform(-4, 4)), -10,
                                   rng.choice(BIKE_COLS), m, coll, rng)
                elif x < 0.5:
                    out += ak.plantenbak(f"{name}_gbak{u}{f}", (ox + 3.2, -0.6, z), 0.0, coll, rng, size=0.45)
                if rng.random() < 0.25:
                    out += ak.schotel(f"{name}_schotel{u}{f}", (ox + 5.6, -1.62, z + 1.0), 0.0, coll)
                if rng.random() < 0.15:
                    out += ak.airco(f"{name}_airco{u}{f}", (ox + 3.0, 0.0, z + 0.15), 0.0, coll)
        if rng.random() < 0.6:
            for k, kind in enumerate(rng.sample(("rest", "papier", "glas", "plastic"), 3)):
                out += ak.afvalcontainer(f"{name}_cont{k}", (L * 0.5 + k * 1.45, -G - 1.1, 0.0), math.pi / 2, kind, coll, rng)
    if t == "appartement_modern" and rng.random() < 0.5:
        out += ak.fietsenrek(f"{name}_rek", (L * 0.3, -1.8, 0.0), 0.0, rng.randint(4, 7), coll, rng)
    hang(prop(out), piv)
    return objs + out


def nb_unit(t):
    return dict(rijtjes_70=5.4, vinex_rij=5.1, tweekap=6.6, galerijflat_60=7.2, appartement_modern=3.6, invul_modern=7.0)[t]


def invul(name, f, gmats, coll, rng):
    objs, _ = nb.invul_modern(0.0, rng, gmats, coll)
    # stretch to the plot (6-8 m) so it closes against both neighbours
    piv = pivot(name, f["a"], f["b"], coll)
    piv.scale.x = f["width"] / 7.0
    return hang(objs, piv)


def front(name, f, b, coll, rng, pmats):
    """Dressing on the pavement in front of one old-type front (the facade on the block edge, the pavement 2.2 m)."""
    L = f["width"]
    if L < 4.0:
        return []
    old = b.get("district") in OLD
    piv = pivot(name, f["a"], f["b"], coll)
    out = []
    x = rng.uniform(1.0, L - 1.0)
    r = rng.random()
    if r < (0.12 if old else 0.06):                          # bike parked against the house
        out += sp.bike(f"{name}_fiets", (x, -0.45, 0.0), math.radians(rng.uniform(-5, 5)), rng.uniform(4, 8),
                       rng.choice(BIKE_COLS), pmats, coll, rng)
    elif r < 0.20:                                           # geveltuintje: a planter or a bench by the door
        out += ak.plantenbak(f"{name}_bak", (x, -0.5, 0.0), 0.0, coll, rng, size=rng.uniform(0.55, 0.85))
        if rng.random() < 0.35:
            out += ak.bankje(f"{name}_bank", (min(L - 1.0, x + 1.4), -0.42, 0.0), math.pi, coll, rng)
    elif r < 0.25 and L > 6:
        out += ak.fietsenrek(f"{name}_rek", (x, -1.75, 0.0), 0.0, rng.randint(3, 5), coll, rng)
    elif r < 0.28:
        out += ak.stroomkast(f"{name}_kast", (x, -0.45, 0.0), 0.0, coll, rng)
    elif r < 0.305 and L > 6:
        for k, kind in enumerate(rng.sample(("rest", "papier", "glas", "plastic"), rng.choice((2, 3)))):
            out += ak.afvalcontainer(f"{name}_cont{k}", (min(L - 1.0, x + k * 1.45), -1.2, 0.0), math.pi / 2, kind, coll, rng)
    elif r < 0.325:
        out += ak.verkeersbord(f"{name}_bord", (x, -2.0, 0.0), 0.0, rng.choice(SIGNS), coll, rng)
    if b.get("corner") and rng.random() < 0.4:
        out += ak.straatnaambord(f"{name}_naam", (L - 0.6, -1.9, 0.0), 0.0, coll)
    # on the wall, by the party wall (no windows there): an air-conditioning unit or a satellite dish upstairs
    top = f.get("top", 6.0)
    if top > 7.0 and rng.random() < 0.12:
        z = 3.7 + 3.05 * rng.randint(1, max(1, int((top - 4.5) / 3.05))) + 0.3
        xe = rng.choice((0.38, L - 0.38))
        out += (ak.airco if rng.random() < 0.6 else ak.schotel)(f"{name}_unit", (xe, 0.0, min(z, top - 1.2)), 0.0, coll)
    if old and L > 6 and rng.random() < 0.012:              # a facade being redone: scaffold and a fence
        out += ak.steiger(f"{name}_steiger", 0.2, L - 0.2, min(top, 16.0), coll, rng, y0=-0.3)
    hang(prop(out), piv)
    return out


def ground(name, tile, coll, rng, brs):
    """Puddles and repair patches on the asphalt, a few tiles pushed up by tree roots."""
    out = []
    x0, y0, x1, y1 = tile["bounds"]
    asph = tile.get("asphalt") or []
    if asph:
        area = sum(abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(r[0], r[0][1:] + r[0][:1]))) / 2 for r in asph)
        asph = brs.ring_list(asph)
        for k in range(int(area / 450)):
            x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
            if not brs.in_rings(x, y, asph):
                continue
            if rng.random() < 0.55:
                out += ak.lap(f"{name}_lap{k}", (x, y, 0.02), (x + rng.uniform(1.0, 2.8), y + rng.uniform(0.7, 1.5), 0.026), coll)
            else:
                out += ak.plas(f"{name}_plas{k}", (x, y, 0.024), rng.uniform(0.4, 1.4), rng.uniform(0.3, 0.9), coll, rng)
    return prop(out)


def tram(name, t, coll):
    L = math.dist(t["a"], t["b"])
    piv = pivot(name, t["a"], t["b"], coll)
    h = t["half"] + 0.9
    return hang(prop(ak.bovenleiding(name, 0.0, L, h, -h, coll)), piv)


def shelter(name, s, coll, rng):
    return prop(ak.bushokje(name, (s["pos"][0], s["pos"][1], 0.0), s["yaw"] + math.pi, coll, rng))
