"""Wereld laden en geheugen (02-12): start /Game/Maps/Wereld in -game and measure loading and memory, no changes made.

  MSYS_NO_PATHCONV=1 python tools/unreal/measure_load.py --out renders/stad/wereld/laden/meting_voor.md [--secs 150]

Measured:
  * launch -> map loaded (LogLoad "Took N seconds to LoadMap") and launch -> first playable frame (the first
    "[swim] at z" line of -LabDebugSwim: the player pawn is possessed and ticking)
  * RAM of the game process (working set, polled every 3 s: peak and the mean of the last 30 s = steady) and its own
    peak working set from Windows; VRAM of the whole GPU (nvidia-smi, minus the idle value before the start)
  * memreport -full right after the map loaded (Saved/Profiling/MemReports): texture streaming pool, loaded
    MaterialInstanceConstant count, the 20 biggest objects; over-budget / pool warnings in the log
"""
import argparse
import datetime
import json
import pathlib
import re
import subprocess
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
GAME = pathlib.Path("D:/RealisticGame")          # the Unreal project lives in the main checkout
UE = r"C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe"
PROJ = GAME / "unreal" / "RealismLab" / "RealismLab.uproject"
SAVED = GAME / "unreal" / "RealismLab" / "Saved"


def gpu_mb():
    r = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True)
    return int(r.stdout.split()[0])


