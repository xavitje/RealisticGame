"""Only the light of /Game/Maps/Wereld (build_world_city.light: fog and exposure for a 2 km city), then save.

  python tools/unreal/run_ue.py wereld_light "Wereld licht" "licht" --timeout 1800 "--args=-ExecutePythonScript=D:/RealisticGame/tools/unreal/wereld_light.py"
"""
import os
import pathlib
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = "1"
os.environ["LAB_WORLD_LIB"] = "1"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build_world_city as bwc  # noqa: E402

assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
bwc.load_all()
bwc.light()
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
unreal.SystemLibrary.quit_editor()
