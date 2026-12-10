"""Interior mapping v2 (Rafi 10-12: v1 was not realistic: no doors, only white walls). Built after the reference photos
in renders/stad/audit2/interieur/ref/: every room has a door or doorway (open doors show a lit hallway or the next room
behind, which is what gives the depth in the Spider-Man windows), wallpaper / paint / wainscot, skirting, a radiator,
switches and sockets, things on the walls (frames, posters, clock, mirror, shelves with books) and clutter (coats,
bags, shoes, laundry, toys, boxes, plants), floor and table lamps, a TV that glows at night. Ceiling 2.6 m, depth 4.5 m.

Helpers (materials, Poly Haven models, camera, lights) come from interior_atlas.py; the projection is the same.
Run: blender -b --factory-startup -P tools/room/interior_v2.py -- [--only=woon_1,gang_2] [--res=1024] [--samples=96]
Writes renders/stad/audit2/interieur/v2/kamers/<room>_<dag|nacht>.jpg and v2/atlas.json.
"""
import json
import math
import pathlib
import random
import sys

import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import interior_atlas as ia                     # noqa: E402
import layout_check                             # noqa: E402
from interior_atlas import pbr, flat, box, put, asset   # noqa: E402

ia.W, ia.H, ia.D = 3.4, 2.6, 4.5
ia.C = ia.D
W, H, D = ia.W, ia.H, ia.D
DOOR = ("back", 0.0, 0.0)      # (where, a, b) of the room being built, for the layout checks
REPORT = {}
SEED = {}      # cell -> the layout try used (day and night must match)
OUT = ia.OUT / "v2"
WARM = (1.0, 0.74, 0.45)
PAINT = [(0.93, 0.91, 0.86), (0.72, 0.78, 0.70), (0.86, 0.76, 0.58), (0.66, 0.73, 0.80), (0.80, 0.62, 0.52),
         (0.90, 0.86, 0.78), (0.55, 0.62, 0.56), (0.78, 0.80, 0.82), (0.88, 0.80, 0.70), (0.45, 0.52, 0.60)]
COATS = [(0.12, 0.13, 0.15), (0.35, 0.22, 0.12), (0.18, 0.25, 0.35), (0.55, 0.12, 0.10), (0.4, 0.42, 0.38)]


# ------------------------------------------------------------------ materials

