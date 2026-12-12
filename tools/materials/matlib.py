"""Niveau 2: reusable scripted materials with knobs (Blender/Cycles).

Import from a Blender script:   sys.path.insert(0, "tools/materials"); import matlib
  mat = matlib.build("baksteen")                 # one material (built once, reused)
  matlib.set_knobs(mat, color=(1, .9, .85), wear=.3, dirt=.5, wet=0)
  matlib.apply_preset(mat, "hout_geverfd")       # named knob set, see PRESETS
Run standalone to write the whole library to assets/materials/matlib.blend:
  blender -b --factory-startup -P tools/materials/matlib.py

Conventions (same for every material, so they scale to any mesh):
  * UV map "UVMap" in METERS (1 UV unit = 1 m). Texture size comes from the Poly Haven metadata (real_size_cm, in mm).
  * Knobs are Value/RGB nodes named knob_color, knob_wear, knob_dirt, knob_wet (+ knob_paint, knob_rust where they apply).
    color = tint/paint colour (white = scan as-is), wear/dirt/wet = 0..1. These names become the parameters of the
    Unreal material instance later (niveau 4).
  * Weathering (shared node group "MAT_Weather") uses world position and the world normal: puddles only on flat
    floors, run-off streaks only on walls, so one material works on floors, walls and roofs.
"""
import json
import pathlib
import sys

try:
    import bpy
except ImportError:  # plain Python (compare.py) only reads the tables below
    bpy = None

ROOT = pathlib.Path(__file__).resolve().parents[2]
TEX = ROOT / "assets" / "textures"
RES = "4k"

