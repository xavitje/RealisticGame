"""One skin per person: every outfit set comes out of the MetaHuman build with its own copy of the same skin, teeth, eye and
hair files (about 240 of 275 MB). This points <naam>_<Set> to the files of <naam>_Heist and removes the copies.

Run in MensenLab after make_people, before the folders go to RealismLab, with the same people:
  echo deel_huid Dennis Milan ... > unreal/MensenLab/Saved/lab_task.txt && UnrealEditor.exe unreal/MensenLab/MensenLab.uproject
"""
import sys

import unreal

eal, MH = unreal.EditorAssetLibrary, "/Game/MetaHumans"
WHO = getattr(sys, "lab_argv", sys.argv)[1:]
assert WHO, "deel_huid <naam> ..."
unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous([MH], True)
for who in WHO:
    own = f"{MH}/{who}_Heist"
    for folder in sorted({p.split("/")[3] for p in eal.list_assets(MH, True) if p.split("/")[3].startswith(who + "_")} - {who + "_Heist"}):
        n = 0
        for path in eal.list_assets(f"{MH}/{folder}", True):
            path = path.split(".")[0]
            keep = path.replace(f"{MH}/{folder}/", own + "/")
            if not eal.does_asset_exist(keep):
                continue
            a, b = unreal.load_asset(keep), unreal.load_asset(path)
            if not isinstance(b, (unreal.Texture2D, unreal.GroomAsset)) or type(a) is not type(b):
                continue
            if isinstance(b, unreal.Texture2D) and (a.blueprint_get_size_x(), a.blueprint_get_size_y()) != (b.blueprint_get_size_x(), b.blueprint_get_size_y()):
                unreal.log_warning(f"[mensen] {path}: another size than {keep}, kept")
                continue
            assert eal.consolidate_assets(a, [b]), path
            n += 1
        eal.save_directory(f"{MH}/{folder}", only_if_is_dirty=True, recursive=True)
        unreal.log(f"[mensen] {folder}: {n} files shared with {who}_Heist")
unreal.SystemLibrary.quit_editor()
