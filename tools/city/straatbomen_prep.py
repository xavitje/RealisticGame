"""Stadsaudit 10-12 (Rafi: street trees = iep, linde, esdoorn; the plane is dropped): split the Sketchfab packs in
assets/models/sketchfab/straatboom_<soort>/ into single trees at real size, as assets/models/sketchfab/
straat_<soort>_<n>/straat_<soort>_<n>.glb, so polder2.scan_lib("straat_<soort>") and polder_export.export_proto make
Unreal protos of them like the polder scans (tools/city/proto_reexport.py). LOD0 only, base at the model's own ground.
  blender -b --factory-startup -P tools/city/straatbomen_prep.py
"""
import pathlib
import sys

import bpy
from mathutils import Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCANS = ROOT / "assets" / "models" / "sketchfab"
# soort: (how many trees from the pack, height m of the tallest; the others keep their size relative to it)
SOORTEN = dict(iep=(3, 18.0), linde=(1, 16.0), esdoorn=(3, 14.0))


def bbox(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    return Vector([min(p[i] for p in pts) for i in range(3)]), Vector([max(p[i] for p in pts) for i in range(3)])


def trees(new):
    """Groups of meshes, one per tree, tallest first: a LOD pack by name prefix (LOD0 only), else by footprint."""
    ms = [o for o in new if o.type == "MESH"]
    if any("_LOD0" in o.name for o in ms):
        by = {}
        for o in ms:
            if "_LOD0" in o.name:
                by.setdefault(o.name.split("_LOD")[0], []).append(o)
        groups = list(by.values())
    else:
        groups = []
        for o in ms:
            lo, hi = bbox([o])
            c = (lo + hi) / 2
            g = next((g for g in groups if abs(g[0].x - c.x) < 0.75 * max((hi - lo).x, 1e-3)
                      and abs(g[0].y - c.y) < 0.75 * max((hi - lo).y, 1e-3)), None)
            if g:
                g[1].append(o)
            else:
                groups.append((c, [o]))
        groups = [g[1] for g in groups]
    return sorted(groups, key=lambda g: -(bbox(g)[1].z - bbox(g)[0].z))


for soort, (n, h) in SOORTEN.items():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(SCANS / f"straatboom_{soort}" / f"straatboom_{soort}.glb"))
    bpy.context.view_layer.update()
    groups = trees(list(bpy.data.objects))[:n]
    lo0, hi0 = bbox(groups[0])
    s = h / (hi0.z - (0.0 if lo0.z < 0 else lo0.z))     # roots below z 0 stay in the soil
    for i, g in enumerate(groups, 1):
        bpy.ops.object.select_all(action="DESELECT")
        lo, hi = bbox(g)
        c = (lo + hi) / 2
        ground = 0.0 if lo.z < 0 else lo.z
        for o in g:
            o.select_set(True)
        bpy.context.view_layer.objects.active = g[0]
        name = f"straat_{soort}_{i}"
        root = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(root)
        for o in g:
            mw = o.matrix_world.copy()
            o.parent = root
            o.matrix_world = mw
            o.matrix_world.translation -= Vector((c.x, c.y, ground))
        root.scale = (s, s, s)
        root.select_set(True)
        bpy.context.view_layer.update()
        out = SCANS / name
        out.mkdir(exist_ok=True)
        bpy.ops.export_scene.gltf(filepath=str(out / f"{name}.glb"), use_selection=True, export_format="GLB")
        lo, hi = bbox(g)
        tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in g)
        print(f"[prep] {name}: {hi.z:.1f} m high, crown {max((hi - lo).x, (hi - lo).y):.1f} m, {tris:,} tris",
              flush=True)
        root.select_set(False)
