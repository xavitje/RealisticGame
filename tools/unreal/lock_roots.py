"""Game M1 (Rafi 29-11: passers-by walk on, jump back, walk on): their walk loops moved the body forward by themselves
(root motion) on top of the sequence moving the actor; the body drifted up to 7 m ahead and snapped back every loop
(measured with -LabTrackWalker). Lock the root of every animation the life uses (/Game/Anim) so only the actor moves."""
import unreal

eal = unreal.EditorAssetLibrary
reg = unreal.AssetRegistryHelpers.get_asset_registry()
n = 0
for a in reg.get_assets_by_path("/Game/Anim", recursive=True):
    if str(a.asset_class_path.asset_name) != "AnimSequence":
        continue
    s = a.get_asset()
    if not s.get_editor_property("force_root_lock"):
        s.set_editor_property("force_root_lock", True)
        eal.save_loaded_asset(s, False)
        n += 1
unreal.log_warning(f"[roots] root lock set on {n} animations")
