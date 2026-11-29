"""Game M1: put force_root_lock of every retargeted animation in /Game/Anim back to the value of its source animation
(lock_roots.py had changed all of them on 29-11; retargeting copies the setting from the source)."""
import unreal

reg = unreal.AssetRegistryHelpers.get_asset_registry()
eal = unreal.EditorAssetLibrary
anims = {}
for a in reg.get_assets_by_path("/Game", recursive=True):
    if str(a.asset_class_path.asset_name) == "AnimSequence" and not str(a.package_path).startswith("/Game/Anim"):
        anims.setdefault(str(a.asset_name), str(a.package_name))
people = ["Pieter", "Anne", "Daan", "Bram", "Sem", "Lotte", "Mila", "Fatima", "Youssef", "Henk", "Ineke", "Sanne"]
n, missing = 0, 0
for a in reg.get_assets_by_path("/Game/Anim", recursive=True):
    if str(a.asset_class_path.asset_name) != "AnimSequence":
        continue
    name = str(a.asset_name)
    base = next((name[:-len(p) - 1] for p in people if name.endswith("_" + p)), None)
    src = anims.get(base) if base else None
    if not src:
        missing += 1
        continue
    want = unreal.load_asset(src).get_editor_property("force_root_lock")
    s = a.get_asset()
    if s.get_editor_property("force_root_lock") != want:
        s.set_editor_property("force_root_lock", want)
        eal.save_loaded_asset(s, False)
        n += 1
unreal.log_warning(f"[roots] restored {n} from their sources, {missing} without a source found")
