"""Weapon parts (Rafi 30-11: choose the sight yourself, a silencer as upgrade): the rifle as a bare gun plus its parts,
each a glb in the rifle's own final frame (X forward, Z up, metres, same centre as gear.py's rifle.glb), so in Unreal
every part hangs on the rifle mesh at the identity transform.
  blender -b --factory-startup -P tools/props/attachments.py
  -> assets/props/gear/rifle.glb (bare, iron sights), assets/props/parts/{sight_holo,sight_acog,suppressor}.glb
Prints the sight points (where the eye looks through) for ULabPlayerComponent.
Then: python tools/unreal/run_ue.py gear "Gear" "importeren" --cmd tools/unreal/import_gear.py"""
import importlib.util
import pathlib
import sys

import bpy
from mathutils import Matrix, Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
# gear.py's helpers (texture wiring, the holo sight); imported, it builds nothing itself
spec = importlib.util.spec_from_file_location("gear", ROOT / "tools" / "props" / "gear.py")
gear = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gear)

OUT_GEAR = ROOT / "assets" / "props" / "gear"
OUT_PARTS = ROOT / "assets" / "props" / "parts"
SILENCER = ROOT / "assets" / "fab" / "Silencer_Tactical_Suppressor_Pack_Variant_01_Free_low-poly_3D_model-6ef1f244" / "blender" / "Silencer01.blend"
src, tex, length = gear.GEAR["rifle"]

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(src))
for o in [o for o in bpy.context.scene.objects if o.type != "MESH"]:
    bpy.data.objects.remove(o)
# keep the ACOG as its own part before gear.holo_sight() deletes it
acog = bpy.data.objects["acog"]
acog_copy = acog.copy()
acog_copy.data = acog.data.copy()
bpy.context.scene.collection.objects.link(acog_copy)
acog_copy.name = "part_acog"
holo = gear.holo_sight()
holo.name = "part_holo"
mats = {m for o in bpy.context.scene.objects for m in o.data.materials if m}
gone = lambda i: not i.packed_file and not pathlib.Path(bpy.path.abspath(i.filepath)).exists()   # noqa: E731
for m in mats:
    for n in [n for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image and gone(n.image)]:
        m.node_tree.nodes.remove(n)
for m in mats:
    if not m.name.startswith(("Holosight", "Red Dot")):
        gear.wire(m, gear.textures_for(m.name, tex, False))
base = [o for o in bpy.context.scene.objects if o.type == "MESH" and not o.name.startswith("part_")]

# the final frame exactly as gear.py builds rifle.glb: bounds of rifle + holo (centre, longest axis -> +X, real length)
def world_verts(objs):
    return [o.matrix_world @ v.co for o in objs for v in o.data.vertices]


vs = world_verts(base + [holo])
lo = Vector([min(v[i] for v in vs) for i in range(3)])
hi = Vector([max(v[i] for v in vs) for i in range(3)])
size = hi - lo
axis = max(range(3), key=lambda i: size[i])
rot = {0: Matrix.Identity(4), 1: Matrix.Rotation(-1.5708, 4, "Z"), 2: Matrix.Rotation(1.5708, 4, "Y")}[axis]
s = length / size[axis]
FINAL = Matrix.Scale(s, 4) @ rot @ Matrix.Translation(-(lo + hi) / 2)


def finalize(objs):
    for o in objs:
        o.data = o.data.copy()
        o.data.transform(FINAL @ o.matrix_world)
        o.matrix_world = Matrix.Identity(4)


finalize(base + [holo, acog_copy])


def export(objs, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True)
    print(f"[parts] {path.name}: {sum(len(o.data.polygons) for o in objs)} faces")


def centre(objs, pick=lambda v: True):
    pts = [v.co for o in objs for v in o.data.vertices if pick(v.co)]
    return sum(pts, Vector()) / max(1, len(pts))


# sight points (cm, glb axes): holo = its red dot; ACOG = the middle of the rear lens; iron = top of the front sight post
red = [p.center for p in holo.data.polygons if holo.data.materials[p.material_index].name.startswith("Red Dot")]
print(f"[parts] sight holo: {tuple(round(v * 100, 2) for v in red[0])}")
ax = [v.co for v in acog_copy.data.vertices]
amin_x = min(v.x for v in ax)
rear = [v for v in ax if v.x < amin_x + 0.01]
rc = sum(rear, Vector()) / len(rear)
print(f"[parts] sight acog: {tuple(round(v * 100, 2) for v in rc)}")
bv = [v.co for o in base for v in o.data.vertices]
max_x = max(v.x for v in bv)
front = [v for v in bv if v.x > max_x - 0.30 and v.x < max_x - 0.10]      # front sight post region, 10-30 cm behind the muzzle
post = max(front, key=lambda v: v.z)
print(f"[parts] sight iron (front post top): {tuple(round(v * 100, 2) for v in post)}")
muzzle_pts = [v for v in bv if v.x > max_x - 0.01]
mz = sum(muzzle_pts, Vector()) / len(muzzle_pts)
print(f"[parts] muzzle: {tuple(round(v * 100, 2) for v in mz)}")

# one mesh named "rifle" (Unreal loads /Game/Lab/Gear/rifle/rifle/StaticMeshes/rifle)
bpy.ops.object.select_all(action="DESELECT")
for o in base:
    o.select_set(True)
bpy.context.view_layer.objects.active = base[0]
bpy.ops.object.join()
rifle = bpy.context.view_layer.objects.active
rifle.name = rifle.data.name = "rifle"
export([rifle], OUT_GEAR / "rifle.glb")
export([holo], OUT_PARTS / "sight_holo.glb")
export([acog_copy], OUT_PARTS / "sight_acog.glb")

# suppressor: Silencer01 (no textures in the download: dark parkerised steel), ~18 cm long, onto the muzzle along +X
for o in list(bpy.context.scene.objects):
    bpy.data.objects.remove(o)
with bpy.data.libraries.load(str(SILENCER)) as (data_from, data_to):
    data_to.objects = data_from.objects
sil = [o for o in data_to.objects if o and o.type == "MESH"][0]
bpy.context.scene.collection.objects.link(sil)
sil.data = sil.data.copy()
sil.data.transform(sil.matrix_world)
sil.matrix_world = Matrix.Identity(4)
ys = [v.co.y for v in sil.data.vertices]
y0, y1 = min(ys), max(ys)
k = 0.18 / (y1 - y0)
sil.data.transform(Matrix.Translation(mz + Vector((-0.02, 0, 0))) @ Matrix.Rotation(-1.5708, 4, "Z") @ Matrix.Scale(k, 4)
                   @ Matrix.Translation((0, -y0, 0)))
m = bpy.data.materials.new("Suppressor_steel")
m.use_nodes = True
b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
b.inputs["Base Color"].default_value = (0.03, 0.03, 0.032, 1.0)
b.inputs["Metallic"].default_value = 0.6
b.inputs["Roughness"].default_value = 0.5
sil.data.materials.clear()
sil.data.materials.append(m)
print(f"[parts] suppressor: {round((y1 - y0) * k * 100, 1)} cm long, from x {round((mz.x - 0.02) * 100, 1)} cm")
export([sil], OUT_PARTS / "suppressor.glb")
