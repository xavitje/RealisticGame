"""Rafi 26-12 ("te kaal en te wit"): the food photos on the packs and posters of the supermarket. Cut-out renders (no
background) of the Poly Haven food models and of heaps made here (crisps, pasta, coffee beans, cheese, cereal, chocolate).

  blender -b --factory-startup -P tools/props/winkel_foto.py -- [names]      -> assets/props/winkel_art/foto_<name>.png
"""
import math
import pathlib
import random
import sys

import bpy
from mathutils import Matrix, Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
EXT, OUT = ROOT / "assets" / "props_ext", ROOT / "assets" / "props" / "winkel_art"
# name: (model, part or None, how many, metres between them)
SCANS = {"appels": ("food_apple_01", None, 5), "citroenen": ("lemon", None, 5), "limoenen": ("food_lime_01", None, 5), "kiwis": ("food_kiwi_01", None, 5),
         "peren": ("food_pears_asian_01", "one", 4), "granaatappels": ("food_pomegranate_01", None, 3), "avocados": ("food_avocado_01", None, 4),
         "bananen": ("bananas", "bunch", 1), "uien": ("yellow_onion", None, 5), "croissants": ("croissant", None, 3), "broodjes": ("hamburger_buns", "one", 4),
         "taart": ("carrot_cake", None, 1), "aardbeientaart": ("strawberry_chocolate_cake", None, 1), "aardappels": ("sweet_potato", None, 5)}
HEAPS = ("chips", "pasta", "koffie", "kaas", "granen", "chocolade", "cola")


