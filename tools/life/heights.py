"""Niveau 8 (leven): a height map of everything you can stand on in the district (street, quay, bridge decks).

Unreal line traces only hit the water planes (the Nanite tiles do not answer queries in the editor), so the people
and cars ended up 1 m in the ground. This casts rays straight down on a 0.5 m grid through the exported tile meshes
(unreal/export/<area>/tile_*.fbx), starting 3 m up so tree crowns are not counted. Misses (water) are NaN.
Writes assets/life/<area>/heights.npy + heights.json (origin, step, shape).

  blender -b --factory-startup -P tools/life/heights.py
"""
import json
import pathlib

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = pathlib.Path(__file__).resolve().parents[2]
AREA = "grachtengordel_oost"
EXP = ROOT / "unreal" / "export" / AREA
OUT = ROOT / "assets" / "life" / AREA
STEP, TOP, DEPTH = 0.5, 3.0, 5.0

infos = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(EXP.glob("tile_*.json"))]
x0 = min(i["bounds"][0] for i in infos)
y0 = min(i["bounds"][1] for i in infos)
x1 = max(i["bounds"][2] for i in infos)
y1 = max(i["bounds"][3] for i in infos)
nx, ny = int(round((x1 - x0) / STEP)), int(round((y1 - y0) / STEP))
H = np.full((ny, nx), np.nan, dtype=np.float32)
down = Vector((0, 0, -1))
for k, info in enumerate(infos):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(EXP / f"tile_{info['tile']}.fbx"))
    bm = bmesh.new()
    dg = bpy.context.evaluated_depsgraph_get()
    for o in bpy.context.scene.objects:
        if o.type == "MESH":
            me = o.evaluated_get(dg).to_mesh()
            me.transform(o.matrix_world)
            bm.from_mesh(me)
            o.evaluated_get(dg).to_mesh_clear()
    tree = BVHTree.FromBMesh(bm)
    bx0, by0, bx1, by1 = info["bounds"]
    hits = 0
    for j in range(int(round((by0 - y0) / STEP)), int(round((by1 - y0) / STEP))):
        y = y0 + (j + 0.5) * STEP
        for i in range(int(round((bx0 - x0) / STEP)), int(round((bx1 - x0) / STEP))):
            x = x0 + (i + 0.5) * STEP
            loc, _, _, _ = tree.ray_cast(Vector((x, y, TOP)), down, TOP + DEPTH)
            if loc is not None and loc.z > -0.9:      # below that is the canal bed or water: not walkable
                H[j, i] = loc.z
                hits += 1
    bm.free()
    print(f"[heights] {k + 1}/{len(infos)} tile {info['tile']}: {hits} hits", flush=True)
OUT.mkdir(parents=True, exist_ok=True)
np.save(OUT / "heights.npy", H)
(OUT / "heights.json").write_text(json.dumps(dict(x0=x0, y0=y0, step=STEP, shape=[ny, nx], top=TOP)))
print(f"[heights] done: {np.isfinite(H).sum()} of {H.size} cells")
