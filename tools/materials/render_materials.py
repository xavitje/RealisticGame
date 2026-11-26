"""Niveau 2: render every material preset on a 2x2 m test plane inside a saved lookdev scene.

Run (after build_lookdev_scene.py --hdri H --cam hero --out DIR):
  blender -b --factory-startup -P tools/materials/render_materials.py -- DIR [--presets a,b] [--knobs]
          [--samples N] [--res WxH]
Writes DIR/<preset>_<cam>.png for cams dichtbij (50 mm, ~0.55 m), hero (fixed lookdev camera) and veraf (50 mm, ~9 m).
--knobs also renders the close camera once per knob (basis, kleur, slijtage, vuil, nat) -> DIR/<preset>_knob_<k>.png.
The plane is a wall (x -1..1, y 0.55, z 0..2), a floor (x -1..1, y -0.7..1.3) or a 40 degree roof behind the props.
"""
import argparse
import math
import pathlib
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import matlib  # noqa: E402

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "lookdev"))
from cycles_gpu import use_gpu  # noqa: E402

GRID = 800          # 2 m / 800 = 2.5 mm quads, enough for true displacement up close
WALL_Y = 0.55
ROOF_PITCH = 40.0
ROOF_EDGE = (0.45, 0.02)  # (y, z) of the lower roof edge
N_ROOF = Vector((0.0, -math.sin(math.radians(ROOF_PITCH)), math.cos(math.radians(ROOF_PITCH))))
# camera = (location, target, focal mm), per orientation
CAMS = {
    "wall":  {"dichtbij": ((0.53, WALL_Y - 0.52, 1.37), (0.35, WALL_Y, 1.25), 50.0),
              "veraf": ((0.0, -9.5, 2.0), (0.0, 0.4, 0.9), 50.0)},
    "floor": {"dichtbij": ((0.50, -0.80, 0.42), (0.45, -0.40, 0.0), 50.0),
              "veraf": ((0.0, -8.0, 3.5), (0.0, 0.3, 0.0), 50.0)},
}
_rt = Vector((0.3, ROOF_EDGE[0] + 0.6 * math.cos(math.radians(ROOF_PITCH)),
              ROOF_EDGE[1] + 0.6 * math.sin(math.radians(ROOF_PITCH))))
# glass: close camera slightly below the target, so the pane reflects sky instead of the grey ground
# (aimed at the bottom-right corner: frame, dust along the lower edge and sky reflection in one view)
CAMS["glass"] = {"dichtbij": ((1.12, WALL_Y - 0.55, 0.30), (0.80, WALL_Y, 0.30), 50.0), "veraf": CAMS["wall"]["veraf"]}
CAMS["roof"] = {"dichtbij": (tuple(_rt + N_ROOF * 0.55 + Vector((0.12, 0, 0))), tuple(_rt), 50.0),
                "veraf": CAMS["wall"]["veraf"]}
# tiling test: 10 m wide plane (1 cm grid), wide camera. Floors 10 x 10 m, the wall 10 x 5 m.
GROOT = ["baksteen", "stoeptegels", "klinkers", "asfalt"]
GROOT_CAMS = {"floor": ((0.0, -9.0, 4.5), (0.0, 4.0, 0.0), 35.0), "wall": ((0.0, -13.0, 2.2), (0.0, WALL_Y, 2.2), 35.0)}
KLEUR = {"stucwerk": (0.55, 0.62, 0.70), "glas": (0.80, 0.90, 1.00), "hout": (0.50, 0.10, 0.08),
         "metaal": (0.50, 0.10, 0.08)}
KLEUR_DEFAULT = (1.20, 0.90, 0.65)   # tint: warmer / more orange than the scan


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--presets", default="all")
    ap.add_argument("--knobs", action="store_true")
    ap.add_argument("--groot", action="store_true", help="also a 10 m plane per GROOT preset, seen from far (tiling test)")
    ap.add_argument("--samples", type=int, default=None)
    ap.add_argument("--res", default=None)
    return ap.parse_args(argv)


def plane(name, mat, w=2.0, h=2.0, grid=GRID):
    """w x h meter grid in local XY, UVs in meters (matlib convention)."""
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=grid, y_subdivisions=round(grid * h / w), size=1.0, calc_uvs=True)
    o = bpy.context.active_object
    o.name = name
    me = o.data
    me.transform(Matrix.Diagonal((w, h, 1.0, 1.0)))
    uv = np.empty(len(me.uv_layers[0].data) * 2, dtype=np.float32)
    me.uv_layers[0].data.foreach_get("uv", uv)
    me.uv_layers[0].data.foreach_set("uv", (uv.reshape(-1, 2) * (w, h)).ravel())
    me.uv_layers[0].name = "UVMap"
    me.materials.append(mat)
    me.shade_smooth()
    return o


def simple_mat(name, albedo, rough):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    if hasattr(m, "use_nodes"):
        m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*albedo, 1)
    b.inputs["Roughness"].default_value = rough
    return m


def box(name, size, loc, mat, uv_m=False):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    o = bpy.context.active_object
    o.name, o.scale = name, size
    o.data.materials.append(mat)
    if uv_m:  # box-mapped UVs in meters, grain (texture v) along the longest side, for matlib materials
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        me, longest = o.data, max(range(3), key=lambda i: size[i])
        uvl = me.uv_layers[0] if me.uv_layers else me.uv_layers.new()
        uvl.name = "UVMap"
        for poly in me.polygons:
            dom = max(range(3), key=lambda i: abs(poly.normal[i]))
            a, b = [i for i in range(3) if i != dom]
            if a == longest:
                a, b = b, a
            for li in poly.loop_indices:
                co = me.vertices[me.loops[li].vertex_index].co
                uvl.data[li].uv = (co[a] + 5.0, co[b] + 5.0)
    return o


