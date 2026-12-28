"""Round 3b (Rafi 28-12: cars and water "much nicer" in GTA V, Mafia and Red Dead): in place, so every mesh keeps its material.
  cars  M_CarPaint and the lacquer of the two drivable cars get a clear coat: a sharp mirror over a duller colour
  water every canal M_Water: three layers of ripples that move over each other instead of a still mirror, olive green, rain rings
  python tools/unreal/run_ue.py mooier "Auto's en water" "bijwerken" --cmd tools/unreal/mooier.py --timeout 1800
  LAB_GOLF=0.5 = how strong the ripples are. Needs MPC_Weer (import_regen.py) first."""
import os

import unreal

eal, mel, MP = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.MaterialProperty
MAT = "/Game/Life/Materials"


def expr(m, cls, x, y, **props):
    e = mel.create_material_expression(m, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def custom(m, x, y, code, links):
    e = expr(m, unreal.MaterialExpressionCustom, x, y, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    ins = [unreal.CustomInput() for _ in links]
    for i, n in zip(ins, links):
        i.set_editor_property("input_name", n)
    e.set_editor_property("inputs", ins)
    e.set_editor_property("code", code)
    for n, (src, pin) in links.items():
        assert mel.connect_material_expressions(src, pin, e, n), n
    return e


def flat(m, cls, y):
    t = expr(m, unreal.MaterialExpressionTruncateLWC, -900, y)
    assert mel.connect_material_expressions(expr(m, cls, -1100, y), "", t, "")
    return t, ""


def lacquer(m):
    if m.get_editor_property("shading_model") == unreal.MaterialShadingModel.MSM_CLEAR_COAT:
        return
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_CLEAR_COAT)
    # the coat itself stays at its defaults (full coat, roughness 0.1): Python does not know those two outputs
    for y, (prop, v) in enumerate(((MP.MP_METALLIC, 0.2), (MP.MP_ROUGHNESS, 0.4))):
        assert mel.connect_material_property(expr(m, unreal.MaterialExpressionConstant, -700, 700 + 80 * y, r=v), "", prop), prop
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    unreal.log_warning(f"[mooier] lak {m.get_path_name()}")


def lens(m):
    """The Octavia has one glass for the headlights and over its tail lamps: white in front (+X), red at the back."""
    if "Lens" in [str(n) for n in mel.get_scalar_parameter_names(m)]:
        return
    glow = mel.get_material_property_input_node(m, MP.MP_EMISSIVE_COLOR)
    assert glow, m.get_path_name()
    e = custom(m, 0, 450, """
// a lamp has a bright heart where you look into it and a dim rim; the mirrors (the middle of the car) have none
float3 front = lerp(0.35, 3.0, pow(saturate(dot(N, V)), 6.0));
return E * lerp(1.0, P.x > 140.0 ? front : P.x < -140.0 ? float3(0.5, 0, 0) : 0.0, Lens);""", {
        "N": (expr(m, unreal.MaterialExpressionPixelNormalWS, -250, 850), ""),
        "V": (expr(m, unreal.MaterialExpressionCameraVectorWS, -250, 950), ""),
        "E": (glow, mel.get_material_property_input_node_output_name(m, MP.MP_EMISSIVE_COLOR)),
        "P": (expr(m, unreal.MaterialExpressionLocalPosition, -250, 600), ""),
        "Lens": (expr(m, unreal.MaterialExpressionScalarParameter, -250, 750, parameter_name="Lens"), "")})
    assert mel.connect_material_property(e, "", MP.MP_EMISSIVE_COLOR)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)


lens(unreal.load_asset(f"{MAT}/M_CarFlat"))
lacquer(unreal.load_asset(f"{MAT}/M_CarPaint"))
for src, dst, car in (("M_CarFlat", "M_CarLak", "vlucht_octavia"), ("M_CarMap", "M_CarLakMap", "politie_touran")):
    if not eal.does_asset_exist(f"{MAT}/{dst}"):
        assert eal.duplicate_asset(f"{MAT}/{src}", f"{MAT}/{dst}")
        lacquer(unreal.load_asset(f"{MAT}/{dst}"))
    mi = unreal.load_asset(f"/Game/Life/CarsLean/{car}/MI_{car}_lak")
    assert mi, car
    mel.set_material_instance_parent(mi, unreal.load_asset(f"{MAT}/{dst}"))
    mel.update_material_instance(mi)
    eal.save_loaded_asset(mi)

