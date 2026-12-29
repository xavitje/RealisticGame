"""Polder --full to Unreal: 100 m tiles on the stad2 grid (key "i_j" = cell x i*100..(i+1)*100, y j*100..), cut from
the built Blender scene, checked by tile_guard and exported like tools/district/build_tile.py does for the city:

  tile_<k>.fbx        ground, ditches, roads, verges, fences, gates, hay, bales, the farm's buildings (Nanite in UE)
  tile_<k>_riet.fbx   reeds (thin stalks: no Nanite, classic LODs in UE, like stad2)
  tile_<k>.json       bounds, materials (UE master + params), "protos": scanned trees / willows / animals as instances
  tile_proto_<scan>.fbx + tile_proto_<scan>.json   one decimated, non-Nanite mesh per scan (its textures as PNG in tex/)

Run (as part of the scene build): blender -b --factory-startup -P tools/city/polder2.py -- --full --tiles auto
Import: LAB_TILES=polder tools/unreal/build_district.py (-> /Game/PolderTegels); place: tools/unreal/wereld_polder.py.

Field material plan (UE, later): the Blender fields blend 2-4 ground scans by large world noise (polder2.field_mat).
For the test tiles each field material goes to M_Scan with its main scan (FIELD_TEX). The full set wants one master
M_Field: two scans (diff/normal/rough) blended by a world-space noise texture, a tint and a macro-variation input,
one instance per field material (wei, wei2, maai, ver, akker, berm, hooi, zwad, mais_top) - 9 instances in all.
Not here: grass blades (millions of instances), the maize plants (instances of the 2 m plant on points), birds.
"""
import json
import math
import os
import pathlib
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "street"))
sys.path.insert(0, str(ROOT / "tools" / "district"))
import export_ue  # noqa: E402
import tile_guard  # noqa: E402

OUT = ROOT / "unreal" / "export" / "polder"
CELL = 100.0
FIELD_TEX = dict(P_wei="Grass001", P_wei2="Grass002", P_maai="Grass003", P_ver="Grass001", P_akker="brown_mud_02",
                 P_berm="Grass003", P_hooi="withered_grass", PF_maistop="Grass002", PF_zwad="withered_grass")
WATER = ("PF_slootwater", "PF_water")
SKIP = ("PF_stad", "PG_", "PF_mais", "PF_ver_", "PF_zee", "PF_kust", "PF_far", "PF_horizon")
LEAF_TRIS, WOOD_TRIS = 30000, 12000    # LOD scan: leaf cards thinned to this, trunk/branches collapsed to this
LEAFY = ("leaf", "lf_", "twig", "blad", "branch", "foliage", "cluster")   # 10-12: street-tree packs


def bounds(key):
    """Key i_j = the 100 m cell (i, j); i_jxN = the N x N cells from it (big tiles far from roads, farms, the city)."""
    k, _, n = key.partition("x")
    i, j = (int(v) for v in k.split("_"))
    n = int(n or 1)
    return (i * CELL, j * CELL, (i + n) * CELL, (j + n) * CELL)


def key_of(x, y):
    return f"{math.floor(x / CELL)}_{math.floor(y / CELL)}"


def world_bbox(o):
    cs = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return min(c.x for c in cs), min(c.y for c in cs), max(c.x for c in cs), max(c.y for c in cs)


def overlaps(bb, b, pad=0.5):
    return bb[0] < b[2] + pad and bb[2] > b[0] - pad and bb[1] < b[3] + pad and bb[3] > b[1] - pad


def clip(me, b):
    """Cut a (world-space) mesh to the tile rect: the ground meshes run on for km."""
    bm = bmesh.new()
    bm.from_mesh(me)
    for co, no in (((b[0], 0, 0), (-1, 0, 0)), ((b[2], 0, 0), (1, 0, 0)), ((0, b[1], 0), (0, -1, 0)), ((0, b[3], 0), (0, 1, 0))):
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=co, plane_no=no, clear_outer=True)
    bm.to_mesh(me)
    bm.free()
    return len(me.polygons) > 0


def local_mw(o):
    """World matrix of an object in a hidden lib collection (never evaluated, so o.matrix_world can be stale)."""
    m = o.matrix_basis.copy()
    while o.parent is not None:
        m = o.parent.matrix_basis @ o.matrix_parent_inverse @ m
        o = o.parent
    return m


