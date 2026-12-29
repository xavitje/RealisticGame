"""Measure each tree scan's root plate height (stadsaudit 10-12: rode eik roots on top of the klinkers): slice the bark
(faces whose material is not a leaf card) every 10 cm from the base up; per slice the 90th-percentile distance of its
vertices from the slice's median xy is the trunk radius there. The trunk radius r_t is the median over 2-3 m; the
root plate ends at the lowest slice above the widest one whose radius is within 1.25 r_t. Prints a json {scan: sink m} for polder2.SINK.
  blender -b --factory-startup -P tools/city/tree_rootplate.py -- rode_eik_1 rode_eik_2 rode_eik_3
"""
import json
import pathlib
import statistics
import sys

import bpy

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "city"))
import polder2  # noqa: E402

LEAF = ("leaf", "blad", "foliage", "twig", "card")


def radius_profile(coll):
    pts = []
    for o in coll.all_objects:
        if o.type != "MESH":
            continue
        mw, me = o.matrix_world, o.data
        bark = {i for i, m in enumerate(me.materials) if m and not any(w in m.name.lower() for w in LEAF)}
        for p in me.polygons:
            if p.material_index in bark:
                for vi in p.vertices:
                    pts.append(mw @ me.vertices[vi].co)
    z0 = min(v.z for v in pts)
    prof = []
    for k in range(40):                         # 0 - 4 m
        sl = [v for v in pts if z0 + k * 0.1 <= v.z < z0 + (k + 1) * 0.1]
        if len(sl) < 8:
            prof.append(None)
            continue
        cx, cy = statistics.median(v.x for v in sl), statistics.median(v.y for v in sl)
        d = sorted(((v.x - cx) ** 2 + (v.y - cy) ** 2) ** 0.5 for v in sl)
        prof.append(d[int(len(d) * 0.9)])
    return prof


out = {}
for scan in sys.argv[sys.argv.index("--") + 1:]:
    polder2.scan_lib(scan.rsplit("_", 1)[0])
    prof = radius_profile(bpy.data.collections[f"S_{scan}"])
    trunk = statistics.median([r for r in prof[20:30] if r]) if any(prof[20:30]) else None
    top = max(range(20), key=lambda k: prof[k] or 0)      # the flare's widest slice; the roots taper below it
    end = next((k * 0.1 for k, r in enumerate(prof) if k > top and r and trunk and r <= 1.25 * trunk), None)
    out[scan] = dict(sink=round(end, 2) if end is not None else None, trunk_r=round(trunk, 3) if trunk else None,
                     base_r=round(prof[0], 2) if prof[0] else None,
                     profile=[round(r, 2) if r else None for r in prof[:25]])
print("[rootplate] " + json.dumps(out), flush=True)
