"""Game M2: import the shooting sounds and textures (tools/props/combat_fx.py) into /Game/Lab/Fx and build two materials:
M_BulletHole (decal) and M_MuzzleFlash (unlit additive).
  python tools/unreal/run_ue.py sfx "Fx" "importeren" --cmd tools/unreal/import_combat_fx.py --timeout 900"""
import pathlib

import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / "assets" / "props" / "combat_fx"
DST = "/Game/Lab/Fx"
lib, mel = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary

tasks = []
for f in sorted(SRC.iterdir()):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path = str(f), DST
    t.automated, t.replace_existing, t.save = True, True, True
    tasks.append(t)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
assert lib.does_asset_exist(f"{DST}/S_RifleShot") and lib.does_asset_exist(f"{DST}/T_BulletHole"), "import failed"

hole = unreal.load_asset(f"{DST}/T_BulletHole")
flash = unreal.load_asset(f"{DST}/T_MuzzleFlash")
flash.set_editor_property("srgb", True)
lib.save_loaded_asset(flash)


def material(name):
    path = f"{DST}/{name}"
    if lib.does_asset_exist(path):
        lib.delete_asset(path)
    return unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, DST, unreal.Material, unreal.MaterialFactoryNew())


m = material("M_BulletHole")
m.set_editor_property("material_domain", unreal.MaterialDomain.MD_DEFERRED_DECAL)
m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
s = mel.create_material_expression(m, unreal.MaterialExpressionTextureSample, -400, 0)
s.set_editor_property("texture", hole)
mel.connect_material_property(s, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
mel.connect_material_property(s, "A", unreal.MaterialProperty.MP_OPACITY)
r = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -400, 300)
r.set_editor_property("r", 0.9)
mel.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
mel.recompile_material(m)
lib.save_loaded_asset(m)

m = material("M_MuzzleFlash")
m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
m.set_editor_property("two_sided", True)
s = mel.create_material_expression(m, unreal.MaterialExpressionTextureSample, -500, 0)
s.set_editor_property("texture", flash)
k = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -500, 250)
k.set_editor_property("r", 40.0)
mul = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -200, 0)
mel.connect_material_expressions(s, "RGB", mul, "A")
mel.connect_material_expressions(k, "", mul, "B")
mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
mel.recompile_material(m)
lib.save_loaded_asset(m)
unreal.log_warning("[fx] done: " + ", ".join(sorted(a.split(".")[0].split("/")[-1] for a in lib.list_assets(DST))))
