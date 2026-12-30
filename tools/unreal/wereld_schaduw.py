"""30-12: the near-black shade by day: affect_distance_field_lighting off on the house tiles (actors Stad2_<k>) of assets/street/stad2/schaduw_tegels.json
(tools/city/schaduw_tegels.py: not beside a building you can enter). Actors only, no mesh changes. Placing a tile again puts it back on: run this after it.
  LAB_KETEN=wereld_schaduw (wereld_keten.py)      LAB_KEYS=2_5,3_5: only these      LAB_SCHADUW=terug: the old values back
The old values are in assets/street/stad2/schaduw_oud.json, written before anything changes."""
import json
import os
import pathlib

import unreal

D = pathlib.Path(__file__).resolve().parents[2] / "assets" / "street" / "stad2"
F, BACK, FLAG = D / "schaduw_oud.json", os.environ.get("LAB_SCHADUW") == "terug", "affect_distance_field_lighting"
old = json.loads(F.read_text()) if F.exists() else {}
safe = json.loads((D / "schaduw_tegels.json").read_text(encoding="utf-8"))["uit"]
want = [k for k in os.environ.get("LAB_KEYS", "").split(",") if k] or (list(old) if BACK else safe)
assert set(want) <= set(old if BACK else safe), f"not in the list: {sorted(set(want) - set(old if BACK else safe))}"
have = {a.get_actor_label(): a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()}
todo = {k: have[f"Stad2_{k}"].static_mesh_component for k in want if f"Stad2_{k}" in have}
assert todo, "no house tile found"
for k, c in todo.items():
    old.setdefault(k, bool(c.get_editor_property(FLAG)))
F.write_text(json.dumps(old, indent=1))
pk = []
for k, c in todo.items():
    v = old[k] if BACK else False
    if c.get_editor_property(FLAG) != v:
        c.get_owner().modify()
        c.set_editor_property(FLAG, v)
        assert c.get_editor_property(FLAG) == v, k
        pk.append(c.get_owner().get_package())
if pk:
    assert unreal.EditorLoadingAndSavingUtils.save_packages(pk, False)
unreal.log_warning(f"[schaduw] {len(pk)} of {len(todo)} house tiles {'back to the old value' if BACK else 'off'}, saved; {len(want) - len(todo)} of the list are not in the Wereld")