def tag_materials():
    for n, tex in FIELD_TEX.items():
        m = bpy.data.materials.get(n)
        if m is not None:
            m["tex"] = tex
    for m in bpy.data.materials:
        if m.name.startswith(("riet", "Riet", "G_riet", "P_riet")) or "riet" in m.name.lower():
            m["plant"] = 1


def material_infos(mats, extra):
    out = {}
    for m in mats:
        if m.name in extra:
            out[m.name] = extra[m.name]
        elif m.name.startswith(WATER):
            out[m.name] = dict(master="M_Water")
        else:
            out[m.name] = export_ue.material_info(m)
    return out


def base_image(m):
    if not m or not m.use_nodes:
        return None
    b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if b and b.inputs["Base Color"].is_linked:
        n = b.inputs["Base Color"].links[0].from_node
        for _ in range(4):
            if n.type == "TEX_IMAGE":
                return n.image
            ins = [i for i in n.inputs if i.is_linked]
            if not ins:
                break
            n = ins[0].links[0].from_node
    return next((n.image for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image
                 and "nor" not in n.image.name.lower()), None)


_DONE = set()


def thin_cards(me, keep, rng):
    """Leaf cards: keep a random share of the cards (loose parts) and grow each kept card by 1/sqrt(keep) about its
    centre, so the crown keeps its cover and outline (collapsing cards instead makes green blobs)."""
    n = len(me.vertices)
    ed = np.empty(len(me.edges) * 2, np.int64)
    me.edges.foreach_get("vertices", ed)
    par = np.arange(n)

    def find(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i
    for a, b in ed.reshape(-1, 2):
        ra, rb = find(a), find(b)
        if ra != rb:
            par[ra] = rb
    root = np.array([find(i) for i in range(n)])
    ids, isl = np.unique(root, return_inverse=True)
    keep_isl = rng.random(len(ids)) < keep
    co = np.empty(n * 3, np.float64)
    me.vertices.foreach_get("co", co)
    co = co.reshape(n, 3)
    cnt = np.bincount(isl, minlength=len(ids))[:, None]
    cen = np.stack([np.bincount(isl, weights=co[:, k], minlength=len(ids)) for k in range(3)], 1) / np.maximum(cnt, 1)
    co = cen[isl] + (co - cen[isl]) / math.sqrt(keep)
    me.vertices.foreach_set("co", co.ravel())
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.verts[i] for i in np.nonzero(~keep_isl[isl])[0]], context="VERTS")
    bm.to_mesh(me)
    bm.free()


def export_proto(cname):
    """One scan collection -> decimated joined mesh tile_proto_<scan>.fbx, its base-colour images as PNG."""
    scan = cname[2:]
    name = f"tile_proto_{scan}"
    if name in _DONE:                     # once per run (overwritten every run: the export folder is never deleted)
        return
    _DONE.add(name)
    lib = bpy.data.collections[cname]
    meshes = [o for o in lib.all_objects if o.type == "MESH"]
    tri = lambda o: sum(len(p.vertices) - 2 for p in o.data.polygons)  # noqa: E731
    leafy = lambda o: any(m and any(k in m.name.lower() for k in LEAFY) for m in o.data.materials)  # noqa: E731
    leaf_t = sum(tri(o) for o in meshes if leafy(o))
    wood_t = sum(tri(o) for o in meshes if not leafy(o))
    total = leaf_t + wood_t
    kl, kw = min(1.0, LEAF_TRIS / max(leaf_t, 1)), min(1.0, WOOD_TRIS / max(wood_t, 1))
    ratio = (kl, kw)
    rng = np.random.default_rng(3)
    tmp = []
    for o in meshes:
        me = o.data.copy()
        if leafy(o) and kl < 1.0:
            thin_cards(me, kl, rng)
        t = bpy.data.objects.new(f"tmp_{o.name}", me)
        bpy.context.scene.collection.objects.link(t)
        t.matrix_world = local_mw(o)
        if not leafy(o) and kw < 1.0:
            d = t.modifiers.new("dec", "DECIMATE")
            d.ratio = kw
        tmp.append(t)
    real = export_ue.realize_all({name: tmp})[name]
    for t in tmp:
        bpy.data.objects.remove(t)
    (OUT / "tex").mkdir(parents=True, exist_ok=True)
    infos = {}
    for me, _ in real:
        for m in me.materials:
            if m is None or m.name in infos:
                continue
            img = base_image(m)
            if img is None:
                infos[m.name] = export_ue.material_info(m)
                continue
            safe = "".join(ch if ch.isalnum() else "_" for ch in f"{scan}_{m.name}")
            path = OUT / "tex" / f"{safe}.png"
            if True:
                cp = img.copy()
                cp.filepath_raw = str(path)
                cp.file_format = "PNG"
                cp.save()
                bpy.data.images.remove(cp)
            infos[m.name] = dict(master="M_Leaf", params=dict(image=str(path).replace("\\", "/")))
    tris = export_ue.export_group(name, real, OUT, {n: n for n in infos})
    (OUT / f"{name}.json").write_text(json.dumps(dict(tile=f"proto_{scan}", proto=True, triangles=tris, ratio=ratio,
                                                      sink=lib.get("sink", 0.0), trees=[], materials=infos)), encoding="utf-8")
    print(f"[polder_export] {name}: {total:,} -> {tris:,} tris (leaf cards kept {kl:.3f}, wood {kw:.3f}), "
          f"{len(infos)} materials", flush=True)