def wallpaper(name, c1, c2, kind, scale=1.0):
    """Procedural wallpaper on metre UVs: streep (stripes), stip (small dots), ruit (soft check), bloem (organic)."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    uv = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    nt.links.new(uv.outputs["UV"], mp.inputs[0])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = (*c1, 1), (*c2, 1)
    if kind == "streep":
        t = nt.nodes.new("ShaderNodeTexWave")
        t.wave_type, t.bands_direction = "BANDS", "X"
        t.inputs["Scale"].default_value = 9 * scale
        ramp.color_ramp.interpolation = "CONSTANT"
        ramp.color_ramp.elements[1].position = 0.55
        out = t.outputs["Fac"]
    elif kind == "stip":
        t = nt.nodes.new("ShaderNodeTexVoronoi")
        t.inputs["Scale"].default_value = 28 * scale
        t.inputs["Randomness"].default_value = 0.0
        t.feature = "DISTANCE_TO_EDGE"
        ramp.color_ramp.interpolation = "CONSTANT"
        ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = (*c2, 1), (*c1, 1)
        ramp.color_ramp.elements[1].position = 0.12
        out = t.outputs["Distance"]
    elif kind == "ruit":
        t = nt.nodes.new("ShaderNodeTexChecker")
        t.inputs["Scale"].default_value = 8 * scale
        t.inputs["Color1"].default_value, t.inputs["Color2"].default_value = (1, 1, 1, 1), (0, 0, 0, 1)
        out = t.outputs["Fac"]
        ramp.color_ramp.elements[1].position = 1.0
        ramp.color_ramp.elements[0].color = (*[a * 0.5 + b * 0.5 for a, b in zip(c1, c2)], 1)
    else:
        t = nt.nodes.new("ShaderNodeTexNoise")
        t.inputs["Scale"].default_value = 14 * scale
        t.inputs["Detail"].default_value = 4
        ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.45, 0.6
        out = t.outputs["Fac"]
    nt.links.new(mp.outputs[0], t.inputs["Vector"])
    nt.links.new(out, ramp.inputs[0])
    nt.links.new(ramp.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.75
    return m


def paint(name, rgb):
    return pbr(name, "white_plaster_02", 2.0, tint=rgb, paint=True)


# ------------------------------------------------------------------ walls with openings

def wall_back(mat, holes):
    """Back wall at y = D with door holes [(x0, x1, top)]; pieces left, between, right and above each hole."""
    xs = [-W / 2 - 0.1]
    for x0, x1, top in sorted(holes):
        box("bw", xs[-1], D, 0, x0, D + 0.12, H, mat)
        box("bw_top", x0, D, top, x1, D + 0.12, H, mat)
        xs.append(x1)
    box("bw", xs[-1], D, 0, W / 2 + 0.1, D + 0.12, H, mat)


def wall_side(sign, mat, holes):
    """Side wall at x = sign * W/2 with door holes [(y0, y1, top)]."""
    x0, x1 = (W / 2, W / 2 + 0.12) if sign > 0 else (-W / 2 - 0.12, -W / 2)
    ys = [-0.3]
    for y0, y1, top in sorted(holes):
        box("sw", x0, ys[-1], 0, x1, y0, H, mat)
        box("sw_top", x0, y0, top, x1, y1, H, mat)
        ys.append(y1)
    box("sw", x0, ys[-1], 0, x1, D + 0.12, H, mat)


def door(where, a, b, top, state, rng, leaf_mat, frame_mat):
    """Frame (architrave) on the room side, the leaf (open at an angle or closed), handle. where: back | left | right."""
    t, fw = 0.015, 0.07
    metal = flat("deurkruk", (0.75, 0.75, 0.74), 0.25, 1.0)
    if where == "back":
        box("arch_l", a - fw, D - t, 0, a, D, top + fw, frame_mat)
        box("arch_r", b, D - t, 0, b + fw, D, top + fw, frame_mat)
        box("arch_t", a, D - t, top, b, D, top + fw, frame_mat)
    else:
        s = 1 if where == "right" else -1
        xw = s * W / 2
        box("arch_l", min(xw, xw - s * t), a - fw, 0, max(xw, xw - s * t), a, top + fw, frame_mat)
        box("arch_r", min(xw, xw - s * t), b, 0, max(xw, xw - s * t), b + fw, top + fw, frame_mat)
        box("arch_t", min(xw, xw - s * t), a, top, max(xw, xw - s * t), b, top + fw, frame_mat)
    if state == "doorway":
        return
    w = b - a - 0.01
    leaf = box("deurblad", 0, 0, 0, w, 0.04, top - 0.01, leaf_mat, 0.004)
    for k in range(2):        # two raised panels on the leaf
        box(f"paneel{k}", 0.12, -0.006, 0.15 + k * 1.0, w - 0.12, 0.0, 0.95 + k * 1.0, leaf_mat, 0.004).parent = leaf
    box("kruk", w - 0.1, -0.07, 1.0, w - 0.06, -0.01, 1.02, metal).parent = leaf
    box("kruk2", w - 0.2, -0.07, 1.0, w - 0.06, -0.05, 1.02, metal).parent = leaf
    ang = 0 if state == "dicht" else rng.uniform(55, 95)
    if where == "back":         # hinge at a, opens into the room
        leaf.location = (a + 0.005, D - 0.06, 0.005)
        leaf.rotation_euler.z = math.radians(-ang)
    else:
        s = 1 if where == "right" else -1
        leaf.location = (s * (W / 2 - 0.06), a + 0.005 if s < 0 else b - 0.005, 0.005)
        leaf.rotation_euler.z = math.radians(90 if s < 0 else -90) + math.radians(-ang if s < 0 else ang) * 1


def beyond(where, a, b, top, kind, rng, day):
    """The space behind an opening: a lit hallway (coats, stairs, a frame) or the next room (doorway)."""
    wall = paint(f"verder_{kind}", rng.choice(PAINT))
    floor = pbr("verder_vloer", rng.choice(("laminate_floor_02", "plank_flooring_02", "tiled_floor_001")), 1.2)
    ceil = flat("ceil2", (0.85, 0.84, 0.8), 0.9)
    if where == "back":
        y0, y1 = D + 0.12, D + (1.3 if kind == "gang" else 3.2)
        x0, x1 = (a - 1.4, b + 1.4) if kind == "gang" else (-W / 2, W / 2)
        box("v_vloer", x0, y0 - 0.2, -0.05, x1, y1, 0, floor)
        box("v_plafond", x0, y0 - 0.2, H, x1, y1, H + 0.05, ceil)
        box("v_achter", x0, y1, 0, x1, y1 + 0.1, H, wall)
        box("v_l", x0 - 0.1, y0, 0, x0, y1, H, wall)
        box("v_r", x1, y0, 0, x1 + 0.1, y1, H, wall)
        cx, cy = (a + b) / 2, (y0 + y1) / 2
        if kind == "gang":
            for i in range(rng.randint(2, 4)):          # coats on hooks on the far wall
                hx = x0 + 0.3 + i * 0.28
                c = box(f"jas{i}", hx - 0.14, y1 - 0.18, 0.9, hx + 0.14, y1 - 0.02, 1.75, flat(f"jas{i}", rng.choice(COATS), 0.9), 0.05)
                c.modifiers.new("s", "SUBSURF").levels = 2
            put(rng.choice(("hanging_picture_frame_01", "hanging_picture_frame_03")), b + 0.6, y1 - 0.02, z=1.4)
            box("v_plint", x0, y1 - 0.015, 0, x1, y1, 0.1, flat("plint", (0.88, 0.87, 0.84), 0.4))
        else:
            put(rng.choice(("wooden_bookshelf_worn", "painted_wooden_cabinet", "drawer_cabinet")), cx + 0.6, y1 - 0.3)
            put(rng.choice(("ArmChair_01", "modern_arm_chair_01", "GreenChair_01")), cx - 0.5, y1 - 1.0, rot=rng.uniform(-30, 30))
            put("potted_plant_02", x1 - 0.4, y1 - 0.4)
    else:
        s = 1 if where == "right" else -1
        xa, xb = sorted((s * (W / 2 + 0.12), s * (W / 2 + (1.3 if kind == "gang" else 3.0))))
        ya, yb = (a - 1.2, b + 1.0) if kind == "gang" else (0.0, D)
        box("v_vloer", xa - 0.2, ya, -0.05, xb + 0.2, yb, 0, floor)
        box("v_plafond", xa - 0.2, ya, H, xb + 0.2, yb, H + 0.05, ceil)
        box("v_eind", xa, yb, 0, xb, yb + 0.1, H, wall)
        box("v_begin", xa, ya - 0.1, 0, xb, ya, H, wall)
        box("v_ver", (xb if s > 0 else xa - 0.1), ya, 0, (xb + 0.1 if s > 0 else xa), yb, H, wall)
        cx, cy = (xa + xb) / 2, (a + b) / 2
        if kind == "kamer":
            put(rng.choice(("sofa_02", "dining_table", "wooden_bookshelf_worn")), cx + s * 0.6, cy, rot=-90 * s)
    lamp_z = H - 0.3
    L = bpy.data.lights.new("verder", "POINT")
    # behind the door: a hall lamp that is on (the warm lit doorway is the depth cue); by day a little sky from elsewhere
    L.energy, L.color, L.shadow_soft_size = (25 if day else 70), (WARM if not day or kind == "gang" else (0.95, 0.97, 1.0)), 0.15
    o = bpy.data.objects.new("verder", L)
    o.location = (cx, cy, lamp_z)
    bpy.context.scene.collection.objects.link(o)
    if kind == "gang":
        sh = flat("kap", (1.0, 0.9, 0.7), 0.5, emit=6.0)
        box("gang_lamp", cx - 0.1, cy - 0.1, H - 0.12, cx + 0.1, cy + 0.1, H - 0.02, sh, 0.02)


# ------------------------------------------------------------------ things in the room

def books(x0, x1, y, z, rng, depth=0.22, along="x"):
    """A row of books standing on a shelf at height z, spines facing the room (-y) or along a side wall."""
    p = x0
    while p < x1 - 0.03:
        t = rng.uniform(0.02, 0.05)
        h = rng.uniform(0.17, 0.30)
        if rng.random() < 0.08:        # a gap or a leaning stack
            p += rng.uniform(0.05, 0.12)
            continue
        col = flat(f"boek{rng.randint(0, 11)}", rng.choice(((0.5, 0.1, 0.08), (0.1, 0.2, 0.35), (0.85, 0.8, 0.65),
                                                              (0.15, 0.3, 0.18), (0.1, 0.1, 0.1), (0.75, 0.55, 0.2),
                                                              (0.9, 0.9, 0.88), (0.4, 0.25, 0.4))), 0.6)
        d = depth * rng.uniform(0.7, 0.95)
        if along == "x":
            box("boek", p, y - d, z, p + t, y, z + h, col)
        else:
            box("boek", y - d if y > 0 else y, p, z, y if y > 0 else y + d, p + t, z + h, col)
        p += t + 0.002


def wall_shelf(x0, x1, z, rng, n=2, wall_y=None):
    wood = pbr("plank", "wood_cabinet_worn_long", 1.0, rough=0.5)
    y = wall_y if wall_y is not None else D
    for k in range(n):
        zz = z + k * 0.38
        box(f"plank{k}", x0, y - 0.24, zz - 0.025, x1, y, zz, wood)
        books(x0 + 0.02, x1 - 0.02 - (0.3 if rng.random() < 0.5 else 0), y, zz, rng)


def poster(x, z, w, h, rng, wall="back"):
    """A print or poster in a thin frame: an abstract colour field (no real artwork)."""
    m = bpy.data.materials.new("poster")
    m.use_nodes = True
    nt = m.node_tree
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = rng.uniform(1.5, 5)
    r = nt.nodes.new("ShaderNodeValToRGB")
    r.color_ramp.elements[0].color = (*[rng.random() * 0.8 for _ in range(3)], 1)
    r.color_ramp.elements[1].color = (*[0.4 + rng.random() * 0.6 for _ in range(3)], 1)
    nt.links.new(n.outputs["Fac"], r.inputs[0])
    nt.links.new(r.outputs[0], nt.nodes["Principled BSDF"].inputs["Base Color"])
    fr = flat("lijst", rng.choice(((0.05, 0.05, 0.05), (0.85, 0.85, 0.83), (0.45, 0.3, 0.15))), 0.4)
    if wall == "back":
        box("lijst", x - w / 2 - 0.02, D - 0.025, z - h / 2 - 0.02, x + w / 2 + 0.02, D, z + h / 2 + 0.02, fr)
        box("print", x - w / 2, D - 0.028, z - h / 2, x + w / 2, D - 0.025, z + h / 2, m)
    else:
        s = 1 if wall == "right" else -1
        xa, xb = sorted((s * W / 2, s * (W / 2 - 0.025)))
        box("lijst", xa, x - w / 2 - 0.02, z - h / 2 - 0.02, xb, x + w / 2 + 0.02, z + h / 2 + 0.02, fr)
        xa, xb = sorted((s * (W / 2 - 0.025), s * (W / 2 - 0.028)))
        box("print", xa, x - w / 2, z - h / 2, xb, x + w / 2, z + h / 2, m)


def radiator(where, a, rng):
    """Dutch panel radiator (type 22) on a side wall or the back wall, with its pipes."""
    wt = flat("radiator", (0.9, 0.9, 0.88), 0.35)
    L = 1.0
    if where == "back":
        box("rad", a, D - 0.12, 0.15, a + L, D - 0.03, 0.75, wt, 0.005)
        for i in range(int(L / 0.05)):
            box("rib", a + i * 0.05, D - 0.125, 0.17, a + i * 0.05 + 0.02, D - 0.12, 0.73, wt)
        box("pijp", a + 0.05, D - 0.06, 0.0, a + 0.07, D - 0.04, 0.15, wt)
    else:
        s = 1 if where == "right" else -1
        x0, x1 = sorted((s * (W / 2 - 0.12), s * (W / 2 - 0.03)))
        box("rad", x0, a, 0.15, x1, a + L, 0.75, wt, 0.005)
        for i in range(int(L / 0.05)):
            xr0, xr1 = sorted((s * (W / 2 - 0.125), s * (W / 2 - 0.12)))
            box("rib", xr0, a + i * 0.05, 0.17, xr1, a + i * 0.05 + 0.02, 0.73, wt)


def switch(where, a, z=1.05):
    wt = flat("schakelaar", (0.95, 0.95, 0.93), 0.3)
    if where == "back":
        box("schak", a, D - 0.012, z, a + 0.08, D, z + 0.08, wt, 0.003)
    else:
        s = 1 if where == "right" else -1
        x0, x1 = sorted((s * W / 2, s * (W / 2 - 0.012)))
        box("schak", x0, a, z, x1, a + 0.08, z + 0.08, wt, 0.003)


def skirting(mat, gaps=()):
    box("sk_l", -W / 2, 0, 0, -W / 2 + 0.015, D, 0.1, mat)
    box("sk_r", W / 2 - 0.015, 0, 0, W / 2, D, 0.1, mat)
    xs = [-W / 2]
    for a, b in sorted(gaps):
        box("sk_b", xs[-1], D - 0.015, 0, a, D, 0.1, mat)
        xs.append(b)
    box("sk_b", xs[-1], D - 0.015, 0, W / 2, D, 0.1, mat)


def wainscot(mat, gaps=()):
    """Lambrisering: painted panelling up to 0.95 m with a rail, on the back and side walls."""
    for nm, x0, y0, x1, y1 in (("lam_l", -W / 2, 0, -W / 2 + 0.02, D), ("lam_r", W / 2 - 0.02, 0, W / 2, D)):
        box(nm, x0, y0, 0, x1, y1, 0.95, mat)
        box(nm + "_rail", x0 - (0.01 if x0 < 0 else -0.01), y0, 0.93, x1 + (0.01 if x0 < 0 else -0.01), y1, 0.98, mat)
    xs = [-W / 2]
    for a, b in sorted(gaps) + [(W / 2, W / 2)]:
        if a > xs[-1]:
            box("lam_b", xs[-1], D - 0.02, 0, a, D, 0.95, mat)
            box("lam_b_rail", xs[-1], D - 0.03, 0.93, a, D, 0.98, mat)
        xs.append(b)


def floor_lamp(x, y, rng, on=True):
    metal = flat("lampvoet", (0.08, 0.08, 0.08), 0.3, 0.8)
    box("voet", x - 0.14, y - 0.14, 0, x + 0.14, y + 0.14, 0.03, metal, 0.01)
    box("stang", x - 0.012, y - 0.012, 0.03, x + 0.012, y + 0.012, 1.45, metal)
    shade = flat("kap_" + str(on), rng.choice(((0.95, 0.9, 0.8), (0.85, 0.75, 0.6), (0.9, 0.88, 0.85))), 0.8,
                 emit=2.5 if on else 0)
    bpy.ops.mesh.primitive_cone_add(radius1=0.22, radius2=0.14, depth=0.3, location=(x, y, 1.5), end_fill_type="NOTHING")
    bpy.context.object.data.materials.append(shade)
    return (x, y, 1.42, 35, WARM, 0.08)


def table_lamp(x, y, z, rng, on=True):
    base = flat("tl_voet", rng.choice(((0.85, 0.83, 0.78), (0.2, 0.3, 0.35), (0.6, 0.4, 0.25))), 0.3)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.06, depth=0.25, location=(x, y, z + 0.125))
    bpy.context.object.data.materials.append(base)
    shade = flat("tl_kap" + str(on), (0.95, 0.9, 0.8), 0.8, emit=2.0 if on else 0)
    bpy.ops.mesh.primitive_cone_add(radius1=0.16, radius2=0.1, depth=0.2, location=(x, y, z + 0.33), end_fill_type="NOTHING")
    bpy.context.object.data.materials.append(shade)
    return (x, y, z + 0.3, 15, WARM, 0.05)


def tv(x, y, rot, z, night):
    """Flat TV; at night (if the room is lit) the screen glows bluish (the 'someone is watching' window)."""
    put("television_02", x, y, rot=rot, z=z)
    return [(x + (0.4 if rot == 90 else -0.4 if rot == -90 else 0), y - (0.5 if rot == 0 else 0), z + 0.45, 8,
             (0.6, 0.75, 1.0), 0.3)] if night else []


def clutter(rng, zone, n, kinds=("tas", "schoen", "doos", "mand", "speel", "kussen", "was")):
    """Small things on the floor: bags, shoes, laundry basket, toys, boxes. zone = (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = zone
    for i in range(n):
        x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
        k = rng.choice(kinds)
        if k == "tas":
            b = box(f"tas{i}", x - 0.18, y - 0.08, 0, x + 0.18, y + 0.08, 0.3, flat(f"tas{i}", rng.choice(COATS), 0.7), 0.04)
            b.rotation_euler.z = rng.uniform(0, 3)
        elif k == "schoen":
            for s in (0, 1):
                box(f"schoen{i}{s}", x + s * 0.12, y, 0, x + s * 0.12 + 0.1, y + 0.28, 0.1,
                    flat(f"schoen{i}", rng.choice(((0.1, 0.1, 0.1), (0.9, 0.9, 0.9), (0.4, 0.25, 0.15))), 0.6), 0.03)
        elif k == "doos":
            box(f"doos{i}", x - 0.2, y - 0.15, 0, x + 0.2, y + 0.15, 0.3, flat("karton", (0.55, 0.4, 0.25), 0.85), 0.006)
        elif k == "mand":
            put("wicker_basket_02", x, y)
        elif k == "speel":
            for j in range(rng.randint(3, 6)):
                xx, yy = x + rng.uniform(-0.3, 0.3), y + rng.uniform(-0.3, 0.3)
                s = rng.uniform(0.04, 0.1)
                box(f"speel{i}{j}", xx, yy, 0, xx + s, yy + s, s, flat(f"speel{j}", rng.choice(((0.9, 0.2, 0.1),
                    (0.1, 0.4, 0.9), (0.95, 0.8, 0.1), (0.2, 0.7, 0.3))), 0.4), 0.005)
        elif k == "kussen":
            put("wicker_basket_01", x, y, rot=rng.uniform(0, 360))      # (cushions on the floor read as junk)
        else:          # a pile of folded laundry
            z = 0.0
            for j in range(rng.randint(3, 6)):
                h = rng.uniform(0.03, 0.06)
                o = box(f"was{i}{j}", x - 0.17, y - 0.13, z, x + 0.17, y + 0.13, z + h,
                        flat(f"was{j}", rng.choice(PAINT + COATS), 0.95), 0.012)
                o.rotation_euler.z = rng.uniform(-0.15, 0.15)
                z += h


def gallery(xc, zc, rng, n=4, wall="back"):
    """A gallery wall: frames and prints of different sizes around (xc, zc)."""
    for i in range(n):
        w, h = rng.choice(((0.3, 0.4), (0.4, 0.3), (0.5, 0.65), (0.25, 0.25), (0.6, 0.45)))
        dx, dz = (i - (n - 1) / 2) * 0.55 + rng.uniform(-0.05, 0.05), rng.uniform(-0.15, 0.2)
        poster(xc + dx, zc + dz, w, h, rng, wall)


def counter_things(s, y0, y1, rng):
    """Stuff on a kitchen worktop along the side wall s: bottles, jars, a board, a dish rack, a plant, pans."""
    x = s * (W / 2 - 0.3)
    y = y0
    while y < y1 - 0.2:
        k = rng.choice(("fles", "pot", "plank", "rek", "plant", "pan", "leeg"))
        if k == "fles":
            for j in range(rng.randint(2, 4)):
                bpy.ops.mesh.primitive_cylinder_add(radius=0.035, depth=rng.uniform(0.2, 0.32),
                                                    location=(x + s * rng.uniform(0, 0.15), y + j * 0.08, 1.05))
                bpy.context.object.data.materials.append(flat(f"fles{j}", rng.choice(((0.1, 0.3, 0.12), (0.5, 0.25, 0.05),
                                                                 (0.85, 0.85, 0.8), (0.6, 0.1, 0.1))), 0.15))
        elif k == "pot":
            for j in range(3):
                bpy.ops.mesh.primitive_cylinder_add(radius=0.05, depth=0.14, location=(x + s * 0.18, y + j * 0.12, 1.0))
                bpy.context.object.data.materials.append(flat("glas_pot", (0.8, 0.75, 0.6), 0.2))
        elif k == "plank":
            box("snijplank", x - 0.12, y, 0.92, x + 0.12, y + 0.35, 0.94, pbr("plankhout", "wood_cabinet_worn_long", 0.5, rough=0.6))
            box("snijplank_s", s * (W / 2 - 0.03) - 0.01, y, 0.92, s * (W / 2 - 0.03) + 0.01, y + 0.3, 1.32,
                pbr("plankhout", "wood_cabinet_worn_long", 0.5, rough=0.6))
        elif k == "rek":
            box("afdruiprek", x - 0.18, y, 0.92, x + 0.18, y + 0.4, 0.97, flat("rek", (0.75, 0.75, 0.75), 0.3, 0.8))
            for j in range(4):
                box(f"bord{j}", x - 0.12, y + 0.08 + j * 0.07, 0.95, x + 0.12, y + 0.09 + j * 0.07, 1.18, flat("bord", (0.93, 0.93, 0.9), 0.2))
        elif k == "plant":
            put(rng.choice(("potted_plant_04", "ceramic_vase_02")), x, y + 0.15, z=0.92, s=0.6)
        elif k == "pan":
            bpy.ops.mesh.primitive_cylinder_add(radius=0.12, depth=0.1, location=(x, y + 0.15, 0.98))
            bpy.context.object.data.materials.append(flat("pan", (0.1, 0.1, 0.1), 0.3, 0.6))
        y += rng.uniform(0.35, 0.6)


def rug(rng, x0, y0, x1, y1):
    m = wallpaper(f"kleed{rng.randint(0, 99)}", rng.choice(((0.5, 0.15, 0.12), (0.2, 0.25, 0.4), (0.7, 0.65, 0.55))),
                  rng.choice(((0.8, 0.7, 0.5), (0.3, 0.3, 0.3), (0.9, 0.88, 0.82))), rng.choice(("ruit", "bloem", "streep")), 2)
    box("kleed", x0, y0, 0, x1, y1, 0.012, m, 0.005)


# ------------------------------------------------------------------ v3 (Rafi 10-12: fuller, like the photos)

def drape(x0, x1, rng, mat, net=False):
    """A curtain hanging just inside the window (y ~ 0.12), floor to rail, folds across x."""
    nx, nz = max(10, int((x1 - x0) * 90)), 2
    folds = max(2, int((x1 - x0) * 9))
    y0, z0, z1 = 0.12 if not net else 0.06, 0.02, H - 0.12
    verts, faces = [], []
    for j in range(nz + 1):
        z = z0 + (z1 - z0) * j / nz
        for i in range(nx + 1):
            t = i / nx
            verts.append((x0 + (x1 - x0) * t, y0 + 0.035 * math.sin(t * folds * 2 * math.pi), z))
    for j in range(nz):
        for i in range(nx):
            a = j * (nx + 1) + i
            faces.append((a, a + 1, a + nx + 2, a + nx + 1))
    me = bpy.data.meshes.new("gordijn")
    me.from_pydata(verts, [], faces)
    o = bpy.data.objects.new("gordijn", me)
    o.data.materials.append(mat)
    bpy.context.scene.collection.objects.link(o)
    o.modifiers.new("t", "SOLIDIFY").thickness = 0.004
    return o


def curtains(rng):
    """Side drapes at both window edges (most Dutch windows), on a rail; sometimes a net curtain across the bottom."""
    if rng.random() < 0.15:
        return
    col = rng.choice(((0.45, 0.12, 0.10), (0.20, 0.25, 0.32), (0.62, 0.55, 0.42), (0.30, 0.36, 0.28), (0.85, 0.82, 0.75),
                      (0.55, 0.45, 0.35), (0.75, 0.68, 0.55)))
    mat = pbr(f"gordijnstof{rng.random()}", rng.choice(("velour_velvet", "denim_fabric", "knitted_fleece")), 0.6, tint=col)
    w = rng.uniform(0.16, 0.3)      # only the edge of the drape shows, as from the street
    drape(-W / 2 + 0.02, -W / 2 + 0.02 + w, rng, mat)
    drape(W / 2 - 0.02 - w, W / 2 - 0.02, rng, mat)
    box("rail", -W / 2, 0.1, H - 0.12, W / 2, 0.14, H - 0.09, flat("rail", (0.2, 0.2, 0.2), 0.3, 0.7))


def cable(x0, y0, x1, y1):
    """A black cable lying on the floor in an L from (x0, y0) to (x1, y1)."""
    m = flat("kabel", (0.02, 0.02, 0.02), 0.5)
    box("kabel", min(x0, x1), y0 - 0.004, 0, max(x0, x1), y0 + 0.004, 0.008, m)
    box("kabel", x1 - 0.004, min(y0, y1), 0, x1 + 0.004, max(y0, y1), 0.008, m)


def wardrobe(x, y, rot_side, rng, corner=0):
    """A two- or three-door wardrobe against a side wall (rot_side = +1 right wall, -1 left wall) or the back (0)."""
    col = rng.choice((pbr("kast_hout2", "dark_wooden_planks", 1.0, rough=0.5), pbr("kast_hout", "kitchen_wood", 1.0, rough=0.5),
                      flat("kast_g", (0.35, 0.37, 0.36), 0.4)))
    metal = flat("greep", (0.7, 0.7, 0.7), 0.25, 1.0)
    w, d, h = rng.choice((1.0, 1.5)), 0.6, 2.0
    if corner:
        x = corner * (W / 2 - w / 2 - 0.03)
    if rot_side == 0:
        box("kledingkast", x - w / 2, D - d, 0, x + w / 2, D, h, col, 0.005)
        for k in range(1, int(w / 0.5)):
            box("naad", x - w / 2 + k * 0.5 - 0.002, D - d - 0.003, 0.02, x - w / 2 + k * 0.5 + 0.002, D - d, h - 0.02, flat("naad", (0.05, 0.05, 0.05), 0.8))
            box("kastgreep", x - w / 2 + k * 0.5 - 0.04, D - d - 0.03, 0.95, x - w / 2 + k * 0.5 - 0.02, D - d, 1.15, metal)
    else:
        xa, xb = sorted((rot_side * (W / 2 - d), rot_side * W / 2))
        box("kledingkast", xa, y - w / 2, 0, xb, y + w / 2, h, col, 0.005)
        xf = rot_side * (W / 2 - d)
        for k in range(1, int(w / 0.5)):
            box("naad", min(xf, xf - rot_side * 0.003), y - w / 2 + k * 0.5 - 0.002, 0.02, max(xf, xf - rot_side * 0.003),
                y - w / 2 + k * 0.5 + 0.002, h - 0.02, flat("naad", (0.05, 0.05, 0.05), 0.8))
            box("kastgreep", min(xf, xf - rot_side * 0.03), y - w / 2 + k * 0.5 - 0.04, 0.95, max(xf, xf - rot_side * 0.03),
                y - w / 2 + k * 0.5 - 0.02, 1.15, metal)
    put(rng.choice(("vintage_suitcase", "cardboard_box_01", "wicker_basket_01")), x if rot_side == 0 else rot_side * (W / 2 - 0.3),
        D - 0.3 if rot_side == 0 else y, z=h)


def clothes_on(x, y, z, rng):
    """Clothes draped over a chair seat / back: a few soft slabs."""
    for j in range(rng.randint(2, 4)):
        c = box(f"kleding{j}", x - 0.2, y - 0.18, z + j * 0.03, x + 0.2, y + 0.18, z + j * 0.03 + 0.04,
                flat(f"kleding{j}", rng.choice(PAINT + COATS), 0.95), 0.015)
        c.rotation_euler.z = rng.uniform(-0.4, 0.4)
        c.modifiers.new("s", "SUBSURF").levels = 1


def monitor(x, y, z, night, rng, w=0.55, rot=0.0):
    """A monitor on a stand facing the window (-y) turned by rot degrees, its screen lit; keyboard and mouse in front."""
    piv = bpy.data.objects.new("monitor", None)
    bpy.context.scene.collection.objects.link(piv)
    piv.location, piv.rotation_euler.z = (x, y, 0), math.radians(rot)
    before = set(bpy.context.scene.objects)
    _monitor(0.0, 0.0, z, night, rng, w)
    for o in set(bpy.context.scene.objects) - before:
        o.parent = piv


def _monitor(x, y, z, night, rng, w):
    blk = flat("scherm", (0.02, 0.02, 0.025), 0.2)
    box("voet", x - 0.1, y - 0.08, z, x + 0.1, y + 0.08, z + 0.015, blk)
    box("arm", x - 0.02, y + 0.02, z, x + 0.02, y + 0.05, z + 0.2, blk)
    box("scherm", x - w / 2, y - 0.02, z + 0.12, x + w / 2, y + 0.01, z + 0.12 + w * 0.6, blk, 0.004)
    glow = rng.choice(((0.75, 0.82, 0.95), (0.9, 0.92, 0.95), (0.35, 0.45, 0.6), (0.85, 0.8, 0.7)))
    box("beeld", x - w / 2 + 0.01, y - 0.0215, z + 0.13, x + w / 2 - 0.01, y - 0.02, z + 0.11 + w * 0.6,
        flat(f"beeld{glow}", glow, 0.2, emit=1.5 if night else 0.6))
    box("toetsenbord", x - 0.22, y - 0.38, z, x + 0.22, y - 0.24, z + 0.02, flat("tb", (0.12, 0.12, 0.13), 0.5), 0.004)
    box("muis", x + 0.3, y - 0.33, z, x + 0.36, y - 0.27, z + 0.025, flat("tb", (0.12, 0.12, 0.13), 0.5), 0.01)


def papers(x, y, z, rng):
    for j in range(rng.randint(1, 3)):
        h = rng.uniform(0.01, 0.06)
        p_ = box("papier", x - 0.105 + j * 0.02, y - 0.15, z, x + 0.105 + j * 0.02, y + 0.15, z + h, flat("papier", (0.93, 0.93, 0.9), 0.8))
        p_.rotation_euler.z = rng.uniform(-0.3, 0.3)
        z += h


def binders(x0, x1, y, z, rng, along="x"):
    p_ = x0
    while p_ < x1 - 0.08:
        col = flat(f"ordner{rng.randint(0, 5)}", rng.choice(((0.1, 0.2, 0.5), (0.6, 0.1, 0.1), (0.1, 0.1, 0.1), (0.2, 0.45, 0.2),
                                                         (0.85, 0.75, 0.2), (0.5, 0.5, 0.5))), 0.5)
        if along == "x":
            box("ordner", p_, y - 0.28, z, p_ + 0.075, y, z + 0.32, col, 0.003)
        else:
            box("ordner", min(y, y - 0.28 * (1 if y > 0 else -1)), p_, z, max(y, y - 0.28 * (1 if y > 0 else -1)), p_ + 0.075, z + 0.32, col, 0.003)
        p_ += 0.08


# ------------------------------------------------------------------ one room

def finishes(rng, style):
    """Walls: paint, wallpaper or wainscot + paint/wallpaper; a floor; skirting colour."""
    c = rng.choice(PAINT)
    if style == "behang":
        c2 = [min(1, v * rng.uniform(0.75, 0.9)) for v in c]
        wall = wallpaper(f"behang{rng.random()}", c, c2, rng.choice(("streep", "stip", "bloem", "streep")), rng.uniform(0.8, 1.3))
    else:
        wall = paint(f"verf{rng.random()}", c)
    return wall


def room(name, v, night, rng):
    """Build one room. Returns the lamp list for night."""
    kind = name
    style = rng.choice(("verf", "behang", "verf", "lambrisering")) if kind not in ("kantoor", "trap", "leeg") else "verf"
    wall = finishes(rng, style)
    trim = flat("trim", rng.choice(((0.92, 0.91, 0.88), (0.92, 0.91, 0.88), (0.3, 0.33, 0.3), (0.55, 0.42, 0.3))), 0.35)
    leaf = trim if rng.random() < 0.7 else pbr("deur_hout", "wood_cabinet_worn_long", 1.0, rough=0.45)
    floor_tex = dict(woon=("herringbone_parquet", "laminate_floor_02", "wood_floor", "rectangular_parquet", "brown_planks_05"),
                     keuken=("floor_tiles_02", "floor_tiles_06", "terracotta_floor_tiles", "laminate_floor_02"),
                     slaap=("laminate_floor_02", "plank_flooring_02", "wood_floor"),
                     kinder=("laminate_floor_02", "plank_flooring_02"), student=("laminate_floor_02", "dark_wooden_planks"),
                     kantoor=("concrete_floor_02", "laminate_floor_02"), trap=("tiled_floor_001", "floor_tiles_08"),
                     leeg=("concrete_floor_02", "plank_flooring_02"))[kind]
    floor = pbr(f"vloer{v}", rng.choice(floor_tex), 1.4)
    box("floor", -W / 2 - 0.1, -0.3, -0.05, W / 2 + 0.1, D + 0.12, 0.0, floor)
    box("ceiling", -W / 2 - 0.1, -0.3, H, W / 2 + 0.1, D + 0.12, H + 0.05, flat("ceil", (0.88, 0.87, 0.84), 0.9))

    # the door: back wall (left/right part) or a side wall near the back; open (lit hallway), ajar, closed, or a doorway
    where = rng.choice(("back", "back", "left", "right"))
    state = rng.choice(("open", "open", "dicht", "doorway")) if kind not in ("trap",) else "open"
    dw = 1.5 if state == "doorway" else 0.88
    top = 2.25 if state == "doorway" else 2.1
    if where == "back":
        a = rng.choice((-W / 2 + 0.25, W / 2 - 0.25 - dw))
        wall_back(wall, [(a, a + dw, top)])
        wall_side(-1, wall, [])
        wall_side(1, wall, [])
    else:
        a = D - 0.3 - dw
        wall_back(wall, [])
        wall_side(-1 if where == "left" else 1, wall, [(a, a + dw, top)])
        wall_side(1 if where == "left" else -1, wall, [])
    b = a + dw
    global DOOR
    DOOR = (where, a, b)
    door(where, a, b, top, state, rng, leaf, trim)
    if state != "dicht":
        beyond(where, a, b, top, "kamer" if state == "doorway" else "gang", rng, not night)
    gaps = [(a - 0.08, b + 0.08)] if where == "back" else []
    skirting(trim, gaps)
    if style == "lambrisering":
        wainscot(trim, gaps)
    switch(where, (b + 0.12) if where == "back" else (a - 0.2))
    # a socket low on the back wall
    sx = 0.9 if where != "back" or a < 0 else -0.9
    box("contact", sx, D - 0.012, 0.25, sx + 0.08, D, 0.33, flat("schakelaar", (0.95, 0.95, 0.93), 0.3), 0.003)
    other = "right" if where == "left" else "left" if where == "right" else rng.choice(("left", "right"))
    d = (1 if a + b > 0 else -1) if where == "back" else (1 if where == "right" else -1)     # the door's side of the room
    if kind != "keuken":            # v4: the furniture wall is the one away from the door, the door side stays a walkway
        other = "right" if d < 0 else "left"
    ry = rng.uniform(0.6, 1.4)
    radiator(other, ry, rng)
    if kind not in ("kantoor", "trap", "leeg"):
        put(rng.choice(("potted_plant_04", "ceramic_vase_04", "brass_vase_01", "antique_ceramic_vase_01")),
            (1 if other == "right" else -1) * (W / 2 - 0.08), ry + 0.3, z=0.76, s=0.7)
    curtains(rng) if kind not in ("trap",) else None
    cable(sx + 0.04, D - 0.02, rng.uniform(-1.2, 1.2), D - rng.uniform(0.3, 0.8))

    free_x = (b + 0.3, W / 2 - 0.2) if where == "back" and a < 0 else (-W / 2 + 0.2, a - 0.3) if where == "back" else (-W / 2 + 0.2, W / 2 - 0.2)
    side = 1 if other == "right" else -1
    lamps = []
    ceiling = rng.choice(("modern_ceiling_lamp_01", "modern_ceiling_lamp_01", "hanging_industrial_lamp"))   # caged_hanging_light renders magenta (texture missing)

    if kind == "woon":
        # v4 rules: the door side (d) is the walkway; sofa faces the TV or the coffee table; nothing in the door corner
        sofa = rng.choice(("sofa_02", "sofa_03", "painted_wooden_sofa"))
        sz = asset(sofa)[1]
        chair = rng.choice(("ArmChair_01", "modern_arm_chair_01", "mid_century_lounge_chair", "Rockingchair_01"))
        if v % 2:       # sofa along the far side wall facing the TV on the door-side wall; dining table at the back
            put(sofa, side * (W / 2 - sz.y / 2 - 0.05), 2.0, rot=-90 * side)
            put("throw_pillows_01", side * (W / 2 - 0.45), 2.0, rot=-90 * side, z=0.38)
            put(rng.choice(("modern_coffee_table_01", "industrial_coffee_table", "coffee_table_round_01")), side * 0.2, 2.0, s=0.85)
            rug(rng, -1.2, 1.2, 1.0, 2.9)
            cz = asset("modern_wooden_cabinet")[1]
            xc = -side * (W / 2 - cz.y * 0.65 / 2 - 0.03)         # flush against the wall
            lamps += tv(xc, 2.0, 90 * side, cz.z * 0.65, night)
            put("modern_wooden_cabinet", xc, 2.0, rot=90 * side, s=0.65)
            put(chair, side * 1.15, min(0.55, 2.0 - sz.x / 2 - 0.55), rot=-135 * side)   # by the window, turned to the coffee table
            lamps.append(floor_lamp(side * (W / 2 - 0.3), 2.0 + sz.x / 2 + 0.3, rng, night))
            tab = rng.choice(("dining_table", "round_wooden_table_01", "gallinera_table", "round_wooden_table_02"))   # painted_wooden_table: textures missing (magenta)
            tx = side * 0.45
            tz = put(tab, tx, 3.6, s=0.75).z * 0.75
            ch = rng.choice(("dining_chair_02", "painted_wooden_chair_01", "gallinera_chair", "gallinera_chair"))
            for cx, cy, r in ((-0.55, 3.6, 90), (0.55, 3.6, -90), (0.0, 4.15, 0), (0.0, 3.05, 180)):      # each faces the table
                if cx * side >= 0 and (cy < 4 or D - 4.15 > 0.3):     # no chair on the walkway side
                    put(ch, tx + cx, cy, rot=r)
            put(rng.choice(("wooden_bowl_01", "ceramic_vase_03", "chess_set")), tx, 3.6, z=tz)
            lamps.append(ia.ceiling_lamp(tx, 3.6, ceiling))
            gallery(side * 0.0 if where != "back" else side * 0.6, 1.7, rng, 3) if where != "back" else poster(side * 0.8, 1.7, 0.7, 0.5, rng)
            plants = ((-side * (W / 2 - 0.35), 0.7), (side * (W / 2 - 0.35), D - 0.35))
        else:            # sofa against the back wall in the far corner, facing the coffee table; armchair turned to it
            sx = side * (W / 2 - sz.x / 2 - 0.1)
            put(sofa, sx, D - sz.y / 2 - 0.05)
            put("throw_pillows_01", sx - 0.3 * side, D - 0.45, z=0.38)
            put(rng.choice(("modern_coffee_table_01", "industrial_coffee_table", "coffee_table_round_01")), sx, D - 1.5, s=0.85)
            rug(rng, sx - 1.1, D - 2.6, sx + 1.1, D - 0.6)
            put(chair, side * (W / 2 - 0.5), D - 2.3, rot=-143 * side)
            gallery(sx, 1.65, rng, rng.randint(3, 5))
            lamps.append(floor_lamp(side * (W / 2 - 0.3), D - 1.3, rng, night))
            put("wooden_bookshelf_worn" if rng.random() < 0.6 else "painted_wooden_shelves", side * (W / 2 - 0.25), 1.2, rot=-90 * side)
            lamps.append(ia.ceiling_lamp(0.0, 2.2, ceiling))
            plants = ((-side * (W / 2 - 0.35), 0.7), (side * (W / 2 - 0.35), 0.35))
        for px, py in plants:
            put(rng.choice(("potted_plant_01", "potted_plant_02", "potted_plant_04")), px, py)
        if free_x[1] - free_x[0] > 0.8 and v % 2:
            wall_shelf(free_x[0], min(free_x[1], free_x[0] + 1.3), 1.25, rng, 2)
        put("wall_clock", side * (W / 2 - 0.03), 3.0, rot=-90 * side, z=1.95) if rng.random() < 0.4 else None
        clutter(rng, (-1.0, 0.6, 1.0, 1.2), rng.randint(1, 3))
    elif kind == "keuken":
        front = ((flat("kast_wit", (0.9, 0.9, 0.88), 0.35), flat("kast_grijs", (0.3, 0.32, 0.33), 0.4),
                            flat("kast_groen", (0.35, 0.45, 0.38), 0.4), pbr("kast_eik", "kitchen_wood", 1.0, rough=0.45)))[(v - 1) % 4]
        top_ = pbr("blad", rng.choice(("wood_cabinet_worn_long", "painted_concrete", "marble_01")), 1.0, rough=0.35)
        metal = flat("greep", (0.7, 0.7, 0.7), 0.25, 1.0)
        # base and wall cabinets along the side wall opposite the door, the fridge at the back
        s = side
        xi, xo = sorted((s * (W / 2 - 0.62), s * W / 2))
        box("onder", xi, 0.6, 0.1, xo, D - 0.7, 0.88, front, 0.004)
        box("blad", xi - 0.02 * s, 0.58, 0.88, xo, D - 0.68, 0.92, top_, 0.003)
        box("tegels", *sorted((s * (W / 2 - 0.01), s * W / 2))[:1], 0.6, 0.92, *sorted((s * (W / 2 - 0.01), s * W / 2))[1:], D - 0.7, 1.5,
            pbr("tegelwand", "square_tiles", 0.6, rough=0.2))
        xi2, xo2 = sorted((s * (W / 2 - 0.35), s * W / 2))
        box("boven", xi2, 0.6, 1.55, xo2, D - 0.7, 2.25, front, 0.004)
        for i in range(int((D - 1.3) / 0.6)):
            yy = 0.6 + i * 0.6
            box(f"greep{i}", s * (W / 2 - 0.65), yy + 0.25, 0.8, s * (W / 2 - 0.63), yy + 0.35, 0.82, metal)
        box("koelkast", *sorted((s * (W / 2 - 0.68), s * W / 2))[:1], D - 0.68, 0, *sorted((s * (W / 2 - 0.68), s * W / 2))[1:], D - 0.02, 1.9,
            flat("koel", (0.9, 0.9, 0.9), 0.25), 0.01)
        for j in range(rng.randint(2, 5)):     # magnets / notes on the fridge
            yy, zz = D - 0.66 + rng.uniform(0.05, 0.5), rng.uniform(1.0, 1.7)
            xx = s * (W / 2 - 0.685)
            box(f"briefje{j}", min(xx, xx - s * 0.003), yy, zz, max(xx, xx - s * 0.003), yy + 0.1, zz + 0.14,
                flat(f"briefje{j}", rng.choice(((1, 1, 0.9), (1, 0.9, 0.4), (0.8, 0.9, 1))), 0.8))
        xc = s * (W / 2 - 0.3)                # worktop centre line
        steel = flat("rvs", (0.75, 0.75, 0.74), 0.25, 1.0)
        # sink with tap at y 1.0, hob with an extractor hood at y 2.4, appliances and things in between
        box("spoelbak", xc - 0.2, 0.8, 0.86, xc + 0.2, 1.3, 0.925, steel)
        box("kraan", s * (W / 2 - 0.08) - 0.015, 1.04, 0.92, s * (W / 2 - 0.08) + 0.015, 1.06, 1.2, steel)
        box("kraan2", min(s * (W / 2 - 0.08), s * (W / 2 - 0.25)), 1.04, 1.18, max(s * (W / 2 - 0.08), s * (W / 2 - 0.25)), 1.06, 1.2, steel)
        box("kookplaat", xc - 0.27, 2.1, 0.92, xc + 0.27, 2.7, 0.93, flat("inductie", (0.02, 0.02, 0.02), 0.1))
        put(rng.choice(("pot_enamel_01", "brass_pan_01", "brass_pot_01")), xc, 2.25, z=0.93, s=0.9)
        xh0, xh1 = sorted((s * (W / 2 - 0.5), s * W / 2))
        box("afzuigkap", xh0, 2.05, 1.6, xh1, 2.75, 1.7, steel, 0.005)
        box("schoorsteen", *sorted((s * (W / 2 - 0.3), s * W / 2))[:1], 2.27, 1.7, *sorted((s * (W / 2 - 0.3), s * W / 2))[1:], 2.53, H, steel)
        box("broodrooster", xc - 0.1, 1.45, 0.92, xc + 0.1, 1.72, 1.1, flat("toaster", rng.choice(((0.75, 0.1, 0.1), (0.85, 0.85, 0.83), (0.1, 0.1, 0.1))), 0.3), 0.02)
        box("koffie", xc - 0.12, 1.8, 0.92, xc + 0.12, 2.0, 1.28, flat("koffiezet", (0.06, 0.06, 0.06), 0.3), 0.01)
        box("koffiekan", xc - 0.07, 1.84, 0.95, xc + 0.07, 1.96, 1.1, flat("kan", (0.2, 0.15, 0.1), 0.1), 0.02)
        box("messenblok", xc - 0.06, 2.85, 0.92, xc + 0.06, 2.97, 1.15, pbr("plankhout", "wood_cabinet_worn_long", 0.5, rough=0.6), 0.01)
        for j in range(4):
            box("mes", xc - 0.04 + j * 0.025, 2.88, 1.15, xc - 0.03 + j * 0.025, 2.94, 1.23, flat("mesgreep", (0.05, 0.05, 0.05), 0.4))
        put("vintage_electric_kettle", xc, 3.15, z=0.92)
        put(rng.choice(("wine_bottles_01", "jug_01")), xc, 3.45, z=0.92)
        put("vintage_microwave", xc, D - 0.95, rot=-90 * s, z=0.92, s=0.5)
        counter_things(s, 0.62, 0.8, rng)
        box("theedoek", xc - 0.32 * s - 0.005, 2.3, 0.45, xc - 0.32 * s + 0.005, 2.55, 0.8,
            wallpaper("doek", (0.9, 0.9, 0.88), (0.7, 0.2, 0.15), "ruit", 6))
        # calendar on the wall by the table, a radio and a plant on the windowsill side
        poster(-s * 1.3 if where != "back" else -s * 1.3, 1.5, 0.3, 0.45, rng, wall="back")
        put("portable_cassette_player", xc, 0.7, rot=-90 * s, z=0.92, s=0.8) if rng.random() < 0.5 else None
        put(rng.choice(("dining_table", "round_wooden_table_01", "gallinera_table")), -s * 0.3, 2.0, s=0.7)
        chair = rng.choice(("dining_chair_02", "painted_wooden_chair_01", "gallinera_chair"))
        for cx, r in ((-0.55, 90), (0.55, -90)):
            put(chair, -s * 0.3 + cx, 2.0, rot=r)
        put(chair, -s * 0.3, 2.65, rot=180)
        ia.ceiling_lamp(-s * 0.3, 2.0, ceiling)
        rug(rng, -s * 0.3 - 0.9, 1.3, -s * 0.3 + 0.9, 2.8) if rng.random() < 0.5 else None
        put("wooden_bowl_01", -s * 0.3, 2.0, z=0.62)
        for j in range(rng.randint(3, 6)):          # fruit in the bowl
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.035, location=(-s * 0.3 + rng.uniform(-0.06, 0.06), 2.0 + rng.uniform(-0.06, 0.06), 0.68 + j * 0.01))
            bpy.context.object.data.materials.append(flat(f"fruit{j % 3}", ((0.8, 0.1, 0.05), (0.95, 0.75, 0.1), (0.4, 0.6, 0.1))[j % 3], 0.4))
        put(rng.choice(("office_notepads", "ceramic_vase_02", "wine_bottles_01")), -s * 0.3 + 0.35, 2.25, z=0.62, s=0.8)
        poster(-s * 0.9 if where != "back" else 0.0, 1.6, 0.4, 0.55, rng)
        put("wall_clock", 0.2 if where != "back" else -s * 0.6, D - 0.03, z=2.0)
        clutter(rng, (-1.2 * s, 0.8, -0.6 * s, 1.2), 1)
        lamps.append((-s * 0.3, 2.0, 1.9, 45, WARM, 0.2))
        lamps.append((s * (W / 2 - 0.4), 2.0, 1.45, 12, (1.0, 0.9, 0.75), 0.4))
    elif kind in ("slaap", "kinder", "student"):
        bw = 1.6 if kind == "slaap" else 0.9
        wood = pbr(f"bedhout{v}", rng.choice(("rectangular_parquet", "dark_wooden_planks", "kitchen_wood")), 1.0, rough=0.5)
        s = side
        # v4b: the bed is built at the origin (head towards +y) under a pivot, then turned: a double bed with its head
        # against the far side wall and a bedside table + lamp either side; single beds with the head against the back wall
        before = set(bpy.context.scene.objects)
        x0, x1, by0 = -(bw + 0.08) / 2, (bw + 0.08) / 2, -1.04
        box("bedframe", x0, by0, 0, x1, by0 + 2.05, 0.3, wood, 0.01)
        box("hoofdbord", x0, by0 + 2.0, 0, x1, by0 + 2.08, 0.95, wood, 0.01)
        box("matras", x0 + 0.04, by0 + 0.03, 0.3, x1 - 0.04, by0 + 2.0, 0.48, flat("matras", (0.9, 0.9, 0.88), 0.9), 0.04)
        duvet = wallpaper(f"dekbed{v}", rng.choice(PAINT), rng.choice(((0.95, 0.95, 0.93), (0.3, 0.35, 0.5))),
                          rng.choice(("streep", "ruit", "bloem")), 3)
        dk = box("dekbed", x0 + 0.01, by0 - 0.02, 0.4, x1 - 0.01, by0 + 1.45, 0.58, duvet, 0.08)
        dk.modifiers.new("s", "SUBSURF").levels = 2
        dis = dk.modifiers.new("d", "DISPLACE")
        tx = bpy.data.textures.new("plooi", "CLOUDS")
        tx.noise_scale = 0.25
        dis.texture, dis.strength = tx, 0.05
        pw = (x1 - x0 - 0.2) / (2 if bw > 1.2 else 1)
        for k in range(2 if bw > 1.2 else 1):
            pl = box(f"kussen{k}", x0 + 0.1 + k * pw, by0 + 1.5, 0.48, x0 + 0.1 + (k + 1) * pw - 0.03, by0 + 1.95, 0.64,
                     flat("kussen", (0.95, 0.95, 0.93), 0.9), 0.06)
            pl.modifiers.new("s", "SUBSURF").levels = 2
        top = box("omslag", x0 + 0.01, by0 + 1.2, 0.58, x1 - 0.01, by0 + 1.45, 0.62, duvet, 0.03)       # duvet folded back
        top.modifiers.new("s", "SUBSURF").levels = 1
        bed = bpy.data.objects.new("bed", None)
        bpy.context.scene.collection.objects.link(bed)
        for o in set(bpy.context.scene.objects) - before - {bed}:
            o.parent = bed
        ns = rng.choice(("painted_wooden_nightstand", "ClassicNightstand_01"))
        if kind == "slaap":
            yc = 2.4
            bed.location, bed.rotation_euler.z = (s * (W / 2 - 1.04), yc, 0), math.radians(-90 * s)
            for ny in (yc - bw / 2 - 0.33, yc + bw / 2 + 0.33):
                nz = put(ns, s * (W / 2 - 0.27), ny, rot=-90 * s).z
                lamps.append(table_lamp(s * (W / 2 - 0.27), ny, nz, rng, night))
            rug(rng, *sorted((s * (W / 2 - 2.0), s * (W / 2 - 2.7))), yc - 1.0, yc + 1.0)
            ch = rng.choice(("painted_wooden_chair_01", "gallinera_chair", "dining_chair_02"))   # WoodenChair_01 is 2.27 m tall, painted_wooden_chair_02 has loose exploded parts
            put(ch, s * (W / 2 - 0.3), 0.45, rot=-90 * s)                 # against the wall by the window, facing into the room
            wardrobe(s * (W / 2 - 0.8), D, 0, rng, corner=s)              # against the back wall in the far corner
        else:
            bed.location = (s * (W / 2 - (bw + 0.08) / 2), D - 1.04, 0)
            rug(rng, *sorted((s * (W / 2 - bw - 0.08), s * (W / 2 - bw - 0.9))), D - 2.3, D - 0.5)
            put("wicker_basket_02", s * (W / 2 - (bw + 0.08) / 2), D - 2.4)      # at the foot of the bed
            nz = put(ns, s * (W / 2 - bw - 0.3), D - 0.3).z
            lamps.append(table_lamp(s * (W / 2 - bw - 0.3), D - 0.3, nz, rng, night))
            ch = rng.choice(("painted_wooden_chair_01", "gallinera_chair", "dining_chair_02"))
        put("ornate_mirror_01", -s * (W / 2 - 0.03), 3.5, rot=90 * s, z=0.9) if rng.random() < 0.4 and where == "back" else None
        wardrobe(0.0, 2.1, -s, rng) if kind == "kinder" else None
        if kind == "kinder":
            clutter(rng, (min(0.0, s * 0.9), 1.4, max(0.0, s * 0.9), 2.0), 4, ("speel", "speel", "mand"))
            for i in range(3):
                poster(s * (W / 2 - 0.5 - i * 0.45) if where != "back" else -0.6 + i * 0.45, 1.5 + (i % 2) * 0.2, 0.35, 0.45, rng)
        elif kind == "student":
            dz = asset("metal_office_desk")[1]
            xd = -s * (W / 2 - dz.y * 0.8 / 2 - 0.03)          # desk against the door-side wall by the window, facing into the room
            put("metal_office_desk", xd, 1.0, rot=90 * s, s=0.8)
            put("classic_laptop", xd, 1.0, rot=90 * s, z=dz.z * 0.8, s=0.8)
            put(ch, xd + s * (dz.y * 0.4 + 0.15), 1.0, rot=-90 * s)      # the desk chair at the desk, facing it
            lamps.append(table_lamp(xd, 1.0 + dz.x * 0.4 - 0.15, dz.z * 0.8, rng, night))
            poster(-s * 0.2, 1.6, 0.6, 0.85, rng)
            poster(-s * 0.9, 1.5, 0.45, 0.6, rng)
            clutter(rng, (-1.0, 0.8, 1.0, 1.5), 3, ("tas", "schoen", "mand"))
        else:
            poster(s * (W / 2 - bw / 2 - 0.1) if where != "back" else 0.3, 1.45, 0.8, 0.5, rng)
            clutter(rng, (-0.8, 0.8, 0.4, 1.5), 2, ("tas", "schoen", "mand"))
        lamps.append(ia.ceiling_lamp(0.0, 2.2, ceiling))
    elif kind == "kantoor":
        # system ceiling: 60 cm tiles (a grid of thin grey T-bars) with recessed light panels
        bar = flat("tprofiel", (0.7, 0.7, 0.68), 0.4)
        for k in range(-3, 4):
            box("t_x", k * 0.6 - 0.01, -0.3, H - 0.012, k * 0.6 + 0.01, D, H, bar)
        for k in range(0, int(D / 0.6) + 1):
            box("t_y", -W / 2, k * 0.6 - 0.01, H - 0.012, W / 2, k * 0.6 + 0.01, H, bar)
        tl = flat("tl", (1.0, 1.0, 1.0), 0.5, emit=3.0 if night else 0.8)
        for y in (1.2, 3.0):
            for x in (-0.9, 0.3):
                box(f"paneel{y}{x}", x + 0.02, y + 0.02, H - 0.015, x + 0.58, y + 0.58, H - 0.005, tl)
        desk = flat("bureaublad", rng.choice(((0.85, 0.84, 0.8), (0.6, 0.45, 0.3), (0.3, 0.3, 0.3))), 0.4)
        leg = flat("poot", (0.15, 0.15, 0.15), 0.3, 0.7)
        x0, x1 = sorted((side * (W / 2 - 0.8), side * W / 2))   # v4: 2 desks against the far wall, the door half is the aisle
        x = side * (W / 2 - 0.4)
        for yy in (1.3, 2.9):
            box("blad", x0, yy - 0.7, 0.72, x1, yy + 0.7, 0.75, desk, 0.004)
            for ly in (yy - 0.65, yy + 0.62):
                box("poot", x0 + 0.05, ly, 0, x1 - 0.05, ly + 0.03, 0.72, leg)
            monitor(x + side * 0.15, yy + 0.15, 0.75, night, rng, rot=-90 * side)
            if rng.random() < 0.5:
                monitor(x + side * 0.12, yy - 0.42, 0.75, night, rng, 0.45, rot=-90 * side)
            put(rng.choice(("SchoolChair_01", "GreenChair_01")), side * (W / 2 - 1.15), yy, rot=90 * side + rng.uniform(-25, 25))
            papers(x, yy + 0.3, 0.75, rng)
            put(rng.choice(("office_notepads", "stationery_supplies", "clipboard", "vintage_stapler")), x - side * 0.2, yy - 0.5, z=0.75, s=0.9)
            if rng.random() < 0.4:
                put("potted_plant_04", x + side * 0.25, yy + 0.55, z=0.75, s=0.5)
        put("metal_trash_can", side * (W / 2 - 0.95), 2.1, s=0.8) if rng.random() < 0.6 else None
        # whiteboard on the side wall opposite the door, binders on the shelves
        xw = -side * (W / 2 - 0.02)          # on the walkway wall, nothing stands in front of it
        box("whiteboard", min(xw, xw + side * 0.02), 1.0, 0.9, max(xw, xw + side * 0.02), 2.6, 2.0, flat("wb", (0.95, 0.95, 0.95), 0.15), 0.005)
        for j in range(rng.randint(3, 6)):
            yy, zz = rng.uniform(1.5, 2.8), rng.uniform(1.1, 1.9)
            box("stift", min(xw, xw + side * 0.023), yy, zz, max(xw, xw + side * 0.023), yy + rng.uniform(0.1, 0.4), zz + 0.006,
                flat(f"stift{j % 3}", ((0.1, 0.1, 0.6), (0.7, 0.1, 0.1), (0.1, 0.1, 0.1))[j % 3], 0.5))
        put("steel_frame_shelves_01", side * (W / 2 - 0.6), D - 0.3)
        binders(*sorted((side * (W / 2 - 1.0), side * (W / 2 - 0.2))), D - 0.05, 0.75, rng)
        put("potted_plant_02", -side * (W / 2 - 0.35), 0.7)
        wall_shelf(0.3, 1.5, 1.4, rng, 1) if where != "back" or a < 0 else None
        put("potted_plant_01", side * 0.3, D - 0.35)      # by the shelves, out of a back door
        put("wall_clock", 0.0, D - 0.03, z=2.0)
        poster(-0.9, 1.6, 0.9, 0.6, rng)
        lamps += [(-0.3, 1.5, H - 0.3, 60, (0.95, 0.97, 1.0), 0.5), (-0.3, 3.3, H - 0.3, 60, (0.95, 0.97, 1.0), 0.5)]
    elif kind == "trap":
        step = pbr("trede", rng.choice(("dark_wooden_planks", "brown_planks_05")), 1.0, rough=0.5)
        s = side
        n, rise, run = 14, 0.185, 0.25
        for i in range(n):       # a straight flight going up away from the window along a side wall
            y = 0.9 + i * run
            if y + run > D:
                break
            x0, x1 = sorted((s * W / 2, s * (W / 2 - 1.0)))
            box(f"trede{i}", x0, y, 0, x1, y + run, (i + 1) * rise, step)
        rail = flat("leuning", (0.12, 0.1, 0.08), 0.4)
        for i in range(0, n, 2):
            y = 0.9 + i * run + run / 2
            if y > D:
                break
            xr = s * (W / 2 - 1.0)
            box(f"spijl{i}", xr - 0.015, y - 0.015, (i + 1) * rise, xr + 0.015, y + 0.015, (i + 1) * rise + 0.9, rail)
        put(rng.choice(("hanging_picture_frame_02", "fancy_picture_frame_01")), -s * (W / 2 - 0.03), 1.6, rot=90 * -s * -1, z=1.5)
        box("brievenbussen", -s * W / 2, 0.4, 1.0, -s * (W / 2 - 0.12), 1.0, 1.4, flat("bus", (0.25, 0.3, 0.32), 0.4, 0.6))
        put("wicker_basket_01", -s * (W / 2 - 0.3), 1.4)
        clutter(rng, (-0.6, 0.6, 0.2, 1.2), 2)
        lamps.append((0, D / 2, H - 0.2, 70, WARM, 0.1))
        box("plafondlamp", -0.12, D / 2 - 0.12, H - 0.08, 0.12, D / 2 + 0.12, H, flat("kap", (1, 0.9, 0.7), 0.5, emit=6.0 if night else 0.3), 0.03)
    else:      # leeg: moving in / out
        karton = flat("karton", (0.55, 0.4, 0.25), 0.85)
        floor = []
        for i in range(9):
            sx, sy, sz = rng.uniform(0.35, 0.6), rng.uniform(0.3, 0.5), rng.uniform(0.3, 0.5)
            if i >= 5 and floor and rng.random() < 0.6:       # stacked on a box that is on the floor
                x, y, z = (*floor.pop(rng.randrange(len(floor))),)
            else:
                for _ in range(30):                          # a free spot in the far half
                    x, y, z = side * rng.uniform(0.5, W / 2 - 0.35), rng.uniform(2.0, D - 0.35), 0.0
                    if all(abs(x - fx) > 0.55 or abs(y - fy) > 0.5 for fx, fy, _ in floor):
                        break
                floor.append((x, y, sz))
            box(f"doos{i}", x - sx / 2, y - sy / 2, z, x + sx / 2, y + sy / 2, z + sz, karton, 0.008)
        put("metal_stool_01", side * 0.2, 1.2)
        put("wooden_bookshelf_worn", side * (W / 2 - 0.2), 1.0, rot=-90 * side)
        lx = side * (W / 2 - 0.05)
        box("ladder", min(lx, lx - side * 0.06), 1.6, 0, max(lx, lx - side * 0.06), 2.1, 1.8, flat("alu", (0.75, 0.76, 0.78), 0.35, 0.8))
        box("snoer", -0.005, 2.2, H - 0.4, 0.005, 2.21, H, flat("snoer", (0.02, 0.02, 0.02), 0.5))
        box("peer", -0.03, 2.17, H - 0.47, 0.03, 2.23, H - 0.4, flat("peer", (1.0, 0.9, 0.7), 0.2, emit=20.0 if night else 0))
        lamps.append((0, 2.2, H - 0.56, 50, (1.0, 0.85, 0.6), 0.02))
    return lamps