def mat(name, rgb, rough=0.5, noise=None, sss=0.0, trans=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Subsurface Weight"].default_value = sss
    b.inputs["Transmission Weight"].default_value = trans
    if noise:
        t, r = nt.nodes.new("ShaderNodeTexNoise"), nt.nodes.new("ShaderNodeValToRGB")
        t.inputs["Scale"].default_value, t.inputs["Detail"].default_value = noise[1], 8
        r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = 0.35, 0.68
        r.color_ramp.elements[0].color, r.color_ramp.elements[1].color = (*noise[0], 1), (*rgb, 1)
        bu = nt.nodes.new("ShaderNodeBump")
        bu.inputs["Strength"].default_value, bu.inputs["Distance"].default_value = 0.4, 0.002
        nt.links.new(t.outputs["Fac"], r.inputs[0])
        nt.links.new(r.outputs[0], b.inputs["Base Color"])
        nt.links.new(t.outputs["Fac"], bu.inputs["Height"])
        nt.links.new(bu.outputs[0], b.inputs["Normal"])
    return m


def grid(name, f, nu, nv, m, thick=0.0):
    """A surface from f(u, v) with u, v in 0..1."""
    vs = [f(i / nu, j / nv) for j in range(nv + 1) for i in range(nu + 1)]
    fs = [(j * (nu + 1) + i, j * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i) for j in range(nv) for i in range(nu)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(vs, [], fs)
    me.materials.append(m)
    me.shade_smooth()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    if thick:
        o.modifiers.new("t", "SOLIDIFY").thickness = thick
    return o


def crisp(k, m, rng):
    a, w = rng.uniform(0.7, 1.3), rng.uniform(0, 6.28)
    def f(u, v):
        r, t = 0.028 * u * (1 + 0.06 * math.sin(3 * v * 6.283 + w)), v * 2 * math.pi
        x, y = r * math.cos(t) * 1.2, r * math.sin(t)
        return x, y, a * (9 * x * x - 14 * y * y) + 0.0012 * math.sin(160 * x + w)
    return grid(f"c{k}", f, 14, 40, m, 0.0011)


def heap(kind):
    rng = random.Random(kind)
    objs = []
    if kind == "chips":
        m = mat("crisp", (0.86, 0.55, 0.13), 0.45, ((0.62, 0.27, 0.04), 60), 0.15)
        objs = [crisp(k, m, rng) for k in range(46)]
        spread, high = 0.085, 0.055
    elif kind == "pasta":
        m = mat("pasta", (0.84, 0.56, 0.18), 0.5, ((0.76, 0.46, 0.11), 30), 0.3)
        def penne(u, v):
            t = v * 2 * math.pi
            r = 0.0055 + 0.0003 * math.cos(18 * t)
            return (u - 0.5) * 0.036 + 0.006 * math.sin(t) , r * math.cos(t), r * math.sin(t)
        objs = [grid(f"p{k}", penne, 6, 72, m, -0.0012) for k in range(90)]
        spread, high = 0.075, 0.05
    elif kind == "koffie":
        m = mat("bean", (0.10, 0.04, 0.018), 0.32, ((0.045, 0.016, 0.008), 50))
        def bean(u, v):
            t, p = u * 2 * math.pi, (v - 0.5) * math.pi
            x, y, z = 0.0062 * math.cos(p) * math.cos(t), 0.0045 * math.cos(p) * math.sin(t), 0.0036 * math.sin(p)
            return x, y, max(z, -0.0006) - (0.0011 * math.exp(-(y / 0.0005) ** 2) if z < 0 else 0) if z < 0 else z
        objs = [grid(f"b{k}", bean, 40, 16, m) for k in range(420)]
        spread, high = 0.06, 0.035
    elif kind == "granen":
        m = mat("flake", (0.80, 0.42, 0.09), 0.55, ((0.55, 0.22, 0.03), 80), 0.1)
        def flake(u, v):
            t = v * 2 * math.pi
            r = 0.012 * u * (1 + 0.22 * math.sin(3 * t) + 0.1 * math.sin(7 * t))
            x, y = r * math.cos(t), r * math.sin(t)
            return x, y, 22 * x * x + 0.0014 * math.sin(500 * x) * math.cos(420 * y)
        objs = [grid(f"f{k}", flake, 9, 30, m, 0.0012) for k in range(230)]
        spread, high = 0.07, 0.045
    elif kind == "chocolade":
        m = mat("choc", (0.085, 0.028, 0.012), 0.28)
        for i in range(9):
            for j in range(4):
                for s in ((0.013, 0.013, 0.007), (0.0105, 0.0105, 0.0095)):
                    bpy.ops.mesh.primitive_cube_add(size=1, location=((i - 4) * 0.027, (j - 1.5) * 0.027, s[2] / 2))
                    o = bpy.context.object
                    o.scale = (s[0] * 2, s[1] * 2, s[2])
                    o.modifiers.new("b", "BEVEL").width = 0.0012
                    o.data.materials.append(m)
                    o.rotation_euler, o.location = (0, 0, 0), Matrix.Rotation(0.4, 3, "Z") @ o.location
                    o.rotation_euler.z = 0.4
        return
    elif kind == "kaas":
        rind, body = mat("rind", (0.86, 0.47, 0.05), 0.35), mat("cheese", (0.93, 0.66, 0.20), 0.5, ((0.90, 0.60, 0.16), 14), 0.25)
        for a0, a1, dx, dz, h in ((0.35, 6.28, 0.0, 0.0, 0.11), (0.0, 0.55, 0.12, 0.0, 0.11)):
            def side(u, v, a0=a0, a1=a1, h=h):
                t, z = a0 + (a1 - a0) * u, (v - 0.5) * 2
                r = 0.17 - 0.028 * abs(z) ** 3
                return r * math.cos(t), r * math.sin(t), h * (v + 0.0)
            def top(u, v, a0=a0, a1=a1, h=h):
                t = a0 + (a1 - a0) * u
                return 0.142 * v * math.cos(t), 0.142 * v * math.sin(t), h
            parts = [grid("s", side, 80, 14, rind), grid("t", top, 80, 4, rind)]
            for t in (a0, a1):
                parts.append(grid("cut", lambda u, v, t=t, h=h: ((0.17 - 0.028 * abs((v - 0.5) * 2) ** 3) * u * math.cos(t),
                                                                 (0.17 - 0.028 * abs((v - 0.5) * 2) ** 3) * u * math.sin(t), h * v), 8, 14, body))
            for p in parts:
                p.location = (dx * 1.4, -dx * 0.9, dz)
                p.rotation_euler.z = -1.05
        return
    elif kind == "cola":
        glass, drink = mat("gl", (1, 1, 1), 0.02, trans=1.0), mat("dr", (0.16, 0.035, 0.008), 0.05, trans=0.75)
        ice = mat("ice", (0.95, 0.98, 1.0), 0.06, trans=0.9)
        def tube(r0, r1, z0, z1, m, th=0.0):
            return grid("g", lambda u, v: ((r0 + (r1 - r0) * v) * math.cos(u * 6.2832), (r0 + (r1 - r0) * v) * math.sin(u * 6.2832), z0 + (z1 - z0) * v), 64, 8, m, th)
        tube(0.030, 0.039, 0.0, 0.15, glass, 0.002)
        bpy.ops.mesh.primitive_cone_add(vertices=64, radius1=0.0285, radius2=0.0355, depth=0.118, location=(0, 0, 0.063))
        bpy.context.object.data.materials.append(drink)
        for k in range(5):
            bpy.ops.mesh.primitive_cube_add(size=0.021, location=(rng.uniform(-0.014, 0.014), rng.uniform(-0.014, 0.014), 0.112 + 0.006 * k), rotation=(rng.random(), rng.random(), rng.random()))
            bpy.context.object.modifiers.new("b", "BEVEL").width = 0.002
            bpy.context.object.data.materials.append(ice)
        return
    # let the pieces fall in a heap: a bowl-shaped pile without physics (dense, turned at random, highest in the middle)
    for o in objs:
        r, t = spread * math.sqrt(rng.random()), rng.uniform(0, 6.283)
        z = high * (1 - (r / spread) ** 1.6) * rng.random() ** 0.4
        o.location = (r * math.cos(t), r * math.sin(t), z + 0.004)
        o.rotation_euler = (rng.gauss(0, 0.5), rng.gauss(0, 0.5), rng.uniform(0, 6.283))


def scan(model, part, n):
    f = next((EXT / model).glob("*.gl*"))
    bpy.ops.import_scene.gltf(filepath=str(f))
    src = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if part == "one":
        for o in src[1:]:
            bpy.data.objects.remove(o)
        src = src[:1]
    elif part:
        src2 = [o for o in src if part in o.name]
        for o in src:
            if o not in src2:
                bpy.data.objects.remove(o)
        src = src2
    bpy.context.view_layer.update()
    ps = [o.matrix_world @ Vector(c) for o in src for c in o.bound_box]
    lo, hi = (Vector([g(p[i] for p in ps) for i in range(3)]) for g in (min, max))
    mid, w = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z)), max(hi.x - lo.x, hi.y - lo.y)
    rng = random.Random(model)
    spots = [(0, 0), (-0.85, 0.35), (0.85, 0.3), (-0.4, 1.0), (0.45, 1.05)][:n]
    for x, y in spots:
        m = Matrix.Translation((x * w, y * w, 0)) @ Matrix.Rotation(rng.uniform(-0.6, 0.6) if n > 1 else 0.35, 4, "Z") @ Matrix.Translation(-mid)
        for o in src:
            c = o.copy()
            c.parent, c.matrix_world = None, m @ o.matrix_world
            bpy.context.scene.collection.objects.link(c)
    for o in src:
        o.hide_render = True


