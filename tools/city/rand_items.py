"""Stad v2 step 6, randen: the edge models of stadsplan v2 ('rand': farms, poplar rows, allotments, ...) at their plan
spots in the polder, with the approved models of rand_models.py (renders 03-12). Exported as a pseudo tile into
unreal/export/stad2/ (tile_rand_<side>.fbx + .json), so build_district.py imports it with the tile materials (leaf cards,
bark, plants) and wereld_stad2.py places it with its district.

  blender -b --factory-startup -P tools/city/rand_items.py -- --side w [--export] [--cams vt,boer]

side w (with district nieuwbouw): Volkstuinen, Boerderij 4/5, Populierenrij 4/5. The polder (rand.py --v2) has a ditch
on every 100 m line (east-west in the west region): the allotment blocks and farms sit between them, poplars skip them.
"""
import argparse
import json
import math
import random
import sys

import bpy  # noqa: I001
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np
from mathutils import Vector

import rand_models as rmo  # noqa: E402  (puts tools/facade etc. on sys.path)
from rand_models import rm, st, groen  # noqa: E402

SIDES = dict(w=("Volkstuinen", "Boerderij 4", "Populierenrij 4", "Boerderij 5", "Populierenrij 5"))
DISTRICT = dict(w="nieuwbouw")
DITCH_CLEAR = 6.0                     # ditch half width 2.5 m + 3 m rough grass + a little
PLOT_X, PLOT_Y = 11.0, 20.0           # rand_models.volkstuin: plots 10 x 18 m with a 1 m path, 1.5 m tile path
MAX_PLOTS = 48                        # shortcut: one complex of ~48 plots (~170k plant triangles each), not the whole 18 ha area


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--side", default="w", choices=sorted(SIDES))
    ap.add_argument("--export", action="store_true")
    ap.add_argument("--cams", default="")
    ap.add_argument("--samples", type=int, default=32)
    ap.add_argument("--res", default="1600x900")
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    return ap.parse_args(argv)


def inside(poly, x, y):
    n, hit = len(poly), False
    for i in range(n):
        (x0, y0), (x1, y1) = poly[i], poly[(i + 1) % n]
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            hit = not hit
    return hit


def ring(r):
    return [tuple(p) for p in r["poly"][0]]


