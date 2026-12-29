# M_AutoVlek: soft dark patch under a car (LabCar.cpp, Blob). Run: UnrealEditor-Cmd <project> -run=pythonscript -script=<this file> -nullrhi
import unreal
EA, ME = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
P = "/Game/Lab/Fx/M_AutoVlek"
if EA.does_asset_exist(P): m = EA.load_asset(P); ME.delete_all_material_expressions(m)
else: m = unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_AutoVlek", "/Game/Lab/Fx", unreal.Material, unreal.MaterialFactoryNew())
m.set_editor_property("material_domain", unreal.MaterialDomain.MD_DEFERRED_DECAL)
m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
uv = ME.create_material_expression(m, unreal.MaterialExpressionTextureCoordinate, -600, 100)
c = ME.create_material_expression(m, unreal.MaterialExpressionCustom, -350, 100)
c.set_editor_property("code", "float2 d = 1 - abs(2 * UV - 1); return 0.85 * smoothstep(0, 0.35, d.x) * smoothstep(0, 0.16, d.y);")
c.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
i = unreal.CustomInput(); i.set_editor_property("input_name", "UV"); c.set_editor_property("inputs", [i])
assert ME.connect_material_expressions(uv, "", c, "UV")
k = ME.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -350, -100)
k.set_editor_property("constant", unreal.LinearColor(0.002, 0.002, 0.002, 1))
assert ME.connect_material_property(k, "", unreal.MaterialProperty.MP_BASE_COLOR)
assert ME.connect_material_property(c, "", unreal.MaterialProperty.MP_OPACITY)
# matt: with the default shine the patch lit up grey under the street lamps
for value, prop in ((1.0, unreal.MaterialProperty.MP_ROUGHNESS), (0.0, unreal.MaterialProperty.MP_SPECULAR), (0.0, unreal.MaterialProperty.MP_METALLIC)):
    v = ME.create_material_expression(m, unreal.MaterialExpressionConstant, -350, 300)
    v.set_editor_property("r", value)
    assert ME.connect_material_property(v, "", prop)
ME.recompile_material(m)
print("VLEK", EA.save_loaded_asset(m))
