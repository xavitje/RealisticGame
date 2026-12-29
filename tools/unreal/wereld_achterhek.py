"""The fence with two chained gates round the yard behind the museum (20-12): imports unreal/export/achterhek/*.fbx
(tools/props/achterhek.py --export) into /Game/Stad/Hek and places it in /Game/Maps/Wereld: the open gap on the west side
(6.4 m) and the passage under the gatehouse on the east side (4.2 m).

  LAB_UEPROJ=D:/RealisticGame/unreal/RealismLab python tools/unreal/run_ue.py wereld_achterhek "Wereld achterhek" "hek" --timeout 1800
      "--args=-ExecutePythonScript=<repo>/tools/unreal/wereld_achterhek.py"
Needs the C++ class AMuseumGate. Removes what a previous run placed (tag lab_achterhek) and saves only its own actors.
Never run while another thread saves the Wereld.
"""
import ast
import math
import os
import pathlib
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = "1"
os.environ["LAB_WORLD_LIB"] = "1"
os.environ["LAB_CITY_LIB"] = "1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import build_world_city as bwc  # noqa: E402

SRC, BASE, TAG = ROOT / "unreal" / "export" / "achterhek", "/Game/Stad/Hek", "lab_achterhek"
O, AX, AY = (-690.62, 122.0), (0.99165781, -0.12889833), (0.12889833, 0.99165781)      # museum frame (x along the canal, y to the back)
# middle of the gate and its ground (museum m; measured in the game 20-12, the editor's traces only find the sea), the model's
# x axis in museum degrees (its +y is the yard), the hinges from the middle (cm), open angle, what stands beside it
# west: on posts between the museum and the house, opens into the yard; east: hung between the walls of the passage, opens along them
GATES = {"west": ((0.6, 103.79, 0.0), -90.0, 210.0, -95.0, [("post", -2.15), ("post", 2.15), ("panel", -3.18), ("panel", 2.20)]),
         "oost": ((57.75, 104.265, 0.04), 90.0, 208.5, 88.0, [])}
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
eal, tools, mel = unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools(), unreal.MaterialEditingLibrary
sme = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)


def colours():
    """The same numbers as the Blender model: its COL table."""
    tree = ast.parse((ROOT / "tools" / "props" / "achterhek.py").read_text(encoding="utf-8"))
    call = next(n.value for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "COL")
    return {k.arg: ast.literal_eval(k.value) for k in call.keywords}


