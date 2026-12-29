"""Floating test on the real sea (08-12): the rowing boat (/Game/Life/Boats/SM_roeiboot, a real model) with physics and
a BuoyancyComponent, four pontoons at the hull's corners, in the Voorhaven and just outside the piers. Saved in the
Wereld as zee_test_boot_*, tagged lab_zee_test (delete them with this script and LAB_BOOT_REMOVE=1).

  python tools/unreal/run_ue.py wereld_boot "Wereld boot" "zee" --timeout 1800
      "--args=-EnablePlugins=Water,PCG,PCGGeometryScriptInterop -ExecutePythonScript=D:/RG_x/tools/unreal/wereld_boot_test.py"
"""
import os
import pathlib
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = "1"
os.environ["LAB_WORLD_LIB"] = "1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import build_world_city as bwc  # noqa: E402

L = unreal.log_warning
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
SEA = -1.01
MASS = 180.0       # kg, a wooden rowing boat
SPOTS = {"haven": (-110.0, 1200.0), "buiten": (-110.0, 1750.0)}    # plan m: the Voorhaven, outside the piers

assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
bwc.load_all()
for a in [a for a in eas.get_all_level_actors() if a.get_actor_label().startswith("zee_test_boot")]:
    eas.destroy_actor(a)
if not os.environ.get("LAB_BOOT_REMOVE"):
    mesh = unreal.load_asset("/Game/Life/Boats/SM_roeiboot")
    box = mesh.get_bounding_box()
    ext, c = (box.max - box.min) * 0.5, (box.max + box.min) * 0.5
    L(f"[boot] roeiboot extent {ext}")
    # the pontoons can only be set on a class default (EditDefaultsOnly): a small Blueprint, StaticMeshActor + buoyancy
    BP = "/Game/Life/Boats/BP_Lab_Roeiboot_Drijft"
    if unreal.EditorAssetLibrary.does_asset_exist(BP):
        unreal.EditorAssetLibrary.delete_asset(BP)
    f = unreal.BlueprintFactory()
    f.set_editor_property("parent_class", unreal.StaticMeshActor)
    bp = unreal.AssetToolsHelpers.get_asset_tools().create_asset(BP.rsplit("/", 1)[1], BP.rsplit("/", 1)[0], None, f)
    handles = sds.k2_gather_subobject_data_for_blueprint(bp)
    h, fail = sds.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=handles[0], new_class=unreal.BuoyancyComponent,
                                                                 blueprint_context=bp))
    L(f"[boot] add buoyancy: {fail}")
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    buoy = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(unreal.SubobjectDataBlueprintFunctionLibrary.get_data(h))
    data = buoy.get_editor_property("buoyancy_data")
    # the plugin's lift per pontoon is (submerged sphere volume, cm3) x buoyancy_coefficient (default 0.1), in
    # kg cm/s2: four 31 cm spheres at 0.1 give ~50 000 against 180 kg x 980 = 176 400, so the boats sank to the bed
    # (08-12). Spheres resting on the keel, the coefficient so that the boat floats with 35 % of their height under.
    R = min(ext.x, ext.y) * 0.45
    data.set_editor_property("pontoons", [
        unreal.SphericalPontoon(relative_location=unreal.Vector(c.x + sx * ext.x * 0.7, c.y + sy * ext.y * 0.6, box.min.z + R),
                                radius=R) for sx in (-1, 1) for sy in (-1, 1)])
    d = 0.7 * R
    # the plugin scales each pontoon's force by its sprung-mass share (ComputeSprungMasses, total 1: ~0.25 each with
    # four), so the four together lift ONE pontoon's volume x coefficient: with /4 here they lifted a quarter (09-12)
    # x1.5: with the full keel ballast the boats rode with the gunwale nearly awash in -game (09-12)
    coef = 1.5 * MASS * 980.0 / (3.14159 / 3 * d * d * (3 * R - d))
    assert 0.2 < coef < 20, coef
    data.set_editor_property("buoyancy_coefficient", coef)
    L(f"[boot] pontoon radius {R:.0f} cm, buoyancy_coefficient {coef:.2f}")
    buoy.set_editor_property("buoyancy_data", data)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    unreal.EditorAssetLibrary.save_loaded_asset(bp)
    cls = unreal.EditorAssetLibrary.load_blueprint_class(BP)
    L(f"[boot] {BP}: {len(buoy.get_editor_property('buoyancy_data').get_editor_property('pontoons'))} pontoons")
    for name, (x, y) in SPOTS.items():
        a = eas.spawn_actor_from_class(cls, unreal.Vector(x * 100, -y * 100, SEA * 100 + 30), unreal.Rotator(roll=0.0, pitch=0.0, yaw=30.0))   # level: only turned 30 deg on the water
        a.set_actor_label(f"zee_test_boot_{name}")
        a.tags = ["lab_zee_test"]
        smc = a.static_mesh_component
        smc.set_mobility(unreal.ComponentMobility.MOVABLE)
        smc.set_static_mesh(mesh)
        smc.set_simulate_physics(True)
        smc.set_collision_profile_name("PhysicsActor")   # BlockAll (the StaticMeshActor default) blocks the WaterBodyCollision channel: no overlap, no water for the pontoons (09-12)
        smc.set_editor_property("generate_overlap_events", True)     # the buoyancy finds the ocean through overlaps (off on StaticMeshActors)
        smc.set_mass_override_in_kg("", MASS, True)
        # the pontoons sit on the keel, below the mesh's own centre of mass (mid-height of the hull): the boats floated
        # but rolled over to 180 deg in 30 s in -game (09-12). The mass down at the keel (ballast, the rower on the
        # floor) puts it below the lift, and some roll damping for the hull's water resistance
        smc.set_center_of_mass(unreal.Vector(0.0, 0.0, -ext.z * 0.9), "")
        smc.set_angular_damping(1.0)
        L(f"[boot] {name}: {a.get_actor_label()} at {a.get_actor_location()}")
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
L("[boot] saved")
unreal.SystemLibrary.quit_editor()
