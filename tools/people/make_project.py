"""Niveau 8 (mensen): a separate UE 5.8 project unreal/MensenLab for MetaHumans + animation.

Separate from RealismLab so building characters never touches the district levels (another job may have RealismLab open).
Same renderer settings as RealismLab (tools/unreal/make_project.py); extra plugin: MetaHuman Creator (scriptable in Python).
Usage: python tools/people/make_project.py
"""
import json
import pathlib
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import make_project as lab  # noqa: E402

PROJ = ROOT / "unreal" / "MensenLab"
UPROJECT = dict(lab.UPROJECT, Description="Realism Lab - mensen (MetaHumans)",
                Plugins=lab.UPROJECT["Plugins"] + [{"Name": "MetaHumanCharacter", "Enabled": True},
                                                {"Name": "MovieRenderPipeline", "Enabled": True}])
ENGINE_INI = lab.ENGINE_INI.replace("/Game/Maps/Reguliersgracht.Reguliersgracht", "/Engine/Maps/Entry").replace(
    "r.SkinCache.CompileShaders=True\n",
    # MetaHuman faces need these (the editor asks for them with a "Missing Project Settings" pop-up)
    "r.SkinCache.CompileShaders=True\nr.GPUSkin.Support16BitBoneIndex=True\nr.GPUSkin.UnlimitedBoneInfluences=True\n")


def main():
    (PROJ / "Config").mkdir(parents=True, exist_ok=True)
    (PROJ / "Content" / "Python").mkdir(parents=True, exist_ok=True)
    (PROJ / "MensenLab.uproject").write_text(json.dumps(UPROJECT, indent=1), encoding="utf-8")
    (PROJ / "Config" / "DefaultEngine.ini").write_text(ENGINE_INI, encoding="utf-8")
    (PROJ / "Config" / "DefaultGame.ini").write_text(lab.GAME_INI.replace("Realism Lab", "Realism Lab Mensen"), encoding="utf-8")
    (PROJ / "Config" / "DefaultEditorPerProjectUserSettings.ini").write_text(
        "[/Script/UnrealEd.EditorPerformanceSettings]\nbThrottleCPUWhenNotForeground=False\nbMonitorEditorPerformance=False\n",
        encoding="utf-8")
    # no revision control in this project: a save popped "Unable to check out" and the modal dialog blocked the task
    (PROJ / "Saved" / "Config" / "WindowsEditor").mkdir(parents=True, exist_ok=True)
    (PROJ / "Saved" / "Config" / "WindowsEditor" / "SourceControlSettings.ini").write_text(
        "[SourceControl.SourceControlSettings]\nProvider=None\n", encoding="utf-8")
    # UE5 mannequin + its animations (idle/walk/jog), same skeleton layout as MetaHumans: source for retargeting.
    # Copied from the engine's template resources, like a Third Person project does (not versioned: .gitignore).
    manny = pathlib.Path(r"C:\Program Files\Epic Games\UE_5.8\Templates\TemplateResources\High\Characters\Content\Mannequins")
    if manny.exists():
        shutil.copytree(manny, PROJ / "Content" / "Characters" / "Mannequins", dirs_exist_ok=True)
    assert "MetaHumanCharacter" in (PROJ / "MensenLab.uproject").read_text(encoding="utf-8")
    print("[mensen] project at", PROJ)


if __name__ == "__main__":
    main()
