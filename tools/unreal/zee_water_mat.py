"""The North Sea surface (07-12: the canal water M_Water made the sea a flat mirror): M_Zee, three panning layers of
the city's ripple normal at swell / chop / ripple scale, stronger than the canals, fading to a calmer far sea (no
tiling glitter at the horizon), grey-green deep water and white foam where the combined slope is steep.
Put on SM_zee_water (tools/city/zee_export.py, LAB_BUILDING=zee import_basis.py). Headless:
  LAB_UEPROJ=... python tools/unreal/run_ue.py zee_water "Zee water" "x" --cmd tools/unreal/zee_water_mat.py
"""
import os
import pathlib
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = "1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import build_level as bl  # noqa: E402

bl.G = "/Game/Zee"
mel, eal = bl.mel, bl.eal
E = unreal.MaterialProperty
tex = bl.ripple_texture()             # the canal water's tiling ripple normal (made from sines, no image), as /Game/Zee

NORMAL = r"""
// three layers (swell, chop, ripple) of the ripple normal; far away only the swell, flattened (horizon calm)
float d = length(wp - cam);
float near = saturate(1.0 - d / 25000.0);
float2 s = a.xy * 1.0 + b.xy * 0.65 * lerp(0.4, 1.0, near) + c.xy * 0.4 * near;
s *= Strength * lerp(0.35, 1.0, near);
return normalize(float3(s, 1.0));
"""
COLOUR = r"""
// deep grey-green North Sea, lighter on the wave faces; foam on the steepest bits (whitecaps), fading with distance
float slope = length(n.xy);
float d = length(wp - cam);
float foam = smoothstep(FoamAt, FoamAt + 0.12, slope) * saturate(1.0 - d / 8000.0) * Foam;
float3 c = lerp(Deep, Shallow, saturate(slope * 2.0));
return lerp(c, float3(0.62, 0.64, 0.62), foam);
"""


