"""Save MPC_Tijd.Nacht (headless): LAB_TIJD=1 for night test shots, LAB_TIJD=0 back to day afterwards.
shortcut: night by editing the saved default, because setting the world's MPC value from the editor Python (nacht_setup.py)
did not reach the shot; the game sets it at runtime from the clock instead."""
import os
import pathlib
import sys

import unreal

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
os.environ["LAB_NO_AUTORUN"] = "1"
import interior_master  # noqa: E402

v = float(os.environ.get("LAB_TIJD", "0"))
mpc = interior_master.tijd(v)
ps = list(mpc.get_editor_property("scalar_parameters"))
for p in ps:
    if str(p.get_editor_property("parameter_name")) == "Nacht":
        p.set_editor_property("default_value", v)
mpc.set_editor_property("scalar_parameters", ps)
interior_master.bl.eal.save_loaded_asset(mpc, only_if_is_dirty=False)
check = [p.get_editor_property("default_value") for p in unreal.load_asset(mpc.get_path_name()).get_editor_property("scalar_parameters")]
unreal.log_warning(f"[tijd] MPC_Tijd.Nacht = {v} saved ({check})")
