"""The sill of the museum's staff door (20-12): in the thickness of the wall lay no floor, a player running out with the loot fell
into a 17 cm slot and stuck fast. One steel block in /Game/Maps/Wereld, the same as Staff_sill in tools/buildings/museum.py:
remove it (tag lab_drempel) once the museum itself has been exported and imported again.

  LAB_UEPROJ=D:/RealisticGame/unreal/RealismLab python tools/unreal/run_ue.py wereld_drempel "Wereld drempel" "personeelsdeur" --timeout 1800
      "--args=-ExecutePythonScript=<repo>/tools/unreal/wereld_drempel.py"
Never run while another thread saves the Wereld.
"""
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

TAG = "lab_drempel"
O, AX, AY = (-690.62, 122.0), (0.99165781, -0.12889833), (0.12889833, 0.99165781)      # museum frame, as in wereld_achterhek.py
LO, HI = (22.05, 100.0 - 0.45, -0.1), (23.15, 100.0, 0.02)                              # museum m: between the jambs, level with the landing
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def main():
    assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
    bwc.load_all()
    gone = [a for a in eas.get_all_level_actors() if a.actor_has_tag(TAG)]
    pkgs = [a.get_package() for a in gone]
    for a in gone:
        eas.destroy_actor(a)
    mx, my, mz = ((p + q) / 2 for p, q in zip(LO, HI))
    at = unreal.Vector((O[0] + mx * AX[0] + my * AY[0]) * 100, -(O[1] + mx * AX[1] + my * AY[1]) * 100, mz * 100)
    a = eas.spawn_actor_from_object(unreal.load_asset("/Engine/BasicShapes/Cube"), at, unreal.Rotator(0, 0, -math.degrees(math.atan2(AX[1], AX[0]))))
    a.set_actor_scale3d(unreal.Vector(*(q - p for p, q in zip(LO, HI))))
    a.static_mesh_component.set_material(0, unreal.load_asset("/Game/Stad/Hek/MI_hek_steel"))
    bwc.mark(a, "Museum_drempel_personeel")
    a.tags = list(a.tags) + [TAG]
    unreal.EditorLoadingAndSavingUtils.save_packages([a.get_package()] + pkgs, False)
    ext = pathlib.Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir())) / "__ExternalActors__/Maps/Wereld"
    disk = sum(TAG.encode() in q.read_bytes() for q in ext.rglob("*.uasset"))
    assert disk == 1, f"{disk} of 1 on disk"
    unreal.log_warning(f"[ue] drempel: removed {len(gone)}, placed 1 at {at}, on disk")


main()
unreal.SystemLibrary.quit_editor()