def layer(m, mask, i, scale, sx, sy):
    mul = bl.expr(m, unreal.MaterialExpressionMultiply, -900, i * 240)
    mel.connect_material_expressions(mask, "", mul, "A")
    mel.connect_material_expressions(bl.expr(m, unreal.MaterialExpressionConstant, -1100, 100 + i * 240, r=scale), "",
                                     mul, "B")
    pan = bl.expr(m, unreal.MaterialExpressionPanner, -700, i * 240, speed_x=sx, speed_y=sy)
    mel.connect_material_expressions(mul, "", pan, "Coordinate")
    s = bl.expr(m, unreal.MaterialExpressionTextureSample, -500, i * 240, texture=tex,
                sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    mel.connect_material_expressions(pan, "", s, "UVs")
    return s


def wire(c, ins):
    for k, (n, src) in enumerate(ins):
        e, pin = src if isinstance(src, tuple) else (src, "")
        mel.connect_material_expressions(e, pin, c, n)


def scalar(m, n, v, y):
    return bl.expr(m, unreal.MaterialExpressionScalarParameter, -500, y, parameter_name=n, default_value=v)


def vector(m, n, v, y):
    return bl.expr(m, unreal.MaterialExpressionVectorParameter, -500, y, parameter_name=n,
                   default_value=unreal.LinearColor(*v, 1.0))


m = bl.new_material("M_Zee")
m.set_editor_property("tangent_space_normal", False)    # world normal: the 1 km quads' own tangents showed as seams
wp = bl.expr(m, unreal.MaterialExpressionWorldPosition, -1500, 0)
cam = bl.expr(m, unreal.MaterialExpressionCameraPositionWS, -1500, 200)
mask = bl.expr(m, unreal.MaterialExpressionComponentMask, -1300, 0, r=True, g=True, b=False, a=False)
mel.connect_material_expressions(wp, "", mask, "")
# swell ~14 m, chop ~4.5 m, ripple ~1.3 m (the texture's waves are 2-9 cycles over the tile)
a, b, c = (layer(m, mask, i, sc, sx, sy) for i, (sc, sx, sy) in
           enumerate(((1 / 1400.0, 0.006, 0.003), (1 / 450.0, -0.012, 0.009), (1 / 130.0, 0.02, -0.016))))
n = bl.custom(m, -200, 0, NORMAL, ["a", "b", "c", "wp", "cam", "Strength"])
wire(n, [("a", (a, "RGB")), ("b", (b, "RGB")), ("c", (c, "RGB")), ("wp", wp), ("cam", cam),
         ("Strength", scalar(m, "Strength", 1.1, 700))])
mel.connect_material_property(n, "", E.MP_NORMAL)
col = bl.custom(m, -200, 400, COLOUR, ["n", "wp", "cam", "Deep", "Shallow", "Foam", "FoamAt"])
wire(col, [("n", n), ("wp", wp), ("cam", cam), ("Deep", vector(m, "Deep", (0.012, 0.024, 0.026), 800)),
           ("Shallow", vector(m, "Shallow", (0.03, 0.055, 0.052), 900)), ("Foam", scalar(m, "Foam", 0.8, 1000)),
           ("FoamAt", scalar(m, "FoamAt", 0.55, 1100))])
mel.connect_material_property(col, "", E.MP_BASE_COLOR)
mel.connect_material_property(scalar(m, "Rough", 0.07, 1200), "", E.MP_ROUGHNESS)
mel.recompile_material(m)
eal.save_loaded_asset(m)
sm = unreal.load_asset("/Game/Stad/Meshes/SM_zee_water")
slots = list(sm.get_editor_property("static_materials"))
for s in slots:
    s.set_editor_property("material_interface", m)
sm.set_editor_property("static_materials", slots)
ns = sm.get_editor_property("nanite_settings")     # 07-12 v4: as Nanite the flat sea showed dashed lines on every
ns.set_editor_property("enabled", False)              # triangle edge (also the 100 m ones); a plain 20k-tri plane is cheap
sm.set_editor_property("nanite_settings", ns)
eal.save_loaded_asset(sm)
unreal.log_warning(f"[ue] zee water: M_Zee on {len(slots)} slots of SM_zee_water (ripple {tex.get_path_name()})")


def copy_instance(dst, src):
    """dst gets src's parent and parameter values (08-12: the dike ground MI_Zee_Z_zode as the city lawn's ground)."""
    dst.set_editor_property("parent", src.get_editor_property("parent"))
    for get_names, get_v, set_v in (
            (mel.get_texture_parameter_names, mel.get_material_instance_texture_parameter_value,
             mel.set_material_instance_texture_parameter_value),
            (mel.get_vector_parameter_names, mel.get_material_instance_vector_parameter_value,
             mel.set_material_instance_vector_parameter_value),
            (mel.get_scalar_parameter_names, mel.get_material_instance_scalar_parameter_value,
             mel.set_material_instance_scalar_parameter_value)):
        for n in get_names(src):
            set_v(dst, n, get_v(src, n))
    mel.update_material_instance(dst)
    eal.save_loaded_asset(dst)


# the dike's grass slopes: the mown city lawn's ground (dark, matte, made to sit under the gazon blades) instead of the
# review's weiland scan, which read mint green at a grazing angle beyond the blades
dike = unreal.load_asset("/Game/Stad/Materials/Instances/MI_Zee_Z_zode")
lawn = unreal.load_asset("/Game/Stad2Tegels/Materials/Instances/MI_Real_grass")
if dike and lawn:
    copy_instance(dike, lawn)
    unreal.log_warning("[ue] zee: MI_Zee_Z_zode = MI_Real_grass ground")
# armour rock and pier core: darker (the beton scan tinted 0.42 came out light beige in the sun)
rock = unreal.load_asset("/Game/Stad/Materials/Instances/MI_Zee_Z_breuksteen")
if rock:
    mel.set_material_instance_vector_parameter_value(rock, "Tint", unreal.LinearColor(0.16, 0.165, 0.18, 1.0))
    mel.update_material_instance(rock)
    eal.save_loaded_asset(rock)
    unreal.log_warning("[ue] zee: MI_Zee_Z_breuksteen darker")
# the pier deck, quay and steps (Z_beton): darker weathered concrete instead of the fresh pale grey (review 08-12)
deck = unreal.load_asset("/Game/Stad/Materials/Instances/MI_Zee_Z_beton")
if deck:
    names = [str(n) for n in mel.get_vector_parameter_names(deck)]
    if "Tint" in names:
        mel.set_material_instance_vector_parameter_value(deck, "Tint", unreal.LinearColor(0.3, 0.3, 0.29, 1.0))
        mel.update_material_instance(deck)
        eal.save_loaded_asset(deck)
        unreal.log_warning("[ue] zee: MI_Zee_Z_beton darker")
    else:
        unreal.log_warning(f"[ue] zee: MI_Zee_Z_beton has no Tint ({names})")

