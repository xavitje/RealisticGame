"""Niveau 7: build ONE 100 m tile of the district in Blender and export it for Unreal straight away.

Run: blender -b --factory-startup -P tools/district/build_tile.py -- --name grachtengordel_oost --tile 0_1
         [--out unreal/export/grachtengordel_oost] [--save]
Reads assets/street/<name>/scene.json + tiles.json (tools/street/prepare_street.py). Writes OUT/tile_<key>.fbx (all static
geometry of the tile in one mesh per material group), OUT/tile_<key>.json (tree/bike/lamp instances, materials, stats).
Everything is the niveau 6 pipeline (tools/street/build_real_street.py), unchanged, applied per tile:
  3DBAG volumes, a generated LOD 0 front on every street-facing wall, land + quay walls, sidewalks, bridges (bridge.py),
  trees (prototype instances in Unreal), lamps, bikes with the collision check, leaves on the street and the water,
  floating debris. Seeds come from the tile key, so a tile is the same every time it is rebuilt.
Tiles can be built in parallel (CPU work, lesson 2): tools/district/build_all.py.
"""
import argparse
import json
import math
import pathlib
import random
import sys
import time

import bpy
import bmesh

ROOT = pathlib.Path(__file__).resolve().parents[2]
for sub in ("street", "facade", "room", "lookdev", "materials", "aging"):
    sys.path.insert(0, str(ROOT / "tools" / sub))
sys.path.append(str(ROOT / "tools" / "city"))     # groen (reeds)
import build_real_street as brs  # noqa: E402
import bridge  # noqa: E402
import export_ue  # noqa: E402
import gevel  # noqa: E402
import hal  # noqa: E402
import street_props as sp  # noqa: E402
import build_shed as bs  # noqa: E402
sys.path.insert(0, str(ROOT / "tools" / "district"))
import dress  # noqa: E402  (stad v2: nieuwbouw rows + street dressing)
import tile_guard  # noqa: E402


# stad stap 3: the city's plots carry a front type (tools/city/city_scene.py); the Wijk's 3DBAG fronts have none
FLOAT = ("Leaves_floating", "Twig_", "Bottle_", "Scum_")   # build_real_street floating_leaves() / debris()
PORTIEK_BRICK = [(0.86, 0.62, 0.50), (0.78, 0.60, 0.56), (0.62, 0.42, 0.36), (0.70, 0.50, 0.40)]


def style(s, f, b, rng):
    """Adjust a fitted gevel spec to the plot's building type, so a district looks like its era."""
    t, kind = f.get("type"), b.get("type")
    rb = random.Random(b["id"])           # one brick and frame colour per building, also when its front is split
    if kind == "woonblok_19e":            # 19th-century walk-up: cornice, plastered or brick, no stoop, no dormer
        s.update(steps=rng.choice((0, 1)), dormer=False, stucco=rng.random() < 0.35, shop=s["bays"] >= 2 and rng.random() < 0.12)
    elif b.get("shop") and t in ("gevel", "winkel"):   # v2 hoekwinkel / shop key building: a shop front
        s.update(shop=s["bays"] >= 2, steps=0, dormer=False)
    elif t == "winkel":                   # shops on every ground floor of the city centre
        s.update(shop=s["bays"] >= 2, steps=0)
    elif t == "portiek":                  # 1930s portiek flats: orange-brown brick, plain big windows, flat roof
        bays = max(2, round(s["width"] / 2.6))       # wide plain windows, piers kept at 0.5 m
        s.update(portiek=True, bays=bays, win_w=math.floor(min(1.75, (s["width"] - (bays + 1) * 0.5) / bays) * 100) / 100,
                 chimney=False)
        s.update(gable="lijst", brick=rb.choice(PORTIEK_BRICK), brick_tex="baksteen", stucco=False, steps=0, shop=False,
                 bars=rb.choice(("geen", "2x2")), dormer=False, frame=rb.choice(((0.80, 0.80, 0.76), (0.85, 0.80, 0.66))))
    elif t == "pakhuis":                  # 1880 warehouse: dark brick, loading doors up the middle, dark frames
        s.update(warehouse=s["bays"] >= 2, brick_tex="baksteen_donker", stucco=False, steps=0, shop=False, dormer=False,
                 bars=rb.choice(("6x6", "3x3")), frame=rb.choice(((0.05, 0.12, 0.08), (0.10, 0.10, 0.10), (0.30, 0.06, 0.04))))
    return s


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="grachtengordel_oost")
    ap.add_argument("--tile", required=True)
    ap.add_argument("--out", default=None)
    ap.add_argument("--save", action="store_true", help="also save the tile as .blend (for control renders)")
    return ap.parse_args(argv)