# share of the Blender blades kept: verges/banks (PG_rand*) and the farm's grass ground all; pastures none for now
# (06-12: a thinned pasture reads as dark spots on bare ground; the full pasture is a performance question)
GRASS_KEEP = dict(verge=1.0, berm_erf=0.85, erf=0.5, field=1.0)
GRASS_SHORT = dict(verge=1.0, berm_erf=0.7, erf=0.55, field=0.6)   # scale on the Blender blade size
FIELD_ROAD = 40.0                             # 06-12: pasture blades only this close to a road (m, to its centre line)
ROADS = []                                    # road centre lines [(n, 2) arrays], set by polder_full before run()
FAILED = []                                  # tiles tile_guard refused (the run goes on)
GRASS = True                                 # False: no baked blades (the whole polder: runtime PCG grass in Unreal)
GRASS_MAX = 300000                            # instances a tile at most (HISM in Unreal, culled past ~120 m)


def card_png(m, path):
    """Poly Haven plants keep colour and alpha in two images (<x>_diff, <x>_alpha), linked from their library .blend:
    load both from disk and write one RGBA PNG. False when the material has no colour image."""
    imgs = [n.image for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image] if m.use_nodes else []
    if not imgs:
        for g in (n for n in m.node_tree.nodes if n.type == "GROUP" and n.node_tree):
            imgs += [n.image for n in g.node_tree.nodes if n.type == "TEX_IMAGE" and n.image]
    disk = lambda im: bpy.path.abspath(im.filepath, library=im.library)  # noqa: E731
    diff = next((im for im in imgs if "diff" in im.name.lower() or "col" in im.name.lower()), None)
    alpha = next((im for im in imgs if "alpha" in im.name.lower() or "opac" in im.name.lower()), None)
    if diff is None:
        return False
    d = bpy.data.images.load(disk(diff), check_existing=False)
    px = np.empty(d.size[0] * d.size[1] * 4, np.float32)
    d.pixels.foreach_get(px)
    px = px.reshape(-1, 4)
    if alpha is not None:
        a = bpy.data.images.load(disk(alpha), check_existing=False)
        if tuple(a.size) == tuple(d.size):
            ap = np.empty(a.size[0] * a.size[1] * 4, np.float32)
            a.pixels.foreach_get(ap)
            px[:, 3] = ap.reshape(-1, 4)[:, 0]
        bpy.data.images.remove(a)
    out = bpy.data.images.new(path.stem, d.size[0], d.size[1], alpha=True)
    out.pixels.foreach_set(px.ravel())
    out.filepath_raw = str(path)
    out.file_format = "PNG"
    out.save()
    bpy.data.images.remove(out)
    bpy.data.images.remove(d)
    return True


