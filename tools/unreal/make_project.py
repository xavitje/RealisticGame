"""Niveau 6: create the Unreal Engine 5.8 project of the lab (no C++, Blueprint-only), set up for realism.

Usage: python tools/unreal/make_project.py
Writes unreal/RealismLab/RealismLab.uproject and Config/*.ini (idempotent: existing files are overwritten with the
same content). Everything else in the project is made by Python editor scripts in tools/unreal/ (lab rule: no clicking).
Renderer choices (UE 5.8 defaults for a realistic look, written out so they are explicit and versioned):
  Lumen GI + reflections, Nanite, virtual shadow maps, software Lumen (niveau 7 v2: hardware ray tracing kept 1.4 GB of geometry in video memory for the district),
  no auto exposure (we set exposure in EV100 ourselves, like the manual metering in Blender), AgX-like filmic tone curve
  is UE's ACES-based default: kept, the difference is documented in LAB.md.
"""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
PROJ = ROOT / "unreal" / "RealismLab"

UPROJECT = {
    "FileVersion": 3,
    "EngineAssociation": "5.8",
    "Category": "",
    "Description": "Realism Lab - Lowland Games",
    "Plugins": [
        {"Name": "PythonScriptPlugin", "Enabled": True},
        {"Name": "EditorScriptingUtilities", "Enabled": True},
        {"Name": "ModelingToolsEditorMode", "Enabled": True, "TargetAllowList": ["Editor"]},
    ],
}

ENGINE_INI = """[/Script/EngineSettings.GameMapsSettings]
EditorStartupMap=/Game/Maps/Reguliersgracht.Reguliersgracht
GameDefaultMap=/Game/Maps/Reguliersgracht.Reguliersgracht

[/Script/Engine.RendererSettings]
r.AllowStaticLighting=False
r.DynamicGlobalIlluminationMethod=1
r.ReflectionMethod=1
r.Shadow.Virtual.Enable=1
r.Nanite.ProjectEnabled=True
r.Lumen.HardwareRayTracing=False
r.RayTracing=False
r.SkinCache.CompileShaders=True
r.DefaultFeature.AutoExposure=False
r.DefaultFeature.MotionBlur=False
r.DefaultFeature.LensFlare=False
r.AntiAliasingMethod=4
r.GenerateMeshDistanceFields=True

[/Script/WindowsTargetPlatform.WindowsTargetSettings]
DefaultGraphicsRHI=DefaultGraphicsRHI_DX12
-D3D12TargetedShaderFormats=PCD3D_SM5
+D3D12TargetedShaderFormats=PCD3D_SM6

[/Script/PythonScriptPlugin.PythonScriptPluginSettings]
bDeveloperMode=False
bRemoteExecution=False
"""

GAME_INI = """[/Script/EngineSettings.GeneralProjectSettings]
ProjectName=Realism Lab
CompanyName=Lowland Games
"""


def main():
    (PROJ / "Config").mkdir(parents=True, exist_ok=True)
    (PROJ / "Content").mkdir(parents=True, exist_ok=True)
    (PROJ / "RealismLab.uproject").write_text(json.dumps(UPROJECT, indent=1), encoding="utf-8")
    (PROJ / "Config" / "DefaultEngine.ini").write_text(ENGINE_INI, encoding="utf-8")
    (PROJ / "Config" / "DefaultGame.ini").write_text(GAME_INI, encoding="utf-8")
    # the editor drops to ~8 fps when its window is not in front: that made the N6 r4 fps measurement worthless
    (PROJ / "Config" / "DefaultEditorPerProjectUserSettings.ini").write_text(
        "[/Script/UnrealEd.EditorPerformanceSettings]\nbThrottleCPUWhenNotForeground=False\nbMonitorEditorPerformance=False\n",
        encoding="utf-8")
    assert json.loads((PROJ / "RealismLab.uproject").read_text(encoding="utf-8"))["EngineAssociation"] == "5.8"
    print("[unreal] project at", PROJ)


if __name__ == "__main__":
    main()