def bank(tile, coll, rng):
    """Park lake (Rafi 04-12): a 4 m slope from the lawn into the water (grass above, mud at the waterline and under it)
    and clumps of common reed in patches (groen.riet, one plain material: the vertex tint does not reach Unreal)."""
    for kind, polys in tile.get("bank", {}).items():       # one mesh per band (gras above, slib at and under the water)
        bm = bmesh.new()
        for poly in polys:
            edges = []
            for ring in poly:
                pts = ring[:-1] if ring[0] == ring[-1] else ring
                vs = [bm.verts.new(p) for p in pts]
                edges += [bm.edges.new((vs[i], vs[(i + 1) % len(vs)])) for i in range(len(vs))]
            bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=edges)
        bm.normal_update()
        for f in bm.faces:
            if f.normal.z < 0:
                f.normal_flip()
        bs.uv_world(bm)
        bs.mesh_obj(f"Bank_{kind}", bm, bs.lib("gras", "Real_grass", dirt=0.2) if kind == "gras" else bs.lib("slib", "Real_slib"), coll)
    if tile.get("reeds"):
        import groen
        lib = groen.library("riet", 8, random.Random(5))
        mat = bpy.data.materials.get("Riet") or bpy.data.materials.new("Riet")
        mat.use_nodes = True
        b = mat.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (0.34, 0.34, 0.17, 1), 0.65   # 04-12: lighter, yellower (UE read too dark)
        mat["plant"] = 1         # UE: two-sided foliage (single-sided blades vanished from behind)
        for v in lib.objects:
            v.data.materials[0] = mat
        vr = random.Random(7)       # own stream: the tile rng also places the bikes after this
        for x, y, z, yaw in tile["reeds"]:
            # 04-12 (UE from afar: one even hedge): open spots and stands of different height along the shore
            if math.sin(x / 11 + y / 17) + 0.7 * math.sin(x / 5.3 - y / 6.1) < -0.9:
                continue
            o = groen.place("riet", coll, (x, y, z), yaw, rng)
            o.scale.z *= 0.85 + 0.17 * math.sin(x / 13 + y / 9) + vr.uniform(-0.1, 0.1)
        for v in list(lib.objects):          # the variants live outside the scene; they must not be exported at 0,0
            bpy.data.objects.remove(v)


def hall_fit(poly, f, W0, D0, P=0.0):
    """The biggest hall rectangle (front on a -> b, depth inward) that stays inside the plot: width and depth shrink
    together until it fits (the plots are convex quads: all four corners inside is enough; no shapely in Blender).
    P: the hall's front line lies that far inward (what it builds in front of it then stays on the plot too)."""
    def inside(x, y):
        hit = False
        for (x1, y1), (x2, y2) in zip(poly, poly[-1:] + poly[:-1]):
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                hit = not hit
        return hit
    (ax, ay), (bx, by) = f["a"], f["b"]
    L = math.hypot(bx - ax, by - ay)
    ux, uy = (bx - ax) / L, (by - ay) / L
    nx, ny = uy, -ux                    # outside is on the right of a -> b
    W, D = W0, D0
    for _ in range(40):
        m = (L - W) / 2
        c = [(ax + ux * (m + s) - nx * d, ay + uy * (m + s) - ny * d) for s, d in ((0.3, 0), (W - 0.3, 0), (W, D + P), (0, D + P))]
        if all(inside(x - 0.3 * nx, y - 0.3 * ny) for x, y in c):    # front corners a hair inward (the front lies on the plot edge)
            return W, D, (ax + ux * m - nx * P, ay + uy * m - ny * P), (ax + ux * (m + W) - nx * P, ay + uy * (m + W) - ny * P)
        W, D = W * 0.96, D * 0.96
    return None


