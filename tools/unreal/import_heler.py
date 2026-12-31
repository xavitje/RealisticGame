"""The gear on sale at the fence (approved by Rafi 19-12: "Goed, zet ze erin"): imports what heler_spullen.py exported and lays
the four things by the fence's coffee table (tag lab_heler) in /Game/Maps/Wereld, with the tags ULabPlayerComponent sells by.
Saves only its own assets and actors.

Before: blender -b --factory-startup -P tools/props/heler_spullen.py -- <tmp> export,muts Pieter_Heist   (and Anne_Heist;
        then export,tassen,lockpick and export,schaar)
Then:   set LAB_UEPROJ=D:/RealisticGame/unreal/RealismLab
        python tools/unreal/run_ue.py heler "Heler" "spullen" --timeout 1800 "--args=-ExecutePythonScript=<repo>/tools/unreal/import_heler.py"
"""
import json
import os
import pathlib
import sys

import unreal

for k in ("LAB_NO_AUTORUN", "LAB_WORLD_LIB", "LAB_CITY_LIB"):
    os.environ[k] = "1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import build_world_city as bwc  # noqa: E402

ONLY = [n for n in os.environ.get("HELER_ONLY", "").split(",") if n]    # these models again, nothing placed (works as --cmd)
SRC, BASE, TAG = ROOT / "unreal" / "export" / "heler", "/Game/Heist/Props", "lab_koop"
MODELS = dict(sporttas="sporttas", tasbanden="sporttas", lockpickset="lockpickset", betonschaar="betonschaar", bivakmuts_tafel="bivakmuts",
              **{f"Bivakmuts_{n}_Heist": "bivakmuts" for n in ("Pieter Anne Dennis Milan Jayden Tarik Bo Ravi Naomi Yara Femke Esra "
                                                              "Mei Dewi").split()})
eal, mel = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
tools = unreal.AssetToolsHelpers.get_asset_tools()
MP, ST = unreal.MaterialProperty, unreal.MaterialSamplerType


def grab(f, where, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.automated, t.save, t.replace_existing = str(f), where, True, True, True
    if options:
        t.options = options
    tools.import_asset_tasks([t])
    a = unreal.load_asset(f"{where}/{f.stem}")
    assert a, f"not imported: {f}"
    return a


def texture(f, where, kind):
    t = grab(f, where)
    t.set_editor_property("srgb", kind == "BC")
    if kind != "BC":
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP if kind == "N" else unreal.TextureCompressionSettings.TC_MASKS)
    if kind == "N":
        t.set_editor_property("flip_green_channel", True)         # OpenGL normals
    eal.save_loaded_asset(t)
    return t


def master(tex):
    """Colour, normal, and roughness (G) and metal (B) times a number each."""
    path = f"{BASE}/M_Heler"
    m = unreal.load_asset(path) or tools.create_asset("M_Heler", BASE, unreal.Material, unreal.MaterialFactoryNew())
    mel.delete_all_material_expressions(m)

    def node(cls, y, **p):
        e = mel.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), -600, y)
        for k, v in p.items():
            e.set_editor_property(k, v)
        return e
    for k, y, st in (("BC", 0, ST.SAMPLERTYPE_COLOR), ("N", 300, ST.SAMPLERTYPE_NORMAL), ("ORM", 600, ST.SAMPLERTYPE_MASKS)):
        s = node("TextureSampleParameter2D", y, parameter_name=k, texture=tex[k], sampler_type=st)
        if k != "ORM":
            assert mel.connect_material_property(s, "RGB", MP.MP_BASE_COLOR if k == "BC" else MP.MP_NORMAL)
    for name, pin, y, prop in (("Ruw", "G", 900, MP.MP_ROUGHNESS), ("Metaal", "B", 1100, MP.MP_METALLIC)):
        mul, n = node("Multiply", y), node("ScalarParameter", y + 100, parameter_name=name, default_value=1.0)
        assert mel.connect_material_expressions(s, pin, mul, "A") and mel.connect_material_expressions(n, "", mul, "B")
        assert mel.connect_material_property(mul, "", prop)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    return m