def volkstuin(r, coll, rng):
    """Blocks of plots in the 100 m strips between the polder ditches (y lines), centred in the area, one block per
    strip, until MAX_PLOTS."""
    poly = ring(r)
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    cy = (min(ys) + max(ys)) / 2
    strips = sorted(range(int(math.floor(min(ys) / 100)), int(math.ceil(max(ys) / 100))), key=lambda k: abs(k * 100 + 50 - cy))
    n, holes = 0, []
    for k in strips:
        y0 = k * 100 + DITCH_CLEAR + 1.5
        ny = int((100 - 2 * DITCH_CLEAR - 1.5) // PLOT_Y)
        # x range where the whole strip is inside the area (sample both strip edges)
        xa = max(next(x for x in np.arange(min(xs), max(xs), 1.0) if inside(poly, x, yy)) for yy in (y0, y0 + ny * PLOT_Y))
        xb = min(next(x for x in np.arange(max(xs), min(xs), -1.0) if inside(poly, x, yy)) for yy in (y0, y0 + ny * PLOT_Y))
        nx = min(int((xb - xa - 4) // PLOT_X), (MAX_PLOTS - n) // ny)
        if nx < 2:
            continue
        x0 = (xa + xb) / 2 - nx * PLOT_X / 2
        _, h = rmo.volkstuin(f"RV{k}", x0, y0, nx, ny, coll, rng)
        holes += h
        n += nx * ny
        if n >= MAX_PLOTS - ny:
            break
    assert n > 40, f"only {n} allotment plots fit"
    return n


def boerderij(r, coll, rng):
    """The plan's 30 x 18 m rect: farm along its long side, its yard centre moved to the middle of the ditch strip."""
    poly = ring(r)[:4]
    e = max(((poly[i], poly[(i + 1) % 4]) for i in range(4)), key=lambda s: math.dist(*s))
    yaw = math.atan2(e[1][1] - e[0][1], e[1][0] - e[0][0])
    if abs(yaw) > math.pi / 2:
        yaw -= math.copysign(math.pi, yaw)          # front to the south-ish, like the review render
    cx, cy = sum(p[0] for p in poly) / 4, sum(p[1] for p in poly) / 4
    cy = math.floor(cy / 100) * 100 + 50            # between two ditches (the farm is ~33 m deep)
    c, s = math.cos(yaw), math.sin(yaw)
    lx, ly = 7.0, 10.5                               # centre of the farm's own footprint (x -8..22, y -6..27)
    return rmo.boerderij(r["name"].replace(" ", ""), (cx - (c * lx - s * ly), cy - (s * lx + c * ly), 0.0), yaw, coll, rng)


def bomenrij(r, coll, rng):
    (x0, y0), (x1, y1) = r["line"]
    L = math.dist((x0, y0), (x1, y1))
    t, n = 0.0, 0
    while t <= L:
        x, y = x0 + (x1 - x0) * t / L, y0 + (y1 - y0) * t / L
        if abs(y - round(y / 100) * 100) > DITCH_CLEAR:
            rmo.populier(f"RP{r['name'][-1]}_{n}", (x, y), rng, coll)
            n += 1
        t += rng.uniform(6.0, 8.0)
    return n


def export(side, coll):
    import export_ue
    out = rm.ROOT / "unreal" / "export" / "stad2"
    out.mkdir(parents=True, exist_ok=True)
    key = f"rand_{side}"
    objs = [o for o in coll.all_objects if o.type in ("MESH", "CURVE")]
    for o in objs:                                  # vegetables: two-sided (M_Plant); they stay Nanite (27 M triangles
        if o.name.startswith("P_"):                 # for 130 plots without it), unlike the 1 cm reed stalks
            for m in o.data.materials:
                if m:
                    m["plant"] = 1
    real = export_ue.realize_all({key: objs})
    used = sorted({mt.name for g in real.values() for me, _ in g for mt in me.materials if mt})
    info = dict(tile=key, district=DISTRICT[side], trees=[], triangles={},
                materials={n: export_ue.material_info(bpy.data.materials[n]) for n in used})
    for g in real:
        info["triangles"][g] = export_ue.export_group(f"tile_{g}", real[g], out, {n: n for n in used})
    (out / f"tile_{key}.json").write_text(json.dumps(info, indent=1, default=str), encoding="utf-8")
    print(f"[rand_items] export {key}: {info['triangles']} triangles, {len(used)} materials", flush=True)


def check(coll, side):
    """Every part in the west polder, none at the origin (the stray-object check of tile_guard)."""
    bpy.context.view_layer.update()
    bad = []
    for o in coll.all_objects:
        if o.type not in ("MESH", "CURVE"):
            continue
        w = o.matrix_world @ (sum((Vector(c) for c in o.bound_box), Vector()) / 8)
        if side == "w" and not (-2300 < w.x < -1000 and -1300 < w.y < 800):
            bad.append((o.name, round(w.x), round(w.y)))
    assert not bad, f"{len(bad)} parts outside the west edge, e.g. {bad[:5]}"


CAMS = dict(vt=((-1300.0, 380.0, 1.7), (-1250.0, 440.0, 1.5), 24),       # at the allotments' southern edge
            boer=((-2040.0, 470.0, 1.7), (-2100.0, 560.0, 5.0), 24),      # farm 5 behind its poplars
            hoog=((-1150.0, 250.0, 120.0), (-1600.0, 600.0, 0.0), 30))


def main():
    a = parse()
    plan = json.loads((rm.ROOT / "assets" / "city" / "stadsplan_v2.json").read_text(encoding="utf-8"))
    items = {r["name"]: r for r in plan["rand"]}
    sc = st.setup(argparse.Namespace(samples=a.samples))
    coll = bpy.data.collections.new("rand_items")
    sc.collection.children.link(coll)
    rng = random.Random(12)
    for name in SIDES[a.side]:
        r = items[name]
        n = dict(volkstuin=volkstuin, boerderij=boerderij, bomenrij=bomenrij)[r["kind"]](r, coll, rng)
        print(f"[rand_items] {name}: {n if isinstance(n, int) else len(n)}", flush=True)
    check(coll, a.side)
    if a.export:
        export(a.side, coll)
    if a.cams:
        bs = rmo.bs
        bs.slab("RI_veld", (-2300, -1300, -0.12), (-1000, 800, -0.02), rmo.mat("RI_weiland", lambda n: rmo.matte(
            bs.lib("weiland", n, color=(0.40, 0.60, 0.28)))), coll=sc.collection)     # render only: the polder field
        out = rm.ROOT / "renders" / "stad" / "rand"
        out.mkdir(parents=True, exist_ok=True)
        rx, ry = (int(v) for v in a.res.split("x"))
        sc.render.resolution_x, sc.render.resolution_y = rx, ry
        for v in a.cams.split(","):
            loc, tgt, f = CAMS[v]
            st.camera(sc, f"items_{v}", loc, tgt, f).data.clip_end = 5000.0
            st.render(sc, f"items_{v}", out, np.random.default_rng(7), a.look, dict(view=v))


if __name__ == "__main__":
    main()
