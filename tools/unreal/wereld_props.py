"""Replace only the downloaded props of the own city models (autosloop, jachthaven, tankstations ...) in
/Game/Maps/Wereld, without the full build_world_city.py run: removes the old Prop_/Props_ actors of those prop names
and places them again with build_grey_city.museum_extras(tag, far=True), then saves.

  python tools/unreal/run_ue.py wereld_props "Wereld props" "props" --timeout 1800 "--args=-ExecutePythonScript=D:/RealisticGame/tools/unreal/wereld_props.py"
"""
import json
import os
import pathlib
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = "1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
os.environ["LAB_WORLD_LIB"] = "1"
import build_world_city as bwc  # noqa: E402  (LAB_WORLD_LIB: importing does not run it)

eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
bwc.load_all()
infos = {}
for name in bwc.OWN:
    f = ROOT / "unreal" / "export" / name / f"{name}.json"
    data = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    if data.get("props"):
        infos[name] = data["props"]
names = {p["name"] for ps in infos.values() for p in ps}


def prop_name(label):            # "Props_band_x149" -> band, "Prop_compressor_0" -> compressor
    if label.startswith("Props_"):
        return label[6:].rsplit("_x", 1)[0]
    if label.startswith("Prop_"):
        return label[5:].rsplit("_", 1)[0]
    return None


assert prop_name("Props_band_x149") == "band" and prop_name("Prop_motorjacht_a_0") == "motorjacht_a"
old = [a for a in eas.get_all_level_actors() if prop_name(a.get_actor_label()) in names]
for a in old:
    eas.destroy_actor(a)
for name, ps in infos.items():
    bwc.bgc.museum_extras(eas, dict(props=ps), tag=bwc.TAG, far=True)
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
unreal.log_warning(f"[ue] Wereld props: removed {len(old)} old prop actors, placed {sum(map(len, infos.values()))} props "
                   f"of {sorted(infos)}; saved")
unreal.SystemLibrary.quit_editor()
