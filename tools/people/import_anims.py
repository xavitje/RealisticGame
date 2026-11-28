"""Niveau 8 (mensen): import Fab mocap FBX animations onto the UE5 mannequin skeleton (commandlet is fine).

Run: UnrealEditor-Cmd.exe unreal/MensenLab/MensenLab.uproject -run=pythonscript -script=tools/people/import_anims.py -unattended
Every assets/fab/<pack>/fbx/**/*.fbx in PACKS goes to /Game/Anim/Fab/<pack>/, on SK_Mannequin (the FBXs use UE5 mannequin
bone names: pelvis, spine_01, clavicle_l ...). retarget.py then puts them on the MetaHumans like the other mannequin anims.
"""
import pathlib

import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
PACKS = {"Dance": "_FREE__2025_Trendy_Dance_Collection_Mocap_Pack*"}  # zwaaien: pack from Rafi still to come
SKELETON = unreal.load_asset("/Game/Characters/Mannequins/Meshes/SK_Mannequin")
assert SKELETON, "UE5 mannequin missing: run tools/people/make_project.py"

tasks = []
for short, pattern in PACKS.items():
    for fbx in sorted({f.resolve() for ext in ("fbx", "FBX") for f in ROOT.glob(f"assets/fab/{pattern}/fbx/**/*.{ext}")}):
        dest = f"/Game/Anim/Fab/{short}"
        if unreal.EditorAssetLibrary.does_asset_exist(f"{dest}/{fbx.stem}"):
            continue
        ui = unreal.FbxImportUI()
        ui.import_mesh, ui.import_animations, ui.import_materials, ui.import_textures = False, True, False, False
        ui.skeleton = SKELETON
        ui.mesh_type_to_import = unreal.FBXImportType.FBXIT_ANIMATION
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.automated, t.save, t.replace_existing = str(fbx), dest, True, True, True
        t.options = ui
        tasks.append(t)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
for t in tasks:
    unreal.log(f"[mensen] imported {pathlib.Path(t.filename).name}: {list(t.imported_object_paths)}")
assert all(t.imported_object_paths for t in tasks), "some FBX did not import"