def export_grass_proto(o):
    """One groen.variants plant object -> tile_proto_gras_<name>.fbx (non-Nanite in Unreal), its card image as PNG."""
    safe = "".join(ch if ch.isalnum() else "_" for ch in o.name)
    name = f"tile_proto_gras_{safe}"
    if name in _DONE:
        return name
    _DONE.add(name)
    t = bpy.data.objects.new(f"tmp_{safe}", o.data.copy())
    bpy.context.scene.collection.objects.link(t)
    real = export_ue.realize_all({name: [t]})[name]
    bpy.data.objects.remove(t)
    (OUT / "tex").mkdir(parents=True, exist_ok=True)
    infos = {}
    for me, _ in real:
        for m in me.materials:
            if m is None or m.name in infos:
                continue
            path = OUT / "tex" / f"gras_{safe}_{''.join(ch if ch.isalnum() else '_' for ch in m.name)}.png"
            if not card_png(m, path):
                infos[m.name] = export_ue.material_info(m)
                continue
            infos[m.name] = dict(master="M_Leaf", params=dict(image=str(path).replace("\\", "/"), foliage=1))
    tris = export_ue.export_group(name, real, OUT, {n: n for n in infos})
    (OUT / f"{name}.json").write_text(json.dumps(dict(tile=name[5:], proto=True, triangles=tris, trees=[],
                                                      materials=infos)), encoding="utf-8")
    print(f"[polder_export] {name}: {tris:,} tris", flush=True)
    return name


def road_segs(b, pad):
    """The road pieces (x0, y0, x1, y1 rows) near the cell b."""
    out = [np.hstack([ln[:-1], ln[1:]]) for ln in ROADS if len(ln) > 1]
    if not out:
        return np.zeros((0, 4))
    s = np.vstack(out)
    keep = ((np.maximum(s[:, 0], s[:, 2]) > b[0] - pad) & (np.minimum(s[:, 0], s[:, 2]) < b[2] + pad)
            & (np.maximum(s[:, 1], s[:, 3]) > b[1] - pad) & (np.minimum(s[:, 1], s[:, 3]) < b[3] + pad))
    return s[keep]


def road_dist(x, y, segs):
    """Distance from (x, y) to the nearest of the road pieces (inf if none)."""
    if not len(segs):
        return math.inf
    a, d = segs[:, :2], segs[:, 2:] - segs[:, :2]
    t = np.clip(((x - a[:, 0]) * d[:, 0] + (y - a[:, 1]) * d[:, 1]) / np.maximum((d * d).sum(1), 1e-9), 0.0, 1.0)
    return float(np.hypot(a[:, 0] + t * d[:, 0] - x, a[:, 1] + t * d[:, 1] - y).min())


assert abs(road_dist(5.0, 3.0, np.array([[0.0, 0.0, 10.0, 0.0]])) - 3.0) < 1e-9          # self-check
assert abs(road_dist(13.0, 4.0, np.array([[0.0, 0.0, 10.0, 0.0]])) - 5.0) < 1e-9


def grass(b, rng, farms=()):
    """The groen.meadow blades (PG_* geometry-nodes scatters) in the cell b as instances {proto: [[x, y, z, yaw, s]]}:
    the verges and ditch banks whole, the pastures thinned (GRASS_KEEP), at most GRASS_MAX."""
    dg = bpy.context.evaluated_depsgraph_get()
    pg = {o.name for o in bpy.data.objects if o.name.startswith("PG_") and overlaps(world_bbox(o), b, pad=2.0)}
    out, n = {}, 0
    segs = road_segs(b, FIELD_ROAD + 5.0)
    fboxes = [(min(c[0] for c in f["corners"]) - 20, min(c[1] for c in f["corners"]) - 20,
               max(c[0] for c in f["corners"]) + 20, max(c[1] for c in f["corners"]) + 20) for f in farms]
    for inst in dg.object_instances:
        if not inst.is_instance or inst.parent is None or inst.parent.original.name not in pg:
            continue
        mw = inst.matrix_world
        x, y = mw.translation.x, mw.translation.y
        if not (b[0] <= x < b[2] and b[1] <= y < b[3]):
            continue
        pn = inst.parent.original.name       # the farm's grass ground (erfgrond) is the boer foreground: whole too
        kind = "verge" if pn.startswith("PG_rand") else "erf" if "erfgrond" in pn else "field"
        if kind == "verge" and any(x0 < x < x1 and y0 < y < y1 for x0, y0, x1, y1 in fboxes):
            kind = "berm_erf"                # the mown verge along a farm's front: shorter (round 4); elsewhere round 3
        if rng.random() > GRASS_KEEP[kind] or (kind == "field" and road_dist(x, y, segs) > FIELD_ROAD):
            continue
        # 06-12 round 4: the farm lawn and the pastures read as a dark crop: shorter tufts (the odd tall weed stays)
        short = GRASS_SHORT[kind] if not (kind != "field" and rng.random() < 0.12) else 1.0
        src = inst.object.original
        loc, rot, sc = mw.decompose()
        out.setdefault(src, []).append([round(x, 3), round(y, 3), round(loc.z, 3),
                                        round(math.degrees(rot.to_euler().z), 1), round(sc.x * short, 3), kind == "field"])
        n += 1
    nf = sum(p[5] for v in out.values() for p in v)
    k = min(1.0, max(0.0, GRASS_MAX - (n - nf)) / max(nf, 1))     # over the cap: thin the pastures, keep the verges
    print(f"[polder_export] grass: {n - nf} verge + {nf} pasture blades, pastures kept {k:.2f}", flush=True)
    # (verges and farm lawn, pastures): the pastures get their own HISMs in Unreal, faded out sooner
    return tuple({export_grass_proto(s): [p[:5] for p in v if p[5] == fld and (not fld or rng.random() < k)]
                  for s, v in out.items() if any(p[5] == fld for p in v)} for fld in (False, True))


