"""Museumkraak: shoulder boards (epaulettes) for the guard as small 3D pieces (the shirt UVs split the shoulder seam, so a
texture can't do it). Commandlet in MensenLab:
  UnrealEditor-Cmd <MensenLab.uproject> -run=pythonscript -script=D:/RealisticGame/tools/people/make_epaulettes.py
Makes /Game/Outfits/Guard/SM_Epaulette (navy strap 13 x 5 x 0.4 cm, X = along the shoulder, collar end at -X) and
SM_EpauletteTrim (silver stripe at the shoulder end + button at the collar end), with their own simple materials.
They are attached to the clavicle bones by tools/people/guard_epaulettes.py.
"""
import unreal

DIR = "/Game/Outfits/Guard"
mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
G = unreal.GeometryScript_Primitives
CENTER = unreal.GeometryScriptPrimitiveOriginMode.CENTER
BASE = unreal.GeometryScriptPrimitiveOriginMode.BASE


def material(name, rgb, rough, metal):
    path = f"{DIR}/{name}"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    m = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, DIR, unreal.Material, unreal.MaterialFactoryNew())
    c = mel.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -400, 0)
    c.set_editor_property("constant", unreal.LinearColor(*rgb, 1))
    mel.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    for prop, v, y in ((unreal.MaterialProperty.MP_ROUGHNESS, rough, 150), (unreal.MaterialProperty.MP_METALLIC, metal, 250)):
        s = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -400, y)
        s.set_editor_property("r", v)
        mel.connect_material_property(s, "", prop)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    return m


def mesh(name, build, mat):
    path = f"{DIR}/{name}"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    dm = unreal.DynamicMesh()
    build(dm)
    sm, outcome = unreal.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(
        dm, path, unreal.GeometryScriptCreateNewStaticMeshAssetOptions())
    assert sm, (name, outcome)
    sm.set_material(0, mat)
    eal.save_loaded_asset(sm)
    b = sm.get_bounding_box()
    unreal.log(f"EPAULETTE {name} {b.max.x - b.min.x:.1f} x {b.max.y - b.min.y:.1f} x {b.max.z - b.min.z:.1f} cm")


def T(x=0.0, y=0.0, z=0.0, pitch=0.0):
    return unreal.Transform(unreal.Vector(x, y, z), unreal.Rotator(0, pitch, 0), unreal.Vector(1, 1, 1))


opt = unreal.GeometryScriptPrimitiveOptions()
navy = material("M_GuardEpauletteNavy", (0.010, 0.014, 0.035), 0.85, 0.0)
silver = material("M_GuardEpauletteSilver", (0.75, 0.75, 0.78), 0.3, 1.0)
mesh("SM_Epaulette", lambda dm: G.append_box(dm, opt, T(), 13.0, 5.0, 0.4, 0, 0, 0, CENTER), navy)


def trim(dm):
    G.append_box(dm, opt, T(x=4.8), 0.7, 5.06, 0.46, 0, 0, 0, CENTER)        # stripe near the shoulder end
    G.append_cylinder(dm, opt, T(x=-5.0, z=0.2), 0.75, 0.35, 16, 0, True, BASE)  # button at the collar end


mesh("SM_EpauletteTrim", trim, silver)