ROOMS = [("woon", 4), ("keuken", 3), ("slaap", 2), ("kinder", 1), ("student", 1), ("kantoor", 2), ("trap", 2), ("leeg", 1)]
CELLS = [f"{n}_{v + 1}" for n, k in ROOMS for v in range(k)]


def sun_through_window(rng):
    """Front wall with a window hole, invisible to the camera but casting shadows, and a low warm sun through it:
    the sun patch on the floor and the bounce light that make the photos look warm instead of flat."""
    wm = flat("voorgevel", (0.5, 0.5, 0.5), 0.9)
    hx0, hx1, hz0, hz1 = -W / 2 + 0.35, W / 2 - 0.35, 0.8, H - 0.25
    parts = [(-W / 2 - 0.5, hx0, 0, H + 0.1), (hx1, W / 2 + 0.5, 0, H + 0.1), (hx0, hx1, 0, hz0), (hx0, hx1, hz1, H + 0.1)]
    for x0, x1, z0, z1 in parts:
        o = box("voorgevel", x0, -0.3, z0, x1, -0.05, z1, wm)
        o.visible_camera = False
    sc = bpy.context.scene
    L = bpy.data.lights.new("zon", "SUN")
    L.energy, L.color, L.angle = rng.uniform(2.5, 4.0), (1.0, 0.88, 0.72), math.radians(1.5)
    o = bpy.data.objects.new("zon", L)
    o.rotation_euler = (math.radians(rng.uniform(52, 62)), 0, math.radians(rng.uniform(-35, 35)))
    sc.collection.objects.link(o)
    for ob in sc.objects:          # the overcast fill through the window gets weaker now the sun is there
        if ob.name.startswith("venster"):
            ob.data.energy = 450


