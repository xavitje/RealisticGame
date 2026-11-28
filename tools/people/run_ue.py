"""Niveau 8 (mensen): run one MensenLab GUI task and keep the editor window in front while it runs.

Usage: python tools/people/run_ue.py "make_people [names]"|film|film3|probe_outfits [timeout_s]
Why the foreground: the editor viewport only writes high-res screenshots while its window is the foreground window
(found in N8: three runs with zero files and no log line; the moment the window came to the front they appeared).
"""
import ctypes
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
PROJ = ROOT / "unreal" / "MensenLab"
UE = r"C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe"
user32 = ctypes.windll.user32


def front(pid):
    found = []

    def cb(hwnd, _):
        p = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid and user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd) > 0:
            found.append(hwnd)
        return True

    user32.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)(cb), 0)
    for h in found:
        user32.ShowWindow(h, 9)  # SW_RESTORE
        user32.SetForegroundWindow(h)


def main():
    task, timeout = sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 2400
    (PROJ / "Saved").mkdir(exist_ok=True)
    (PROJ / "Saved" / "lab_task.txt").write_text(task)
    proc = subprocess.Popen([UE, str(PROJ / "MensenLab.uproject")])
    t0 = time.time()
    while proc.poll() is None:
        if time.time() - t0 > timeout:  # never leave an editor idling for hours (happened twice in N8)
            proc.kill()
            sys.exit(f"[mensen] {task}: timeout after {timeout:.0f} s, editor killed")
        front(proc.pid)
        time.sleep(3)
        log = PROJ / "Saved" / "Logs" / "MensenLab.log"   # watchdog: stop at once on a crash or a Python error
        if time.time() - t0 > 30 and log.exists():
            bad = [ln for ln in log.read_text(encoding="utf-8", errors="replace").splitlines()
                   if any(k in ln for k in ("LogPython: Error", "Assertion failed", "=== Critical error", "Fatal error"))]
            if bad:
                proc.kill()
                sys.exit(f"[mensen] {task}: stopped: {bad[0][:250]}")
    print(f"[mensen] {task}: editor exited {proc.returncode} after {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
