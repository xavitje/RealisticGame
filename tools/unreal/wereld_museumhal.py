"""16-12: the museum hall and its gallery were blown out by day. The hall's exposure volume may close to EV100 12.3, but the
histogram meter stops at 2^4 by default and never got there; histogram_log_max 12 lets it (the night look stays the same).
Also compresses the painting textures (wereld_schilderijen.compress). Saves only that volume and those textures.

  python tools/unreal/run_ue.py museumhal "Museumhal" "belichting" --timeout 1800 "--args=-ExecutePythonScript=<repo>/tools/unreal/wereld_museumhal.py"
"""
import os
import pathlib
import sys

import unreal

os.environ["LAB_SCHILDERIJ_LIB"] = "1"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import wereld_schilderijen as ws  # noqa: E402

ws.compress()
assert ws.bwc.les.load_level(ws.bwc.MAP), f"cannot load {ws.bwc.MAP}"
ws.bwc.load_all()
v = [a for a in ws.eas.get_all_level_actors() if isinstance(a, unreal.PostProcessVolume) and a.get_actor_label() == "museum_exposure_hal"]
assert len(v) == 1, f"{len(v)} hall volumes: {[a.get_actor_label() for a in ws.eas.get_all_level_actors() if isinstance(a, unreal.PostProcessVolume)]}"
s = v[0].get_editor_property("settings")
s.set_editor_property("override_histogram_log_max", True)
s.set_editor_property("histogram_log_max", 12.0)
v[0].set_editor_property("settings", s)
unreal.EditorLoadingAndSavingUtils.save_packages([v[0].get_package()], False)
unreal.log_warning(f"[ue] museumhal: histogram_log_max 12, exposure {s.get_editor_property('auto_exposure_min_brightness'):.1f}-{s.get_editor_property('auto_exposure_max_brightness'):.1f}; saved {v[0].get_package().get_name()}")
unreal.SystemLibrary.quit_editor()