# name: texture id, displacement height (m), porosity (how much water darkens it), worn roughness,
#       dirt colour (linear), default tint, extra knobs
MATERIALS = {
    # red_brick scan: course 69.7 mm, brick+joint 232 mm (autocorrelation of the height map). Waalformaat = 50 mm + 12 mm
    # joint = 62 mm course, 210 + 10 mm = 220 mm -> scale u 0.95, v 0.89. Tint: deeper Dutch red-brown instead of orange.
    "baksteen":    dict(tex="red_brick",          disp=0.010, poro=0.85, worn_rough=0.95, dirt=(0.035, 0.032, 0.028),
                        scale=(0.95, 0.89), tint=(0.78, 0.60, 0.56),
                        shuffle=(1 / 6, 1 / 20, 0.0481)),  # 6 bricks x 20 courses per scan, mortar at v=0.048
    "baksteen_donker": dict(tex="brick_wall_10", disp=0.010, poro=0.85, worn_rough=0.95, dirt=(0.035, 0.032, 0.028),
                        scale=(0.72, 0.72)),   # measured (FFT of the height map): 86 mm courses -> waalformaat 62 mm
    "baksteen_geel": dict(tex="yellow_brick", disp=0.010, poro=0.85, worn_rough=0.95, dirt=(0.035, 0.032, 0.028)),
    # stadsaudit 09-12, more facade variety: weathered old brick with grey mortar, and a multi-coloured hand-made brick
    # (both ~89 mm courses in the scan -> 0.72 for the 62 mm Dutch waalformaat, as baksteen_donker)
    "baksteen_oud": dict(tex="red_bricks_02", disp=0.010, poro=0.85, worn_rough=0.95, dirt=(0.035, 0.032, 0.028),
                         scale=(0.72, 0.72)),
    "baksteen_bont": dict(tex="mixed_brick_wall", disp=0.010, poro=0.85, worn_rough=0.95, dirt=(0.035, 0.032, 0.028),
                          scale=(0.72, 0.72)),
    "klinkers_oud": dict(tex="floor_klinkers_01", disp=0.012, poro=0.75, worn_rough=0.55, dirt=(0.025, 0.024, 0.020),
                        tint=(0.72, 0.58, 0.55)),   # yellow scan tinted to the grey-red of Amsterdam street klinkers
    "stucwerk":    dict(tex="white_stucco_02",    disp=0.002, poro=0.70, worn_rough=0.95, dirt=(0.045, 0.042, 0.035),
                        tint=(0.92, 0.89, 0.83)),
    # square 30 x 30 tiles (300 mm period in both directions, measured)
    "stoeptegels": dict(tex="concrete_pavement_02", disp=0.006, poro=0.70, worn_rough=0.55, dirt=(0.030, 0.028, 0.024),
                        shuffle=(0.0, 1 / 6, 0.1602), joint_moss=True),  # 6 x 6 tiles; no sideways shift: the hand-laid tiles
                        # in the scan are not on an exact grid, sideways shifts made joints jump 5-10 mm (v3)
    "klinkers":    dict(tex="brick_pavement_04",  disp=0.010, poro=0.75, worn_rough=0.55, dirt=(0.025, 0.024, 0.020)),
    # asphalt_02 (Rafi prefers it over the smooth asphalt_04 of v3); its one crack repeated every 3 m as parallel lines,
    # blend2 turns half of the area 90 degrees so the cracks no longer line up
    "asfalt":      dict(tex="asphalt_02",         disp=0.003, poro=0.45, worn_rough=0.60, dirt=(0.040, 0.037, 0.032),
                        blend2=True),
    # motorways (ring, Snelweg A): porous asphalt (ZOAB) is darker and even, without the city streets' cracks
    "zoab":        dict(tex="asphalt_04",         disp=0.003, poro=0.45, worn_rough=0.70, dirt=(0.040, 0.037, 0.032)),
    "beton":       dict(tex="concrete_floor_02",  disp=0.002, poro=0.70, worn_rough=0.60, dirt=(0.030, 0.028, 0.024),
                        tint=(0.93, 0.95, 1.0)),
    # S-shaped pantiles (Hollandse pan) instead of the Mediterranean barrel tiles of v1
    "dakpannen":   dict(tex="roof_09",            disp=0.030, poro=0.65, worn_rough=0.90, dirt=(0.030, 0.034, 0.022),
                        scale=(0.68, 0.68), tint=(1.10, 0.86, 0.76), res="8k"),  # metadata says 4 m: pans came out 33 cm wide, real ~23
    "hout":        dict(tex="weathered_planks",   disp=0.004, poro=0.80, worn_rough=0.90, dirt=(0.030, 0.027, 0.022),
                        paint=True),
    "metaal":      dict(tex="metal_plate_02",     disp=0.002, poro=0.00, worn_rough=0.30, dirt=(0.030, 0.026, 0.020),
                        paint=True, rust="rust_coarse_01", metal=True),
    "glas":        dict(glass=True, dirt=(0.20, 0.18, 0.15)),
    # park lawns and courtyards; v2 (Wereld ronde 2): the leafy_grass scan is mostly dead leaves (mean sRGB 151,131,89)
    # and read as sand fields from the street and the air -> Grass004 (python tools/fetch_assets.py --acg Grass004 --size 2)
    "gras":        dict(tex="Grass004",           disp=0.010, poro=0.55, worn_rough=0.95, dirt=(0.030, 0.028, 0.020),
                        tint=(0.85, 0.90, 0.72)),
    # flat roofs (bitumen with grit); v2: was a plain colour without texture, a flat grey from the air
    "bitumen":     dict(tex="asphalt_02",         disp=0.003, poro=0.45, worn_rough=0.80, dirt=(0.040, 0.037, 0.032),
                        tint=(0.38, 0.38, 0.40)),
    # natural slate (church spire and roofs); python tools/fetch_assets.py --tex roof_slates_03
    "leisteen":    dict(tex="roof_slates_03",     disp=0.020, poro=0.30, worn_rough=0.70, dirt=(0.030, 0.032, 0.030),
                        tint=(0.30, 0.32, 0.37)),   # the scan is light grey (mean 0.44): real slate albedo is ~0.12, blue-grey
    # green pasture for the polder round the city; python tools/fetch_assets.py --acg Grass004 --size 2
    "weiland":     dict(tex="Grass004",           disp=0.010, poro=0.55, worn_rough=0.95, dirt=(0.030, 0.028, 0.020),
                        tint=(0.80, 0.90, 0.70)),   # olive scan (khaki in low sun); v2: (0.6, 1, 0.55) read lime under the Wereld sun
    # stad v2 edges (Poly Haven CC0, fetched with tools/fetch_assets.py --tex <id>): soil, mud, sheds, ground under grass
    "akker":       dict(tex="farm_soil",          disp=0.020, poro=0.85, worn_rough=0.95, dirt=(0.030, 0.026, 0.020)),
    "slib":        dict(tex="brown_mud_02",       disp=0.010, poro=0.90, worn_rough=0.60, dirt=(0.030, 0.026, 0.020)),
    "zand":        dict(tex="coast_sand_01",      disp=0.010, poro=0.90, worn_rough=0.90, dirt=(0.030, 0.028, 0.022)),
    "basalt":      dict(tex="cobblestone_large_01", disp=0.020, poro=0.70, worn_rough=0.80, dirt=(0.020, 0.020, 0.018),
                        tint=(0.35, 0.35, 0.37)),   # a basalt setting (zetting) reads as dark irregular cobbles
    "graszode":    dict(tex="sparse_grass",       disp=0.010, poro=0.60, worn_rough=0.95, dirt=(0.030, 0.028, 0.020)),
    "planken_bruin": dict(tex="weathered_plank_siding", disp=0.004, poro=0.80, worn_rough=0.90, dirt=(0.030, 0.027, 0.022)),
    "planken_groen": dict(tex="green_rough_planks", disp=0.004, poro=0.80, worn_rough=0.90, dirt=(0.030, 0.027, 0.022)),
    "planken_blauw": dict(tex="blue_painted_planks", disp=0.004, poro=0.80, worn_rough=0.90, dirt=(0.030, 0.027, 0.022)),
    "planken_wit": dict(tex="distressed_painted_planks", disp=0.004, poro=0.80, worn_rough=0.90, dirt=(0.030, 0.027, 0.022)),
}
# How each material sits on the 2x2 m test plane
ORIENT = {"baksteen": "wall", "stucwerk": "wall", "hout": "wall", "metaal": "wall", "glas": "wall",
          "stoeptegels": "floor", "klinkers": "floor", "asfalt": "floor", "beton": "floor", "dakpannen": "roof", "leisteen": "roof", "weiland": "floor", "bitumen": "floor"}