def shoot(name):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    p = bpy.context.preferences.addons["cycles"].preferences
    p.compute_device_type = "OPTIX"
    p.get_devices()
    for d in p.devices:
        d.use = d.type == "OPTIX"
    sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising = "GPU", 96, True
    sc.render.film_transparent, sc.render.resolution_x, sc.render.resolution_y = True, 1024, 1024
    sc.view_settings.look = "AgX - Punchy"
    sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0.9, 0.95, 1.0, 1)
    sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.55
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ps = [i.matrix_world @ Vector(c) for i in dg.object_instances if i.object.type == "MESH" and not i.object.hide_render for c in i.object.bound_box]
    lo, hi = (Vector([g(q[i] for q in ps) for i in range(3)]) for g in (min, max))
    c, r = (lo + hi) / 2, (hi - lo).length / 2
    for loc, e, s, col in (((-2, -2, 3), 260, 1.6, (1, 0.93, 0.82)), ((3, -1, 1.5), 90, 2.0, (0.85, 0.92, 1)), ((0.5, 3, 2.2), 180, 1.2, (1, 1, 1))):
        d = bpy.data.lights.new("l", "AREA")
        d.energy, d.size, d.color = e * r * r, s * r, col
        o = bpy.data.objects.new("l", d)
        o.location = c + Vector(loc) * r * 1.2
        o.rotation_euler = (c - o.location).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(o)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    v = Vector((0.0, -1.0, 0.62 if name != "cola" else 0.12)).normalized()
    cam.data.lens, cam.data.clip_start = 70, 0.001
    cam.location = c + v * r * 4.3
    cam.rotation_euler = (-v).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    sc.render.filepath = str(OUT / f"foto_{name}.png")
    bpy.ops.render.render(write_still=True)
    print("[foto]", name, flush=True)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for n in sys.argv[sys.argv.index("--") + 1:] or [*SCANS, *HEAPS]:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scan(*SCANS[n]) if n in SCANS else heap(n)
        shoot(n)
