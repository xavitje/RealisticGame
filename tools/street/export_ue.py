"""Niveau 6: export the Blender street (assets/scenes/<name>.blend) for Unreal Engine 5.

Run: blender -b --factory-startup -P tools/street/export_ue.py -- [--blend assets/scenes/reguliersgracht.blend]
         [--out unreal/export/reguliersgracht]
Writes OUT/:
  <group>.fbx      static geometry joined per group, so UE gets a few hundred Nanite meshes instead of 30.000:
                   house_<n> (every generated facade), bag_<tile> (3DBAG buildings per 60 m tile), ground, bridges, props
  tree_<k>.fbx     6 elm prototypes with their leaf cards made real (UE places instances of these, like foliage)
  placements.json  tree / bike / lamp instances (position, rotation, scale), cameras, sun, water level
  materials.json   every Blender material -> UE master + parameters (texture id and size, tint colour, roughness ...)
Blender's node materials cannot travel to UE; their PARAMETERS do (the knob values of niveau 2), and tools/unreal/
rebuilds them from the same CC0 scans. Coordinates: meters, Blender axes; the UE import converts (Y flips, cm).
"""
import argparse
import json
import math
import pathlib
import random
import sys
import time

import bmesh
import numpy as np
import bpy
from mathutils import Matrix

ROOT = pathlib.Path(__file__).resolve().parents[2]
for sub in ("street", "facade", "room", "lookdev", "materials", "aging"):
    sys.path.insert(0, str(ROOT / "tools" / sub))
import matlib  # noqa: E402
import street_props as sp  # noqa: E402
from build_real_street import CAMS  # noqa: E402

TILE = 60.0


def material_info(m):
    """Blender material -> {master, params} for UE (the niveau 2 knobs travel as parameters)."""
    n = m.name
    nodes = m.node_tree.nodes if m.node_tree else []
    knob = lambda k, d: (tuple(nodes[k].outputs[0].default_value[:3]) if nodes[k].type == "RGB" else  # noqa: E731
                         nodes[k].outputs[0].default_value) if k in nodes else d
    if n.startswith("Gevel_winglass"):       # house windows: interior mapping (UV = room + 0-1 over the opening, gevel.window_uv)
        return dict(master="M_Interior")     # own master, so build_tile's look-alike merge keeps it apart from M_Glass
    if n.startswith("Gevel_shopglass"):      # shop windows: see-through, the display behind shows (10-12)
        return dict(master="M_GlassClear")
    if m.get("glass") or n.startswith(("Gevel_glass", "Jar_glass", "Shed_glass")):
        return dict(master="M_Glass")
    if "tex" in m.keys():
        tex = m["tex"]
        meta = json.loads((matlib.TEX / tex / f"{tex}.json").read_text(encoding="utf-8"))
        size = (meta.get("real_size_cm") or [2000])[0] / 1000.0
        sc = matlib.MATERIALS.get(next((k for k, v in matlib.MATERIALS.items() if v.get("tex") == tex), ""), {})
        su, sv = sc.get("scale", (1.0, 1.0))
        paint = knob("knob_paint", 0.0)
        p = dict(tex=tex, size_u=size * su, size_v=size * sv, tint=knob("knob_color", (1, 1, 1)), paint=paint)
        moss = knob("knob_moss", 0.0)
        if moss:                             # 12-12: moss in the joints of the stoeptegels (M_ScanMoss)
            return dict(master="M_ScanMoss", params=dict(p, moss=moss))
        return dict(master="M_Paint" if paint and paint > 0.5 else "M_Scan", params=p)
    if n.startswith(("Prop_leaf", "Leaf_fallen", "NB_haagblad")):       # stad v2: hedge leaves are leaf cards too
        img = next((nd.image.name for nd in nodes if nd.type == "TEX_IMAGE"), None)
        return dict(master="M_Leaf", params=dict(image=img))
    if n.startswith("Prop_bark"):
        return dict(master="M_Bark")        # niveau 7: world-projected (curve UVs stretch the scan along a branch)
    if n == "Canal_water" or n.startswith("Scum"):     # scum is a noise-masked film: no UE equivalent yet, render as water
        return dict(master="M_Water")
    dec = next((nd.image for nd in nodes if nd.type == "TEX_IMAGE" and nd.image and "decals" in nd.image.filepath.replace("\\", "/")), None)
    if dec is not None:          # stad v2 aankleding: signs, house numbers, graffiti, posters (an image with alpha on a card)
        rel = dec.filepath.replace("\\", "/").split("/decals/", 1)[-1]
        return dict(master="M_Leaf", params=dict(image=rel))
    b = next((nd for nd in nodes if nd.type == "BSDF_PRINCIPLED"), None)
    col = (0.4, 0.4, 0.4)
    if b and not b.inputs["Base Color"].is_linked:
        col = tuple(b.inputs["Base Color"].default_value[:3])
    elif b:     # bs.simple(noise=...): colour * noise via a Vector Math node; its first input holds the colour
        src = b.inputs["Base Color"].links[0].from_node
        if src.type == "VECT_MATH" and not src.inputs[0].is_linked:
            col = tuple(src.inputs[0].default_value[:3])
    rough = b.inputs["Roughness"].default_value if b and not b.inputs["Roughness"].is_linked else 0.7
    metal = b.inputs["Metallic"].default_value if b and not b.inputs["Metallic"].is_linked else 0.0
    if m.get("ue_glow"):                 # lit letters and lamps (26-12): cd/m2 in Unreal
        return dict(master="M_Glow", params=dict(color=tuple(b.inputs["Emission Color"].default_value[:3]), glow=float(m["ue_glow"])))
    return dict(master="M_Plant" if m.get("plant") else "M_Simple", params=dict(color=col, roughness=rough, metallic=metal))


