"""assets/props/combat_fx/S_Siren.wav (tools/props/siren_fx.py) -> /Game/Lab/Fx/S_Siren, looping."""
from pathlib import Path

import unreal

t = unreal.AssetImportTask()
t.filename, t.destination_path = str(Path(__file__).resolve().parents[2] / "assets/props/combat_fx/S_Siren.wav"), "/Game/Lab/Fx"
t.automated, t.replace_existing, t.save = True, True, True
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
s = unreal.load_asset("/Game/Lab/Fx/S_Siren")
assert s, "import failed"
s.set_editor_property("looping", True)
unreal.EditorAssetLibrary.save_loaded_asset(s)
print("SIREN ok", s.get_editor_property("duration"), s.get_editor_property("looping"))
