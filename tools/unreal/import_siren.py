"""assets/props/combat_fx: S_Siren.wav (tools/props/siren_fx.py, looping) and S_CarSplash.wav (splash_fx.py) -> /Game/Lab/Fx."""
from pathlib import Path

import unreal

for name, loop in (("S_Siren", True), ("S_CarSplash", False)):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path = str(Path(__file__).resolve().parents[2] / f"assets/props/combat_fx/{name}.wav"), "/Game/Lab/Fx"
    t.automated, t.replace_existing, t.save = True, True, True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    s = unreal.load_asset(f"/Game/Lab/Fx/{name}")
    assert s, f"import of {name} failed"
    s.set_editor_property("looping", loop)
    unreal.EditorAssetLibrary.save_loaded_asset(s)
    print("SOUND ok", name, s.get_editor_property("duration"), s.get_editor_property("looping"))