def hall(b, seed, coll):
    """One of the three approved hall types on a bedrijfshal plot, chosen by the size that fits; False: the plot is
    too small or odd for a hall (the old cladding box stays)."""
    import hallen
    f = max(b["fronts"], key=lambda q: q["width"])
    pts = [p[:2] for p in b["roof"][0]]
    (ax, ay), (bx, by) = f["a"], f["b"]
    L = math.hypot(bx - ax, by - ay)
    D0 = max(abs((x - ax) * (by - ay) / L - (y - ay) * (bx - ax) / L) for x, y in pts)
    # what each type builds in front of its front line (facing -y): the distributiehal's office head with canopy ~12 m,
    # the groothandel's entrance ~3 m, the units' canopies ~1 m. The whole hall stays on its plot: the front line
    # moves that far inward (09-12, Rafi: "gebouwen in elkaar"; the office stuck 12 m into the plot in front)
    def fit_for(P):
        return hall_fit(pts, f, L - 1.0, D0 - 1.0 - P, P)
    fit = fit_for(12.5)
    kind = "dc" if fit and fit[0] >= 50 and fit[1] >= 32 else None
    if not kind:
        fit = fit_for(3.5)
        kind = "gh" if fit and fit[0] >= 40 and fit[1] >= 26 else None
    if not kind:
        fit = fit_for(1.5)
        kind = "bu"
    print(f"[hal] {b['id']}: front {L:.0f} m, depth {D0:.0f} m, {kind} fit {fit and [round(v, 1) for v in fit[:2]]}", flush=True)
    if not fit or fit[0] < 18 or fit[1] < 14:
        return False
    W, D, a, bb = fit
    rng = random.Random(seed)
    H0 = max(p[2] for p in b["roof"][0])
    before = set(bpy.data.objects)
    if kind == "dc":
        hallen.distributiehal(0.0, rng, coll, W=W, D=D, H=max(H0, 10.0))
    elif kind == "bu":
        n = max(2, round(W / 10.0))
        hallen.bedrijfsunits(0.0, rng, coll, n=n, UW=W / n, D=D, H=max(H0, 7.2))
    else:
        hallen.groothandel(0.0, rng, coll, W=W, D=D, H=max(H0, 8.0))
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:                       # letters are text curves: meshes for the export
        if o.type in ("FONT", "CURVE"):
            bpy.context.view_layer.objects.active = o
            for x in bpy.context.view_layer.objects:
                x.select_set(x is o)
            bpy.ops.object.convert(target="MESH")
    piv = bpy.data.objects.new(f"Hal_{b['id']}", None)
    coll.objects.link(piv)
    for o in [o for o in bpy.data.objects if o not in before and o.parent is None and o is not piv]:
        o.parent = piv
    brs.place([o for o in piv.children][:1] or [piv], dict(a=a, b=bb), 0.0)
    return True


