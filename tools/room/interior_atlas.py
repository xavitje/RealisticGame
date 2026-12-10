"""Interior mapping (Rafi 10-12, the "Spider-Man trick"): Blender renders of Dutch rooms, one image per room, packed in
an atlas for the M_Interior window material. Nothing of this goes into the city as 3D: the furniture (Poly Haven, CC0,
tools/fetch_assets.py --model) only exists to render these images.

Projection (what the Unreal shader undoes): the room is a box W x H x D metres behind the window plane (y = 0, room at
y > 0, x across, z up). The camera stands on the room's axis at distance C in front of that plane and frames exactly
the W x H opening, so a point at depth y lands at 0.5 + (p - 0.5) * C / (C + y) in normalised room coordinates; with
C = D the back wall fills the middle half of the image. atlas.json keeps W, H, D, C and the cell order.

Run: blender -b --factory-startup -P tools/room/interior_atlas.py -- [--only woon_1,keuken_2] [--res 1024] [--samples 96]
Writes renders/stad/audit2/interieur/kamers/<room>_<dag|nacht>.jpg, a review sheet per light, atlas_<light>.jpg and
atlas.json.
"""
import json
import math
import pathlib
import random
import sys

import bpy
from mathutils import Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
MODELS = ROOT / "assets" / "models"
TEX = ROOT / "assets" / "textures"
OUT = ROOT / "renders" / "stad" / "audit2" / "interieur"
W, H, D = 3.4, 2.7, 3.6         # room behind one window: wide, ceiling height, depth (m)
C = D                           # camera distance in front of the window plane: back wall at half size
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
arg = lambda k, d: next((a.split("=", 1)[1] for a in argv if a.startswith(f"--{k}=")), d)   # noqa: E731
RES = int(arg("res", 1024))
SAMPLES = int(arg("samples", 96))
ONLY = [s for s in arg("only", "").split(",") if s]


# ------------------------------------------------------------------ scene, materials

def reset():
    _lib.clear()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type == "OPTIX"
    sc.cycles.device = "GPU"
    sc.cycles.samples = SAMPLES
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = RES, round(RES * H / W)
    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 92
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    return sc


