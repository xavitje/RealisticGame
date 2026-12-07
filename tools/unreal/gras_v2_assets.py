"""Grass v2 assets (07-12): the gras_zode.py blade patches as Nanite meshes, the blade material M_GrasBlad and one
instance per kind (gazon = mown city lawn, weide = pasture/verge). Headless:
  LAB_UEPROJ=... python tools/unreal/run_ue.py gras_assets "Gras v2" "x" --cmd tools/unreal/gras_v2_assets.py
Then polder_pcg.py places them (kinds gazon / zode).
"""
import os
import pathlib
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = "1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import build_level as bl  # noqa: E402

bl.G = "/Game/Gras"
SRC = ROOT / "unreal" / "export" / "gras"
mel, eal = bl.mel, bl.eal
E = unreal.MaterialProperty

COLOUR = r"""
// vc: R height 0..1, G random per blade, B dry per blade. Large dry/green patches from a cheap value noise.
float t = vc.r;
float2 p = wp.xy / (PatchSize * 100.0);
float2 i = floor(p), f = frac(p);
f = f * f * (3.0 - 2.0 * f);
float h00 = frac(sin(dot(i, float2(127.1, 311.7))) * 43758.5);
float h10 = frac(sin(dot(i + float2(1, 0), float2(127.1, 311.7))) * 43758.5);
float h01 = frac(sin(dot(i + float2(0, 1), float2(127.1, 311.7))) * 43758.5);
float h11 = frac(sin(dot(i + float2(1, 1), float2(127.1, 311.7))) * 43758.5);
float n = lerp(lerp(h00, h10, f.x), lerp(h01, h11, f.x), f.y);
float3 c = lerp(Root, Tip, pow(saturate(t), 0.8));
c *= lerp(1.0 - VarAmt, 1.0 + VarAmt, vc.g);                          // per blade value
c = lerp(c, c.gbr * float3(0.9, 1.0, 1.0) + c * 0.1, (vc.g - 0.5) * VarAmt);   // slight hue shift
float dry = saturate(vc.b * 0.8 + (n - 0.5) * DryPatch * 2.0);
c = lerp(c, Dry * lerp(0.55, 1.0, t), dry);
c *= lerp(0.85, 1.1, n) * lerp(1.0 - PatchVar, 1.0 + PatchVar, pr);    // patches; per instance (0.6 m) value
float3 lf = Leaf * lerp(0.8, 1.2, vc.g) * lerp(0.9, 1.1, n);          // clover / weed leaves (vertex alpha 1)
return max(lerp(c, lf, saturate(sp)), 0.0);
"""
WIND = r"""
float s = sin(time * Speed + dot(wp.xy, float2(0.011, 0.007))) * 0.6 + sin(time * Speed * 2.3 + dot(wp.xy, float2(-0.023, 0.017))) * 0.4;
float2 d = float2(0.8, 0.6);
float3 o = float3(d * (s * 0.5 + 0.5) * Amp * t * t, 0.0);
// sink the blades into the ground with distance instead of popping at the cull (v3 07-12: a hard line at ~30 m)
float f = saturate((length(wp - cam) - FadeStart) / (FadeEnd - FadeStart));
o.z -= (wp.z - op.z) * f;
return o;
"""


def scalar(m, name, v, x, y):
    return bl.expr(m, unreal.MaterialExpressionScalarParameter, x, y, parameter_name=name, default_value=v)


def vector(m, name, v, x, y):
    return bl.expr(m, unreal.MaterialExpressionVectorParameter, x, y, parameter_name=name,
                   default_value=unreal.LinearColor(*v, 1.0))


def custom(m, x, y, code, ins, out):
    c = bl.custom(m, x, y, code, [n for n, _ in ins], out)
    for k, (_, src) in enumerate(ins):
        e, pin = src if isinstance(src, tuple) else (src, "")
        mel.connect_material_expressions(e, pin, c, ins[k][0])
    return c


