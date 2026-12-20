"""The TV cabinet in the base stood across 63 cm of the living room door (found on the escape test, 20-12): make it fit
between the door and the back wall, as tools/buildings/basis.py places it now.
  python tools/unreal/run_ue.py tvkast "Wereld" "tv-kast" --timeout 1800 "--args=-ExecutePythonScript=<repo>/tools/unreal/wereld_tvkast.py"
"""
import os
import pathlib
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = "1"
os.environ["LAB_WORLD_LIB"] = "1"
os.environ["LAB_CITY_LIB"] = "1"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "unreal"))
import build_world_city as bwc  # noqa: E402

KAST, TV = (-63912.9, -6488.5, 60.0), (-63919.8, -6489.4, 128.0)      # where they stood
SCHAAL, DY = 0.61, 19.0                                                # 2.36 -> 1.44 m long; 19 cm deeper into the house
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def at(p):
    v = unreal.Vector(*p)
    hit = [a for a in eas.get_all_level_actors() if isinstance(a, unreal.StaticMeshActor) and (a.get_actor_location() - v).length() < 3]
    assert len(hit) == 1, f"{len(hit)} actors at {p}"
    return hit[0]


def main():
    assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
    bwc.load_all()
    kast, tv = at(KAST), at(TV)
    names = [a.static_mesh_component.static_mesh.get_name() for a in (kast, tv)]
    assert "cabinet" in names[0] and "television" in names[1], names
    top = kast.get_actor_bounds(False)[1].z * 2
    unreal.log_warning(f"[ue] tvkast: was {kast.get_actor_bounds(False)[1] * 2} cm")
    for a, dz in ((kast, 0.0), (tv, -top * (1 - SCHAAL))):
        a.set_actor_location(a.get_actor_location() + unreal.Vector(-0.1288 * DY, 0.9917 * DY, dz), False, False)
    kast.set_actor_scale3d(kast.get_actor_scale3d() * SCHAAL)
    unreal.EditorLoadingAndSavingUtils.save_packages([kast.get_package(), tv.get_package()], False)
    unreal.log_warning(f"[ue] tvkast: now {kast.get_actor_bounds(False)[1] * 2} cm at {kast.get_actor_location()}, tv {tv.get_actor_location()}, {kast.get_package().get_name()} {tv.get_package().get_name()}")


main()
unreal.SystemLibrary.quit_editor()