def main():
    t0 = time.time()
    a = parse()
    d = ROOT / "assets" / "street" / a.name
    scene = json.loads((d / "scene.json").read_text(encoding="utf-8"))
    tile = json.loads((d / "tiles.json").read_text(encoding="utf-8"))[a.tile]
    out = pathlib.Path(a.out or ROOT / "unreal" / "export" / a.name)
    out.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    coll = bpy.context.scene.collection
    ix, iy = (int(v) for v in a.tile.split("_"))
    rng = random.Random(1000 * ix + iy + 7)
    gmats = gevel.materials()
    pmats = sp.materials()
    wz = scene["water_z"]

    # buildings: 3DBAG volume + a LOD 0 front on every street-facing wall
    wall_m, roof_m = brs.background_wall(), gmats["roof"]
    flat_m = bs.lib("bitumen", "Roof_bitumen")     # v2: scanned bitumen with grit (was a flat colour)
    n_front, bare = 0, 0.0         # bare = metres of street wall without a generated front (keuring)
    for bi in tile["buildings"]:
        b = scene["buildings"][bi]
        fronts = []
        if b.get("type") == "bedrijfshal" and b.get("fronts") and hall(b, 1000 * ix + iy + bi, coll):
            n_front += 1               # Rafi 08-12 ("Ja is goed"): the approved halls (hallen.py) on their plot
            continue
        if b.get("type") == "bedrijfshal":   # a steel hall: cladding walls + roller doors, windows on its street side
            for f in b["fronts"]:
                (ax, ay), (bx, by) = f["a"], f["b"]
                H = max(p[2] for w in b["walls"] for p in w)
                objs = hal.build(math.hypot(bx - ax, by - ay), H, 1000 * ix + iy + bi, gmats, coll, shop=b.get("shop", False))
                brs.place(objs, f, 0.0)
                n_front += 1
            brs.bag_building(b, hal.cladding(rng), roof_m, flat_m, coll, [], street0=True)
            continue
        if b.get("invul"):                 # v2: modern infill (nieuwbouw.invul_modern) on the plot's one front
            f = dict(b["fronts"][0], top=15.6)
            dress.invul(f"Invul_{bi}", f, gmats, coll, random.Random(b["id"]))
            n_front += 1
            brs.bag_building(b, wall_m, roof_m, flat_m, coll, [f], street0=True)
            continue
        for f in b["fronts"]:
            k = math.ceil(f["width"] / 8.4)
            ax, ay = f["a"]
            bx, by = f["b"]
            for i in range(k):
                sub = dict(f, a=(ax + (bx - ax) * i / k, ay + (by - ay) * i / k),
                           b=(ax + (bx - ax) * (i + 1) / k, ay + (by - ay) * (i + 1) / k), width=f["width"] / k)
                if sub["width"] < 2.4:
                    bare += sub["width"]
                    continue
                s = brs.fit_front(sub, rng, brs.front_profile(b, sub))   # follows the real roof (Rafi 27-11)
                if s is None:
                    bare += sub["width"]
                    continue
                s.update(age=rng.uniform(0.6, 1.0), dirt=rng.uniform(0.5, 0.9), wear=rng.uniform(0.3, 0.6))
                style(s, sub, b, rng)
                try:
                    gevel.check_spec(s)
                except ValueError:
                    bare += sub["width"]
                    continue
                objs = gevel.build(s, x0=0.0, lod=0, mats=gmats, coll=coll)
                brs.place(objs, sub, 0.0)       # on the street (3DBAG ground heights made stoops float)
                sub["top"] = s["top"]
                fronts.append(sub)
                n_front += 1
        brs.bag_building(b, wall_m, roof_m, flat_m, coll, fronts, street0=True)   # every wall down to the street
        if a.name != "grachtengordel_oost":   # v2 city: street dressing in front of the old-type fronts
            for j, f in enumerate(fronts):
                dress.front(f"Dress_{bi}_{j}", f, b, coll, rng, pmats)
    for ri in tile.get("rows", []):        # v2: post-war and modern rows (nieuwbouw.py) with their own dressing
        r = scene["rows"][ri]
        dress.row(f"Row_{ri}", r, gmats, coll, random.Random(r["seed"]))
        n_front += 1
    for k in tile.get("tram", []):
        dress.tram(f"Tram_{k}", scene["tram"][k], coll)
    for k in tile.get("shelters", []):
        dress.shelter(f"Abri_{k}", scene["shelters"][k], coll, rng)

    # ground, leaves, debris (the water surface itself is a plane in Unreal)
    klinkers = brs.roughen_street(bs.lib("klinkers_oud", "Real_klinkers", dirt=0.75, wear=0.55))
    tiles_m = bs.lib("stoeptegels", "Real_tiles", dirt=0.45, wear=0.3)
    if tile["land"]:   # the park lake has a sloped bank in front of the land's side (bank() below), no quay wall
        brs.poly_mesh("Land", tile["land"], 0.0, klinkers, coll, depth=-wz + 1.5,
                      side_mat=bs.lib("slib", "Real_slib") if tile.get("bank") else brs.quay_wall())
    if tile.get("bank") or tile.get("reeds"):
        bank(tile, coll, rng)
    if tile["sidewalks"]:
        brs.poly_mesh("Sidewalks", tile["sidewalks"], 0.12, tiles_m, coll, depth=0.14)
    if tile.get("meadow"):                # v2 edge cells: the polder's grass up to the cell edge (rand.py --v2)
        brs.poly_mesh("Meadow", tile["meadow"], 0.0, bs.lib("weiland", "Rand_gras"), coll, depth=0.3)
    if tile.get("grass"):                 # stad: park lawns
        brs.poly_mesh("Grass", tile["grass"], 0.03, bs.lib("gras", "Real_grass", dirt=0.2), coll, depth=0.05)
    if tile.get("asphalt"):               # stad: main roads and new-town streets (the Wijk is all klinkers)
        brs.poly_mesh("Asphalt", tile["asphalt"], 0.02, bs.lib("asfalt", "Real_asphalt", dirt=0.5, wear=0.4), coll, depth=0.04)
    # water of this tile and its 8 neighbours: trees keep 1.6 m from the quay edge, no street leaves over the water
    alltiles = json.loads((d / "tiles.json").read_text(encoding="utf-8"))
    wet = brs.ring_list([poly for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                         for poly in alltiles.get(f"{ix + dx}_{iy + dy}", {}).get("water", [])])
    trees = list(tile["trees"])
    for x, y in tile["added_trees"]:
        if rng.random() < 0.22:
            continue
        trees.append((x + rng.uniform(-1.2, 1.2), y + rng.uniform(-1.2, 1.2)))
    trees = brs.keep_off_water(trees, wet)
    if tile["water"]:
        area = sum(abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(r[0], r[0][1:] + r[0][:1]))) / 2 for r in tile["water"])
        brs.floating_leaves(tile["water"], wz, coll, rng, n=int(area * 0.9))     # same density as niveau 6
        brs.debris(tile["water"], wz, coll, rng, n=int(area * 0.016))
    if "Leaf_fallen_0" not in bpy.data.materials:   # a tile without water still needs the fallen-leaf materials
        brs.floating_leaves([[[(0, 0), (1, 0), (1, 1)]]], wz, coll, rng, n=0)
    if tile.get("asphalt") and a.name != "grachtengordel_oost":
        dress.ground(f"Imp_{a.tile}", tile, coll, rng, brs)
    if trees and tile["land"]:
        brs.street_leaves(tile["land"], trees, coll, rng, per_tree=150, water=wet)
    for k in tile["bridges"]:
        r = scene["roads"][k]
        bridge.build(f"Bridge_{k}", r["line"], r["width"] + 2.0, wz, coll, rng)
    for k, (x, y) in enumerate(tile["lamps"] + tile["added_lamps"]):
        sp.lamp_post(f"Lamp_{k}", (x, y, 0.0), pmats, coll)
    for k, (x, y) in enumerate(tile["bollards"]):
        sp.bollard(f"Post_{k}", (x, y, 0.0), pmats, coll)

    # bikes against trees: the collision check of niveau 6 round 4 (lesson 44)
    obstacles = [(tx, ty, 0.45) for tx, ty in trees] + [(lx, ly, 0.25) for lx, ly in tile["lamps"] + tile["added_lamps"]]
    bikes = []
    for k, (tx, ty) in enumerate(trees):
        if rng.random() > 0.45:
            continue
        for _ in range(12):
            ang = rng.uniform(0, 2 * math.pi)
            bx, by = tx + 0.55 * math.cos(ang), ty + 0.55 * math.sin(ang)
            yaw = ang + math.pi / 2
            pts = [(bx + dd * math.cos(yaw), by + dd * math.sin(yaw)) for dd in (-0.95, -0.5, 0.0, 0.5, 0.95)]
            if all(math.hypot(px - ox, py - oy) > orad + 0.12 for px, py in pts for ox, oy, orad in obstacles
                   if (ox, oy) != (tx, ty)) and all(math.hypot(px - tx, py - ty) > 0.42 for px, py in pts):
                break
        else:
            continue
        col = rng.choice(((0.02, 0.02, 0.02),) * 4 + ((0.25, 0.03, 0.02), (0.05, 0.10, 0.20), (0.55, 0.50, 0.40)))
        sp.bike(f"Bike_{a.tile}_{k}", (bx, by, 0.0), yaw, rng.uniform(6, 10), col, pmats, coll, rng)
        obstacles += [(px, py, 0.3) for px, py in pts]
        bikes.append(dict(pos=(bx, by, 0.0)))
    t_build = time.time() - t0

    if a.save:
        bpy.ops.wm.save_as_mainfile(filepath=str(out / f"tile_{a.tile}.blend"))
    # export: every static object of the tile joined into one mesh (materials kept as slots), one FBX (lesson 38)
    for o in bpy.data.objects:
        if "Dice" in o.modifiers:
            o.modifiers["Dice"].show_viewport = False
    statics = [o for o in bpy.data.objects if o.type in ("MESH", "CURVE") and o.users_collection
               and not o.name.startswith(("LeafCard", "Water"))]
    # 1-12 (swimming): leaves and debris floating on the water go in their own mesh without collision; in the tile
    # mesh (complex-as-simple collision) they carried the player over the canals
    floating = [o for o in statics if o.name.startswith(FLOAT)]
    statics = [o for o in statics if not o.name.startswith(FLOAT)]
    # 04-12: reeds in their own mesh without Nanite (Nanite simplified the 1 cm stalks away; preserve-area made sheets)
    reeds = [o for o in statics if o.name.startswith("P_riet")]
    statics = [o for o in statics if not o.name.startswith("P_riet")]
    # stad v2: the street dressing and bikes in their own mesh (tile_<k>_props) with their own material budget
    props = [o for o in statics if o.get("prop") or o.name.startswith("Bike_")] if a.name != "grachtengordel_oost" else []
    statics = [o for o in statics if not (o.get("prop") or o.name.startswith("Bike_"))] if props else statics
    groups = {f"tile_{a.tile}": statics, f"tile_{a.tile}_float": floating}
    if props:
        groups[f"tile_{a.tile}_props"] = props
    if reeds:
        groups[f"tile_{a.tile}_riet"] = reeds
    realized = export_ue.realize_all(groups)
    bad = tile_guard.check(a.tile, tile["bounds"], realized)      # keuring before export: stop on a bad tile
    if bad:
        print("\n".join(f"[guard] {p}" for p in bad), flush=True)
        raise SystemExit(f"[tile] {a.tile}: tile_guard found {len(bad)} problems, not exported")
    # v2: Nanite takes at most 64 material sections per mesh; v1 tiles had ~107 (one per house) and silently rendered
    # WITHOUT Nanite. Merge materials that look alike (same scan/master, colours rounded), coarser until <= 60.
    infos, rename, tris, steps = {}, {}, 0, []
    for g, items in realized.items():
        used_g = sorted({m.name for me, _ in items for m in me.materials if m})
        for n in used_g:
            infos.setdefault(n, export_ue.material_info(bpy.data.materials[n]))
        q = 0.02
        while True:
            def sig(i):
                return json.dumps(i, sort_keys=True, default=str) if q == 0 else json.dumps(
                    json.loads(json.dumps(i, default=str), parse_float=lambda v: round(float(v) / q) * q), sort_keys=True)
            canon = {}
            ren = {n: canon.setdefault(sig(infos[n]), n) for n in used_g}
            if len(canon) <= 60:
                break
            q *= 1.6
        # a material merged in one mesh keeps its own name in the other: rename per group
        t_ = export_ue.export_group(g, items, out, ren)
        if g == f"tile_{a.tile}":
            tris = t_
        rename.update({v: v for v in ren.values()})
        steps.append(f"{g[len('tile_' + a.tile):] or 'main'} {len(used_g)}->{len(canon)} (step {q:.2f})")
    used = sorted(infos)
    canon = rename
    print(f"[tile] {a.tile}: materials " + ", ".join(steps), flush=True)
    rng2 = random.Random(ix * 31 + iy)
    info = dict(tile=a.tile, bounds=tile["bounds"], fronts=n_front, buildings=len(tile["buildings"]), triangles=tris,
                rows=len(tile.get("rows", [])), district=tile.get("district", ""),
                trees=[dict(pos=(x, y, 0.0), proto=rng2.randrange(6), yaw=rng2.uniform(0, 360)) for x, y in trees],
                bikes=len(bikes), build_s=round(t_build, 1), total_s=round(time.time() - t0, 1), bare_m=round(bare, 1),
                materials={n: infos[n] for n in set(rename.values())}, merged=len(used))
    # keuring (v2): every material slot filled, no street leaf over the water, trees off the quay edge
    empty = [k for k, v in info["materials"].items() if not v]
    assert not empty, f"empty material info: {empty[:5]}"
    assert all(not brs.in_rings(t["pos"][0], t["pos"][1], wet) for t in info["trees"]), "tree in the water"
    (out / f"tile_{a.tile}.json").write_text(json.dumps(info), encoding="utf-8")
    print(f"[tile] {a.tile}: {len(tile['buildings'])} buildings, {n_front} fronts ({bare:.0f} m bare wall), {len(trees)} trees, {len(bikes)} bikes, "
          f"{tris:,} tris, build {t_build:.0f} s, total {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main()
