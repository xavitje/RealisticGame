"""Game M1 (Rafi 29-11: passers-by walk on, jump back, walk on): their walk loops moved the body forward by themselves
(root motion) on top of the sequence moving the actor; the body drifted up to 7 m ahead and snapped back every loop
(measured with -LabTrackWalker). That was the MovieSceneAnimMixer plugin (now off); locking the roots did not help and
bent the walkers' legs (Rafi 29-11), so this script now UNDOES the root lock on /Game/Anim (LAB_ROOT_LOCK=1 sets it)."""
import os
import unreal

eal = unreal.EditorAssetLibrary
reg = unreal.AssetRegistryHelpers.get_asset_registry()
n = 0
for a in reg.get_assets_by_path("/Game/Anim", recursive=True):
    if str(a.asset_class_path.asset_name) != "AnimSequence":
        continue
    s = a.get_asset()
    want = os.environ.get("LAB_ROOT_LOCK") == "1"
    if s.get_editor_property("force_root_lock") != want:
        s.set_editor_property("force_root_lock", want)
        eal.save_loaded_asset(s, False)
        n += 1
unreal.log_warning(f"[roots] root lock changed on {n} animations")