def ram(pid):
    """(working set MB, peak working set MB) of the process, 0 when it is gone."""
    r = subprocess.run(["powershell", "-NoProfile", "-Command",
                        f"$p=Get-Process -Id {pid} -ErrorAction SilentlyContinue; if($p){{\"$($p.WorkingSet64) $($p.PeakWorkingSet64)\"}}"],
                       capture_output=True, text=True)
    v = r.stdout.split()
    return (int(v[0]) // 2**20, int(v[1]) // 2**20) if len(v) == 2 else (0, 0)


def stamp(line):
    m = re.match(r"\[(\d{4}\.\d\d\.\d\d-\d\d\.\d\d\.\d\d):(\d{3})\]", line)
    return datetime.datetime.strptime(m.group(1), "%Y.%m.%d-%H.%M.%S").timestamp() + int(m.group(2)) / 1000 if m else None


def memreport_numbers(text):
    """From a memreport -full: process memory, the class table (count and resource size per class), the biggest
    single meshes and textures, Nanite GPU memory."""
    out, classes, objs = {}, [], []
    m = re.search(r"Process Physical Memory: ([0-9.]+) MB used, ([0-9.]+) MB peak", text)
    if m:
        out["memreport_process_mb"] = float(m.group(1))
    for cls, cnt, res in re.findall(r"^\s+(\w+)\s+(\d+)\s+[0-9.]+\s+[0-9.]+\s+([0-9.]+)\s", text.split('obj list class=SkeletalMesh -resourcesizesort')[0], re.M):
        classes.append((float(res) / 1024, cls, int(cnt)))
    out["mic_count"] = next((c for _, k, c in classes if k == "MaterialInstanceConstant"), None)
    for kind, path, res in re.findall(r"^\s+(StaticMesh|SkeletalMesh) (/\S+)\s+[0-9.]+\s+[0-9.]+\s+([0-9.]+)\s", text, re.M):
        objs.append((float(res) / 1024, kind, path.split(".")[0]))
    for w, h, kb, path in re.findall(r"^\d+x\d+ \(\d+ KB, -?\d+\), (\d+)x(\d+) \((\d+) KB\), \w+, \w+, (/\S+?),", text, re.M):
        objs.append((int(kb) / 1024, f"Texture2D {w}x{h}", path.split(".")[0]))
    m = re.search(r"Shown \d+ entries with name Nanite\. Size: ([0-9.]+)/([0-9.]+) MB", text)
    if m:
        out["nanite_gpu_mb"], out["rhi_tracked_mb"] = float(m.group(1)), float(m.group(2))
    best = {}
    for mb, kind, path in objs:
        best[path] = max(best.get(path, (0, kind)), (mb, kind))
    return out, sorted(classes, reverse=True)[:15], sorted(((mb, k, p) for p, (mb, k) in best.items()), reverse=True)[:20]


def csv_numbers(t0):
    """Texture streaming from the CSV profile (csvprofile): mean of the last 300 frames of every TextureStreaming
    column (MB), and the max of the over-budget column."""
    import csv
    d = SAVED / "Profiling" / "CSV"
    new = [c for c in d.glob("*.csv") if c.stat().st_mtime > t0] if d.exists() else []
    if not new:
        return {}
    rows = list(csv.DictReader(max(new, key=lambda c: c.stat().st_mtime).open(encoding="utf-8", errors="replace")))
    rows = [r for r in rows if (r.get("FrameTime") or "").replace(".", "", 1).isdigit()]
    out = {}
    for k in rows[0] if rows else []:
        if k.startswith("TextureStreaming/"):
            v = [float(r[k]) for r in rows[-300:] if (r.get(k) or "").replace(".", "", 1).replace("-", "", 1).isdigit()]
            if v:
                out["csv_" + k.split("/", 1)[1]] = round(sum(v) / len(v), 1)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--map", default="/Game/Maps/Wereld")
    ap.add_argument("--secs", type=int, default=150)
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", default="Wereld laden: meting")
    ap.add_argument("--args", default="")
    a = ap.parse_args()
    assert a.map.startswith("/Game/") and ":" not in a.map, f"bad map path {a.map}: use MSYS_NO_PATHCONV=1"
    log = SAVED / "Logs" / "lab_measure_load.log"
    log.unlink(missing_ok=True)
    reports = SAVED / "Profiling" / "MemReports"
    before = set(reports.rglob("*.memreport")) if reports.exists() else set()
    idle = gpu_mb()
    t0 = time.time()
    p = subprocess.Popen([UE, str(PROJ), a.map, "-game", "-windowed", "-ResX=1920", "-ResY=1080", "-nosplash", "-LabNoMenu",
                          "-LabDebugSwim", "-ExecCmds=memreport -full,csvprofile frames=4000", f"-abslog={log}", *a.args.split()])
    samples = []
    while time.time() - t0 < a.secs and p.poll() is None:
        time.sleep(3)
        samples.append((time.time() - t0, *ram(p.pid), gpu_mb() - idle))
    peak_ws = max(s[2] for s in samples)
    if p.poll() is None:
        p.kill()
    time.sleep(3)
    text = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
    lines = text.splitlines()
    first = next((stamp(ln) for ln in lines if stamp(ln)), None)        # the log's first timestamped line ~ launch
    loadmap = [float(x) for x in re.findall(r"Took ([0-9.]+) seconds to LoadMap", text)]
    play = next((stamp(ln) for ln in lines if "[swim] at z" in ln), None)
    rep = sorted(set(reports.rglob("*.memreport")) - before, key=lambda f: f.stat().st_mtime) if reports.exists() else []
    mem, classes, biggest = memreport_numbers(rep[-1].read_text(encoding="utf-8", errors="replace")) if rep else ({}, [], [])
    mem.update(csv_numbers(t0))
    warn = [ln.split("]", 2)[-1][:200] for ln in lines if re.search(r"over budget|overbudget|pool (is )?full|too small", ln, re.I)]
    steady = [s for s in samples if s[0] > samples[-1][0] - 30]
    res = dict(map=a.map, args=a.args, launch_to_loadmap_s=loadmap, launch_to_play_s=round(play - first, 1) if play and first else None,
               ram_peak_mb=max(peak_ws, max(s[1] for s in samples)), ram_steady_mb=round(sum(s[1] for s in steady) / len(steady)),
               vram_peak_mb=max(s[3] for s in samples), vram_steady_mb=round(sum(s[3] for s in steady) / len(steady)),
               memreport=rep[-1].name if rep else None, **mem, warnings=len(warn))
    out = ROOT / a.out
    out.parent.mkdir(parents=True, exist_ok=True)
    md = [f"# {a.title}", "", f"{datetime.datetime.now():%Y-%m-%d %H:%M}, `{a.map}` in -game (editor exe, 1920x1080), "
          f"{a.secs} s, args `{a.args or '-'}`. Script: tools/unreal/measure_load.py", "", "| meting | waarde |", "|---|---|"]
    md += [f"| {k} | {v} |" for k, v in res.items()]
    md += ["", "## Klassen met het meeste geheugen bij de start (memreport, resource size)", "", "| MB | klasse | aantal |", "|---|---|---|"]
    md += [f"| {mb:.0f} | {cls} | {n} |" for mb, cls, n in classes]
    md += ["", "## 20 grootste geladen assets bij de start (meshes: resource size; textures: grootte in geheugen)", "",
           "| MB | soort | asset |", "|---|---|---|"]
    md += [f"| {mb:.1f} | {k} | {p} |" for mb, k, p in biggest]
    md += ["", f"## Waarschuwingen ({len(warn)})", ""] + [f"- {w}" for w in sorted(set(warn))[:15]]
    md += ["", "## RAM/VRAM-verloop (s, werkset MB, VRAM MB boven idle)", "", "```"] + [f"{s[0]:5.0f} {s[1]:6d} {s[3]:6d}" for s in samples] + ["```"]
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    (out.with_suffix(".json")).write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
