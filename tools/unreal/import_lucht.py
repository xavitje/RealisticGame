"""Round 2 (27-12): night sky dome material + textures (tools/props/lucht.py) into /Game/Lab/Sky. LabHeist.cpp spawns the
dome, clouds and fog in every world itself, so nothing is placed in the Wereld. Also logs what the engine's cloud material
can be tuned with (lines [lucht]).
  python tools/unreal/run_ue.py lucht "Lucht" "importeren" --cmd tools/unreal/import_lucht.py --timeout 900"""
import pathlib

import unreal

SRC = pathlib.Path(__file__).resolve().parents[2] / "assets" / "props" / "lucht"
DST = "/Game/Lab/Sky"
lib, mel = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
tasks = []
for n in ("T_Sterren", "T_Maan"):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path = str(SRC / f"{n}.png"), DST
    t.automated, t.replace_existing, t.save = True, True, False
    tasks.append(t)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
for n in ("T_Sterren", "T_Maan"):
    x = unreal.load_asset(f"{DST}/{n}")
    assert x, n
    x.set_editor_property("srgb", False)
    x.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_ALPHA)      # BC4: one channel, half a byte per pixel
    x.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)        # always seen at one size
    x.set_editor_property("never_stream", True)
    lib.save_loaded_asset(x)

path = f"{DST}/M_Nachthemel"
if lib.does_asset_exist(path):
    lib.delete_asset(path)
m = unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_Nachthemel", DST, unreal.Material, unreal.MaterialFactoryNew())
m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
m.set_editor_property("is_sky", True)                    # drawn as the sky itself: the clouds go over it
m.set_editor_property("two_sided", True)


def expr(cls, y, **props):
    e = mel.create_material_expression(m, cls, -900, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


sky = expr(unreal.MaterialExpressionSkyAtmosphereViewLuminance, -300)
cam = expr(unreal.MaterialExpressionCameraVectorWS, -150)
moon_dir = expr(unreal.MaterialExpressionVectorParameter, 0, parameter_name="MoonDir", default_value=unreal.LinearColor(0.7, 0.3, 0.64, 0))
stars = expr(unreal.MaterialExpressionScalarParameter, 200, parameter_name="Stars", default_value=2.0)
moon = expr(unreal.MaterialExpressionScalarParameter, 300, parameter_name="Moon", default_value=6.0)
t_stars = expr(unreal.MaterialExpressionTextureObject, 400, texture=unreal.load_asset(f"{DST}/T_Sterren"),
               sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_ALPHA)
t_moon = expr(unreal.MaterialExpressionTextureObject, 600, texture=unreal.load_asset(f"{DST}/T_Maan"),
              sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_ALPHA)
sun_dir = expr(unreal.MaterialExpressionVectorParameter, 700, parameter_name="SunDir", default_value=unreal.LinearColor(1, 0, 0, 0))
dusk = expr(unreal.MaterialExpressionScalarParameter, 850, parameter_name="Dusk", default_value=0.0)
warm = expr(unreal.MaterialExpressionScalarParameter, 950, parameter_name="Warm", default_value=1.0)
disc = expr(unreal.MaterialExpressionSkyAtmosphereLightDiskLuminance, 1050)
NAMES = ("Sky", "Cam", "MoonDir", "Stars", "Moon", "TStars", "TMoon", "SunDir", "Dusk", "Warm", "Disc")
hlsl = expr(unreal.MaterialExpressionCustom, 100, description="stars and moon", output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3)
inputs = [unreal.CustomInput() for _ in NAMES]
for i, n in zip(inputs, NAMES):
    i.set_editor_property("input_name", n)
hlsl.set_editor_property("inputs", inputs)
hlsl.set_editor_property("code", """
float3 d = -normalize(Cam);
float2 uv = float2(frac(atan2(d.y, d.x) / 6.2831853 + 1.0), acos(clamp(d.z, -1.0, 1.0)) / 3.14159265);
float s = Texture2DSampleLevel(TStars, TStarsSampler, uv, 0).r;
float3 c = s * s * Stars * smoothstep(0.03, 0.3, d.z) * float3(0.92, 0.96, 1.0);      // haze eats the low ones
float3 f = normalize(MoonDir.xyz);
float3 r = normalize(cross(float3(0, 0, 1), f));
float3 u = cross(f, r);
float2 p = float2(dot(d, r), dot(d, u)) / 0.0070;                                       // 0.4 deg radius, 1.5x the real one
if (dot(d, f) > 0.9 && dot(p, p) < 1.0)
{
    float a = smoothstep(1.0, 0.94, dot(p, p));
    c = lerp(c, Texture2DSampleLevel(TMoon, TMoonSampler, p * float2(0.5, -0.5) + 0.5, 0).r * Moon * float3(1.0, 0.96, 0.88), a);
}
// the afterglow (28-12, as GTA V and Red Dead do it: set by hand, not computed): fire low where the sun went down, rose
// above it, a dusky belt on the other side, deep blue overhead. Warm 1 = just after sunset, 0 = the last blue
float h = saturate(d.z);
float t = dot(normalize(d.xy + 0.0001), normalize(SunDir.xy)) * 0.5 + 0.5;
t *= t;
float3 zenith = lerp(float3(0.010, 0.026, 0.075), float3(0.035, 0.075, 0.19), Warm);
float3 low = lerp(lerp(float3(0.022, 0.045, 0.105), float3(0.20, 0.125, 0.17), Warm),
                  lerp(float3(0.13, 0.065, 0.045), float3(0.80, 0.32, 0.11), Warm), t);
float3 glow = lerp(zenith, low, exp(-h * lerp(3.5, 6.0, t)));
glow += float3(0.22, 0.06, 0.10) * Warm * t * exp(-pow(abs(h - 0.22) / 0.12, 2.0));
return Sky + c + glow * Dusk + Disc * step(0.99, Warm);      // the setting sun itself; later that light is the moon
""")
for e, n in zip((sky, cam, moon_dir, stars, moon, t_stars, t_moon, sun_dir, dusk, warm, disc), NAMES):
    assert mel.connect_material_expressions(e, "", hlsl, n), n
assert mel.connect_material_property(hlsl, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
mel.recompile_material(m)
lib.save_loaded_asset(m)

cloud = unreal.load_asset("/Engine/EngineSky/VolumetricClouds/m_SimpleVolumetricCloud_Inst")
unreal.log_warning(f"[lucht] cloud material {cloud}")
if cloud:
    for n in mel.get_scalar_parameter_names(cloud):
        unreal.log_warning(f"[lucht] scalar {n} = {mel.get_material_instance_scalar_parameter_value(cloud, n)}")
    for n in mel.get_vector_parameter_names(cloud):
        unreal.log_warning(f"[lucht] vector {n} = {mel.get_material_instance_vector_parameter_value(cloud, n)}")
unreal.log_warning("[lucht] done")
