"""Run one Unreal step with a watchdog (niveau 7 v2: in version 1 a Python error left the editor idle for 47 min and
nobody noticed). Starts Unreal, follows its log, and stops it at once on a Python error, a crash or a time limit.
Every run is an activity in the niveau 7 logbook (tools/lablog.py).

  python tools/unreal/run_ue.py ID "title" "description" --cmd SCRIPT [--timeout 3600]      headless commandlet
  python tools/unreal/run_ue.py ID "title" "description" --task district [--timeout 1800]   editor + Saved/lab_task.txt
  python tools/unreal/run_ue.py ID "title" "description" --args "<extra unreal arguments>"   anything else (e.g. -game)
Exit code 0 = Unreal ended normally and the log has no error.
"""
import argparse
import os
import pathlib
import shlex
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
UE = pathlib.Path(r"C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64")
# LAB_UEPROJ: the Unreal project folder when the scripts run from a worktree without the (untracked) Content
UEP = pathlib.Path(os.environ.get("LAB_UEPROJ") or ROOT / "unreal" / "RealismLab")
PROJ = UEP / "RealismLab.uproject"
FATAL = ("LogPython: Error", "Assertion failed", "=== Critical error", "Fatal error", "Unable to build Nanite")


def log(*a):
    subprocess.run([sys.executable, str(ROOT / "tools" / "lablog.py"), *a], check=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("id")
    ap.add_argument("title")
    ap.add_argument("desc")
    ap.add_argument("--cmd")
    ap.add_argument("--task")
    ap.add_argument("--args", default="")
    ap.add_argument("--timeout", type=float, default=3600)
    ap.add_argument("--front", action="store_true", help="keep the editor window in front (fps, screenshots)")
    a = ap.parse_args()
    logname = f"lab_{a.id}"
    logfile = UEP / "Saved" / "Logs" / f"{logname}.log"
    logfile.unlink(missing_ok=True)
    if a.cmd:
        argv = [str(UE / "UnrealEditor-Cmd.exe"), str(PROJ), "-run=pythonscript", f"-script={ROOT / a.cmd}",
                "-unattended", "-nop4", "-nosplash"]
    else:
        if a.task:
            (UEP / "Saved" / "lab_task.txt").write_text(a.task)
        exe = "UnrealEditor-Cmd.exe" if "-run=" in a.args else "UnrealEditor.exe"     # commandlets (HLOD) headless
        argv = [str(UE / exe), str(PROJ), "-nosplash"]
    argv += shlex.split(a.args) + [f"-log={logname}.log"]
    log("start", a.id, a.title, a.desc)
    t0 = time.time()
    p = subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    pos, why = 0, None
    if a.front:
        sys.path.insert(0, str(ROOT / "tools" / "people"))
        from run_ue import front   # tools/people/run_ue.py: viewport/fps only honest with the window in front
    while p.poll() is None:
        time.sleep(5)
        if a.front:
            front(p.pid)
        if logfile.exists():
            with logfile.open("rb") as f:
                f.seek(pos)
                chunk = f.read()
                pos += len(chunk)
            for line in chunk.decode("utf-8", errors="replace").splitlines():
                if any(k in line for k in FATAL):
                    why = line.strip()[:250]
                    break
        if why is None and time.time() - t0 > a.timeout:
            why = f"time limit {a.timeout:.0f} s"
        if why:
            p.kill()
            break
    p.wait()
    rc = p.returncode
    if why is None and rc != 0 and not a.task:      # the editor closed by shoot.py ends with code 1: not an error
        why = f"exit code {rc}"
    lines = logfile.read_text(encoding="utf-8", errors="replace").splitlines() if logfile.exists() else []
    ue = [ln.split("LogPython: ")[-1] for ln in lines if "[ue]" in ln][-3:]
    log("end", a.id, ("MISLUKT: " + why if why else "ok") + " | " + " / ".join(ue)[:300])
    print("\n".join(ue))
    print("FAILED: " + why if why else f"ok in {time.time() - t0:.0f} s")
    sys.exit(1 if why else 0)


if __name__ == "__main__":
    main()
