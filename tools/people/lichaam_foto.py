"""Pictures in the running game of people you can play as (lab.body), to check clothes, bag straps and balaclava (31-12).

  python tools/people/lichaam_foto.py <out folder> Mei_Heist:1,Mei_Leer:0       (1 = with bag and balaclava, front and back)
"""
import math
import pathlib
import shutil
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
P, OUT = ROOT / "unreal" / "RealismLab", pathlib.Path(sys.argv[1]).resolve()
NAMES = sys.argv[2].split(",")
W, H = ("900", "1200")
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


X, Y = 25000, -51670
def goto(): run(f"lab.goto {X} {Y} 150 0")
run("lab.god", "DisableAllScreenMessages", "heist.hour 12")
time.sleep(30); goto(); time.sleep(25); goto(); time.sleep(5)
for n in NAMES:
    body, geared = n.split(":")
    run(f"lab.body {body} {geared}")
    time.sleep(4)
    for v, a in (("voor", 20), ("achter", 160)) if geared == "1" else (("voor", 15),):
        c, s_ = math.cos(math.radians(a)), math.sin(math.radians(a))
        run(f"lab.cam {X + 250 * c:.0f} {Y + 250 * s_:.0f} 130 -4 {a + 180}")
        time.sleep(2.5)
        f = OUT / f"{body}_{v}.png"; f.unlink(missing_ok=True)
        run(f"HighResShot {W}x{H} filename=\"{f.as_posix()}\"")
        e = time.time() + 40
        while not f.exists() and time.time() < e: time.sleep(0.3)
        print(f.name, f.exists(), flush=True)
run("quit")
try: p.wait(90)
except subprocess.TimeoutExpired: print("STILL OPEN", p.pid)
