"""Museumkraak: bake the guard shirt's object-space position and normal into its UV layout (for placing patches).

Run: blender -b --factory-startup -P tools/people/bake_shirt_maps.py
In:  assets/people/guard/SM_Shirt_04_man.fbx (tools/people/export_guard_shirt.py)
Out: assets/people/guard/shirt_pos.exr, shirt_nrm.exr (RGB = xyz in metres / unit normal), plus front/side renders.
"""
import pathlib
import sys

import bpy

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "lookdev"))
DIR = ROOT / "assets" / "people" / "guard"
RES = 2048

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(DIR / "shirt.fbx"))
obs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
bpy.context.view_layer.objects.active = obs[0]
for o in obs:
    o.select_set(True)
if len(obs) > 1:
    bpy.ops.object.join()
ob = bpy.context.view_layer.objects.active
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
xs, ys, zs = zip(*[v.co for v in ob.data.vertices])
print("SHIRT bbox x %.3f..%.3f y %.3f..%.3f z %.3f..%.3f verts %d uvs %s" % (
    min(xs), max(xs), min(ys), max(ys), min(zs), max(zs), len(xs), [u.name for u in ob.data.uv_layers]))
ob.data.uv_layers.active_index = 0

sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.samples = 1
sc.cycles.device = "CPU"
for name, attr in (("pos", "Position"), ("nrm", "Normal")):
    img = bpy.data.images.new(f"shirt_{name}", RES, RES, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    geo, em, out, tex = (nt.nodes.new(t) for t in ("ShaderNodeNewGeometry", "ShaderNodeEmission",
                                                    "ShaderNodeOutputMaterial", "ShaderNodeTexImage"))
    nt.links.new(geo.outputs[attr], em.inputs["Color"])
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    tex.image = img
    nt.nodes.active = tex
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    sc.render.bake.margin = 8
    bpy.ops.object.bake(type="EMIT")
    img.filepath_raw = str(DIR / f"shirt_{name}.exr")
    img.file_format = "OPEN_EXR"
    img.save()
    print("SHIRT baked", img.filepath_raw)