def pbr(name, tex, tile=1.0, tint=None, rough=None, paint=False):
    """Poly Haven texture set (assets/textures/<tex>/), UV in metres / tile, optional colour multiply. paint: a painted
    wall, the tint as colour with only a trace of the scan (the bare plaster scans read as grey concrete)."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    tex = alt(tex, TEXSWAP)
    if tint and paint and ALT["rng"]:
        tint = ALT["rng"].choice(PAINT2)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    uv = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / tile, 1 / tile, 1 / tile)
    nt.links.new(uv.outputs["UV"], mp.inputs["Vector"])

    def img(kind, data):
        f = next((TEX / tex).glob(f"{tex}_{kind}_*.*"), None)
        if not f:
            return None
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(str(f), check_existing=True)
        if data:
            n.image.colorspace_settings.name = "Non-Color"
        nt.links.new(mp.outputs[0], n.inputs[0])
        return n
    dif = img("diff", False)
    col = dif.outputs[0]
    if paint:
        bw = nt.nodes.new("ShaderNodeRGBToBW")
        nt.links.new(col, bw.inputs[0])
        mr = nt.nodes.new("ShaderNodeMapRange")       # plaster value 0..1 -> 0.9..1.05 around the paint colour
        mr.inputs[3].default_value, mr.inputs[4].default_value = 0.88, 1.05
        nt.links.new(bw.outputs[0], mr.inputs[0])
        col = mr.outputs[0]
    if tint:
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        nt.links.new(col, mix.inputs[6])
        mix.inputs[7].default_value = (*tint, 1)
        col = mix.outputs[2]
    nt.links.new(col, b.inputs["Base Color"])
    r = img("rough", True)
    if r and rough is None:
        nt.links.new(r.outputs[0], b.inputs["Roughness"]) if not paint else None
    else:
        b.inputs["Roughness"].default_value = rough if rough is not None else 0.6
    if paint:
        b.inputs["Roughness"].default_value = 0.85
    n = img("nor_gl", True)
    if n:
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 0.6
        nt.links.new(n.outputs[0], nm.inputs["Color"])
        nt.links.new(nm.outputs[0], b.inputs["Normal"])
    return m


def flat(name, rgb, rough=0.5, metal=0.0, emit=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*rgb, 1)
        b.inputs["Emission Strength"].default_value = emit
    return m


def box(name, x0, y0, z0, x1, y1, z1, mat, bevel=0.0):
    """Axis box with UVs in metres on every face (so pbr() tiles by size)."""
    me = bpy.data.meshes.new(name)
    v = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    f = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    me.from_pydata(v, [], f)
    uvl = me.uv_layers.new(name="UVMap")
    for p in me.polygons:
        n = p.normal
        ax = (1, 2) if abs(n.x) > 0.5 else (0, 2) if abs(n.y) > 0.5 else (0, 1)
        for li in p.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            uvl.data[li].uv = (co[ax[0]], co[ax[1]])
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.data.materials.append(mat)
    if bevel:
        md = o.modifiers.new("b", "BEVEL")
        md.width, md.segments = bevel, 2
    return o


# ------------------------------------------------------------------ Poly Haven models

_lib = {}
# page 2 of the atlas (Rafi 10-12: more variety): the same layouts with other furniture, floors and paint, picked per
# room from these look-alikes (ALT holds the room's rng while a page-2 room is built)
ALT = dict(rng=None)
SWAP = dict(sofa_02=("painted_wooden_sofa", "vintage_day_bed", "sofa_03"), sofa_03=("sofa_02", "painted_wooden_sofa"),
            modern_arm_chair_01=("Rockingchair_01", "ArmChair_01", "GreenChair_01"),
            mid_century_lounge_chair=("Rockingchair_01", "modern_arm_chair_01"),
            modern_coffee_table_01=("industrial_coffee_table", "gallinera_table", "small_wooden_table_01"),
            CoffeeTable_01=("industrial_coffee_table", "modern_coffee_table_02"),
            coffee_table_round_01=("round_wooden_table_02", "small_wooden_table_01"),
            television_02=("Television_01", "boombox", "vintage_radio_transceiver"), Television_01=("television_02", "gaming_console"),
            potted_plant_01=("potted_plant_02", "vintage_grandfather_clock_01"), potted_plant_02=("ceramic_vase_02", "brass_vase_01", "potted_plant_04"),
            hanging_picture_frame_02=("fancy_picture_frame_02", "hanging_picture_frame_01"),
            hanging_picture_frame_01=("hanging_picture_frame_03", "fancy_picture_frame_02"),
            wooden_bookshelf_worn=("painted_wooden_shelves", "wooden_display_shelves_01"),
            dining_chair_02=("gallinera_chair", "painted_wooden_chair_02", "WoodenChair_01"),
            painted_wooden_chair_01=("painted_wooden_chair_02", "gallinera_chair"), bar_chair_round_01=("wooden_stool_01", "metal_stool_01"),
            dining_table=("painted_wooden_table", "gallinera_table"), round_wooden_table_01=("round_wooden_table_02", "painted_wooden_table"),
            vintage_electric_kettle=("cassette_player", "ceramic_vase_03"), jug_01=("ceramic_vase_04", "wicker_basket_02"),
            wooden_bowl_01=("chess_set", "wicker_basket_01"),
            ClassicNightstand_01=("painted_wooden_nightstand", "small_wooden_table_01"),
            painted_wooden_nightstand=("ClassicNightstand_01", "side_table_tall_01"),
            modern_ceiling_lamp_01=("caged_hanging_light", "hanging_industrial_lamp"),
            SchoolChair_01=("GreenChair_01", "painted_wooden_chair_02"), GreenChair_01=("SchoolChair_01", "Ottoman_01"),
            classic_laptop=("cassette_player", "decorative_book_set_01"))
TEXSWAP = dict(laminate_floor_02=("herringbone_parquet", "wood_floor", "brown_planks_05"),
               rectangular_parquet=("herringbone_parquet", "wood_floor"), diagonal_parquet=("wood_floor", "laminate_floor_02"),
               plank_flooring_02=("brown_planks_05", "herringbone_parquet"), floor_tiles_06=("floor_tiles_02", "terracotta_floor_tiles"),
               tiled_floor_001=("floor_tiles_08", "marble_01"), white_plaster_02=("beige_wall_002", "grey_plaster_03", "white_plaster_02"),
               beige_wall_001=("beige_wall_002",), grey_plaster_02=("grey_plaster_03",), wood_cabinet_worn_long=("kitchen_wood",),
               dark_wooden_planks=("brown_planks_05", "wood_floor"))
PAINT2 = [(0.70, 0.78, 0.74), (0.93, 0.86, 0.72), (0.62, 0.68, 0.78), (0.86, 0.74, 0.70), (0.84, 0.84, 0.80), (0.55, 0.60, 0.52)]


def alt(name, table):
    r = ALT["rng"]
    if r is None or name not in table:
        return name
    if name not in ALT.setdefault("pick", {}):        # one choice per name per room (size lookups and put agree)
        pool = [n for n in table[name] if (MODELS / n).exists() or (TEX / n).exists()]
        ALT["pick"][name] = r.choice(pool) if pool else name
    return ALT["pick"][name]


def asset(name):
    """Load a downloaded model once into a hidden collection; returns (collection, size, bottom-centre)."""
    if name in _lib:
        return _lib[name]
    f = next((MODELS / name).glob("*_1k.blend"), None) or next((MODELS / name).glob("*.blend"))
    with bpy.data.libraries.load(str(f)) as (src, dst):
        dst.objects = src.objects
    coll = bpy.data.collections.new(f"A_{name}")
    keep = [o for o in dst.objects if o and not o.hide_render and not o.name.lower().startswith(("wdg", "wgt", "cs_"))]
    for o in keep:
        coll.objects.link(o)
    lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    bpy.context.view_layer.update()
    for o in keep:
        if o.type == "MESH":
            for c in o.bound_box:
                w = o.matrix_world @ Vector(c)
                lo, hi = Vector(map(min, lo, w)), Vector(map(max, hi, w))
    coll.instance_offset = ((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z)
    _lib[name] = (coll, hi - lo)
    return _lib[name]


def put(name, x, y, rot=0.0, z=0.0, s=1.0):
    """Instance a model with its bottom centre at (x, y, z); rot 0 = facing the window (-y), 90 = facing +x."""
    coll, size = asset(alt(name, SWAP))
    e = bpy.data.objects.new(f"I_{name}", None)
    e.instance_type = "COLLECTION"
    e.instance_collection = coll
    e.location = (x, y, z)
    e.rotation_euler.z = math.radians(rot)
    e.scale = (s, s, s)
    bpy.context.scene.collection.objects.link(e)
    return size


# ------------------------------------------------------------------ the room shell and lights

def shell(floor, wall, ceil_rgb=(0.86, 0.85, 0.82), skirting=True):
    box("floor", -W / 2 - 0.1, -0.3, -0.05, W / 2 + 0.1, D + 0.1, 0.0, floor)
    box("back", -W / 2 - 0.1, D, 0.0, W / 2 + 0.1, D + 0.1, H, wall)
    box("left", -W / 2 - 0.1, -0.3, 0.0, -W / 2, D, H, wall)
    box("right", W / 2, -0.3, 0.0, W / 2 + 0.1, D, H, wall)
    box("ceiling", -W / 2 - 0.1, -0.3, H, W / 2 + 0.1, D + 0.1, H + 0.05, flat("ceil", ceil_rgb, 0.9))
    # the window wall: the reveal around the opening, so light falls in as through a real window (its inside face)
    if skirting:
        sk = flat("skirting", (0.85, 0.84, 0.8), 0.4)
        box("sk_b", -W / 2, D - 0.015, 0, W / 2, D, 0.08, sk)
        box("sk_l", -W / 2, 0, 0, -W / 2 + 0.015, D, 0.08, sk)
        box("sk_r", W / 2 - 0.015, 0, 0, W / 2, D, 0.08, sk)


def light(kind, rng, lamps=()):
    """dag: overcast sky through the window; nacht: dark blue outside, the room's own lamps (warm), maybe a TV."""
    sc = bpy.context.scene
    w = bpy.data.worlds.new(kind)
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    if kind == "dag":
        env = w.node_tree.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(str(ROOT / "assets" / "hdri" / "kloofendal_overcast_puresky_2k.exr"))
        w.node_tree.links.new(env.outputs[0], bg.inputs[0])
        bg.inputs[1].default_value = 1.6
        # daylight through the window: a large soft area light in the opening, facing into the room
        L = bpy.data.lights.new("venster", "AREA")
        L.shape, L.size, L.size_y = "RECTANGLE", W * 0.8, H * 0.7
        L.energy, L.color = 900, (0.95, 0.97, 1.0)
        o = bpy.data.objects.new("venster", L)
        o.location = (0, -0.05, H * 0.55)
        o.rotation_euler = (math.radians(-90), 0, 0)
        sc.collection.objects.link(o)
    else:
        L = bpy.data.lights.new("straat", "AREA")            # street lamp spill through the window
        L.shape, L.size, L.size_y = "RECTANGLE", W * 0.6, H * 0.4
        L.energy, L.color = 12, (1.0, 0.75, 0.45)
        o = bpy.data.objects.new("straat", L)
        o.location = (0.6, -0.05, H * 0.75)
        o.rotation_euler = (math.radians(-110), 0, 0)
        sc.collection.objects.link(o)
        bg.inputs[0].default_value = (0.004, 0.006, 0.012, 1)
        bg.inputs[1].default_value = 1.0
        for (x, y, z, watt, col, r) in lamps:
            L = bpy.data.lights.new("lamp", "POINT")
            L.energy, L.color, L.shadow_soft_size = watt, col, r
            o = bpy.data.objects.new("lamp", L)
            o.location = (x, y, z)
            sc.collection.objects.link(o)