def footprints():
    """(name, x0, y0, z0, x1, y1, z1) of every top-level object: instanced models from their size, rotated; meshes from
    their evaluated bounds (with their children, e.g. the door leaf's panels)."""
    from mathutils import Vector
    sizes = {c: sz for c, sz in ia._lib.values()}
    out = []
    bpy.context.view_layer.update()
    for o in bpy.context.scene.objects:
        if o.parent or o.type not in ("MESH", "EMPTY"):
            continue
        if o.type == "EMPTY" and o.instance_collection in sizes:
            sz, sc = sizes[o.instance_collection], o.scale.x
            c, s_ = abs(math.cos(o.rotation_euler.z)), abs(math.sin(o.rotation_euler.z))
            hx, hy = (c * sz.x + s_ * sz.y) * sc / 2, (s_ * sz.x + c * sz.y) * sc / 2
            x, y, z = o.location
            out.append((o.name.split(".")[0][2:], x - hx, y - hy, z, x + hx, y + hy, z + sz.z * sc))
            continue
        pts = [ob.matrix_world @ Vector(c) for ob in [o, *o.children_recursive] if ob.type == "MESH" for c in ob.bound_box]
        if not pts:
            continue
        out.append((o.name.split(".")[0], min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts),
                    max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return out


def report(cell):
    """Layout checks of the room just built (layout_check.py); prints them and returns the problem count."""
    items = footprints()
    res = layout_check.check(items, DOOR, W, D, H)
    chairs = [(o.name.split(".")[0][2:], o.location.x, o.location.y, math.degrees(o.rotation_euler.z))
              for o in bpy.context.scene.objects if o.name.startswith("I_") and layout_check.seat(o.name[2:]) and not o.parent]
    res["stoelen"] = layout_check.seats(chairs, items, W, D)
    if ia.arg("dump", ""):
        (OUT / f"layout_{cell}.json").write_text(json.dumps(dict(door=DOOR, items=layout_check.furniture(items)), indent=0), encoding="utf-8")
    n = sum(len(v) for v in res.values())
    print(f"[layout] {cell}: {'OK' if not n else str(n) + ' problemen'}", flush=True)
    for k, v in res.items():
        for m in v:
            print(f"[layout]   {k}: {m}", flush=True)
    return res


def render(cell, kind):
    name, v = cell.rsplit("_", 1)
    night = kind == "nacht"
    off = night and random.Random(cell + "nacht").random() < 0.3
    # v4: build the day room; if the layout checks fail, roll the door and the variant again (up to 8 tries), keep the
    # first clean one (or the one with the fewest problems); the night render rebuilds the same try. Kitchens stay as they were.
    tries = [SEED.get(cell, 0)] if night or name == "keuken" else range(8)
    best = None
    for k in tries:
        sc = ia.reset()
        ia.ALT["rng"], ia.ALT["pick"] = None, {}
        rng = random.Random(f"v2{cell}" + (f"#{k}" if k else ""))
        lamps = room(name, int(v), night and not off, rng)
        last = k
        if night:
            break
        res = report(f"{cell}#{k}")
        n = sum(len(x) for x in res.values())
        if best is None or n < best[0]:
            best = (n, k, res)
        if n == 0:
            break
    if not night:
        n, k, REPORT[cell] = best
        REPORT[cell] = dict(REPORT[cell], poging=k)
        SEED[cell] = k
        if k != last:                            # the scene holds the last try: rebuild the chosen one
            sc = ia.reset()
            ia.ALT["rng"], ia.ALT["pick"] = None, {}
            lamps = room(name, int(v), False, random.Random(f"v2{cell}" + (f"#{k}" if k else "")))
    if ia.arg("check", ""):
        return
    ia.camera()
    ia.light(kind, rng, [] if off else lamps)
    if kind == "dag":
        sun_through_window(rng)
    sc.view_settings.exposure = -1.0 if kind == "dag" else -0.4
    out = OUT / "kamers" / f"{cell}_{kind}.jpg"
    out.parent.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)
    print(f"[kamer] {cell} {kind} -> {out.name}", flush=True)


def main():
    for cell in ia.ONLY or CELLS:
        for kind in (("dag",) if ia.arg("check", "") else ("dag", "nacht")):
            render(cell, kind)
    (OUT / f"layout_rapport{'_check' if ia.arg('check', '') else ''}.json").write_text(json.dumps(REPORT, indent=1, ensure_ascii=False), encoding="utf-8")
    (OUT / "atlas.json").write_text(json.dumps(dict(W=W, H=H, D=D, C=ia.C, cells=CELLS, grid=[4, 4]), indent=1), encoding="utf-8")


main()
