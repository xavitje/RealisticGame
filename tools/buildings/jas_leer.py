"""The leather jacket of "Clothes" by Naira (@naira001, Sketchfab, CC BY 4.0, assets/props_ext/kleren/kleren.glb) on
its own, without the hanger, in metres, as assets/props_ext/jas_leer/jas_leer.glb (stap 21: an alternative to the
ragged jacket scan for the basis kapstok). Run: blender -b --factory-startup -P tools/buildings/jas_leer.py"""
import pathlib
import bpy

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / "assets" / "props_ext" / "kleren" / "kleren.glb"
OUT = ROOT / "assets" / "props_ext" / "jas_leer" / "jas_leer.glb"
KEEP = {"Object_3", "Object_4", "Object_5"}          # zipper/buckles + the two coat shells (listed 14-12)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(SRC))
for o in list(bpy.data.objects):
    if o.type == "MESH" and o.name not in KEEP:
        bpy.data.objects.remove(o)
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
assert len(meshes) == 3, [o.name for o in meshes]
for o in meshes:
    o.data.transform(o.matrix_world)
    o.parent = None
    o.matrix_world.identity()
    o.data.transform(__import__("mathutils").Matrix.Scale(0.01, 4))   # the source is in cm
for o in list(bpy.data.objects):
    if o.type != "MESH":
        bpy.data.objects.remove(o)
OUT.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.export_scene.gltf(filepath=str(OUT), export_format="GLB")
print("[jas_leer] wrote", OUT, sum(len(o.data.polygons) for o in meshes), "faces", flush=True)
