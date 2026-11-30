"""Niveau 7 v2: fps measured in the game itself (-game), not in the editor: no editor overhead, and no throttling
when another window is in front (version 1 measured 8 fps for that reason). The player stands at the PlayerStart
on the Reguliersgracht quay; the CSV profiler records every frame.

  python tools/unreal/measure_game.py [--map /Game/Maps/Wijk] [--frames 2400]
Writes media/niveau7/game_fps.json (average and 1 % lowest fps over the last half of the frames, i.e. after loading).
"""
import argparse
import csv
import json
import pathlib
import subprocess
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
UE = r"C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe"
PROJ = ROOT / "unreal" / "RealismLab" / "RealismLab.uproject"
CSV = ROOT / "unreal" / "RealismLab" / "Saved" / "Profiling" / "CSV"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--map", default="/Game/Maps/Wijk")
    ap.add_argument("--frames", type=int, default=2400)
    ap.add_argument("--res", default="2560x1440")
    # M0 target: 1440p with DLSS Quality (2/3 of the resolution, upscaled by DLSS)
    ap.add_argument("--cmds", default="t.MaxFPS 0,r.NGX.DLSS.Enable 1,r.ScreenPercentage 66.7")
    ap.add_argument("--args", default="-LabNoMenu", help="extra game arguments, e.g. '-LabNoMenu -LabEnemies=10 -LabGear=1'")
    a = ap.parse_args()
    t0 = time.time()
    p = subprocess.Popen([UE, str(PROJ), a.map, "-game", "-windowed", f"-ResX={a.res.split('x')[0]}", f"-ResY={a.res.split('x')[1]}", "-nosplash",
                          "-csvExitOnCompletion", f"-ExecCmds={a.cmds},csvprofile frames={a.frames}", f"-abslog={CSV.parents[1] / 'Logs' / 'lab_game.log'}", *a.args.split()])
    f = None
    while time.time() - t0 < 900:
        time.sleep(5)
        new = [c for c in CSV.glob("*.csv") if c.stat().st_mtime > t0] if CSV.exists() else []
        if new and p.poll() is not None:
            f = max(new, key=lambda c: c.stat().st_mtime)
            break
        if new and time.time() - max(c.stat().st_mtime for c in new) > 20:
            f = max(new, key=lambda c: c.stat().st_mtime)
            break
    if p.poll() is None:
        p.kill()
    assert f, "no CSV profile written (check -csvCaptureFrames in this engine version)"
    rows = list(csv.DictReader(f.open(encoding="utf-8", errors="replace")))
    ft = [float(r["FrameTime"]) for r in rows if r.get("FrameTime", "").replace(".", "", 1).isdigit()]
    ft = ft[len(ft) // 2:]
    avg = 1000.0 / (sum(ft) / len(ft))
    low = 1000.0 / sorted(ft)[int(len(ft) * 0.99)]
    out = dict(map=a.map, res=a.res, cmds=a.cmds, args=a.args, frames=len(ft), avg_fps=round(avg, 1), low1_fps=round(low, 1), csv=f.name)
    (ROOT / "media" / "niveau7").mkdir(parents=True, exist_ok=True)
    (ROOT / "media" / "niveau7" / "game_fps.json").write_text(json.dumps(out, indent=1))
    print(out)


if __name__ == "__main__":
    main()
