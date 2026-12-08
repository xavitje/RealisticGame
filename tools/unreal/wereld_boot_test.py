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
SPOTS = {"haven": (-110.0, 1200.0), "buiten": (-110.0, 1750.0)}    # plan m: the Voorhaven, outside the piers

assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
bwc.load_all()
for a in [a for a in eas.get_all_level_actors() if a.get_actor_label().startswith("zee_test_boot")]:
    eas.destroy_actor(a)
if not os.environ.get("LAB_BOOT_REMOVE"):
    mesh = unreal.load_asset("/Game/Life/Boats/SM_roeiboot")
    box = mesh.get_bounding_box()
    ext = (box.max - box.min) * 0.5
    L(f"[boot] roeiboot extent {ext}")
    for name, (x, y) in SPOTS.items():
        a = eas.spawn_actor_from_object(mesh, unreal.Vector(x * 100, -y * 100, SEA * 100 + 30), unreal.Rotator(0, 0, 30))
        a.set_actor_label(f"zee_test_boot_{name}")
        a.tags = ["lab_zee_test"]
        smc = a.static_mesh_component
        smc.set_mobility(unreal.ComponentMobility.MOVABLE)
        smc.set_simulate_physics(True)
        smc.set_mass_override_in_kg("", 180.0, True)
        root = sds.k2_gather_subobject_data_for_instance(a)[0]
        h, fail = sds.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=root, new_class=unreal.BuoyancyComponent))
        buoy = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(unreal.SubobjectDataBlueprintFunctionLibrary.get_data(h))
        c = (box.max + box.min) * 0.5
        pts = [unreal.SphericalPontoon(relative_location=unreal.Vector(c.x + sx * ext.x * 0.7, c.y + sy * ext.y * 0.6, box.min.z + 10.0),
                                       radius=min(ext.x, ext.y) * 0.45)
               for sx in (-1, 1) for sy in (-1, 1)]
        data = buoy.get_editor_property("buoyancy_data")
        data.set_editor_property("pontoons", pts)
        buoy.set_editor_property("buoyancy_data", data)
        L(f"[boot] {name}: {a.get_actor_label()} at {a.get_actor_location()}, buoyancy {buoy}, {len(pts)} pontoons")
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
L("[boot] saved")
unreal.SystemLibrary.quit_editor()
