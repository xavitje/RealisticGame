"""Game M0 (Rafi 29-11: crouching in the test): the Game Animation Sample's crouch loops (UEFN mannequin skeleton, copied
to /Game/Characters/UEFN_Mannequin/Animations/Crouch) become playable on the UE5 mannequin that drives the player:
both skeletons have the same bones, so the mannequin skeleton lists the UEFN one as compatible. Root locked: the
character moves the capsule, the loop only animates in place.
  python tools/unreal/run_ue.py crouch "Hurken" "animaties" --cmd tools/unreal/setup_crouch.py"""
import unreal

eal = unreal.EditorAssetLibrary
manny = unreal.load_asset("/Game/Characters/Mannequins/Meshes/SK_Mannequin")
uefn = unreal.load_asset("/Game/Characters/UEFN_Mannequin/Meshes/SK_UEFN_Mannequin")
assert manny and uefn
comp = list(manny.get_editor_property("compatible_skeletons"))
if not any(c.get_path_name() == uefn.get_path_name() for c in comp if c):
    comp.append(uefn)
    manny.set_editor_property("compatible_skeletons", comp)
    eal.save_loaded_asset(manny, False)
paths = [f"/Game/Characters/UEFN_Mannequin/Animations/Crouch/M_Neutral_Crouch_Loop_{d}" for d in ("F", "B", "LL", "RR")]
paths.append("/Game/Characters/UEFN_Mannequin/Animations/Idle/M_Neutral_Crouch_Idle_Loop")
for p in paths:
    a = unreal.load_asset(p)
    assert a, f"missing {p}"
    a.set_editor_property("force_root_lock", True)
    eal.save_loaded_asset(a, False)
    unreal.log_warning(f"[crouch] {a.get_name()}: {a.get_play_length():.2f} s")
