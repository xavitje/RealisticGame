"""Kraak stap 25: import the police car and the Octavia (tools/life/heist_cars.py -- --export) as drivable parts:
/Game/Life/CarsLean/<car>/SM_<car>_body, _wheel_l, _wheel_r, with their materials on the meshes. Places nothing.

  python tools/unreal/run_ue.py stap25_autos "Auto's" "import" --cmd tools/life/import_heist_cars.py
"""
import json
import pathlib

import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
eal, mel = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
MP = unreal.MaterialProperty
ses = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.EditorStaticMeshLibrary   # commandlet: no subsystem


def run(src, dest, name, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = str(src), dest, name
    t.automated, t.save, t.replace_existing = True, True, True
    if options:
        t.options = options
    tools.import_asset_tasks([t])
    a = unreal.load_asset(f"{dest}/{name}")
    assert a, f"import failed: {src}"
    return a


def mesh(src, dest, name):
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_materials, o.import_textures = True, False, False
    o.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
    o.static_mesh_import_data.combine_meshes = True
    o.static_mesh_import_data.build_nanite = True
    o.static_mesh_import_data.generate_lightmap_u_vs = False
    o.static_mesh_import_data.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    return run(src, dest, name, o)


def master(name, textured):
    path = f"/Game/Life/Materials/{name}"
    if eal.does_asset_exist(path):
        return unreal.load_asset(path)
    m = tools.create_asset(name, "/Game/Life/Materials", unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("used_with_nanite", True)
    if textured:
        c = mel.create_material_expression(m, unreal.MaterialExpressionTextureSampleParameter2D, -500, 0)
        c.set_editor_property("parameter_name", "Map")
        mel.connect_material_property(c, "RGB", MP.MP_BASE_COLOR)
    else:
        c = mel.create_material_expression(m, unreal.MaterialExpressionVectorParameter, -500, 0)
        c.set_editor_property("parameter_name", "Color")
        mel.connect_material_property(c, "", MP.MP_BASE_COLOR)
        e = mel.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -500, 500)
        e.set_editor_property("parameter_name", "Emit")
        x = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -250, 450)
        mel.connect_material_expressions(c, "", x, "A")
        mel.connect_material_expressions(e, "", x, "B")
        mel.connect_material_property(x, "", MP.MP_EMISSIVE_COLOR)
    for k, (par, prop, v) in enumerate((("Metal", MP.MP_METALLIC, 0.0), ("Rough", MP.MP_ROUGHNESS, 0.3))):
        n = mel.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -500, 250 + 100 * k)
        n.set_editor_property("parameter_name", par)
        n.set_editor_property("default_value", v)
        mel.connect_material_property(n, "", prop)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    return m


def instance(dest, name, parent, color=None, tex=None, **scalars):
    path = f"{dest}/{name}"
    mi = unreal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset(
        name, dest, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mi.set_editor_property("parent", parent)
    if color:
        mel.set_material_instance_vector_parameter_value(mi, "Color", unreal.LinearColor(*color, 1))
    if tex:
        mel.set_material_instance_texture_parameter_value(mi, "Map", tex)
    for k, v in scalars.items():
        mel.set_material_instance_scalar_parameter_value(mi, k, v)
    eal.save_loaded_asset(mi)
    return mi


FLAT, MAP = master("M_CarFlat", False), master("M_CarMap", True)
GLASS = unreal.load_asset("/Game/Life/Materials/M_CarGlassOpaque")
assert GLASS, "M_CarGlassOpaque missing (build_life.py makes it)"
for car in ("politie_touran", "vlucht_octavia"):
    d, ext = ROOT / "assets" / "life" / "cars" / car, ROOT / "assets" / "props_ext" / car
    dest = f"/Game/Life/CarsLean/{car}"
    info = json.loads((d / "car.json").read_text())
    mats = {"Ruit": GLASS}
    for slot, v in info["materials"].items():
        if slot.startswith("Vlak_"):
            mats[slot] = instance(dest, f"MI_{car}_{slot}", FLAT, color=v["color"], Metal=float(v["metal"]), Rough=v["rough"], Emit=v["emit"])
    mats["Kenteken"] = instance(dest, f"MI_{car}_kenteken", MAP, tex=run(ext / "kenteken.png", dest, f"T_{car}_kenteken"), Rough=0.35)
    if "Politie_lak" in info["materials"]:
        mats["Politie_lak"] = instance(dest, f"MI_{car}_lak", MAP, tex=run(ext / "livery.png", dest, f"T_{car}_livery"), Rough=0.28)
    if "Lak_donkergrijs" in info["materials"]:
        mats["Lak_donkergrijs"] = instance(dest, f"MI_{car}_lak", FLAT, color=(0.035, 0.038, 0.042), Metal=0.35, Rough=0.28, Emit=0.0)
    for part in ("body", "wheel_l", "wheel_r"):
        sm = mesh(d / f"{part}.fbx", dest, f"SM_{car}_{part}")
        names = [str(s.material_slot_name) for s in sm.static_materials]
        for i, n in enumerate(names):
            assert n in mats, f"{car} {part}: unknown slot {n}"
            sm.set_material(i, mats[n])
        ses.remove_collisions(sm)
        if part == "body":                          # physics (ALabCar) needs a simple hull; the wheels are raycasts
            ses.add_simple_collisions(sm, unreal.ScriptCollisionShapeType.NDOP26)
            n = ses.get_simple_collision_count(sm) + ses.get_convex_collision_count(sm)
            assert n, f"{car}: body without simple collision"
        eal.save_loaded_asset(sm)
        b = sm.get_bounding_box()
        unreal.log_warning(f"[heistcars] {car} {part}: {len(names)} slots, size cm {[round(getattr(b.max, a) - getattr(b.min, a)) for a in 'xyz']}, "
                           f"min {[round(getattr(b.min, a)) for a in 'xyz']}, empty {sum(1 for s in sm.static_materials if not s.material_interface)}")
unreal.log_warning("[heistcars] done")