def export_tile(key, coll, farms):
    b = bounds(key)
    OUT.mkdir(parents=True, exist_ok=True)
    made, farm_protos = [], []
    for f in farms:                       # the farm whose yard centre is in this tile: its buildings become real here
        cx, cy = f["O"][0] - f["Y"][0] * 50, f["O"][1] - f["Y"][1] * 50
        if not (b[0] <= cx < b[2] and b[1] <= cy < b[3]):
            continue
        fm = f["obj"].matrix_world.copy()
        for o in f["obj"].instance_collection.all_objects:
            mw = fm @ local_mw(o)
            if o.type == "EMPTY" and o.instance_type == "COLLECTION" and o.instance_collection:
                farm_protos.append((o.instance_collection, mw))      # the yard's scanned trees: instances
            elif o.type in ("MESH", "CURVE"):
                t = o.copy()
                t.parent = None
                bpy.context.scene.collection.objects.link(t)
                t.matrix_world = mw
                made.append(t)
        print(f"[polder_export] {key}: farm {f['obj'].name}: {len(made)} parts, {len(farm_protos)} trees", flush=True)
    bpy.context.view_layer.update()
    whole = set(made)                     # farm buildings: whole (tile_guard allows 50 m past the cell)
    statics, reeds, protos, farm = [], [], [], []
    for c, mw in farm_protos:
        if c.name.startswith("S_"):
            loc, rot, sc = mw.decompose()
            protos.append(dict(proto=c.name[2:], pos=(round(loc.x, 3), round(loc.y, 3), round(loc.z, 3)),
                               yaw=round(math.degrees(rot.to_euler().z), 2), scale=round(sc.x, 4)))
    for o in list(coll.all_objects) + made:
        if o.name.startswith(SKIP):
            continue
        if o.type == "EMPTY" and o.instance_type == "COLLECTION" and o.instance_collection \
                and o.instance_collection.name.startswith("S_"):
            x, y = o.matrix_world.translation.x, o.matrix_world.translation.y
            if b[0] <= x < b[2] and b[1] <= y < b[3]:
                loc, rot, sc = o.matrix_world.decompose()
                protos.append(dict(proto=o.instance_collection.name[2:], pos=(round(x, 3), round(y, 3), round(loc.z, 3)),
                                   yaw=round(math.degrees(rot.to_euler().z), 2), scale=round(sc.x, 4)))
            continue
        if o.type not in ("MESH", "CURVE") or any(m.type == "NODES" for m in getattr(o, "modifiers", [])):
            continue
        if o in whole:
            farm.append(o)
            continue
        if not overlaps(world_bbox(o), b):
            continue
        (reeds if o.name.startswith("P_riet") else statics).append(o)
    groups = {f"tile_{key}": statics, "farm": farm}
    if reeds:
        groups[f"tile_{key}_riet"] = reeds
    real = export_ue.realize_all(groups)
    for g, items in real.items():         # world space, cut to the tile (the farm's buildings stay whole)
        keep = []
        for me, mw in items:
            me.transform(mw)
            if g == "farm" or clip(me, b):
                keep.append((me, Matrix.Identity(4)))
            else:
                bpy.data.meshes.remove(me)
        real[g] = keep
    # a farm is whole in the tile of its yard centre; its yard (up to 135 m) may reach 40 m past the guard's 50 m
    fb = (b[0] - 40.0, b[1] - 40.0, b[2] + 40.0, b[3] + 40.0)
    bad = tile_guard.check(key, b, {g: v for g, v in real.items() if g != "farm"}) + \
        tile_guard.check(key, fb, {"farm": real["farm"]})
    real[f"tile_{key}"] += real.pop("farm")
    if bad:
        print("\n".join(f"[guard] {p}" for p in bad), flush=True)
        print(f"[polder_export] {key}: tile_guard found {len(bad)} problems, not exported", flush=True)
        FAILED.append(key)
        for o in made:
            bpy.data.objects.remove(o)
        return
    tag_materials()
    mats = {m for items in real.values() for me, _ in items for m in me.materials if m}
    infos = material_infos(mats, {})
    tris = {}
    for g, items in real.items():
        tris[g] = export_ue.export_group(g, items, OUT, {n: n for n in infos})
    for cname in sorted({f"S_{p['proto']}" for p in protos}):
        export_proto(cname)
    gr, grf = grass(b, np.random.default_rng(11), farms) if GRASS else ({}, {})
    (OUT / f"tile_{key}.json").write_text(json.dumps(dict(tile=key, bounds=b, triangles=tris, trees=[], protos=protos,
                                                          grass=gr, grass_field=grf, materials=infos)),
                                         encoding="utf-8")
    print(f"[polder_export] {key}: grass {sum(len(v) for v in gr.values())} + pasture "
          f"{sum(len(v) for v in grf.values())} instances", flush=True)
    print(f"[polder_export] {key}: {len(statics)} statics, {len(reeds)} reeds, {len(protos)} instances "
          f"({sorted({p['proto'] for p in protos})}), {tris} tris, {len(infos)} materials", flush=True)
    for o in made:                        # the made-real farm goes again (the next tile may not have it)
        bpy.data.objects.remove(o)