def camera():
    sc = bpy.context.scene
    cam = bpy.data.cameras.new("cam")
    cam.sensor_fit = "HORIZONTAL"
    cam.sensor_width = 36.0
    cam.lens = 36.0 / 2 / ((W / 2) / C)       # frame exactly W at distance C
    cam.clip_start = 0.05
    o = bpy.data.objects.new("cam", cam)
    o.location = (0, -C, H / 2)
    o.rotation_euler = (math.radians(90), 0, 0)
    sc.collection.objects.link(o)
    sc.camera = o


# ------------------------------------------------------------------ rooms

WARM = (1.0, 0.78, 0.52)
PAINT = [(0.92, 0.90, 0.85), (0.80, 0.84, 0.80), (0.88, 0.82, 0.74), (0.78, 0.81, 0.86), (0.95, 0.94, 0.92)]


def ceiling_lamp(x, y, model="modern_ceiling_lamp_01"):
    size = asset(alt(model, SWAP))[1]
    put(model, x, y, z=H - size.z)
    return (x, y, H - size.z * 0.8, 60, WARM, 0.1)


def woon(v, rng):
    floor = pbr(f"vloer_w{v}", ("laminate_floor_02", "rectangular_parquet", "diagonal_parquet", "plank_flooring_02")[v % 4], 1.5)
    shell(floor, pbr(f"muur_w{v}", "white_plaster_02", 2.0, tint=PAINT[v % 5], paint=True))
    sofa = ("sofa_02", "sofa_03", "sofa_02", "sofa_03")[v % 4]
    if v % 2 == 0:      # sofa along the back wall, TV on a low cabinet at the left
        sz = asset(alt(sofa, SWAP))[1]
        put(sofa, 0.2, D - sz.y / 2 - 0.05)
        put(("modern_coffee_table_01", "CoffeeTable_01", "coffee_table_round_01", "modern_coffee_table_02")[v % 4], 0.2, D - 1.5)
        put("modern_wooden_cabinet", -W / 2 + 0.36, 1.9, rot=90, s=0.8)
        put(("television_02", "Television_01")[v // 2 % 2], -W / 2 + 0.36, 1.9, rot=90, z=0.55)
        put("potted_plant_01", W / 2 - 0.4, D - 0.4)
        put(("hanging_picture_frame_02", "fancy_picture_frame_01")[v // 2 % 2], 0.2, D - 0.03, z=1.45)
    else:               # bookshelf at the back, sofa at the left facing right, armchair
        put(("wooden_bookshelf_worn", "wooden_display_shelves_01")[v // 2 % 2], -0.4, D - 0.35)
        sz = asset(alt(sofa, SWAP))[1]
        put(sofa, -W / 2 + sz.y / 2 + 0.05, 1.9, rot=90)
        put(("modern_arm_chair_01", "mid_century_lounge_chair")[v // 2 % 2], W / 2 - 0.6, 2.2, rot=-110)
        put("side_table_01", W / 2 - 0.4, D - 0.4)
        put("potted_plant_02", W / 2 - 0.4, D - 0.4, z=0.55)
        put("coffee_table_round_01", -0.1, 1.9, s=0.75)
        put("hanging_picture_frame_01", 1.0, D - 0.03, z=1.2)
    put("throw_pillows_01", -0.3 if v % 2 == 0 else -W / 2 + 0.5, D - 0.5 if v % 2 == 0 else 1.9, z=0.36)
    rug = flat(f"kleed{v}", ((0.55, 0.5, 0.42), (0.3, 0.33, 0.4), (0.6, 0.35, 0.3), (0.45, 0.45, 0.43))[v % 4] if not ALT["rng"] else
               ALT["rng"].choice(((0.25, 0.3, 0.25), (0.65, 0.6, 0.5), (0.35, 0.2, 0.2), (0.2, 0.22, 0.3))), 0.98)
    box("kleed", -0.9, 1.0 if v % 2 else D - 2.3, 0.0, 1.1, 2.6 if v % 2 else D - 0.7, 0.012, rug, 0.005)
    return [ceiling_lamp(0.2, 2.0), (W / 2 - 0.4, D - 0.4, 1.1, 25, WARM, 0.15)]


def keuken(v, rng):
    shell(pbr(f"vloer_k{v}", ("floor_tiles_06", "tiled_floor_001", "laminate_floor_02")[v % 3], 1.2),
          pbr(f"muur_k{v}", "white_plaster_02", 2.0, tint=PAINT[(v + 2) % 5], paint=True))
    front = [flat("kast_wit", (0.88, 0.88, 0.86), 0.35), flat("kast_grijs", (0.32, 0.34, 0.35), 0.4),
             pbr("kast_eik", "wood_cabinet_worn_long", 1.0, rough=0.45)][v % 3]
    top = pbr(f"blad{v}", "painted_concrete", 1.0, tint=((0.25, 0.24, 0.23), (0.85, 0.84, 0.8), (0.4, 0.38, 0.36))[v % 3], rough=0.35)
    metal = flat("greep", (0.7, 0.7, 0.7), 0.25, 1.0)
    tiles = pbr(f"tegels{v}", "square_tiles", 0.6, rough=0.2)
    x0, x1, yb = -W / 2, W / 2 - 0.75, D - 0.62          # base cabinets along the back wall, fridge at the right
    box("onder", x0, yb, 0.1, x1, D, 0.88, front, 0.004)
    box("plint", x0, yb + 0.06, 0.0, x1, D, 0.1, flat("plint", (0.1, 0.1, 0.1), 0.6))
    box("blad", x0, yb - 0.02, 0.88, x1, D, 0.92, top, 0.003)
    box("achterwand", x0, D - 0.01, 0.92, x1, D, 1.5, tiles)
    box("boven", x0, D - 0.35, 1.5, x1, D, 2.2, front, 0.004)
    n = int((x1 - x0) / 0.6)
    for i in range(n):          # doors: a seam and a handle per 60 cm
        xa = x0 + i * (x1 - x0) / n
        box(f"naad{i}", xa - 0.002, yb - 0.002, 0.1, xa + 0.002, yb, 0.88, flat("naad", (0.05, 0.05, 0.05), 0.8))
        box(f"greep{i}", xa + 0.25, yb - 0.03, 0.78, xa + 0.35, yb - 0.01, 0.8, metal)
        box(f"greepb{i}", xa + 0.25, D - 0.38, 1.55, xa + 0.35, D - 0.36, 1.57, metal)
    box("koelkast", x1 + 0.03, D - 0.66, 0.0, W / 2, D, 2.05, flat("koel", (0.9, 0.9, 0.9) if v != 1 else (0.55, 0.56, 0.57), 0.25, 0.3 if v == 1 else 0), 0.01)
    box("koel_greep", x1 + 0.08, D - 0.69, 0.9, x1 + 0.1, D - 0.66, 1.5, metal)
    put("electric_stove", -0.2, D - 0.32) if v == 0 else box("kookplaat", -0.5, yb + 0.05, 0.92, 0.1, D - 0.05, 0.93, flat("inductie", (0.02, 0.02, 0.02), 0.1))
    put("vintage_electric_kettle", x0 + 0.5, D - 0.3, z=0.92)
    put("jug_01", x0 + 0.9, D - 0.25, z=0.92)
    put("vintage_microwave", x1 - 0.35, D - 0.3, z=0.92, s=0.5)
    put(("dining_table", "round_wooden_table_01", "dining_table")[v % 3], -0.1, 1.4, s=(0.62, 0.75, 0.6)[v % 3])
    chair = ("dining_chair_02", "painted_wooden_chair_01", "bar_chair_round_01")[v % 3]
    for cx, cy, r in ((-0.7, 1.4, 90), (0.5, 1.4, -90), (-0.1, 2.1, 180)):
        put(chair, cx, cy, rot=r)
    put("wooden_bowl_01", -0.1, 1.4, z=(0.88 * 0.62, 1.01 * 0.75, 0.88 * 0.6)[v % 3])
    return [(-0.1, 1.4, 2.0, 40, WARM, 0.2), (0.0, D - 0.4, 1.45, 15, (1.0, 0.9, 0.75), 0.4)]


def slaap(v, rng):
    shell(pbr(f"vloer_s{v}", ("plank_flooring_02", "laminate_floor_02", "dark_wooden_planks")[v % 3], 1.5),
          pbr(f"muur_s{v}", ("beige_wall_001", "white_plaster_02", "grey_plaster_02")[v % 3], 2.0, tint=PAINT[(v + 1) % 5], paint=True))
    wood = pbr(f"bedhout{v}", ("rectangular_parquet", "dark_wooden_planks", "wood_cabinet_worn_long")[v % 3], 1.0, rough=0.5)
    duvet = flat(f"dekbed{v}", ((0.82, 0.8, 0.74), (0.35, 0.42, 0.5), (0.7, 0.55, 0.5))[v % 3], 0.95)
    bw, bl = (1.6, 1.4, 0.9)[v % 3], 2.0
    bx = (0.0, -0.4, -W / 2 + 0.5)[v % 3]
    box("bedframe", bx - bw / 2 - 0.04, D - bl - 0.04, 0.0, bx + bw / 2 + 0.04, D, 0.32, wood, 0.01)
    box("hoofdbord", bx - bw / 2 - 0.04, D - 0.06, 0.0, bx + bw / 2 + 0.04, D, 1.0, wood, 0.01)
    box("matras", bx - bw / 2, D - bl, 0.32, bx + bw / 2, D - 0.06, 0.5, flat("matras", (0.9, 0.9, 0.88), 0.9), 0.04)
    d = box("dekbed", bx - bw / 2 - 0.03, D - bl - 0.03, 0.42, bx + bw / 2 + 0.03, D - 0.55, 0.6, duvet, 0.08)
    sub = d.modifiers.new("s", "SUBSURF")
    sub.levels = sub.render_levels = 2
    dis = d.modifiers.new("d", "DISPLACE")
    tx = bpy.data.textures.new("plooi", "CLOUDS")
    tx.noise_scale = 0.25
    dis.texture, dis.strength = tx, 0.04
    for k in range(2 if bw > 1.2 else 1):
        px = bx + (k - 0.5) * bw / 2 if bw > 1.2 else bx
        p = box(f"kussen{k}", px - 0.32, D - 0.5, 0.5, px + 0.32, D - 0.12, 0.64, flat("kussen", (0.95, 0.95, 0.93), 0.9), 0.06)
        p.modifiers.new("s", "SUBSURF").levels = 2
    for sx in (-1, 1):
        nx = bx + sx * (bw / 2 + 0.3)
        if abs(nx) < W / 2 - 0.2:
            put(("painted_wooden_nightstand", "ClassicNightstand_01", "side_table_tall_01")[v % 3], nx, D - 0.3)
    put(("drawer_cabinet", "vintage_wooden_drawer_01", "vintage_cabinet_01")[v % 3], W / 2 - 0.35, 1.3, rot=-90,
        s=(0.9, 1.0, 0.85)[v % 3])
    put("hanging_picture_frame_03", bx, D - 0.03, z=1.35)
    put("alarm_clock_01", bx + bw / 2 + 0.3, D - 0.3, z=0.66) if bx + bw / 2 + 0.3 < W / 2 - 0.2 else None
    return [ceiling_lamp(0.0, 1.8), (bx - bw / 2 - 0.3, D - 0.3, 0.95, 15, WARM, 0.1)]


def kantoor(v, rng):
    shell(pbr(f"vloer_o{v}", ("concrete_floor_02", "laminate_floor_02")[v % 2], 1.5),
          pbr(f"muur_o{v}", "white_plaster_02", 2.0, tint=(0.93, 0.93, 0.92), paint=True))
    for i, x in enumerate((-0.85, 0.85)):
        put("metal_office_desk", x, 1.6, rot=180, s=0.8)
        put(("SchoolChair_01", "GreenChair_01")[v], x, 1.0)
        put("classic_laptop", x, 1.6, rot=180, z=0.63, s=0.8)
        put("desk_lamp_arm_01", x + 0.55, 1.75, z=0.63, s=0.6)
    put("steel_frame_shelves_01", -W / 2 + 0.6, D - 0.3)
    put("drawer_cabinet", W / 2 - 0.65, D - 0.3)
    put("potted_plant_01", 0.1, D - 0.35)
    put("wall_clock", 0.1, D - 0.03, z=2.0)
    tl = flat("tl", (1.0, 1.0, 1.0), 0.5, emit=3.0)
    for y in (1.2, 2.6):
        box(f"tl{y}", -1.0, y - 0.1, H - 0.04, 1.0, y + 0.1, H, tl)
    return [(0, 1.2, H - 0.3, 50, (0.95, 0.97, 1.0), 0.5), (0, 2.6, H - 0.3, 50, (0.95, 0.97, 1.0), 0.5)]


def trap(v, rng):
    shell(pbr(f"vloer_t{v}", ("tiled_floor_001", "floor_tiles_06")[v % 2], 1.0),
          pbr(f"muur_t{v}", ("plastered_wall_04", "grey_plaster_02")[v % 2], 2.0, tint=((0.9, 0.86, 0.76), (0.85, 0.87, 0.88))[v % 2], paint=True))
    step = pbr("trede", "dark_wooden_planks", 1.0, rough=0.5)
    n, rise, run = 14, 0.19, 0.23
    for i in range(n):        # a straight flight up along the back wall, from the right to the left
        x = W / 2 - 0.4 - i * run
        if x < -W / 2:
            break
        box(f"trede{i}", x - run, D - 1.0, 0.0, x, D, (i + 1) * rise, step)
    rail = flat("leuning", (0.12, 0.1, 0.08), 0.4)
    for i in range(0, n, 2):
        x = W / 2 - 0.4 - i * run - run / 2
        if x < -W / 2:
            break
        box(f"spijl{i}", x - 0.015, D - 1.0, (i + 1) * rise, x + 0.015, D - 0.97, (i + 1) * rise + 0.9, rail)
    box("leuning", -W / 2, D - 1.02, 0.95, W / 2 - 0.4, D - 0.95, 1.0, rail)
    put("wall_clock" if v else "hanging_picture_frame_02", -W / 2 + 0.03, 1.2, rot=90, z=1.6)
    box("deur", W / 2 - 0.01, 0.4, 0.0, W / 2, 1.3, 2.1, flat("deur", (0.4, 0.25, 0.15), 0.5))
    box("brievenbussen", -W / 2, 0.3, 1.0, -W / 2 + 0.12, 1.2, 1.5, flat("bus", (0.25, 0.3, 0.32), 0.4, 0.6)) if v else None
    return [(0, D / 2, H - 0.2, 70, (1.0, 0.85, 0.65), 0.1)]


def leeg(v, rng):
    shell(pbr(f"vloer_l{v}", ("concrete_floor_02", "plank_flooring_02")[v % 2], 1.5),
          pbr(f"muur_l{v}", "white_plaster_02", 2.0, tint=(0.8, 0.78, 0.74)))
    karton = flat("karton", (0.55, 0.4, 0.25), 0.85)
    for i in range(5 + v * 3):
        sx, sy, sz = rng.uniform(0.35, 0.6), rng.uniform(0.3, 0.5), rng.uniform(0.3, 0.5)
        x, y = rng.uniform(-W / 2 + 0.4, W / 2 - 0.4), rng.uniform(1.5, D - 0.3)
        z = 0.0 if i < 4 else rng.choice((0.0, 0.45))
        box(f"doos{i}", x - sx / 2, y - sy / 2, z, x + sx / 2, y + sy / 2, z + sz, karton, 0.008)
    box("snoer", -0.005, 1.795, H - 0.4, 0.005, 1.805, H, flat("snoer", (0.02, 0.02, 0.02), 0.5))
    box("peer", -0.03, 1.77, H - 0.47, 0.03, 1.83, H - 0.4, flat("peer", (1.0, 0.9, 0.7), 0.2, emit=20.0))
    put("metal_stool_01", 0.9, 1.6) if v else None
    return [(0, 1.8, H - 0.56, 50, (1.0, 0.85, 0.6), 0.02)]      # just under the bulb (inside it the light is shut in)


# 16 rooms per page = the 16 room numbers of gevel.window_uv (atlas 4 x 4, cell = room number); page 2 has the same
# room types with other furniture (Unreal picks the page per window from its world position): 32 rooms
ROOMS = [("woon", woon, 4), ("keuken", keuken, 3), ("slaap", slaap, 3), ("kantoor", kantoor, 2), ("trap", trap, 2),
         ("leeg", leeg, 2)]
CELLS = [f"{n}_{v + 1 + page * k}" for page in (0, 1) for n, _, k in ROOMS for v in range(k)]


def render(room, kind):
    name, fn, k = next(r for r in ROOMS if room.startswith(r[0] + "_"))
    v = int(room.rsplit("_", 1)[1]) - 1
    sc = reset()
    rng = random.Random(f"{room}")
    ALT["rng"], ALT["pick"] = (random.Random(f"alt{room}") if v >= k else None), {}
    lamps = fn(v % k, rng)
    camera()
    # night: about a third of the rooms have their lights off (only the sky glow and a neighbour's spill)
    off = kind == "nacht" and random.Random(room + "nacht").random() < 0.3
    light(kind, rng, [] if off else lamps)
    sc.view_settings.exposure = -0.9 if kind == "dag" else -0.3     # seen from the street a room is darker than outside
    out = OUT / "kamers" / f"{room}_{kind}.jpg"
    out.parent.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)
    print(f"[kamer] {room} {kind} -> {out.name}", flush=True)
    return out


def main():
    rooms = ONLY or CELLS
    for room in rooms:
        for kind in ("dag", "nacht"):
            render(room, kind)
    (OUT / "atlas.json").write_text(json.dumps(dict(W=W, H=H, D=D, C=C, cells=CELLS, grid=[4, 4], pages=2), indent=1),
                                    encoding="utf-8")


if __name__ == "__main__":      # interior_v2.py imports the helpers
    main()
