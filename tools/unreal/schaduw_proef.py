"""The near-black shade of the Kalverstraat: one camera in the -game, one change at a time, nothing saved.  python tools/unreal/schaduw_proef.py <outdir> [tests]
Prints the share of near-black pixels per test (LAB_UEPROJ = the project with the Wereld)."""
import math
import os
import pathlib
import re
import subprocess
import sys
import time

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "people"))
from run_ue import front  # noqa: E402

OUT = pathlib.Path(sys.argv[1]).resolve()
OUT.mkdir(parents=True, exist_ok=True)
CAM, AT = (243, 516.4, 1.9), (264, 517.3, 0.8)          # kalver5_west of 28-12
PY = """import re
import unreal
n = 0
for c in unreal.ObjectIterator(unreal.StaticMeshComponent):
    m = c.static_mesh
    if m and c.get_owner() and re.fullmatch(r"{mesh}", m.get_name()):
        p = c.get_owner().get_actor_bounds(False)[0]
        if abs(p.x - 25500) < 16000 and abs(p.y + 51700) < 16000:
            c.set_editor_property("affect_distance_field_lighting", {on})
            n += 1
            unreal.log_warning(f"[proef] {{m.get_name()}} field {on}")
unreal.log_warning(f"[proef] {{n}} components, field {on}")
"""


def py(name, **kw):
    f = OUT / f"{name}.py"
    f.write_text(PY.format(**kw))
    return f"py {f.as_posix()}"


TILE = r"SM_tile_-?\d+_-?\d+"
FIELD = {"huizen": TILE, "spullen": TILE + "_(?!grond).+", "bomen": "SM_tile_proto.*", "grond": TILE + "_grond", "alles_behalve_grond": "SM_tile_(?!.*_grond$).*"}
CVAR = {"zonder_mesh_sdf": "r.Lumen.TraceMeshSDFs", "dfao_uit": "r.DistanceFieldAO", "lumen_gi_uit": "r.Lumen.DiffuseIndirect.Allow"}
WANT = sys.argv[2].split(",") if len(sys.argv) > 2 else [*FIELD, *CVAR]
TESTS = [("basis", [], [])]
TESTS += [(n, [py(n + "_uit", mesh=FIELD[n], on=False)], [py(n + "_aan", mesh=FIELD[n], on=True)]) if n in FIELD else (n, [f"{CVAR[n]} 0"], [f"{CVAR[n]} 1"]) for n in WANT]
TESTS += [("basis_na", [], [])]
UE = r"C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe"
PROJ = os.environ.get("LAB_UEPROJ", str(ROOT / "unreal" / "RealismLab"))
ini = pathlib.Path(PROJ, "Saved/Config/WindowsEditor/GameUserSettings.ini")
own = ini.read_bytes() if ini.exists() else None
cmd, log = OUT / "cmds.txt", OUT / "proef.log"
cmd.unlink(missing_ok=True)
p = subprocess.Popen([UE, f"{PROJ}/RealismLab.uproject", "/Game/Maps/Wereld", "-game", "-windowed", "-ResX=1920", "-ResY=1080", "-nosplash", "-LabNoMenu",
                      "-LabHour=12", "-LabGod", f"-LabCmdFile={cmd}", f"-abslog={log}"])
print("pid", p.pid, flush=True)


def wait(s):
    e = time.time() + s
    while time.time() < e and p.poll() is None:
        front(p.pid)
        time.sleep(3)


def run(lines, limit=90):
    t = cmd.with_suffix(".tmp")
    t.write_text("\n".join(lines))
    t.replace(cmd)
    e = time.time() + limit
    while cmd.exists() and p.poll() is None and time.time() < e:
        front(p.pid)
        time.sleep(1)
    return not cmd.exists()


def dark(f):
    px = list(Image.open(f).convert("L").resize((480, 270)).tobytes())
    return round(100 * sum(v < 8 for v in px) / len(px), 1), round(sum(px) / len(px), 1)


try:
    assert run(["stat none", "showhud"], 1500), "the game never took the commands"
    dx, dy = AT[0] - CAM[0], -(AT[1] - CAM[1])
    h, yaw = math.hypot(dx, dy), math.degrees(math.atan2(dy, dx))
    for s in (25, 12):
        run([f"lab.goto {CAM[0] * 100 - dx / h * 400:.0f} {-CAM[1] * 100 - dy / h * 400:.0f} 130 {yaw:.1f}"])
        wait(s)
    run(["heist.hour 12", f"lab.cam {CAM[0] * 100:.0f} {-CAM[1] * 100:.0f} {CAM[2] * 100:.0f} {math.degrees(math.atan2(AT[2] - CAM[2], h)):.1f} {yaw:.1f}"])
    wait(90)                                            # the light settles for 90 s here (28-12: 39% black after 20 s, 17% after 90 s)
    for name, on, off in TESTS:
        run(on + ["heist.light"])
        wait(40 if on else 10)
        f = OUT / f"{name}.png"
        f.unlink(missing_ok=True)
        run([f'HighResShot 1920x1080 filename="{f.as_posix()}"'])
        wait(8)
        print(name, "near-black %, mean:", dark(f) if f.exists() else "no picture", flush=True)
        run(off)
        wait(30 if off else 1)
finally:
    if p.poll() is None:
        p.kill()
        p.wait()
    if own:
        ini.write_bytes(own)
    print("\n".join(sorted(set(re.findall(r"\[proef\].*|LogPython: Error.*|Command not recognized.*", log.read_text(errors="replace"))))) if log.exists() else "no log")
