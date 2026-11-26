"""Niveau 3: age the niveau 1 crate with the generic aging system (tools/aging/age.py).

Run:  blender -b --factory-startup -P tools/aging/age_crate.py -- --state nieuw|gebruikt|oud --in X.blend --out Y.blend
The input is a crate from tools/props/build_crate.py (use --chips per state for the geometric wear).
Adds: aging layer on every material, rust streaks below nails, a paper label (fake brand) on the front.
"""
import argparse
import pathlib
import random
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import age  # noqa: E402

STATES = {"nieuw": 0.0, "gebruikt": 0.5, "oud": 1.0}

argv = sys.argv[sys.argv.index("--") + 1:]
ap = argparse.ArgumentParser()
ap.add_argument("--state", choices=STATES, required=True)
ap.add_argument("--in", dest="src", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--seed", type=int, default=11)
a = ap.parse_args(argv)
bpy.ops.wm.open_mainfile(filepath=str(pathlib.Path(a.src).resolve()))
t = STATES[a.state]
rng = random.Random(a.seed)
root = bpy.data.objects["Crate"]
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
nails = [o for o in meshes if o.name.startswith("Nail_")]
boards = [o for o in meshes if o not in nails]

# freeze the boards: their waviness (Displace) samples GLOBAL coordinates, so moving the crate would reshape the
# boards under the decals (found in a test: a hole in the label). Decals need the final geometry.
dg = bpy.context.evaluated_depsgraph_get()
for o in boards:
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    o.modifiers.clear()
    o.data = me
mats = age.age_objects(meshes, t)
streaks = age.rust_streaks(nails, boards, t, rng, parent=root)
front = bpy.data.objects["Long_F1"]   # middle slat of the long front side
c = sum((front.matrix_world @ Vector(v) for v in front.bound_box), Vector()) / 8
lab = age.label(boards, (c.x - 0.09, c.y - 0.02, c.z), (0, -1, 0), (0, 0, 1), (0.12, 0.08), t, parent=root)
assert lab is not None and len(lab.data.polygons) > 300, "label did not land on the front slat"
print(f"[age] {a.state}: {len(mats)} materials aged, {len(streaks)} rust streaks, label {len(lab.data.polygons)} faces")
out = pathlib.Path(a.out).resolve()
out.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.file.make_paths_relative()
bpy.ops.wm.save_as_mainfile(filepath=str(out), relative_remap=True)
