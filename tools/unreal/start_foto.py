"""Pictures of the running game for the start and loading screen (Content/Splash; 31-12). Runs without window focus.

  python tools/unreal/start_foto.py <out folder> <list.txt> [width height]
list.txt, one picture per line, in scene metres (as the map in LabHUD.cpp): name hour camX camY camZ atX atY atZ
"""
import math
import pathlib
import shutil
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
P, OUT = ROOT / "unreal" / "RealismLab", pathlib.Path(sys.argv[1]).resolve()
SHOTS = [ln.split() for ln in pathlib.Path(sys.argv[2]).read_text().splitlines() if ln.strip() and ln[0] != "#"]
W, H = sys.argv[3:5] if len(sys.argv) > 4 else ("1920", "1080")
OUT.mkdir(parents=True, exist_ok=True)
cmd, log = OUT / "cmds.txt", OUT / "foto.log"
for f in (cmd, log):
    f.unlink(missing_ok=True)
p = subprocess.Popen([r"C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe", str(P / "RealismLab.uproject"), "/Game/Maps/Wereld", "-game", "-windowed",
                      "-ResX=1920", "-ResY=1080", "-nosplash", "-LabNoMenu", "-NoLiveCoding", f"-LabCmdFile={cmd.as_posix()}", f"-abslog={log}"])
print("pid", p.pid, flush=True)


def run(*lines, limit=1500):
    t = cmd.with_suffix(".tmp")
    t.write_text("\n".join(lines))
    t.replace(cmd)
    e = time.time() + limit
    while cmd.exists() and p.poll() is None and time.time() < e:
        time.sleep(0.5)
    assert not cmd.exists(), "the game does not answer"


run("lab.god", "DisableAllScreenMessages", "showhud")
time.sleep(40)
was = (1e9, 1e9)
for name, hour, *v in SHOTS:
    x, y, z, ax, ay, az = map(float, v)
    d = math.hypot(ax - x, ay - y)
    yaw, pitch = math.degrees(math.atan2(-(ay - y), ax - x)), math.degrees(math.atan2(az - z, d))
    bx, by = x - (ax - x) / d * 5, y - (ay - y) / d * 5                    # the player stands behind the camera
    go, far = f"lab.goto {bx * 100:.0f} {-by * 100:.0f} 150 {yaw:.1f}", math.dist(was, (x, y)) > 60
    cam = f"lab.cam {x * 100:.0f} {-y * 100:.0f} {z * 100:.0f} {pitch:.1f} {yaw:.1f}"
    run(go, f"heist.hour {hour}", cam)
    time.sleep(22 if far else 6)
    if far:                                                                 # the street was not there yet and he fell in the water, whose camera wins: once more
        run(go, cam)
        time.sleep(4)
    was, f = (x, y), OUT / f"{name}.png"
    f.unlink(missing_ok=True)
    run(f"HighResShot {W}x{H} filename=\"{f.as_posix()}\"")
    e = time.time() + 40
    while not f.exists() and time.time() < e:
        time.sleep(0.5)
    print(name, "ok" if f.exists() else "NO PICTURE", flush=True)
run("quit")
try:
    p.wait(90)
except subprocess.TimeoutExpired:
    print("STILL OPEN", p.pid)
