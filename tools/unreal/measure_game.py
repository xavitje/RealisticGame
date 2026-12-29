"""Niveau 7 v2: fps measured in the game itself (-game), not in the editor: no editor overhead, and no throttling
when another window is in front (version 1 measured 8 fps for that reason). The player stands at the PlayerStart
on the Reguliersgracht quay; the CSV profiler records every frame.

  python tools/unreal/measure_game.py [--map /Game/Maps/Wijk] [--frames 2400]
  python tools/unreal/measure_game.py --exe D:/RG_build/Windows/RealismLab.exe --out wereld_nul_cooked.json   (packaged)
Writes media/niveau7/game_fps.json (average and 1 % lowest fps over the last half of the frames, i.e. after loading).
"""
import argparse
import csv
import json
import os
import re
import pathlib
import subprocess
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
UE = r"C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe"
# LAB_UEPROJ: the project dir to run (as run_ue.py), e.g. D:/RealisticGame/unreal/RealismLab
PROJ = pathlib.Path(os.environ.get("LAB_UEPROJ", ROOT / "unreal" / "RealismLab")) / "RealismLab.uproject"
CSV = PROJ.parent / "Saved" / "Profiling" / "CSV"


def gpu_used_mb():
    """Whole-GPU memory in use (nvidia-smi); the peak over the run is the game's VRAM plus the desktop's ~0.5 GB."""
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=10)
        return int(r.stdout.split()[0])
    except Exception:
        return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--map", default="/Game/Maps/Wijk")
    ap.add_argument("--frames", type=int, default=2400)
    ap.add_argument("--res", default="2560x1440")
    # M0 target: 1440p with DLSS Quality (2/3 of the resolution, upscaled by DLSS)
    ap.add_argument("--cmds", default="t.MaxFPS 0,r.NGX.DLSS.Enable 1,r.ScreenPercentage 66.7")
    ap.add_argument("--args", default="-LabNoMenu", help="extra game arguments, e.g. '-LabNoMenu -LabEnemies=10 -LabGear=1'")
    ap.add_argument("--exe", help="a packaged (cooked) game exe instead of the editor, e.g. D:/RG_build/Windows/RealismLab.exe")
    ap.add_argument("--out", default="game_fps.json")
    a = ap.parse_args()
    # Git Bash turns /Game/... into C:/Program Files/Git/Game/... and the cook silently falls back to the default map
    assert all(m.startswith("/Game/") and ":" not in m for m in a.map.split("+")), f"bad map path {a.map}: use MSYS_NO_PATHCONV=1"
    global CSV
    if a.exe:     # a packaged game writes its Saved/ next to the exe
        CSV = pathlib.Path(a.exe).parent / "RealismLab" / "Saved" / "Profiling" / "CSV"
    gamelog = CSV.parents[1] / "Logs" / "lab_game.log"
    gamelog.unlink(missing_ok=True)
    head = [a.exe, a.map] if a.exe else [UE, str(PROJ), a.map, "-game"]
    t0 = time.time()
    p = subprocess.Popen([*head, "-windowed", f"-ResX={a.res.split('x')[0]}", f"-ResY={a.res.split('x')[1]}", "-nosplash",
                          "-csvExitOnCompletion", f"-ExecCmds={a.cmds},csvprofile frames={a.frames}", f"-abslog={gamelog}", *a.args.split()])
    f, vram = None, 0
    while time.time() - t0 < 900:
        time.sleep(5)
        vram = max(vram, gpu_used_mb())
        new = [c for c in CSV.glob("*.csv") if c.stat().st_mtime > t0] if CSV.exists() else []
        if new and p.poll() is not None and not a.exe:     # a packaged RealismLab.exe is a launcher that exits at once
            f = max(new, key=lambda c: c.stat().st_mtime)
            break
        if new and time.time() - max(c.stat().st_mtime for c in new) > 20:
            f = max(new, key=lambda c: c.stat().st_mtime)
            break
    if p.poll() is None:
        p.kill()
    if a.exe:     # the packaged game ignores -csvExitOnCompletion
        subprocess.run(["taskkill", "/F", "/IM", "RealismLab*.exe"], capture_output=True)
        time.sleep(5)     # the killed game still holds the CSV for a moment
    assert f, "no CSV profile written (check -csvCaptureFrames in this engine version)"
    rows = list(csv.DictReader(f.open(encoding="utf-8", errors="replace")))
    ft = [float(r["FrameTime"]) for r in rows if r.get("FrameTime", "").replace(".", "", 1).isdigit()]
    ft = ft[len(ft) // 2:]
    avg = 1000.0 / (sum(ft) / len(ft))
    low = 1000.0 / sorted(ft)[int(len(ft) * 0.99)]
    log = gamelog.read_text(encoding="utf-8", errors="replace") if gamelog.exists() else ""
    load = re.findall(r"Took ([0-9.]+) seconds to LoadMap", log)      # LogLoad line, one per map load
    out = dict(map=a.map, exe=a.exe, res=a.res, cmds=a.cmds, args=a.args, frames=len(ft), avg_fps=round(avg, 1),
               low1_fps=round(low, 1), loadmap_s=[float(x) for x in load], peak_gpu_mb=vram,
               mesh_waits=log.count("being ready"), csv=f.name)
    (ROOT / "media" / "niveau7").mkdir(parents=True, exist_ok=True)
    (ROOT / "media" / "niveau7" / a.out).write_text(json.dumps(out, indent=1))
    print(out)


if __name__ == "__main__":
    main()
