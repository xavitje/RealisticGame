"""Read only, no Unreal: every face near the ground of the tile FBX files (old tile and new ground), for tools/city/gazon_scan.py.
  blender -b --factory-startup -P tools/city/tegel_fbx.py -- out.json <stad2 dir> <stad2_grond dir> [key ...]
  out: {tile: {"oud"|"nieuw": {slot: [[-1, x, y, z, x, y, z, x, y, z], ...]}}} in cm, Unreal axes, corners between -3 and 30 cm, standing faces too"""
import json
import pathlib
import sys

import bpy

out, old, new, *keys = sys.argv[sys.argv.index("--") + 1:]
old, new = pathlib.Path(old), pathlib.Path(new)
keys = keys or sorted(p.stem[5:-6] for p in new.glob("tile_*_grond.fbx"))


def low(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path))
    res = {}
    for o in bpy.data.objects:
        if o.type != "MESH":
            continue
        me = o.data
        me.calc_loop_triangles()
        P = [o.matrix_world @ v.co for v in me.vertices]
        for t in me.loop_triangles:
            p = [P[i] for i in t.vertices]
            if min(v.z for v in p) < -0.03 or max(v.z for v in p) > 0.30 or (p[1] - p[0]).cross(p[2] - p[0]).length < 2e-3:
                continue
            slot = me.materials[t.material_index].name.split(".")[0] if me.materials else "-"
            res.setdefault(slot, []).append([-1] + [round(c, 1) for v in p for c in (v.x * 100, -v.y * 100, v.z * 100)])
    return res


res = {}
for n, k in enumerate(keys):
    res[k] = {w: low(p) for w, p in (("oud", old / f"tile_{k}.fbx"), ("nieuw", new / f"tile_{k}_grond.fbx")) if p.exists()}
    print("[fbx]", n + 1, len(keys), k, flush=True)
pathlib.Path(out).write_text(json.dumps(res))
