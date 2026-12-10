"""Curtains and blinds for M_Interior (Rafi 10-12): a second, flat layer just behind the window glass, drawn over the
room image. Rendered in Blender as RGBA (alpha = how much of the room it hides), seen square-on from the street,
orthographic over a 1 x 1 window frame (the window's 0-1 UV stretches over it).

Cells (atlas 4 x 2, gordijnen.png): 0 none, 1 vitrage half (cafe net), 2 vitrage full, 3 side drapes open,
4 drapes nearly closed, 5 roller blind half down, 6 venetian blind (lamellen) down, 7 venetian blind half.
Run: blender -b --factory-startup -P tools/room/curtain_atlas.py
"""
import math
import pathlib

import bpy

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "renders" / "stad" / "audit2" / "interieur"
RES = 512


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type == "OPTIX"
    sc.cycles.device = "GPU"
    sc.cycles.samples = 64
    sc.render.film_transparent = True
    sc.render.resolution_x = sc.render.resolution_y = RES
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.0
    cam = bpy.data.cameras.new("cam")
    cam.type, cam.ortho_scale = "ORTHO", 1.0
    o = bpy.data.objects.new("cam", cam)
    o.location, o.rotation_euler = (0.5, -2.0, 0.5), (math.radians(90), 0, 0)
    sc.collection.objects.link(o)
    sc.camera = o
    for x, e in ((-1.0, 3.0), (2.0, 1.5)):       # soft daylight from the street side, a little from the side
        L = bpy.data.lights.new("l", "AREA")
        L.size, L.energy = 3.0, 18 * e
        lo = bpy.data.objects.new("l", L)
        lo.location, lo.rotation_euler = (x, -3.0, 1.2), (math.radians(80), 0, math.atan2(x - 0.5, 3.0))
        sc.collection.objects.link(lo)
    return sc


def cloth(name, rgb, alpha, rough=0.9):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Alpha"].default_value = alpha
    if alpha < 1:      # net curtain: a fine weave, holes in the alpha
        wave = nt.nodes.new("ShaderNodeTexWave")
        wave.inputs["Scale"].default_value = 180
        mix = nt.nodes.new("ShaderNodeMath")
        mix.operation = "MULTIPLY"
        mix.inputs[1].default_value = alpha * 1.6
        nt.links.new(wave.outputs["Fac"], mix.inputs[0])
        nt.links.new(mix.outputs[0], b.inputs["Alpha"])
    return m


def folded(name, x0, x1, z0, z1, folds, depth, mat, y=0.0):
    """A hanging curtain: a sheet with vertical folds (sine across x), gathered a little at the top."""
    nx, nz = max(8, int((x1 - x0) * 120)), 24
    verts, faces = [], []
    for j in range(nz + 1):
        z = z0 + (z1 - z0) * j / nz
        for i in range(nx + 1):
            x = x0 + (x1 - x0) * i / nx
            verts.append((x, y + depth * math.sin(i / nx * folds * 2 * math.pi), z))
    for j in range(nz):
        for i in range(nx):
            a = j * (nx + 1) + i
            faces.append((a, a + 1, a + nx + 2, a + nx + 1))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    o = bpy.data.objects.new(name, me)
    o.data.materials.append(mat)
    bpy.context.scene.collection.objects.link(o)
    return o


def slats(name, z0, z1, mat, tilt=20, pitch=0.025):
    """Venetian blind: 25 mm aluminium slats from z1 down to z0, tilted."""
    z = z1
    k = 0
    while z > z0:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0.5, 0.05, z))
        s = bpy.context.object
        s.scale = (1.0, 0.025, 0.0012)
        s.rotation_euler.x = math.radians(tilt)
        s.data.materials.append(mat)
        z -= pitch
        k += 1
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.5, 0.05, z1 + 0.015))
    bpy.context.object.scale = (1.0, 0.04, 0.03)
    bpy.context.object.data.materials.append(mat)


def cell(i):
    sc = reset()
    white, cream = (0.92, 0.91, 0.88), (0.85, 0.80, 0.70)
    drape = [(0.45, 0.12, 0.10), (0.20, 0.25, 0.32), (0.62, 0.55, 0.42), (0.30, 0.36, 0.28)][i % 4]
    if i == 1:
        folded("vitrage", 0.0, 1.0, 0.0, 0.5, 9, 0.012, cloth("net", white, 0.4))
        bpy.ops.mesh.primitive_cylinder_add(radius=0.006, depth=1.0, location=(0.5, 0.0, 0.51), rotation=(0, math.radians(90), 0))
    elif i == 2:
        folded("vitrage", 0.0, 1.0, 0.0, 1.0, 12, 0.015, cloth("net", cream, 0.38))
    elif i in (3, 4):
        w = 0.22 if i == 3 else 0.46
        for a, b in ((0.0, w), (1.0 - w, 1.0)):
            folded("gordijn", a, b, 0.0, 1.0, max(2, int(w * 12)), 0.02, cloth("drape", drape, 1.0))
        if i == 3:
            folded("vitrage", w - 0.02, 1.0 - w + 0.02, 0.0, 1.0, 8, 0.01, cloth("net", white, 0.45), y=0.04)
    elif i == 5:
        bpy.ops.mesh.primitive_plane_add(size=1, location=(0.5, 0.03, 0.75), rotation=(math.radians(90), 0, 0))
        p = bpy.context.object
        p.scale = (1.0, 0.5, 1.0)
        p.data.materials.append(cloth("rol", (0.86, 0.84, 0.78), 1.0, 0.8))
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0.5, 0.02, 0.505))
        bpy.context.object.scale = (1.0, 0.02, 0.012)
        bpy.context.object.data.materials.append(cloth("roll", (0.7, 0.7, 0.7), 1.0, 0.4))
    elif i in (6, 7):
        m = bpy.data.materials.new("alu")
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (0.78, 0.79, 0.80, 1)
        b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = 0.6, 0.35
        slats("lamel", 0.0 if i == 6 else 0.45, 0.98, m, tilt=35 if i == 6 else 10)
    out = OUT / "gordijnen" / f"gordijn_{i}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)
    print(f"[gordijn] {i} -> {out.name}", flush=True)


for i in range(8):
    cell(i)
