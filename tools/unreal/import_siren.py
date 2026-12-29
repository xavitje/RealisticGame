"""assets/props/combat_fx: S_Regen, S_Siren, S_CarSplash, S_Swim, S_ChainGrip, S_ChainCut, engine, alarm clock and shop .wav (tools/props/real_fx.py) -> /Game/Lab/Fx; rain, siren, swim and engines loop."""
from pathlib import Path

import unreal

for name, loop in (("S_Regen", True), ("S_Siren", True), ("S_CarSplash", False), ("S_Swim", True), ("S_ChainGrip", False), ("S_ChainCut", False),
                   ("S_MotorDiesel_Laag", True), ("S_MotorDiesel_Hoog", True), ("S_MotorBenzine_Laag", True), ("S_MotorBenzine_Hoog", True),
                   ("S_Wekker", False), ("S_Kassalade", False), ("S_Winkelbel", False), ("S_Scanner", False), ("S_Eten", False),
                   ("S_AutoDeurOpen", False), ("S_AutoDeurDicht", False), ("S_AutoStart", False), ("S_Banden", True)):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path = str(Path(__file__).resolve().parents[2] / f"assets/props/combat_fx/{name}.wav"), "/Game/Lab/Fx"
    t.automated, t.replace_existing, t.save = True, True, True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    s = unreal.load_asset(f"/Game/Lab/Fx/{name}")
    assert s, f"import of {name} failed"
    s.set_editor_property("looping", loop)
    unreal.EditorAssetLibrary.save_loaded_asset(s)
    print("SOUND ok", name, s.get_editor_property("duration"), s.get_editor_property("looping"))