# Named knob sets. A preset = material + knob values (the material graph stays the same).
PRESETS = {
    "baksteen":       ("baksteen",    dict(wear=0.2, dirt=0.35, wet=0.0)),
    "baksteen_donker": ("baksteen_donker", dict(wear=0.2, dirt=0.35, wet=0.0)),
    "baksteen_geel":  ("baksteen_geel", dict(wear=0.2, dirt=0.35, wet=0.0)),
    "baksteen_oud":   ("baksteen_oud", dict(wear=0.2, dirt=0.35, wet=0.0)),
    "baksteen_bont":  ("baksteen_bont", dict(wear=0.2, dirt=0.35, wet=0.0)),
    "klinkers_oud":   ("klinkers_oud", dict(wear=0.4, dirt=0.6, wet=0.0)),
    "stucwerk":       ("stucwerk",    dict(wear=0.1, dirt=0.35, wet=0.0)),
    "stoeptegels":    ("stoeptegels", dict(wear=0.3, dirt=0.4, wet=0.0)),
    "klinkers":       ("klinkers",    dict(wear=0.3, dirt=0.45, wet=0.0)),
    "asfalt":         ("asfalt",      dict(wear=0.3, dirt=0.3, wet=0.0)),
    "zoab":           ("zoab",        dict(wear=0.1, dirt=0.25, wet=0.0)),
    "beton":          ("beton",       dict(wear=0.2, dirt=0.35, wet=0.0)),
    "hout_kaal":      ("hout",        dict(wear=0.3, dirt=0.3, wet=0.0, paint=0.0)),
    "hout_geverfd":   ("hout",        dict(color=(0.70, 0.68, 0.60), wear=0.35, dirt=0.3, wet=0.0, paint=1.0)),
    "metaal_geverfd": ("metaal",      dict(color=(0.05, 0.16, 0.10), wear=0.3, dirt=0.3, wet=0.0, paint=1.0, rust=0.25)),
    "metaal_roestig": ("metaal",      dict(wear=0.6, dirt=0.3, wet=0.0, paint=0.35, rust=0.75,
                                           color=(0.10, 0.14, 0.12))),
    "glas":           ("glas",        dict(color=(0.93, 0.97, 0.95), wear=0.2, dirt=0.45, wet=0.0)),
    "dakpannen":      ("dakpannen",   dict(wear=0.2, dirt=0.45, wet=0.0)),
    "gras":           ("gras",        dict(wear=0.0, dirt=0.2, wet=0.0)),
    "leisteen":       ("leisteen",    dict(wear=0.1, dirt=0.3, wet=0.0)),
    "weiland":        ("weiland",     dict(wear=0.0, dirt=0.1, wet=0.0)),
    "bitumen":        ("bitumen",     dict(wear=0.1, dirt=0.3, wet=0.0)),
    "zand": ("zand", dict(wear=0.0, dirt=0.0, wet=0.0)),
    "basalt": ("basalt", dict(wear=0.2, dirt=0.5, wet=0.0)),
    "akker": ("akker", dict(wear=0.0, dirt=0.1, wet=0.0)),
    "slib": ("slib", dict(wear=0.0, dirt=0.0, wet=0.0)),
    "graszode": ("graszode", dict(wear=0.0, dirt=0.1, wet=0.0)),
    "planken_bruin": ("planken_bruin", dict(wear=0.0, dirt=0.35, wet=0.0)),
    "planken_groen": ("planken_groen", dict(wear=0.0, dirt=0.35, wet=0.0)),
    "planken_blauw": ("planken_blauw", dict(wear=0.0, dirt=0.35, wet=0.0)),
    "planken_wit": ("planken_wit", dict(wear=0.0, dirt=0.35, wet=0.0)),
}

# ---------------------------------------------------------------------------- node helpers


def sock(sockets, name, kind=None):
    """Enabled socket by name (Mix nodes have one A/B per data type, only one set is enabled)."""
    for s in sockets:
        if s.name == name and s.enabled and (kind is None or s.type == kind):
            return s
    raise KeyError(name)