def models():
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX false")
    o = unreal.FbxImportUI()
    for k, v in dict(import_mesh=True, import_as_skeletal=False, import_materials=False, import_textures=False, import_animations=False,
                     automated_import_should_detect_type=False, mesh_type_to_import=unreal.FBXImportType.FBXIT_STATIC_MESH).items():
        o.set_editor_property(k, v)
    d = o.static_mesh_import_data
    d.set_editor_property("combine_meshes", True)
    d.set_editor_property("convert_scene_unit", False)
    d.set_editor_property("import_uniform_scale", 100.0)          # the files are in metres
    d.set_editor_property("auto_generate_collision", False)
    d.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    parent, out = None, {}
    for name, folder in MODELS.items():
        if ONLY and name not in ONLY:
            continue
        where = f"{BASE}/{folder}"
        rep = json.loads((SRC / f"{name}.json").read_text())
        if eal.does_asset_exist(f"{where}/SM_{name}"):
            eal.delete_asset(f"{where}/SM_{name}")                # a reimport would keep the old import settings
        sm = grab(SRC / f"SM_{name}.fbx", where, o)
        slots = list(sm.get_editor_property("static_materials"))
        assert len(slots) == len(rep), f"{name}: {len(slots)} slots, {len(rep)} materials"
        for i, r in enumerate(rep):
            if name == "tasbanden":                               # webbing out of the bag's own textures
                slots[i].set_editor_property("material_interface", unreal.load_asset(f"{where}/MI_sporttas_0"))
                continue
            tex = {k: texture(SRC / f, where, k) for k, f in r["tex"].items()}
            parent = parent or master(tex)
            mi = unreal.load_asset(f"{where}/MI_{name}_{i}") or tools.create_asset(f"MI_{name}_{i}", where, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
            mel.set_material_instance_parent(mi, parent)
            for k, t in tex.items():
                mel.set_material_instance_texture_parameter_value(mi, k, t)
            mel.set_material_instance_scalar_parameter_value(mi, "Ruw", r["rough"])
            mel.set_material_instance_scalar_parameter_value(mi, "Metaal", r["metal"])
            eal.save_loaded_asset(mi)
            slots[i].set_editor_property("material_interface", mi)
        sm.set_editor_property("static_materials", slots)
        eal.save_loaded_asset(sm)
        b = sm.get_bounding_box()
        unreal.log_warning(f"[ue] {name}: {b.max - b.min} cm, {sm.get_num_triangles(0)} tris, {len(rep)} materials")
        out[name] = sm
        size = b.max - b.min
        assert 10 < max(size.x, size.y, size.z) < 90, f"{name}: wrong scale"
        assert not name.startswith("Bivakmuts") or 120 < b.min.z < b.max.z < 200, f"{name}: not at head height: {b.min} {b.max}"
    return out


def main():
    if os.environ.get("HELER_PLACE"):                             # only lay them down again
        sms = {n: unreal.load_asset(f"{BASE}/{d}/SM_{n}") for n, d in MODELS.items()}
    else:
        sms = models()
    if ONLY:
        return
    assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
    bwc.load_all()
    acts = eas.get_all_level_actors()
    old = [a for a in acts if a.actor_has_tag(TAG)]
    gone = [a.get_package() for a in old]                         # their files go only when these are saved too
    for a in old:
        eas.destroy_actor(a)
    table = [a for a in acts if a.actor_has_tag("lab_heler")]
    assert len(table) == 1, f"{len(table)} tables tagged lab_heler"
    o, e = table[0].get_actor_bounds(False)
    top, floor = o.z + e.z, o.z - e.z
    long_x = e.x > e.y
    unreal.log_warning(f"[ue] table middle {o} half {e}, top {top:.1f}")

    def at(along, across, z):                                     # cm from the table's middle, along its long side
        return unreal.Vector(o.x + (along if long_x else across), o.y + (across if long_x else along), z)
    turn = 0.0 if long_x else 90.0
    half = max(e.x, e.y)
    placed = []
    # the bolt cutters' length runs along y, the other things' along x; the big bag stands on the floor at the table's head, away from the sofa (too dark there)
    for name, tag, pos, yaw in (("betonschaar", "lab_koop_betonschaar", at(0, 17, top), turn + 90),
                                ("lockpickset", "lab_koop_lockpick", at(-32, -12, top), turn + 15),
                                ("bivakmuts_tafel", "lab_koop_bivakmuts", at(22, -12, top), turn + 80),
                                ("sporttas", "lab_koop_tas", at(half + 35, 0, floor), turn + 90)):
        a = eas.spawn_actor_from_class(unreal.StaticMeshActor, pos, unreal.Rotator(0, 0, yaw))
        a.static_mesh_component.set_static_mesh(sms[name])
        a.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        a.set_actor_label(f"Heler_{name}")
        a.tags = [TAG, tag]
        a.set_editor_property("is_spatially_loaded", table[0].get_editor_property("is_spatially_loaded"))
        placed.append(a)
        bo, be = a.get_actor_bounds(False)
        unreal.log_warning(f"[ue] {name} at {pos}, bottom {bo.z - be.z:.1f}, size {be * 2.0}")
    unreal.EditorLoadingAndSavingUtils.save_packages([a.get_package() for a in placed] + gone, False)
    ext = pathlib.Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir())) / "__ExternalActors__/Maps/Wereld"
    disk = [q.name for q in ext.rglob("*.uasset") if b"lab_koop_" in q.read_bytes()]
    assert len(disk) == 4, f"{len(disk)} of 4 on disk"
    unreal.log_warning(f"[ue] heler: 4 things placed and saved: {disk}")


main()
unreal.SystemLibrary.quit_editor()
