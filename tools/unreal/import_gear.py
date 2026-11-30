"""Game M0: import the player's gear (tools/props/gear.py -> assets/props/gear/*.glb) into /Game/Lab/Gear as Nanite meshes.
  python tools/unreal/run_ue.py gear "Gear" "importeren" --cmd tools/unreal/import_gear.py --timeout 900"""
import pathlib

import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
tasks = []
# the gear, and the weapon parts (sights, suppressor: tools/props/attachments.py) into /Game/Lab/Parts
for src in sorted((ROOT / "assets" / "props" / "gear").glob("*.glb")) + sorted((ROOT / "assets" / "props" / "parts").glob("*.glb")):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path = str(src), ("/Game/Lab/Parts/" if src.parent.name == "parts" else "/Game/Lab/Gear/") + src.stem
    t.automated, t.replace_existing, t.save = True, True, True
    tasks.append(t)
# a reimport kept the first import's materials (without textures: white gear, Rafi 29-11): start clean
for folder in ("/Game/Lab/Gear", "/Game/Lab/Parts"):
    if unreal.EditorAssetLibrary.does_directory_exist(folder):
        unreal.EditorAssetLibrary.delete_directory(folder)
assert len(tasks) == 6, f"expected rifle, pistol, flashlight + 3 parts, found {len(tasks)}"
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
for t in tasks:
    meshes = [p for p in t.imported_object_paths if isinstance(unreal.load_asset(p), unreal.StaticMesh)]
    assert meshes, f"no mesh from {t.filename}"
    sm = unreal.load_asset(meshes[0])
    ns = sm.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", True)
    sm.set_editor_property("nanite_settings", ns)
    unreal.EditorAssetLibrary.save_loaded_asset(sm)
    unreal.log_warning(f"[gear] {meshes[0]}")
