"""Stap 19: import the per-surface impact sounds/textures (tools/props/impact_fx.py) into /Game/Lab/Fx and build
M_ImpactDust (lit translucent: unlit dust went black at the daytime exposure; params Color, Opacity) and M_GlassCrack (decal). Existing Fx assets are untouched.
  python tools/unreal/run_ue.py impact_fx "Inslagen" "importeren" --cmd tools/unreal/import_impact_fx.py --timeout 900"""
import pathlib

import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / "assets" / "props" / "combat_fx" / "impact"
DST = "/Game/Lab/Fx"
lib, mel = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
tasks = []
for f in sorted(SRC.iterdir()):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path = str(f), DST
    t.automated, t.replace_existing, t.save = True, True, True
    tasks.append(t)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
for n in ("T_Dust", "T_GlassCrack", "S_ImpactBrick", "S_ImpactPlaster", "S_ImpactGlass"):
    assert lib.does_asset_exist(f"{DST}/{n}"), n


def material(name):
    path = f"{DST}/{name}"
    if lib.does_asset_exist(path):
        lib.delete_asset(path)
    return unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, DST, unreal.Material, unreal.MaterialFactoryNew())


m = material("M_ImpactDust")
m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
m.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL)
m.set_editor_property("two_sided", True)
s = mel.create_material_expression(m, unreal.MaterialExpressionTextureSample, -600, 0)
s.set_editor_property("texture", unreal.load_asset(f"{DST}/T_Dust"))
col = mel.create_material_expression(m, unreal.MaterialExpressionVectorParameter, -600, -250)
col.set_editor_property("parameter_name", "Color")
col.set_editor_property("default_value", unreal.LinearColor(0.5, 0.45, 0.4, 1))
op = mel.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -600, 300)
op.set_editor_property("parameter_name", "Opacity")
op.set_editor_property("default_value", 0.6)
mul = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -250, 200)
mel.connect_material_expressions(s, "A", mul, "A")
mel.connect_material_expressions(op, "", mul, "B")
mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_OPACITY)
mel.recompile_material(m)
lib.save_loaded_asset(m)

m = material("M_GlassCrack")
m.set_editor_property("material_domain", unreal.MaterialDomain.MD_DEFERRED_DECAL)
m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
s = mel.create_material_expression(m, unreal.MaterialExpressionTextureSample, -400, 0)
s.set_editor_property("texture", unreal.load_asset(f"{DST}/T_GlassCrack"))
mel.connect_material_property(s, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
mel.connect_material_property(s, "A", unreal.MaterialProperty.MP_OPACITY)
r = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -400, 300)
r.set_editor_property("r", 0.15)
mel.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
mel.recompile_material(m)
lib.save_loaded_asset(m)
unreal.log_warning("[fx] impact done")
