"""Game M1: the UE5 mannequin's rifle/pistol poses (hold/aim) play on Pieter's MetaHuman body (ULabBodyAnimInstance):
the MetaHuman body skeleton lists the mannequin skeleton as compatible (same bone names).
  python tools/unreal/run_ue.py hold "Richtpose" "skeletten" --cmd tools/unreal/setup_hold.py"""
import unreal

body = unreal.load_asset("/Game/MetaHumans/Pieter_Heist/Body/SKM_Pieter_Heist_BodyMesh")
mh = body.get_editor_property("skeleton")
manny = unreal.load_asset("/Game/Characters/Mannequins/Meshes/SK_Mannequin")
comp = list(mh.get_editor_property("compatible_skeletons"))
if not any(c and c.get_path_name() == manny.get_path_name() for c in comp):
    comp.append(manny)
    mh.set_editor_property("compatible_skeletons", comp)
    unreal.EditorAssetLibrary.save_loaded_asset(mh, False)
unreal.log_warning(f"[hold] {mh.get_path_name()} compatible: {[c.get_name() for c in mh.get_editor_property('compatible_skeletons') if c]}")