def material(name="M_GrasBlad", wind=True):
    """wind=False (M_GrasBlad_stil, mown lawn): no world position offset, so Nanite and the virtual shadow cache treat
    the lawn as static (the v1 test: 34 fps on the lawn, 17-21 in the windy pasture)."""
    m = bl.new_material(name)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("tangent_space_normal", False)
    m.set_editor_property("used_with_nanite", True)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    vc = bl.expr(m, unreal.MaterialExpressionVertexColor, -1200, 0)
    wp = bl.expr(m, unreal.MaterialExpressionWorldPosition, -1200, 200)
    col = custom(m, -500, 0, COLOUR, [
        ("vc", vc), ("wp", wp), ("Root", vector(m, "Root", (0.025, 0.05, 0.012), -900, -300)),
        ("Tip", vector(m, "Tip", (0.11, 0.19, 0.045), -900, -200)), ("Dry", vector(m, "Dry", (0.28, 0.25, 0.12), -900, -100)),
        ("VarAmt", scalar(m, "VarAmt", 0.18, -900, 0)), ("DryPatch", scalar(m, "DryPatch", 0.3, -900, 100)),
        ("PatchSize", scalar(m, "PatchSize", 14.0, -900, 200)), ("PatchVar", scalar(m, "PatchVar", 0.08, -900, 260)),
        ("pr", bl.expr(m, unreal.MaterialExpressionPerInstanceRandom, -1200, 300)), ("sp", (vc, "A")),
        ("Leaf", vector(m, "Leaf", (0.022, 0.055, 0.02), -900, 320))], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    mel.connect_material_property(col, "", E.MP_BASE_COLOR)
    tr = bl.expr(m, unreal.MaterialExpressionMultiply, -200, 300)
    mel.connect_material_expressions(col, "", tr, "A")
    mel.connect_material_expressions(scalar(m, "Trans", 0.35, -400, 400), "", tr, "B")
    mel.connect_material_property(tr, "", E.MP_SUBSURFACE_COLOR)
    # normal: the blade normal pulled up, so a field shades like a soft surface (no black backs, no glitter)
    nrm = custom(m, -500, 500, "return normalize(lerp(n, float3(0, 0, 1), Up));",
                 [("n", bl.expr(m, unreal.MaterialExpressionVertexNormalWS, -800, 500)),
                  ("Up", scalar(m, "UpBias", 0.55, -800, 600))], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    mel.connect_material_property(nrm, "", E.MP_NORMAL)
    ao = custom(m, -500, 700, "return lerp(Base, 1.0, saturate(vc.r));",
                [("vc", vc), ("Base", scalar(m, "RootAO", 0.35, -800, 750))], unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    mel.connect_material_property(ao, "", E.MP_AMBIENT_OCCLUSION)
    mel.connect_material_property(scalar(m, "Rough", 0.62, -300, 850), "", E.MP_ROUGHNESS)
    mel.connect_material_property(scalar(m, "Spec", 0.35, -300, 950), "", E.MP_SPECULAR)
    if not wind:
        mel.recompile_material(m)
        eal.save_loaded_asset(m)
        return m
    tm = bl.expr(m, unreal.MaterialExpressionTime, -800, 1100)
    vcr = bl.expr(m, unreal.MaterialExpressionComponentMask, -800, 1200, r=True, g=False, b=False, a=False)
    mel.connect_material_expressions(vc, "", vcr, "")
    wind = custom(m, -500, 1100, WIND, [("time", tm), ("wp", wp), ("t", vcr), ("Amp", scalar(m, "WindAmp", 2.0, -800, 1300)),
                                       ("Speed", scalar(m, "WindSpeed", 1.6, -800, 1400)),
                                       ("cam", bl.expr(m, unreal.MaterialExpressionCameraPositionWS, -800, 1500)),
                                       ("op", bl.expr(m, unreal.MaterialExpressionObjectPositionWS, -800, 1600)),
                                       ("FadeStart", scalar(m, "FadeStart", 1800.0, -800, 1700)),
                                       ("FadeEnd", scalar(m, "FadeEnd", 3000.0, -800, 1800))],
                  unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    mel.connect_material_property(wind, "", E.MP_WORLD_POSITION_OFFSET)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    return m


INST = dict(   # mown lawn: even, fresh, little straw, no wind; pasture: rougher, more dry blades and patches, wind
    # v2 07-12: v1 tips read lime/yellow next to real lawns: darker, bluer greens
    gazon=dict(Root=(0.018, 0.036, 0.012), Tip=(0.05, 0.10, 0.028), Dry=(0.15, 0.15, 0.08), VarAmt=0.14, DryPatch=0.1,
               PatchSize=7.0, PatchVar=0.07),
    weide=dict(Root=(0.02, 0.036, 0.012), Tip=(0.065, 0.12, 0.035), Dry=(0.22, 0.2, 0.11), VarAmt=0.22, DryPatch=0.3,
               PatchSize=16.0, PatchVar=0.12, WindAmp=3.0),
)


def mesh(path, mi):
    opts = unreal.FbxImportUI()
    for k, v in dict(import_mesh=True, import_materials=False, import_textures=False, import_as_skeletal=False).items():
        opts.set_editor_property(k, v)
    sd = opts.static_mesh_import_data
    for k, v in dict(combine_meshes=True, build_nanite=False, generate_lightmap_u_vs=False, auto_generate_collision=False,
                     import_uniform_scale=1.0, vertex_color_import_option=unreal.VertexColorImportOption.REPLACE).items():
        sd.set_editor_property(k, v)
    res = bl.import_file(path, f"{bl.G}/Meshes", opts, name=path.stem)
    sm = next(r for r in res if isinstance(r, unreal.StaticMesh))
    sm.set_material(0, mi)
    body = sm.get_editor_property("body_setup")
    if body:
        body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    ns = sm.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", True)
    ns.set_editor_property("shape_preservation", unreal.NaniteShapePreservation.PRESERVE_AREA)  # thin blades keep their area
    sm.set_editor_property("nanite_settings", ns)
    eal.save_loaded_asset(sm)
    bl.log("gras mesh", sm.get_path_name(), sm.get_num_triangles(0) if hasattr(sm, "get_num_triangles") else "")
    return sm


def main():
    mats = dict(gazon=material("M_GrasBlad_stil", wind=False), weide=material())
    for kind, p in INST.items():
        mi = bl.instance(f"Gras_{kind}", mats[kind], p)
        for f in sorted(SRC.glob(f"SM_Gras_{kind}_*.fbx")):
            mesh(f, mi)
    bl.log("gras v2 assets done")


main()