def meshes():
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX false")
    o = unreal.FbxImportUI()
    for k, v in dict(import_mesh=True, import_as_skeletal=False, import_materials=False, import_textures=False, import_animations=False,
                     automated_import_should_detect_type=False, mesh_type_to_import=unreal.FBXImportType.FBXIT_STATIC_MESH).items():
        o.set_editor_property(k, v)
    d = o.static_mesh_import_data
    for k, v in dict(combine_meshes=True, convert_scene_unit=False, import_uniform_scale=100.0, auto_generate_collision=False,
                     normal_import_method=unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS).items():
        d.set_editor_property(k, v)
    mats = {}
    for n, (rgb, rough, metal) in colours().items():
        mi = unreal.load_asset(f"{BASE}/MI_hek_{n}") or tools.create_asset(f"MI_hek_{n}", BASE, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        mel.set_material_instance_parent(mi, unreal.load_asset("/Game/Stad/Materials/M_Simple"))
        mel.set_material_instance_vector_parameter_value(mi, "Color", unreal.LinearColor(*rgb, 1))
        mel.set_material_instance_scalar_parameter_value(mi, "Roughness", rough)
        mel.set_material_instance_scalar_parameter_value(mi, "Metallic", metal)
        eal.save_loaded_asset(mi)
        mats[n] = mi
    out = {}
    for f in sorted(SRC.glob("SM_hek_*.fbx")):
        if eal.does_asset_exist(f"{BASE}/{f.stem}"):
            eal.delete_asset(f"{BASE}/{f.stem}")                  # a reimport would keep the old import settings
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.automated, t.save, t.replace_existing, t.options = str(f), BASE, True, True, True, o
        tools.import_asset_tasks([t])
        sm = unreal.load_asset(f"{BASE}/{f.stem}")
        assert sm, f"not imported: {f}"
        slots = list(sm.get_editor_property("static_materials"))
        for s in slots:
            s.set_editor_property("material_interface", mats[str(s.get_editor_property("imported_material_slot_name")).split(".")[0]])
        sm.set_editor_property("static_materials", slots)
        n = f.stem[7:]
        if not n.startswith("chain"):
            sme.add_simple_collisions(sm, unreal.ScriptCollisionShapeType.BOX)
        eal.save_loaded_asset(sm)
        b = sm.get_bounding_box()
        unreal.log_warning(f"[ue] hek {n}: {b.min} .. {b.max}, {sm.get_num_triangles(0)} tris, {len(slots)} slots")
        out[n] = sm
    b = out["leaf_l"].get_bounding_box()
    assert 200 < b.max.x < 215 and b.max.y > 5 > -b.min.y and 215 < b.max.z < 225, f"leaf: wrong scale or side: {b.min} {b.max}"
    return out


def main():
    sm = meshes()
    assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
    bwc.load_all()
    gone = [a for a in eas.get_all_level_actors() if a.actor_has_tag(TAG)]
    pkgs = [a.get_package() for a in gone]
    for a in gone:
        eas.destroy_actor(a)
    placed = []

    def add(a, label, loaded=True):
        bwc.mark(a, label)
        a.tags = list(a.tags) + [TAG]
        a.set_editor_property("is_spatially_loaded", loaded)
        placed.append(a)
        return a
    for name, ((mx, my, mz), deg, hinge, angle, rest) in GATES.items():
        cx, cy = O[0] + mx * AX[0] + my * AY[0], O[1] + mx * AX[1] + my * AY[1]
        yaw = -(math.degrees(math.atan2(AX[1], AX[0])) + deg)
        rot = unreal.Rotator(0, 0, yaw)
        ux, uy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))

        def at(s):                                                # s m along the fence from the middle
            return unreal.Vector(cx * 100 + s * 100 * ux, -cy * 100 + s * 100 * uy, mz * 100)
        g = add(eas.spawn_actor_from_class(unreal.MuseumGate, at(0.0), rot), f"Achterhek_poort_{name}", False)      # always loaded: it remembers the cut chain
        for comp, part, off in (("leaf", "leaf_l", (-hinge, 0, 0)), ("leaf2", "leaf_r", (hinge, 0, 0)), ("chain", "chain", (0, 0, 0)),
                                ("chain_floor", "chain_floor", (10, 28, 0))):
            c = g.get_editor_property(comp)
            c.set_static_mesh(sm[part])
            c.set_relative_location(unreal.Vector(*off), False, False)
        g.get_editor_property("use_point").set_relative_location(unreal.Vector(0, 0, 100), False, False)
        g.set_editor_property("open_angle", angle)
        for i, (part, s) in enumerate(rest):
            a = add(eas.spawn_actor_from_object(sm[part], at(s), rot), f"Achterhek_{part}_{name}_{i}")
            a.static_mesh_component.set_collision_response_to_channel(unreal.CollisionChannel.ECC_VISIBILITY, unreal.CollisionResponseType.ECR_IGNORE)
            a.static_mesh_component.set_collision_response_to_channel(unreal.CollisionChannel.ECC_CAMERA, unreal.CollisionResponseType.ECR_IGNORE)
    unreal.EditorLoadingAndSavingUtils.save_packages([a.get_package() for a in placed] + pkgs, False)
    ext = pathlib.Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir())) / "__ExternalActors__/Maps/Wereld"
    disk = sum(TAG.encode() in q.read_bytes() for q in ext.rglob("*.uasset"))
    assert disk == len(placed), f"{disk} of {len(placed)} on disk"
    unreal.log_warning(f"[ue] achterhek: removed {len(gone)}, placed {len(placed)}, all on disk")


main()
unreal.SystemLibrary.quit_editor()
