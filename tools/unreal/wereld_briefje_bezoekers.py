"""25-12: the four note places moved to spots a daytime visitor reaches (ticket desk, shop, coffee counter, front hall); three of
the old ones lay behind the staff door the note opens. Backs up the four note actor packages to D:/RG_backup/briefje_2512
first and saves only those. The game reads the code of the keypad door nearest lab_note_0 on its floor: still the staff door.

  python tools/unreal/run_ue.py briefje2 "Briefje" "bezoekersplekken" --timeout 1800 "--args=-ExecutePythonScript=<repo>/tools/unreal/wereld_briefje_bezoekers.py"
"""
import pathlib
import shutil
import sys

import unreal

MAP = "/Game/Maps/Wereld"

# museum m (x east, y north, z up) and yaw, as museum.json; the note lies on the counter top
SPOTS = [(-631.95, 122.55, 2.58, -7.0),     # ticket desk, between the two tills
         (-636.65, 124.80, 2.20, 23.0),     # shop table with the mugs
         (-650.86, 166.55, 2.74, 83.0),     # coffee counter beside the machine
         (-668.828, 126.731, 2.705, 0.0)]   # front hall, the old place 3
BACKUP = pathlib.Path("D:/RG_backup/briefje_2512")

eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
assert les.load_level(MAP), f"cannot load {MAP}"
notes = sorted((a for a in eas.get_all_level_actors() if a.actor_has_tag("lab_note")), key=lambda a: a.get_actor_label())
assert len(notes) == 4, [a.get_actor_label() for a in notes]
BACKUP.mkdir(parents=True, exist_ok=True)
for a in notes:
    src = pathlib.Path(unreal.Paths.project_content_dir()) / (a.get_package().get_name().removeprefix("/Game/") + ".uasset")
    assert src.exists(), src
    shutil.copy2(src, BACKUP / src.name)
    unreal.log_warning(f"[ue] briefje backup {a.get_actor_label()}: {src}")
packs = []
for a in notes:
    k = int(str(next(t for t in a.tags if str(t).startswith("lab_note_"))).rsplit("_", 1)[1])
    x, y, z, yaw = SPOTS[k]
    a.set_actor_location_and_rotation(unreal.Vector(x * 100, -y * 100, z * 100 + 0.05), unreal.Rotator(0, 0, -yaw), False, True)
    packs.append(a.get_package())
    unreal.log_warning(f"[ue] briefje {k}: {a.get_actor_location()}")
assert unreal.EditorLoadingAndSavingUtils.save_packages(packs, False)
unreal.log_warning(f"[ue] briefje: {len(packs)} places saved")
unreal.SystemLibrary.quit_editor()
