"""Eén wereld, stap 1 (nulmeting): cook + package the game, so it starts like a real game instead of
UnrealEditor.exe -game (which builds missing meshes/shaders at every start: the 111x "Waiting on static mesh ... being
ready" of 1-12). Reads Content only; writes Saved/Cooked, the DDC and the build folder.

  python tools/unreal/package_game.py --ignore-cook-errors [--maps /Game/Maps/Wereld] [--out D:/RG_build] [--timeout 10800]
Then:  python tools/unreal/measure_game.py --exe D:/RG_build/Windows/RealismLab.exe --out wereld_nul_cooked.json
The first cook compiles every shader and takes long; later cooks are incremental.
"""
import argparse
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
UAT = pathlib.Path(r"C:\Program Files\Epic Games\UE_5.8\Engine\Build\BatchFiles\RunUAT.bat")
PROJ = ROOT / "unreal" / "RealismLab" / "RealismLab.uproject"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--maps", default="/Game/Maps/Wereld", help="maps to cook, '+'-separated")
    ap.add_argument("--out", default=r"D:\RG_build")
    ap.add_argument("--config", default="Development")
    ap.add_argument("--timeout", type=float, default=3 * 3600)
    # 1-12: two Game Animation Sample ABPs reference the disabled MovieSceneAnimMixer plugin; everything else cooks
    ap.add_argument("--ignore-cook-errors", action="store_true")
    a = ap.parse_args()
    # Git Bash turns /Game/... into C:/Program Files/Git/Game/... and the cook silently falls back to the default map
    assert all(m.startswith("/Game/") and ":" not in m for m in a.maps.split("+")), f"bad map path {a.maps}: use MSYS_NO_PATHCONV=1"
    # the start screen lives in the engine's empty map (LabStart.h)
    logf = ROOT / "unreal" / "RealismLab" / "Saved" / "Logs" / "lab_package.log"
    argv = [str(UAT), "BuildCookRun", f"-project={PROJ}", "-noP4", "-platform=Win64", f"-clientconfig={a.config}",
            "-build", "-cook", f"-map={a.maps}+/Engine/Maps/Entry", "-stage", "-pak", "-archive", f"-archivedirectory={a.out}",
            "-unattended", "-utf8output"] + (["-IgnoreCookErrors"] if a.ignore_cook_errors else [])
    t0 = time.time()
    with logf.open("w", encoding="utf-8") as f:
        p = subprocess.Popen(argv, stdout=f, stderr=subprocess.STDOUT)
        try:
            rc = p.wait(timeout=a.timeout)
        except subprocess.TimeoutExpired:
            p.kill()
            rc = "timeout"
    mins = (time.time() - t0) / 60
    tail = logf.read_text(encoding="utf-8", errors="replace").splitlines()[-15:]
    print(f"package exit {rc} after {mins:.0f} min, log {logf}")
    print("\n".join(tail))
    exe = pathlib.Path(a.out) / "Windows" / "RealismLab.exe"
    print(f"exe: {exe} ({'found' if exe.exists() else 'MISSING'})")
    sys.exit(0 if rc == 0 and exe.exists() else 1)


if __name__ == "__main__":
    main()