def place(preset, mat):
    orient = matlib.ORIENT[mat.name]
    o = plane(f"TEST_{preset}", mat)
    objs = [o]
    if orient == "floor":
        o.location = (0.0, 0.3, 0.003)
    elif orient == "wall":
        o.rotation_euler = (math.radians(90), 0, 0)
        o.location = (0.0, WALL_Y, 1.0)
    else:
        a = math.radians(ROOF_PITCH)
        o.rotation_euler = (a, 0, 0)
        o.location = (0.0, ROOF_EDGE[0] + math.cos(a), ROOF_EDGE[1] + math.sin(a))
    if mat.name == "glas":
        # unlit room behind the window: dark walls and one light block, so transmission and reflection both read
        dark = simple_mat("room_dark", (0.06, 0.06, 0.06), 0.9)
        for nm, size, loc in [("room_back", (2.1, 0.02, 2.05), (0, 1.62, 1.02)),
                              ("room_left", (0.02, 1.05, 2.05), (-1.05, 1.1, 1.02)),
                              ("room_right", (0.02, 1.05, 2.05), (1.05, 1.1, 1.02)),
                              ("room_top", (2.1, 1.05, 0.02), (0, 1.1, 2.04)),
                              ("room_floor", (2.1, 1.05, 0.02), (0, 1.1, 0.01))]:
            objs.append(box(nm, size, loc, dark))
        objs.append(box("room_block", (0.5, 0.3, 0.8), (0.45, 1.3, 0.42), simple_mat("room_block", (0.45,) * 3, 0.7)))
        # window frame: 8 x 7 cm, reusing the library's painted-wood preset (the same material as hout_geverfd)
        frame = matlib.apply_preset("hout_geverfd")
        for nm, size, loc in [("frame_left", (0.08, 0.07, 2.08), (-1.0, WALL_Y, 1.0)),
                              ("frame_right", (0.08, 0.07, 2.08), (1.0, WALL_Y, 1.0)),
                              ("frame_top", (2.08, 0.07, 0.08), (0.0, WALL_Y, 2.0)),
                              ("frame_bottom", (2.08, 0.07, 0.08), (0.0, WALL_Y, 0.04))]:
            objs.append(box(nm, size, loc, frame, uv_m=True))
    return orient, objs


def camera(name, loc, target, focal):
    cd = bpy.data.cameras.new(name)
    cd.sensor_width, cd.lens, cd.clip_start = 36.0, focal, 0.02
    o = bpy.data.objects.new(name, cd)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return o


def render(scene, cam, path, res=None):
    scene.camera = cam
    saved = scene.render.resolution_x, scene.render.resolution_y
    if res:
        scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.filepath = str(path)
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    scene.render.resolution_x, scene.render.resolution_y = saved
    print(f"[mat] {path.name} {time.time() - t0:.1f}s", flush=True)
    return round(time.time() - t0, 1)


def main():
    a = parse()
    d = pathlib.Path(a.dir).resolve()
    bpy.ops.wm.open_mainfile(filepath=str(d / "scene.blend"))
    scene = bpy.context.scene
    use_gpu(scene, "mat")
    if a.samples:
        scene.cycles.samples = a.samples
    if a.res:
        scene.render.resolution_x, scene.render.resolution_y = (int(v) for v in a.res.split("x"))
    hero = bpy.data.objects["hero"]
    presets = list(matlib.PRESETS) if a.presets == "all" else a.presets.split(",")
    times = {}
    for preset in presets:
        mat = matlib.apply_preset(preset)
        orient, objs = place(preset, mat)
        cams = {k: camera(f"{preset}_{k}", *v) for k, v in CAMS["glass" if mat.name == "glas" else orient].items()}
        cams["hero"] = hero
        for k in ("dichtbij", "hero", "veraf"):
            times[f"{preset}_{k}"] = render(scene, cams[k], d / f"{preset}_{k}.png")
        if a.knobs:
            base = matlib.get_knobs(mat)
            col = KLEUR.get(mat.name, KLEUR_DEFAULT)
            variants = {"basis": {}, "kleur": {"color": col}, "slijtage": {"wear": 1.0}, "vuil": {"dirt": 1.0},
                        "nat": {"wet": 1.0}}
            if "paint" in base and base["paint"] == 0.0:
                variants["kleur"] = {"color": col, "paint": 1.0}  # bare wood: the colour knob is the paint colour
            for vname, ks in variants.items():
                matlib.set_knobs(mat, **{**base, **ks})
                render(scene, cams["dichtbij"], d / f"{preset}_knob_{vname}.png", res=(960, 540))
            matlib.set_knobs(mat, **base)
        for o in objs + [c for k, c in cams.items() if k != "hero"]:
            bpy.data.objects.remove(o, do_unlink=True)
        if a.groot and preset in GROOT:
            big = plane(f"GROOT_{preset}", mat, 10.0, 10.0 if orient == "floor" else 5.0, grid=1000)
            if orient == "floor":
                big.location = (0.0, 4.3, 0.003)
            else:
                big.rotation_euler = (math.radians(90), 0, 0)
                big.location = (0.0, WALL_Y, 2.5)
            cam = camera(f"{preset}_groot", *GROOT_CAMS[orient])
            times[f"{preset}_groot"] = render(scene, cam, d / f"{preset}_groot.png")
            for o in (big, cam):
                bpy.data.objects.remove(o, do_unlink=True)
    (d / "materials_times.txt").write_text("\n".join(f"{k} {v}" for k, v in times.items()), encoding="utf-8")


if __name__ == "__main__":
    main()