class G:
    """Tiny graph builder: g.n('Math', operation='MULTIPLY', inputs={0: x, 1: 0.5}) -> node."""

    def __init__(self, tree):
        self.t = tree
        self.x = 0

    def n(self, kind, inputs=None, **props):
        node = self.t.nodes.new("ShaderNode" + kind)
        self.x += 1
        node.location = (self.x * 40 % 4000, -(self.x // 100) * 300)
        for k, v in props.items():
            setattr(node, k, v)
        for key, val in (inputs or {}).items():
            s = node.inputs[key] if isinstance(key, int) else sock(node.inputs, key)
            self.feed(s, val)
        return node

    def feed(self, s, val):
        if isinstance(val, bpy.types.NodeSocket):
            self.t.links.new(val, s)
        elif isinstance(val, bpy.types.Node):
            self.t.links.new(val.outputs[0], s)
        else:
            s.default_value = val if not isinstance(val, tuple) or len(val) != 3 or s.type != "RGBA" else (*val, 1)

    # shortcuts
    def math(self, op, a, b=0.0, clamp=False):
        return self.n("Math", {0: a, 1: b}, operation=op, use_clamp=clamp).outputs[0]

    def mix(self, fac, a, b, dtype="RGBA"):
        node = self.n("Mix", data_type=dtype)
        k = {"RGBA": "RGBA", "FLOAT": "VALUE", "VECTOR": "VECTOR"}[dtype]
        self.feed(sock(node.inputs, "Factor", "VALUE"), fac)
        self.feed(sock(node.inputs, "A", k), a)
        self.feed(sock(node.inputs, "B", k), b)
        return sock(node.outputs, "Result", k)

    def ramp(self, v, lo, hi, out_lo=0.0, out_hi=1.0, smooth=True):
        node = self.n("MapRange", {"Value": v, "From Min": lo, "From Max": hi, "To Min": out_lo, "To Max": out_hi},
                      interpolation_type="SMOOTHSTEP" if smooth else "LINEAR")
        return node.outputs[0]

    def noise(self, vec, scale, detail=4.0, rough=0.5, dims="3D"):
        return self.n("TexNoise", {"Vector": vec, "Scale": scale, "Detail": detail, "Roughness": rough},
                      noise_dimensions=dims).outputs["Fac"]


# ---------------------------------------------------------------------------- shared weathering group


def weather_group():
    """Inputs: Color, Rough, Height(0..1), AO, Tint, Wear, Dirt, Wet, DirtColor, Porosity, WornRough.
    Outputs: Color, Rough, Flat (0..1: puddle, normal should go flat), WearMask."""
    if "MAT_Weather" in bpy.data.node_groups:
        return bpy.data.node_groups["MAT_Weather"]
    t = bpy.data.node_groups.new("MAT_Weather", "ShaderNodeTree")
    for name, kind in [("Color", "Color"), ("Rough", "Float"), ("Height", "Float"), ("AO", "Float"),
                       ("Tint", "Color"), ("Wear", "Float"), ("Dirt", "Float"), ("Wet", "Float"),
                       ("DirtColor", "Color"), ("Porosity", "Float"), ("WornRough", "Float")]:
        t.interface.new_socket(name, in_out="INPUT", socket_type=f"NodeSocket{kind}")
    for name, kind in [("Color", "Color"), ("Rough", "Float"), ("Flat", "Float"), ("WearMask", "Float")]:
        t.interface.new_socket(name, in_out="OUTPUT", socket_type=f"NodeSocket{kind}")
    g = G(t)
    gi = t.nodes.new("NodeGroupInput")
    go = t.nodes.new("NodeGroupOutput")
    I = gi.outputs
    geo = g.n("NewGeometry")
    pos = geo.outputs["Position"]
    up = g.n("SeparateXYZ", {0: geo.outputs["True Normal"]}).outputs[2]
    floor = g.ramp(up, 0.85, 0.95)      # flat floors only (roofs and walls get no puddles)
    wall = g.ramp(up, 0.5, 0.15)        # 1 on vertical walls, fades out on slopes

    # 1. tint + large-scale variation (breaks tiling from afar): +-8% brightness, +-0.06 roughness
    col = g.mix(1.0, I["Color"], I["Tint"]).node
    col.blend_type = "MULTIPLY"
    col = sock(col.outputs, "Result", "RGBA")
    macro = g.noise(pos, 0.6, detail=3.0)
    col = g.n("HueSaturation", {"Value": g.ramp(macro, 0.3, 0.7, 0.92, 1.08, smooth=False), "Color": col}).outputs[0]
    rough = g.math("ADD", I["Rough"], g.ramp(macro, 0.3, 0.7, -0.06, 0.06, smooth=False))

    # 2. wear: high points and a fine noise, threshold moves with the knob. Worn = lighter, less saturated.
    fine = g.noise(pos, 18.0, detail=6.0, rough=0.6)
    wear_src = g.math("ADD", g.math("MULTIPLY", I["Height"], 0.6), g.math("MULTIPLY", fine, 0.5))
    thr = g.math("SUBTRACT", 1.15, g.math("MULTIPLY", I["Wear"], 0.85))
    wmask = g.ramp(g.math("SUBTRACT", wear_src, thr), -0.04, 0.04)
    worn = g.n("HueSaturation", {"Saturation": 0.75, "Value": 1.18, "Color": col}).outputs[0]
    col = g.mix(wmask, col, worn)
    rough = g.mix(g.math("MULTIPLY", wmask, 0.8), rough, I["WornRough"], "FLOAT")

    # 3. dirt: cavities (AO, low height) + patches; on walls also streaks running down from above
    cav = g.math("ADD", g.math("SUBTRACT", 1.0, I["AO"]), g.math("MULTIPLY", g.math("SUBTRACT", 1.0, I["Height"]), 0.5))
    patch = g.noise(pos, 2.2, detail=5.0, rough=0.6)
    streak_vec = g.n("VectorMath", {0: pos, 1: (14.0, 14.0, 0.6)}, operation="MULTIPLY").outputs[0]
    streak = g.math("MULTIPLY", g.noise(streak_vec, 1.0, detail=3.0), wall)
    dsrc = g.math("ADD", g.math("ADD", g.math("MULTIPLY", cav, 0.8), g.math("MULTIPLY", patch, 0.45)),
                  g.math("MULTIPLY", streak, 0.45))
    dthr = g.math("SUBTRACT", 1.4, g.math("MULTIPLY", I["Dirt"], 0.9))
    dmask = g.math("MULTIPLY", g.ramp(g.math("SUBTRACT", dsrc, dthr), -0.25, 0.25), g.math("ADD", 0.3, g.math("MULTIPLY", I["Dirt"], 0.7)))
    grime = g.mix(0.65, col, I["DirtColor"])  # grime is a film: 35% of the surface still shows through
    col = g.mix(dmask, col, grime)
    rough = g.mix(g.math("MULTIPLY", dmask, 0.5), rough, 0.92, "FLOAT")

    # 4. wetness: porous surfaces darken, everything gets glossier; walls in streaks, floors get puddles in low spots
    wet_var = g.mix(wall, 1.0, g.ramp(g.noise(streak_vec, 1.3, detail=2.0), 0.35, 0.65, 0.55, 1.0), "FLOAT")
    w = g.math("MULTIPLY", I["Wet"], wet_var)
    darken = g.math("SUBTRACT", 1.0, g.math("MULTIPLY", g.math("MULTIPLY", w, I["Porosity"]), 0.75))
    col = g.n("VectorMath", {0: col, 1: g.n("CombineXYZ", {0: darken, 1: darken, 2: darken})},
              operation="MULTIPLY").outputs[0]
    rough = g.mix(g.ramp(w, 0.15, 1.0), rough, g.math("MULTIPLY", rough, 0.25), "FLOAT")
    # scans store height very differently (often 0.8-1.0), so puddle shape comes mostly from a large noise
    low = g.math("ADD", g.math("MULTIPLY", g.math("SUBTRACT", 1.0, I["Height"]), 0.2),
                 g.math("MULTIPLY", g.ramp(g.noise(pos, 0.9, detail=3.0), 0.3, 0.7, smooth=False), 0.8))
    pthr = g.math("SUBTRACT", 1.05, g.math("MULTIPLY", g.ramp(I["Wet"], 0.45, 1.0, smooth=False), 0.43))
    puddle = g.math("MULTIPLY", g.ramp(g.math("SUBTRACT", low, pthr), -0.02, 0.02), floor)
    rough = g.mix(puddle, rough, 0.02, "FLOAT")

    t.links.new(col, go.inputs["Color"])
    t.links.new(g.math("MINIMUM", g.math("MAXIMUM", rough, 0.0), 1.0), go.inputs["Rough"])
    t.links.new(puddle, go.inputs["Flat"])
    t.links.new(wmask, go.inputs["WearMask"])
    return t


# ---------------------------------------------------------------------------- texture set


def texture_set(g, tex_id, vec, scale=(1.0, 1.0), shuffle=None, blend2=False, res=RES):
    """Image maps as sockets (diff, rough, nor_gl, ao, disp, normal).
    scale   = (u, v) size correction, e.g. to bring a brick scan to waalformaat (measured from the height map).
    shuffle = (pu, pv, phase) in texture UV: every row (course) of a brick/tile scan samples a random other part of the scan:
              shifted a whole number of units pu sideways and an even number of rows pv up/down (keeps the bond).
              Joints stay continuous, but the scan no longer repeats as a visible pattern. pu, pv = 1/n (a seamless
              scan holds a whole number of bricks/tiles); phase = where the joint sits (measured from the height map).
    blend2  = for unstructured scans (asphalt): a second lookup, turned 90 degrees and offset, switched in with a soft
              noise mask, so features of the scan (a crack) stop lining up into parallel lines."""
    meta = json.loads((TEX / tex_id / f"{tex_id}.json").read_text(encoding="utf-8"))
    size_m = (meta.get("real_size_cm") or [2000])[0] / 1000.0  # Poly Haven gives millimetres
    mapped = g.n("Mapping", {"Vector": vec, "Scale": (1 / (size_m * scale[0]), 1 / (size_m * scale[1]), 1 / size_m)}).outputs[0]
    if shuffle:
        pu, pv, phase = shuffle
        sep = g.n("SeparateXYZ", {0: mapped})
        row = g.math("FLOOR", g.math("DIVIDE", g.math("SUBTRACT", sep.outputs[1], phase), pv))
        rnd = g.n("TexWhiteNoise", {"W": row}, noise_dimensions="1D").outputs["Color"]
        rc = g.n("SeparateColor", {0: rnd})
        shift = g.math("MULTIPLY", g.math("FLOOR", g.math("MULTIPLY", rc.outputs[0], 9.0)), pu)
        vshift = g.math("MULTIPLY", g.math("FLOOR", g.math("MULTIPLY", rc.outputs[1], 7.0)), 2.0 * pv)
        mapped = g.n("CombineXYZ", {0: g.math("ADD", sep.outputs[0], shift),
                                    1: g.math("ADD", sep.outputs[1], vshift)}).outputs[0]
    lookups = [mapped]
    if blend2:
        sm = g.n("SeparateXYZ", {0: mapped})  # turned 90 degrees: (u, v) -> (-v, u), plus an offset
        lookups.append(g.n("CombineXYZ", {0: g.math("SUBTRACT", 0.37, sm.outputs[1]),
                                          1: g.math("ADD", sm.outputs[0], 0.61)}).outputs[0])
        pos = g.n("NewGeometry").outputs["Position"]
        bmask = g.ramp(g.noise(pos, 0.45, detail=2.0), 0.46, 0.54)
    out = {}
    for key, cs in [("diff", "sRGB"), ("rough", "Non-Color"), ("nor_gl", "Non-Color"), ("ao", "Non-Color"),
                    ("disp", "Non-Color")]:
        f = next((TEX / tex_id).glob(f"{tex_id}_{key}_{res}.*"), None) or next((TEX / tex_id).glob(f"{tex_id}_{key}_*.*"))
        img = bpy.data.images.load(str(f), check_existing=True)
        img.colorspace_settings.name = cs
        socks = []
        for vec_in in lookups:
            node = g.n("TexImage", {"Vector": vec_in})
            node.image = img
            socks.append(node.outputs["Color"])
        if key == "nor_gl" and len(socks) == 2:  # tangent-space normal of the turned lookup turns back: (r, g) -> (g, 1 - r)
            nc = g.n("SeparateColor", {0: socks[1]})
            socks[1] = g.n("CombineColor", {0: nc.outputs[1], 1: g.math("SUBTRACT", 1.0, nc.outputs[0]),
                                            2: nc.outputs[2]}).outputs[0]
        out[key] = socks[0] if len(socks) == 1 else g.mix(bmask, socks[0], socks[1])
    out["normal"] = g.n("NormalMap", {"Color": out["nor_gl"], "Strength": 1.0}).outputs[0]
    out["size_m"] = size_m
    return out


def knob(g, name, value):
    if isinstance(value, tuple):
        node = g.n("RGB", name=name, label=name)
        node.outputs[0].default_value = (*value, 1.0)
    else:
        node = g.n("Value", name=name, label=name)
        node.outputs[0].default_value = value
    return node.outputs[0]


def new_material(name):
    m = bpy.data.materials.new(name)
    if hasattr(m, "use_nodes"):
        m.use_nodes = True
    m.node_tree.nodes.clear()
    if hasattr(m, "displacement_method"):
        m.displacement_method = "BOTH"
    elif hasattr(m.cycles, "displacement_method"):
        m.cycles.displacement_method = "BOTH"
    return m


# ---------------------------------------------------------------------------- materials


def build(name):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    spec = MATERIALS[name]
    if spec.get("glass"):
        return build_glass(name, spec)
    m = new_material(name)
    t = m.node_tree
    g = G(t)
    uv = g.n("UVMap", uv_map="UVMap").outputs[0]
    tx = texture_set(g, spec["tex"], uv, spec.get("scale", (1.0, 1.0)), spec.get("shuffle"), spec.get("blend2", False),
                     spec.get("res", RES))
    k_col = knob(g, "knob_color", spec.get("tint", (1.0, 1.0, 1.0)))
    k_wear, k_dirt, k_wet = (knob(g, f"knob_{k}", 0.0) for k in ("wear", "dirt", "wet"))
    height = tx["disp"]
    hval = g.n("SeparateColor", {0: height}).outputs[0]
    base_col, base_rough, normal = tx["diff"], tx["rough"], tx["normal"]
    rval = g.n("SeparateColor", {0: base_rough}).outputs[0]
    ao = g.n("SeparateColor", {0: tx["ao"]}).outputs[0]
    metallic, disp_h, tint = 0.0, hval, k_col

    if spec.get("paint"):
        k_paint = knob(g, "knob_paint", 0.0)
        # paint chips: where wear is high (edges/high points) and a chip noise; the knob 'paint' is coverage
        pos = g.n("NewGeometry").outputs["Position"]
        # Paint lets go where water gets at it: along grooves/joints (low AO), the bottom 60 cm of walls (splash zone),
        # in clusters. Fine chip noise gives the ragged flake edge.
        # shortcut: no convex-edge mask yet (pointiness is useless on low-poly meshes); needs a baked edge mask per prop.
        chip = g.ramp(g.noise(pos, 22.0, detail=8.0, rough=0.7), 0.32, 0.68, smooth=False)
        groove = g.ramp(ao, 0.85, 0.45, smooth=False)
        zc = g.n("SeparateXYZ", {0: pos}).outputs[2]
        bottom = g.ramp(zc, 0.6, 0.0)
        cluster = g.ramp(g.noise(pos, 1.6, detail=3.0), 0.35, 0.65, smooth=False)
        # metal: no splash-zone chipping (read as a dirt band in v2), only seams and the chip noise
        where = g.math("MAXIMUM", groove, g.math("MULTIPLY", bottom, 0.0 if spec.get("metal") else 0.8))
        chip_src = g.math("ADD", g.math("ADD", g.math("MULTIPLY", chip, 0.6), g.math("MULTIPLY", where, 0.45)),
                          g.math("MULTIPLY", cluster, 0.25))
        exposed = g.ramp(g.math("SUBTRACT", chip_src, g.math("SUBTRACT", 1.05, g.math("MULTIPLY", k_wear, 0.75))),
                         -0.01, 0.01)
        # partial coverage (paint < 1): smaller, sharper remnants instead of large blobs
        cover = g.ramp(g.math("SUBTRACT", k_paint, g.math("MULTIPLY", g.ramp(g.noise(pos, 7.0, detail=8.0, rough=0.7),
                                                                             0.3, 0.7, smooth=False), 1.0)), -0.01, 0.01)
        paint = g.math("MULTIPLY", cover, g.math("SUBTRACT", 1.0, exposed))
        bare_col, bare_rough = base_col, rval
        if spec.get("rust"):
            # bare steel rusts: rust where the chip mask is open and in cavities, amount = knob_rust
            k_rust = knob(g, "knob_rust", 0.0)
            rx = texture_set(g, spec["rust"], uv)
            rnoise = g.noise(g.n("NewGeometry").outputs["Position"], 3.0, detail=6.0, rough=0.65)
            rsrc = g.math("ADD", g.math("MULTIPLY", rnoise, 0.7), g.math("MULTIPLY", g.math("SUBTRACT", 1.0, ao), 0.6))
            rust = g.ramp(g.math("SUBTRACT", rsrc, g.math("SUBTRACT", 1.0, k_rust)), -0.05, 0.05)
            steel_col = g.n("HueSaturation", {"Saturation": 0.2, "Value": 1.6, "Color": base_col}).outputs[0]
            bare_col = g.mix(rust, steel_col, rx["diff"])
            rr = g.n("SeparateColor", {0: rx["rough"]}).outputs[0]
            bare_rough = g.mix(rust, g.math("MULTIPLY", rval, 0.7), rr, "FLOAT")
            metallic = g.math("MULTIPLY", g.math("SUBTRACT", 1.0, rust), g.math("SUBTRACT", 1.0, paint))
            normal = g.mix(rust, normal, rx["normal"], "VECTOR")
            rh = g.n("SeparateColor", {0: rx["disp"]}).outputs[0]
            disp_h = g.math("ADD", hval, g.math("MULTIPLY", rust, g.math("MULTIPLY", rh, 0.4)))
        # paint: knob colour, semi-gloss, follows the surface underneath but softened; slightly raised
        # aged paint: chalky/faded in patches (+-12% value, a little desaturated)
        fade = g.noise(pos, 4.0, detail=5.0)
        paint_col = g.n("HueSaturation", {"Color": k_col, "Saturation": g.ramp(fade, 0.3, 0.7, 1.0, 0.85),
                                          "Value": g.ramp(fade, 0.3, 0.7, 0.9, 1.12)}).outputs[0]
        paint_rough = g.math("ADD", 0.38, g.math("MULTIPLY", g.noise(uv, 40.0), 0.15))
        if spec.get("rust"):
            # rust bleeds out of chips and runs down over the paint as thin brown streaks
            svec = g.n("VectorMath", {0: pos, 1: (35.0, 35.0, 1.2)}, operation="MULTIPLY").outputs[0]
            bleed = g.math("MULTIPLY", g.ramp(g.noise(svec, 1.0, detail=4.0), 0.55, 0.75),
                           g.math("MINIMUM", g.math("MULTIPLY", k_rust, 1.6), 0.8))
            paint_col = g.mix(bleed, paint_col, (0.12, 0.05, 0.02))
            paint_rough = g.mix(bleed, paint_rough, 0.75, "FLOAT")
        base_col = g.mix(paint, bare_col, paint_col)
        rval = g.mix(paint, bare_rough, paint_rough, "FLOAT")
        flat_n = g.n("NormalMap", {"Strength": 1.2 if spec.get("metal") else 0.6, "Color": tx["nor_gl"]}).outputs[0]
        # orange peel: paint is never perfectly smooth (tiny bumps, ~1 mm)
        peel = g.n("Bump", {"Height": g.noise(pos, 700.0, detail=2.0), "Strength": 0.12, "Distance": 0.0005,
                            "Normal": flat_n})
        normal = g.mix(paint, normal, peel.outputs[0], "VECTOR")
        disp_h = g.math("ADD", disp_h, g.math("MULTIPLY", paint, 0.08))
        tint = (1.0, 1.0, 1.0)  # on paintable materials the colour knob is the paint colour
        # rust is porous (takes up water and darkens), bare steel is not
        bare_poro = g.math("MULTIPLY", rust, 0.7) if spec.get("rust") else spec["poro"]
        poro = g.mix(paint, bare_poro, 0.08, "FLOAT")
    else:
        poro = spec["poro"]

    if spec.get("joint_moss"):
        # 12-12 (Rafi: "kijk hoe echt onkruid en mos eruit ziet"): old Dutch pavement has moss and algae in the joints,
        # dark green to near black, thick in patches and thin elsewhere, and grit; knob_moss 0 leaves the tile as it was
        k_moss = knob(g, "knob_moss", 0.0)
        pos = g.n("NewGeometry").outputs["Position"]
        # the scan's own joints are 3-5 mm and read as clean grout; moss swells out of them 0.5-2 cm. Distance to the
        # joint grid in UV metres: 30 cm tiles, joints at u = 0 and v = 0.297 (mod 0.3), checked in a top-down render
        uvs = g.n("SeparateXYZ", {0: uv})
        def jdist(c, off):
            f = g.math("FRACT", g.math("ADD", g.math("DIVIDE", c, 0.3), off))
            return g.math("MULTIPLY", g.math("ABSOLUTE", g.math("SUBTRACT", f, 0.5)), 0.3)
        d = g.math("MINIMUM", jdist(uvs.outputs[0], 0.5), jdist(uvs.outputs[1], 0.5 - 0.297 / 0.3))
        patch = g.ramp(g.noise(pos, 0.9, detail=3.0), 0.38, 0.62)  # where it is thick (metres across)
        fine = g.ramp(g.noise(pos, 25.0, detail=5.0, rough=0.75), 0.4, 0.62)
        amount = g.math("MULTIPLY", k_moss, g.math("ADD", 0.25, g.math("MULTIPLY", patch, 0.75)))
        width = g.math("ADD", 0.0015, g.math("MULTIPLY", g.math("MULTIPLY", amount, fine), 0.011))   # stays in the joint
        joint = g.ramp(g.math("DIVIDE", d, width), 1.0, 0.55)       # ragged edge from the fine noise
        moss = g.math("MINIMUM", g.math("MULTIPLY", joint, g.math("MINIMUM", g.math("MULTIPLY", amount, 2.0), 1.0)), 1.0)
        moss_col = g.mix(g.ramp(g.noise(pos, 4.0, detail=3.0), 0.4, 0.65), (0.03, 0.06, 0.012), (0.08, 0.14, 0.025))   # dark to fresh green
        grime = g.math("MULTIPLY", g.ramp(g.math("DIVIDE", d, 0.006), 1.0, 0.3), g.math("MULTIPLY", k_moss, 0.7))
        base_col = g.mix(grime, base_col, (0.06, 0.055, 0.045))     # every joint is dark with dirt, moss or not
        base_col = g.mix(moss, base_col, moss_col)
        rval = g.mix(moss, rval, 0.92, "FLOAT")
        # a grey-green algae film creeps a few mm onto the tile edges where the moss is thick
        film = g.math("MULTIPLY", g.math("MULTIPLY", g.ramp(g.math("DIVIDE", d, width), 2.2, 1.0), g.math("MULTIPLY", amount, 0.3)),
                      g.math("SUBTRACT", 1.0, moss))
        base_col = g.mix(film, base_col, (0.12, 0.13, 0.09))
    w = g.n("Group")
    w.node_tree = weather_group()
    for key, val in [("Color", base_col), ("Rough", rval), ("Height", hval), ("AO", ao), ("Tint", tint),
                     ("Wear", k_wear), ("Dirt", k_dirt), ("Wet", k_wet), ("DirtColor", spec["dirt"]),
                     ("Porosity", poro), ("WornRough", spec["worn_rough"])]:
        g.feed(w.inputs[key], val)
    flatn = g.n("NewGeometry").outputs["Normal"]
    bsdf = g.n("BsdfPrincipled", {"Base Color": w.outputs["Color"], "Roughness": w.outputs["Rough"],
                                  "Metallic": metallic,
                                  "Normal": g.mix(w.outputs["Flat"], normal, flatn, "VECTOR")})
    # puddles fill the low spots: flatten displacement there too
    disp_h = g.mix(w.outputs["Flat"], disp_h, g.math("MAXIMUM", disp_h, 0.5), "FLOAT")
    disp = g.n("Displacement", {"Height": disp_h, "Midlevel": 0.5, "Scale": spec["disp"]})
    out = t.nodes.new("ShaderNodeOutputMaterial")
    t.links.new(bsdf.outputs[0], out.inputs["Surface"])
    t.links.new(disp.outputs[0], out.inputs["Displacement"])
    m["tex"] = spec["tex"]
    return m


def build_glass(name, spec):
    """Thin-wall float glass (6 mm pane as a single plane). wear = fine scratches, dirt = dust film (bottom corners,
    edges), wet = droplets and runs. color = transmission tint."""
    m = new_material(name)
    t = m.node_tree
    g = G(t)
    k_col = knob(g, "knob_color", (0.93, 0.97, 0.95))
    k_wear, k_dirt, k_wet = (knob(g, f"knob_{k}", 0.0) for k in ("wear", "dirt", "wet"))
    pos = g.n("NewGeometry").outputs["Position"]
    uv = g.n("UVMap", uv_map="UVMap").outputs[0]
    uvs = g.n("SeparateXYZ", {0: uv})
    # dust: more near the bottom edge and corners of the pane, mottled
    edge = g.math("MINIMUM", g.math("MINIMUM", uvs.outputs[0], g.math("SUBTRACT", 2.0, uvs.outputs[0])),
                  g.math("MINIMUM", uvs.outputs[1], g.math("SUBTRACT", 2.0, uvs.outputs[1])))
    near_edge = g.ramp(edge, 0.25, 0.0)
    bottom = g.ramp(uvs.outputs[1], 0.8, 0.0)
    mott = g.noise(pos, 6.0, detail=8.0, rough=0.65)
    dsrc = g.math("ADD", g.math("ADD", g.math("MULTIPLY", near_edge, 0.5), g.math("MULTIPLY", bottom, 0.35)),
                  g.math("MULTIPLY", mott, 0.5))
    dust = g.math("MULTIPLY", g.ramp(g.math("SUBTRACT", dsrc, g.math("SUBTRACT", 1.1, k_dirt)), -0.3, 0.3),
                  g.math("MULTIPLY", k_dirt, 0.6))
    # scratches: long thin random lines (stretched noise -> thin band)
    svec = g.n("VectorMath", {0: pos, 1: (2.0, 2.0, 220.0)}, operation="MULTIPLY").outputs[0]
    sc = g.ramp(g.math("ABSOLUTE", g.math("SUBTRACT", g.noise(svec, 1.0, detail=1.0), 0.5)), 0.006, 0.0)
    scratch = g.math("MULTIPLY", sc, g.math("MULTIPLY", k_wear, g.ramp(g.noise(pos, 3.0), 0.45, 0.6)))
    rough = g.math("ADD", g.math("MULTIPLY", scratch, 0.35), g.math("MULTIPLY", dust, 0.6))
    # droplets: voronoi cells -> round bumps; only some cells carry a drop; runs below larger drops
    vor = g.n("TexVoronoi", {"Vector": pos, "Scale": 90.0, "Randomness": 1.0}, feature="F1")
    dist = vor.outputs["Distance"]
    has = g.math("GREATER_THAN", g.n("SeparateColor", {0: vor.outputs["Color"]}).outputs[0],
                 g.math("SUBTRACT", 1.0, g.math("MULTIPLY", k_wet, 0.8)))
    drop = g.math("MULTIPLY", g.ramp(dist, 0.32, 0.0), has)
    rvec = g.n("VectorMath", {0: pos, 1: (60.0, 60.0, 1.5)}, operation="MULTIPLY").outputs[0]
    run = g.math("MULTIPLY", g.ramp(g.noise(rvec, 1.0, detail=1.0), 0.62, 0.68), g.ramp(k_wet, 0.5, 1.0))
    water = g.math("MAXIMUM", drop, g.math("MULTIPLY", run, 0.6))
    bump = g.n("Bump", {"Height": water, "Strength": 0.9, "Distance": 0.002})
    glass = g.n("BsdfPrincipled", {"Base Color": k_col, "Roughness": rough, "IOR": 1.52,
                                   "Transmission Weight": 1.0, "Normal": bump.outputs[0]})
    try:
        sock(glass.inputs, "Thin Wall").default_value = True
    except KeyError:
        pass
    grime = g.n("BsdfPrincipled", {"Base Color": spec["dirt"], "Roughness": 1.0})
    mixs = g.n("MixShader", {0: g.math("MINIMUM", dust, 0.85), 1: glass.outputs[0], 2: grime.outputs[0]})
    out = t.nodes.new("ShaderNodeOutputMaterial")
    t.links.new(mixs.outputs[0], out.inputs["Surface"])
    m["glass"] = True
    return m


# ---------------------------------------------------------------------------- knobs


def set_knobs(mat, **k):
    names = {"color": "knob_color", "wear": "knob_wear", "dirt": "knob_dirt", "wet": "knob_wet",
             "paint": "knob_paint", "rust": "knob_rust"}
    for key, val in k.items():
        node = mat.node_tree.nodes.get(names[key])
        if node is None:
            raise KeyError(f"{mat.name} has no knob {key}")
        node.outputs[0].default_value = (*val, 1.0) if isinstance(val, tuple) else val


def get_knobs(mat):
    out = {}
    for n in mat.node_tree.nodes:
        if n.name.startswith("knob_"):
            v = n.outputs[0].default_value
            out[n.name[5:]] = tuple(round(x, 3) for x in v[:3]) if n.type == "RGB" else round(v, 3)
    return out


def apply_preset(preset):
    mat_name, knobs = PRESETS[preset]
    mat = build(mat_name)
    defaults = {"wear": 0.0, "dirt": 0.0, "wet": 0.0}
    if "knob_paint" in mat.node_tree.nodes:
        defaults["paint"] = 0.0
    if "knob_rust" in mat.node_tree.nodes:
        defaults["rust"] = 0.0
    defaults["color"] = MATERIALS[mat_name].get("tint", (0.93, 0.97, 0.95) if mat_name == "glas" else (1.0, 1.0, 1.0))
    set_knobs(mat, **{**defaults, **knobs})
    return mat


def _selftest():
    m = apply_preset("metaal_roestig")
    k = get_knobs(m)
    assert k["rust"] == 0.75 and k["paint"] == 0.35, k
    set_knobs(m, wet=0.5)
    assert get_knobs(m)["wet"] == 0.5
    for name in MATERIALS:
        build(name)
    assert len([m for m in bpy.data.materials if m.name in MATERIALS]) == len(MATERIALS)
    print("[matlib] selftest ok:", ", ".join(MATERIALS))


if __name__ == "__main__":
    _selftest()
    out = ROOT / "assets" / "materials" / "matlib.blend"
    out.parent.mkdir(parents=True, exist_ok=True)
    for m in bpy.data.materials:
        m.use_fake_user = True
    bpy.ops.wm.save_as_mainfile(filepath=str(out))
    print("[matlib] saved", out)