def realize_all(groups):
    """Evaluated mesh copies (modifiers applied, curves -> meshes) of every object, all from ONE depsgraph: linking a
    new object invalidates the depsgraph, and re-evaluating 250 trees per object made the first version take hours."""
    dg = bpy.context.evaluated_depsgraph_get()
    out = {}
    for g, objs in groups.items():
        out[g] = []
        for obj in objs:
            me = bpy.data.meshes.new_from_object(obj.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
            if len(me.polygons):
                out[g].append((me, obj.matrix_world.copy()))
            else:
                bpy.data.meshes.remove(me)
    return out


def export_group(name, items, out, rename=None):
    """items: [(mesh, matrix)] -> one joined object -> OUT/name.fbx"""
    if not items:
        return 0
    # one mesh from numpy arrays (niveau 7 v2: bpy.ops.object.join took 99 of 113 s for the 8000 parts of a tile,
    # bmesh.from_mesh still 65 s)
    t0 = time.time()
    mats, slot = [], {}
    co, lv, ls, lt, mi, sm, uv, uv2 = [], [], [], [], [], [], [], []
    any_size = False
    nv = nl = 0
    for me, mw in items:
        me.transform(mw)
        remap = []
        for m in me.materials:
            key = (rename or {}).get(m.name, m.name) if m else ""      # rename: merge look-alike materials
            if key not in slot:
                slot[key] = len(mats)
                mats.append(bpy.data.materials[key] if key else None)
            remap.append(slot[key])
        remap = np.array(remap or [0])
        v = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", v)
        lvi = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", lvi)
        st = np.empty(len(me.polygons), np.int32)
        tt = np.empty(len(me.polygons), np.int32)
        mm = np.empty(len(me.polygons), np.int32)
        ss = np.empty(len(me.polygons), bool)
        me.polygons.foreach_get("loop_start", st)
        me.polygons.foreach_get("loop_total", tt)
        me.polygons.foreach_get("material_index", mm)
        me.polygons.foreach_get("use_smooth", ss)
        u = np.zeros(len(me.loops) * 2, np.float32)
        if me.uv_layers:
            (me.uv_layers.get("UVMap") or me.uv_layers[0]).data.foreach_get("uv", u)
        u2 = np.zeros(len(me.loops) * 2, np.float32)      # UV 1: window size in metres (gevel.pane), else 0
        if me.uv_layers.get("Size"):
            me.uv_layers["Size"].data.foreach_get("uv", u2)
            any_size = True
        co.append(v); lv.append(lvi + nv); ls.append(st + nl); lt.append(tt); mi.append(remap[np.minimum(mm, len(remap) - 1)])
        sm.append(ss); uv.append(u); uv2.append(u2)
        nv += len(me.vertices)
        nl += len(me.loops)
    t_read = time.time() - t0
    bpy.data.batch_remove([me for me, _ in items])      # one by one is O(n) each: minutes for 8000 meshes
    jm = bpy.data.meshes.new(name)
    jm.vertices.add(nv)
    jm.vertices.foreach_set("co", np.concatenate(co))
    jm.loops.add(nl)
    jm.loops.foreach_set("vertex_index", np.concatenate(lv))
    np_ = sum(len(x) for x in lt)
    jm.polygons.add(np_)
    jm.polygons.foreach_set("loop_start", np.concatenate(ls))
    jm.polygons.foreach_set("material_index", np.concatenate(mi).astype(np.int32))
    jm.polygons.foreach_set("use_smooth", np.concatenate(sm))
    jm.uv_layers.new(name="UVMap").data.foreach_set("uv", np.concatenate(uv))
    if any_size:
        jm.uv_layers.new(name="Size").data.foreach_set("uv", np.concatenate(uv2))
    jm.update(calc_edges=True)
    for m in mats or [None]:
        jm.materials.append(m)
    j = bpy.data.objects.new(name, jm)
    bpy.context.scene.collection.objects.link(j)
    t1 = time.time()
    for o in bpy.context.scene.objects:
        o.select_set(False)
    j.select_set(True)
    bpy.context.view_layer.objects.active = j
    bpy.ops.export_scene.fbx(filepath=str(out / f"{name}.fbx"), use_selection=True, apply_unit_scale=True,
                             mesh_smooth_type="FACE", use_mesh_modifiers=False, add_leaf_bones=False,
                             object_types={"MESH"}, axis_forward="-Y", axis_up="Z")
    print(f"[export] {name}: {len(items)} parts, merge {t1 - t0:.1f} s (read {t_read:.1f} s), fbx {time.time() - t1:.1f} s", flush=True)
    tris = sum(len(p.vertices) - 2 for p in j.data.polygons)
    bpy.data.objects.remove(j)
    return tris


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--blend", default=str(ROOT / "assets" / "scenes" / "reguliersgracht.blend"))
    ap.add_argument("--out", default=str(ROOT / "unreal" / "export" / "reguliersgracht"))
    ap.add_argument("--only-trees", action="store_true", help="the meshes exist already: only the tree prototypes")
    a = ap.parse_args(argv)
    bpy.ops.wm.open_mainfile(filepath=a.blend)
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for o in bpy.data.objects:                  # adaptive subdivision is a render-time thing: off for export
        if "Dice" in o.modifiers:
            o.modifiers["Dice"].show_viewport = False
        if o.name.startswith("Elm_") and o.name.endswith("_canopy"):
            o.modifiers.clear()                     # leaf particles: the trees travel as prototypes + instances

    roots = lambda o: o if o.parent is None else roots(o.parent)  # noqa: E731
    groups, trees, bikes, lamps = {}, [], [], []
    for o in bpy.data.objects:
        if o.type not in ("MESH", "CURVE") or o.name.startswith(("LeafCard", "Water")) or not o.users_collection:
            continue
        r = roots(o)
        nm = o.name
        if nm.startswith("Elm_"):
            if nm.endswith("_wood"):
                trees.append(o)
            continue
        if r.name.startswith("Bike_"):
            if r not in bikes:
                bikes.append(r)
            continue
        if nm.startswith("Lamp_") and not nm.endswith("_head"):
            lamps.append(o)
            continue
        if nm.startswith("Lamp_"):
            continue
        if r.name.startswith("House_"):
            g = "house_" + r.name.split("_")[1]
        elif nm.startswith("NL.IMBAG"):
            c = o.data.vertices[0].co if o.type == "MESH" and len(o.data.vertices) else (0, 0, 0)
            g = f"bag_{int(math.floor(c[0] / TILE))}_{int(math.floor(c[1] / TILE))}"
        elif nm.startswith("Bridge_"):
            g = "bridges"
        elif nm.startswith(("Land", "Sidewalks")):
            g = "ground"
        elif nm.startswith("Leaves_floating"):
            g = "leaves_floating"
        else:
            g = "props"
        groups.setdefault(g, []).append(o)
    mats = {m.name: material_info(m) for m in bpy.data.materials if m.users}
    stats = {}
    realized = {} if a.only_trees else realize_all(groups)
    for g in sorted(realized):
        stats[g] = export_group(g, realized[g], out)
        print(f"[export] {g}: {stats[g]:,} tris", flush=True)
    # tree prototypes: 6 elms made in a clean collection with their leaf cards realized
    rng = random.Random(61)
    pm = sp.materials()
    coll = bpy.context.scene.collection
    for k in range(6):
        wood, em = sp.tree(f"Proto_{k}", (0.0, 0.0, 0.0), rng, pm, coll)
        dg = bpy.context.evaluated_depsgraph_get()
        items = [(bpy.data.meshes.new_from_object(wood.evaluated_get(dg), depsgraph=dg), wood.matrix_world.copy())]
        # all leaf cards into ONE mesh with bmesh (one object per card made the join take 15 min per tree)
        lb = bmesh.new()
        uvl = lb.loops.layers.uv.new("UVMap")
        cards = {}
        for inst in dg.object_instances:
            if inst.is_instance and inst.parent and inst.parent.original == em:
                me = inst.object.original.data
                if me.name not in cards:
                    cards[me.name] = (me, len(cards))
                mw = inst.matrix_world
                vs = [lb.verts.new(mw @ v.co) for v in me.vertices]
                for poly in me.polygons:
                    f = lb.faces.new([vs[i] for i in poly.vertices])
                    f.material_index = cards[me.name][1]
                    for lp, li in zip(f.loops, poly.loop_indices):
                        lp[uvl].uv = me.uv_layers[0].data[li].uv
        lme = bpy.data.meshes.new(f"tree_{k}_leaves")
        lb.to_mesh(lme)
        lb.free()
        for me, _ in sorted(cards.values(), key=lambda t: t[1]):
            lme.materials.append(me.materials[0])
        items.append((lme, Matrix.Identity(4)))
        stats[f"tree_{k}"] = export_group(f"tree_{k}", items, out)
        bpy.data.objects.remove(em)
        bpy.data.objects.remove(wood)
    place = dict(
        # tree curves live at the origin with world coordinates: the base is point 1 of the trunk (first spline)
        trees=[dict(pos=tuple(t.data.splines[0].points[1].co[:3]), proto=i % 6, yaw=rng.uniform(0, 360))
               for i, t in enumerate(trees)],
        bikes=[dict(pos=tuple(b.location), rot=tuple(b.rotation_euler)) for b in bikes],
        lamps=[dict(pos=tuple(l.location)) for l in lamps],
        cams={k: dict(loc=v[0], target=v[1], focal=v[2]) for k, v in CAMS.items()},
        sun=dict(elevation=38.0, azimuth=-125.0), water_z=min(o.location.z for o in bpy.data.objects
                                                             if o.name.startswith("Water")))
    (out / "placements.json").write_text(json.dumps(place, indent=1), encoding="utf-8")
    (out / "materials.json").write_text(json.dumps(mats, indent=1), encoding="utf-8")
    total = sum(stats.values())
    print(f"[export] {len(stats)} meshes, {total:,} triangles; {len(place['trees'])} trees, {len(place['bikes'])} bikes, "
          f"{len(place['lamps'])} lamps; biggest: {sorted(stats.items(), key=lambda kv: -kv[1])[:4]}", flush=True)
    assert total > 100000 and len(place["trees"]) > 50


if __name__ == "__main__":
    main()
