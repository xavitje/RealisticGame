"""Niveau 7: build and export every tile of the district, N Blender processes at a time (CPU work, lesson 2).

Usage: python tools/district/build_all.py [--name grachtengordel_oost] [--jobs 4] [--only 0_0,1_0]
Every tile is a separate activity in the niveau 7 logbook (tools/lablog.py) with its own start and end time.
A tile whose FBX already exists is skipped (rerun after a failure only redoes what is missing).
"""
import argparse
import json
import pathlib
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[2]
BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"


def log(*args):
    subprocess.run([sys.executable, str(ROOT / "tools" / "lablog.py"), *args], check=False)


def one(name, key, out):
    if (out / f"tile_{key}.fbx").exists() and (out / f"tile_{key}.json").exists():
        return key, "skip"
    log("start", f"tile-{key}", f"Tegel {key} bouwen + exporteren", f"Blender headless, tools/district/build_tile.py --tile {key}")
    p = subprocess.run([BLENDER, "-b", "--factory-startup", "--python-exit-code", "1", "-P",
                        str(ROOT / "tools" / "district" / "build_tile.py"), "--", "--name", name, f"--tile={key}"],   # '=': a key like -2_-2 would be read as an option
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    line = next((ln for ln in p.stdout.splitlines() if ln.startswith("[tile]")), "")
    if p.returncode != 0:
        lines = (p.stdout + p.stderr).splitlines()
        err = [ln for ln in lines if "Error" in ln or "Traceback" in ln][-3:] or lines[-3:]   # else: the last words
        log("end", f"tile-{key}", "MISLUKT: " + " | ".join(err)[:300])
        return key, "fail"
    log("end", f"tile-{key}", line.replace("[tile] ", "").replace("|", "/"))
    return key, "ok"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="grachtengordel_oost")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    tiles = json.loads((ROOT / "assets" / "street" / a.name / "tiles.json").read_text(encoding="utf-8"))
    keys = a.only.split(",") if a.only else sorted(tiles, key=lambda k: -len(tiles[k]["buildings"]))   # big first
    out = ROOT / "unreal" / "export" / a.name
    t0 = time.time()
    with ThreadPoolExecutor(a.jobs) as ex:
        res = list(ex.map(lambda k: one(a.name, k, out), keys))
    fails = [k for k, r in res if r == "fail"]
    print(f"[all] {len(res)} tiles in {time.time() - t0:.0f} s, failed: {fails}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
