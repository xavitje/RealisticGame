"""Check render of a saved tile .blend (build_tile.py --save): python tile_view.py -- blend out.png cx,cy,cz tx,ty,tz [lens] [samples]
Camera and target in the plan frame (as shoot_wereld views), so a Blender view can be set next to the Unreal shot."""
import os, sys, math
import bpy
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.open_mainfile(filepath=a[0])
sc = bpy.context.scene
for f in filter(None, os.environ.get("TILE_VIEW_MORE", "").split(",")):    # neighbour tiles in the same view
    with bpy.data.libraries.load(f) as (src, dst):
        dst.objects = src.objects
    for o in dst.objects:
        if o is not None:
            sc.collection.objects.link(o)
cam_loc = Vector([float(v) for v in a[2].split(",")]); tgt = Vector([float(v) for v in a[3].split(",")])
lens = float(a[4]) if len(a) > 4 else 24
cd = bpy.data.cameras.new("C"); cd.lens = lens; cd.clip_end = 3000
co = bpy.data.objects.new("C", cd); sc.collection.objects.link(co); co.location = cam_loc
co.rotation_euler = (tgt - cam_loc).to_track_quat("-Z", "Y").to_euler(); sc.camera = co
w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
nt = w.node_tree; sky = nt.nodes.new("ShaderNodeTexSky")
for k, v in (("sun_elevation", math.radians(32)), ("sun_rotation", math.radians(200))):
    if hasattr(sky, k): setattr(sky, k, v)
nt.links.new(sky.outputs[0], nt.nodes["Background"].inputs[0]); nt.nodes["Background"].inputs[1].default_value = 0.35
if os.environ.get("TILE_VIEW_WATER"):     # the water is a plane per tile in Unreal, not in the tile .blend
    x0, y0, x1, y1, z = map(float, os.environ["TILE_VIEW_WATER"].split(","))
    bpy.ops.mesh.primitive_plane_add(size=1, location=((x0 + x1) / 2, (y0 + y1) / 2, z))
    wp = bpy.context.object; wp.scale = (x1 - x0, y1 - y0, 1)
    wm = bpy.data.materials.new("Water"); wm.use_nodes = True
    bs = wm.node_tree.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = (0.02, 0.035, 0.03, 1); bs.inputs["Roughness"].default_value = 0.04
    wp.data.materials.append(wm)
sd = bpy.data.lights.new("S", "SUN"); sd.energy = 4.0; sd.angle = math.radians(0.6)
so = bpy.data.objects.new("S", sd); sc.collection.objects.link(so); so.rotation_euler = (math.radians(58), 0, math.radians(200 - 180))
# a plain ground far out so the horizon is not empty
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = int(a[5]) if len(a) > 5 else 24
sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = 1280, 720
sc.view_settings.exposure = float(os.environ.get("TILE_VIEW_EXPO", 0))
try: sc.view_settings.look = "AgX - Medium High Contrast"
except Exception: pass
sc.render.filepath = a[1]; bpy.ops.render.render(write_still=True)