def self_test():
    assert bounds("-23_-1") == (-2300.0, -100.0, -2200.0, 0.0) and key_of(-2250.0, -0.5) == "-23_-1"
    assert bounds("-24_-8x4") == (-2400.0, -800.0, -2000.0, -400.0)
    me = bpy.data.meshes.new("t")
    me.from_pydata([(-50, -50, 0), (150, -50, 0), (150, 50, 0), (-50, 50, 0)], [], [(0, 1, 2, 3)])
    assert clip(me, (0, 0, 100, 100))
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    assert min(xs) >= -1e-4 and max(xs) <= 100 + 1e-4 and min(ys) >= -1e-4, (xs, ys)
    bpy.data.meshes.remove(me)


def run(keys, coll, farms, views=None):
    """views: the Blender cameras {name: (eye, target, focal)}; the ground views of the test tiles and one aerial
    per tile go to OUT/views.json for tools/unreal/shoot_polder.py."""
    self_test()
    import time
    if os.environ.get("LAB_SKIP_EXISTING"):          # resume a sector run: tiles with a json are done
        keys = [k for k in keys if not (OUT / f"tile_{k}.json").exists()]
    for n, k in enumerate(keys):
        t0 = time.time()
        export_tile(k, coll, farms)
        print(f"[polder_export] tile {n + 1}/{len(keys)} {k}: {time.time() - t0:.1f} s", flush=True)
    print(f"[polder_export] done, {len(keys) - len(FAILED)} tiles, guard refused {FAILED}", flush=True)
    if views:
        old = OUT / "views.json"                     # merge: a sector run keeps the views of earlier sectors
        out = json.loads(old.read_text(encoding="utf-8")) if old.exists() else {}
        out.update({f"polder_{n}": [list(views[n][0]), list(views[n][1])] for n in ("boer", "dijkweg") if n in views})
        for k in keys:
            x0, y0, x1, y1 = bounds(k)
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            out[f"polder_lucht_{k}"] = [[cx - 90, cy - 120, 60], [cx, cy, 0]]
        (OUT / "views.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
