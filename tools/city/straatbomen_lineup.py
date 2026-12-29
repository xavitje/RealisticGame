"""Stadsaudit 10-12: lineup of the 4 downloaded street-tree candidates (assets/models/sketchfab/straatboom_<naam>/, CC BY)
next to a 1.8 m measuring pole (red/white 0.3 m bands; there is no human model on this PC for Blender), for Rafi's
review before anything goes to Unreal. One tree per pack (iep, esdoorn: the tallest LOD0 tree), each scaled to a
typical Dutch street-tree height, base at the model's own ground (z 0, or its lowest point if that is above 0).
  blender -b --factory-startup -P tools/city/straatbomen_lineup.py -- [--samples 96] [--res 1920x1080]
Writes renders/stad/audit2/straatbomen/lineup_<view>.jpg and prints [lineup] json (height, crown width, clear trunk).
"""
import argparse
import json
import math
import pathlib
import sys

import bpy
from mathutils import Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCANS = ROOT / "assets" / "models" / "sketchfab"
OUT = ROOT / "renders" / "stad" / "audit2" / "straatbomen"
HDRI = next((ROOT / "assets" / "hdri").glob("*.exr"), None) or next((ROOT / "assets" / "hdri").glob("*.hdr"), None)
# naam: target height m (typical mature street tree in a Dutch city)
TREES = dict(iep=18.0, linde=16.0, esdoorn=14.0, plataan=20.0)
LEAF = ("foliage", "leaf", "branch", "cluster", "billboard")

a = argparse.ArgumentParser()
a.add_argument("--samples", type=int, default=96)
a.add_argument("--res", default="1920x1080")
args = a.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])


def bbox(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    return Vector([min(p[i] for p in pts) for i in range(3)]), Vector([max(p[i] for p in pts) for i in range(3)])


def one_tree(new):
    """The meshes of one tree: a pack is grouped by overlapping footprints, LOD0 only, the tallest group wins."""
    ms = [o for o in new if o.type == "MESH" and "LOD1" not in o.name and "LOD2" not in o.name and "LOD3" not in o.name
          and "Billboard" not in o.name]
    if any("_LOD0" in o.name for o in ms):         # a LOD pack: one tree = one name prefix (Acer_large_1_LOD0_...)
        by = {}
        for o in (o for o in ms if "_LOD0" in o.name):     # not the pack's checker backdrop
            by.setdefault(o.name.split("_LOD")[0], []).append(o)
        return max(by.values(), key=lambda g: bbox(g)[1].z - bbox(g)[0].z)
    groups = []
    for o in ms:
        lo, hi = bbox([o])
        c = (lo + hi) / 2
        g = next((g for g in groups if abs(g["c"].x - c.x) < 3 * max(1.0, (hi - lo).x * 0.25)
                  and abs(g["c"].y - c.y) < 3 * max(1.0, (hi - lo).y * 0.25)), None)
        if g is None:
            groups.append(dict(c=c, objs=[o]))
        else:
            g["objs"].append(o)
    return max(groups, key=lambda g: bbox(g["objs"])[1].z - bbox(g["objs"])[0].z)["objs"]


def load(naam, x):
    glb = SCANS / f"straatboom_{naam}" / f"straatboom_{naam}.glb"
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(glb))
    new = [o for o in bpy.data.objects if o not in before]
    keep = one_tree(new)
    for o in new:
        if o.type == "MESH" and o not in keep:
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.context.view_layer.update()
    keep = [o for o in keep if o.name in bpy.data.objects]
    lo, hi = bbox(keep)
    ground = max(lo.z, 0.0) if lo.z < 0 else lo.z          # roots below z 0 stay in the soil
    s = TREES[naam] / (hi.z - ground)
    root = bpy.data.objects.new(f"T_{naam}", None)
    bpy.context.scene.collection.objects.link(root)
    for o in keep:
        mw = o.matrix_world.copy()
        o.parent = root
        o.matrix_world = mw
    c = (lo + hi) / 2
    root.location = (0, 0, 0)
    for o in keep:
        o.matrix_world.translation -= Vector((c.x, c.y, ground))
    root.scale = (s, s, s)
    root.location = (x, 0, 0)
    bpy.context.view_layer.update()
    lo, hi = bbox(keep)
    bark = [o for o in keep if not any(w in "".join(m.name.lower() for m in o.data.materials if m) for w in LEAF)]
    leaves = [o for o in keep if o not in bark]
    clear = bbox(leaves)[0].z if leaves else 0.0
    tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in keep)
    return dict(height_m=round(hi.z, 2), crown_m=round(max((hi - lo).x, (hi - lo).y), 2),
                clear_trunk_m=round(clear, 2), triangles=tris, scale=round(s, 4)), hi.z


def pole(x):
    """1.8 m pole, 4 cm thick, red/white bands of 0.3 m."""
    for i in range(6):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.04, depth=0.3, location=(x, -3, 0.15 + 0.3 * i))
        o = bpy.context.object
        m = bpy.data.materials.new(f"pole{i % 2}")
        m.diffuse_color = (0.8, 0.05, 0.03, 1) if i % 2 == 0 else (0.9, 0.9, 0.9, 1)
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = m.diffuse_color
        o.data.materials.append(m)


bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
info, xs, top = {}, {}, 0.0
for i, naam in enumerate(TREES):
    xs[naam] = i * 16.0
    info[naam], h = load(naam, xs[naam])
    top = max(top, h)
    pole(xs[naam] + 3.5)
bpy.ops.mesh.primitive_plane_add(size=200, location=(24, 0, 0))
g = bpy.context.object
gm = bpy.data.materials.new("grond")
gm.use_nodes = True
gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.18, 0.17, 0.15, 1)
gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
g.data.materials.append(gm)

w = bpy.data.worlds.new("w")
sc.world = w
w.use_nodes = True
nt = w.node_tree
if HDRI:
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(str(HDRI))
    nt.links.new(env.outputs["Color"], nt.nodes["Background"].inputs["Color"])
sun = bpy.data.objects.new("zon", bpy.data.lights.new("zon", "SUN"))
sun.data.energy = 3.0
sun.rotation_euler = (math.radians(50), 0, math.radians(30))
sc.collection.objects.link(sun)

rx, ry = (int(v) for v in args.res.split("x"))
sc.render.engine = "CYCLES"
sc.cycles.samples = args.samples
sc.render.resolution_x, sc.render.resolution_y = rx, ry
sc.render.image_settings.file_format = "JPEG"
sc.render.image_settings.quality = 90
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "OPTIX"
prefs.get_devices()
for d in prefs.devices:
    d.use = d.type == "OPTIX"
sc.cycles.device = "GPU"
sc.view_settings.view_transform = "AgX"

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam)
sc.camera = cam
mid = (xs["iep"] + xs["plataan"]) / 2
OUT.mkdir(parents=True, exist_ok=True)
views = dict(
    overzicht=((mid, -70, 9), (mid, 0, 9), 35),
    **{f"boom_{n}": ((x + 1.5, -30, 5.0), (x + 1.0, 0, 8.5), 35) for n, x in xs.items()},
    **{f"stam_{n}": ((x + 3.0, -11, 1.6), (x + 1.6, 0, 2.0), 35) for n, x in xs.items()},
)
for name, (loc, at, lens) in views.items():
    cam.location = loc
    cam.data.lens = lens
    cam.rotation_euler = (Vector(at) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = str(OUT / f"lineup_{name}.jpg")
    bpy.ops.render.render(write_still=True)
print("[lineup] " + json.dumps(info), flush=True)