NORMAL = """
float d = length(WP - Cam), near = saturate(1.0 - d / 12000.0);
float2 s = (A.xy * 0.8 + B.xy * 0.7 * lerp(0.4, 1.0, near) + C.xy * 0.45 * near) * Strength;
float2 ring = 0;
if (Hard > 0.0 && d < 4000.0)
{
    struct FRing { float r(float2 p) { return frac(sin(dot(fmod(p, 512.0), float2(127.1, 311.7))) * 43758.5453); } } H;
    for (int k = 0; k < 2; k++)
    {
        float2 q = WP.xy / 28.0 + k * float2(0.37, 0.71), c = floor(q);
        float age = frac(T * 1.1 + H.r(c + k * 19.0));
        float2 at = frac(q) - 0.5 - 0.35 * (float2(H.r(c + 3.0), H.r(c + 7.0)) - 0.5);
        float l = length(at), w = (l - age * 0.4) * 34.0;
        ring += normalize(at + 0.0001) * sin(w) * exp(-w * w * 0.12) * (1.0 - age) * step(H.r(c + 11.0), Hard);
    }
}
return normalize(float3(s + ring * 0.3 * saturate(2.0 - d / 2000.0), 1.0));
"""
# canal water: dark olive, a little lighter on the faces of the ripples
COLOUR = "return lerp(float3(0.010, 0.016, 0.009), float3(0.030, 0.042, 0.022), saturate(length(N.xy) * 2.5));"

reg = unreal.AssetRegistryHelpers.get_asset_registry()
reg.scan_paths_synchronous(["/Game"], True)
weer = unreal.load_asset("/Game/Lab/Sky/MPC_Weer")
assert weer, "run import_regen.py first"
waters = [d.get_asset() for d in reg.get_assets_by_class(unreal.TopLevelAssetPath("/Script/Engine", "Material")) if str(d.asset_name) == "M_Water"]
for m in waters:
    tex = [unreal.load_asset(m.get_path_name().split("/Materials/")[0] + "/Textures/T_T_WaterRipple")]      # get_used_textures is empty in a commandlet
    assert tex[0], f"{m.get_path_name()}: no ripple texture"
    while (left := mel.get_num_material_expressions(m)):       # one call skips nodes: it deletes from the list it walks
        mel.delete_all_material_expressions(m)
        assert mel.get_num_material_expressions(m) < left, m.get_path_name()
    m.set_editor_property("tangent_space_normal", False)      # one flow over all the water planes, whatever way they lie
    wp = flat(m, unreal.MaterialExpressionWorldPosition, 0)
    xy = expr(m, unreal.MaterialExpressionComponentMask, -700, 0, r=True, g=True, b=False, a=False)
    mel.connect_material_expressions(wp[0], "", xy, "")
    layers = []
    for i, (cm, sx, sy) in enumerate(((800.0, 0.010, 0.006), (230.0, -0.022, 0.015), (75.0, 0.03, -0.035))):
        mul = expr(m, unreal.MaterialExpressionMultiply, -500, 200 * i, const_b=1.0 / cm)
        mel.connect_material_expressions(xy, "", mul, "A")
        pan = expr(m, unreal.MaterialExpressionPanner, -350, 200 * i, speed_x=sx, speed_y=sy)
        mel.connect_material_expressions(mul, "", pan, "Coordinate")
        s = expr(m, unreal.MaterialExpressionTextureSample, -200, 200 * i, texture=tex[0], sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        mel.connect_material_expressions(pan, "", s, "UVs")
        layers.append((s, "RGB"))
    n = custom(m, 200, 100, NORMAL, {
        "WP": wp, "Cam": flat(m, unreal.MaterialExpressionCameraPositionWS, 700), "A": layers[0], "B": layers[1], "C": layers[2],
        "T": (expr(m, unreal.MaterialExpressionTime, -200, 700), ""),
        "Hard": (expr(m, unreal.MaterialExpressionCollectionParameter, -200, 800, collection=weer, parameter_name="Regen"), ""),
        "Strength": (expr(m, unreal.MaterialExpressionConstant, -200, 900, r=float(os.environ.get("LAB_GOLF", "0.5"))), "")})
    assert mel.connect_material_property(n, "", MP.MP_NORMAL)
    assert mel.connect_material_property(custom(m, 450, 0, COLOUR, {"N": (n, "")}), "", MP.MP_BASE_COLOR)
    assert mel.connect_material_property(expr(m, unreal.MaterialExpressionConstant, 450, 300, r=0.05), "", MP.MP_ROUGHNESS)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    unreal.log_warning(f"[mooier] water {m.get_path_name()}")
unreal.log_warning(f"[mooier] done: {len(waters)} waters")
