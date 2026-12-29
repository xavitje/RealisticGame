"""The nine Drissi Works cars in the running game (after rit.py of the brandless cars, 29-12). Changes nothing in the project; closes the game with quit
and puts Rafi's GameUserSettings.ini back (a -game run in a window overwrites the resolution).
  python tools/unreal/drissi_rit.py <out folder> [kies] [plek] [rijden] [nacht] [park]      LAB_CARS=x1,rossa: only those
kies: the candidate places from above; plek: photos of the parking places of assets/life/drissi_plekken.json; rijden: each car on a straight road (0-50, 0-100, top after 10 s, brake, turn, height, photo); nacht: photos with the lamps on;
park: gets into each car that stands parked there, photo, and drives out of the bay over the kerbs. Results: <out>/rit.json."""
import ctypes
import json
import math
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "people"))
from run_ue import front  # noqa: E402

u, P = ctypes.windll.user32, pathlib.Path(os.environ.get("LAB_UEPROJ") or ROOT / "unreal" / "RealismLab")
S, STEPS = pathlib.Path(sys.argv[1]).resolve(), sys.argv[2:] or ["plek", "rijden", "nacht", "park"]
S.mkdir(parents=True, exist_ok=True)
CARS = (os.environ.get("LAB_CARS") or "x1,x1r,ottocento,orizzonte,ala,anima,terra,ritmo,rossa").split(",")
INFO = {c: json.loads((ROOT / "assets/life/cars" / f"dw_{c}" / "car.json").read_text()) for c in CARS}
cmd, log, shots, ini = S / "cmds.txt", S / "rit.log", P / "Saved/Screenshots", P / "Saved/Config/WindowsEditor/GameUserSettings.ini"
W, A_, S_, D, E, SPACE = 0x57, 0x41, 0x53, 0x44, 0x45, 0x20
cmd.unlink(missing_ok=True)
log.unlink(missing_ok=True)
shutil.copy2(ini, S / "GameUserSettings.ini")
p = subprocess.Popen([r"C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe", str(P / "RealismLab.uproject"), "/Game/Maps/Wereld", "-game", "-windowed",
                      "-ResX=1920", "-ResY=1080", "-nosplash", "-LabNoMenu", "-LabPerf", "-LabCarTrace", "-LabCarLog", f"-LabCmdFile={cmd.as_posix()}", f"-abslog={log}",
                      "-ExecCmds=r.NGX.DLSS.Enable 1,r.ScreenPercentage 66.7,t.MaxFPS 0"], env={**os.environ, "UE-ZenLimitProcessLifetime": "false"})
print("pid", p.pid, flush=True)
t0 = time.time()


def win():
    out = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def f(h, _):
        q = ctypes.c_ulong()
        u.GetWindowThreadProcessId(ctypes.c_void_p(h), ctypes.byref(q))
        if q.value == p.pid and u.IsWindowVisible(ctypes.c_void_p(h)):
            out.append(h)
        return True
    u.EnumWindows(f, None)
    return out[0]


def key(vk, down):
    u.PostMessageW(ctypes.c_void_p(win()), 0x100 if down else 0x101, vk, 1 | u.MapVirtualKeyW(vk, 0) << 16 | (0 if down else 0xC0000000))


def hold(vks, s):
    e = time.time() + s
    while time.time() < e:
        for v in vks:
            key(v, 1)
        time.sleep(.2)
    for v in vks:
        key(v, 0)


def wait(s):
    e = time.time() + s
    while time.time() < e and p.poll() is None:
        front(p.pid)
        time.sleep(1)


def run(lines, limit=60, keep=()):
    t = cmd.with_suffix(".tmp")
    t.write_text("\n".join(lines))
    t.replace(cmd)
    e = time.time() + limit
    while cmd.exists() and p.poll() is None and time.time() < e:
        for v in keep:
            key(v, 1)
        time.sleep(.2) if keep else (front(p.pid), time.sleep(.5))
    return not cmd.exists()


def text(at):
    with open(log, "rb") as f:
        f.seek(at)
        return f.read().decode("utf-8", "replace")


def trace(at):      # time, dt, x, y, z, camera xyz, yaw, pitch, camera yaw, speed cm/s
    return [q for m in re.findall(r"\[trace\] ([-0-9. ]+)\r?\n", text(at)) if len(q := [float(v) for v in m.split()]) == 12]      # the last line can be half written


def size():
    return log.stat().st_size


def photo(name, keep=()):
    t = time.time() - 1
    run(["shot"], keep=keep)
    e = time.time() + 15
    while time.time() < e:
        for v in keep:
            key(v, 1)
        n = [x for x in shots.rglob("*.png") if x.stat().st_mtime > t]
        if n:
            time.sleep(.6)
            Image.open(n[0]).convert("RGB").save(S / f"{name}.jpg", quality=90)
            n[0].unlink()
            return True
        time.sleep(.2)
    return False


def cam(x, y, z, turn, dist, high):
    a = math.radians(turn)
    return f"lab.cam {x + math.cos(a) * dist:.0f} {y + math.sin(a) * dist:.0f} {z + high:.0f} {-math.degrees(math.atan2(high - 50, dist)):.1f} {turn + 180:.1f}"


def get_in():
    for _ in range(8):
        s = size()
        hold([E], .3)
        wait(2)
        if trace(s):
            return s
    return None


def day(h):
    run([f"heist.hour {h}", "lab.Rain 0", "lab.Wet 0"])


def candidates():
    """Straight from above, nose up: is there a tree, a lamp post or a driveway in the empty place? Saved/drissi_kandidaten.json, neighbours one after the other."""
    was = (1e9, 1e9)
    for k, (x, y, z, yaw) in json.loads((P / "Saved" / "drissi_kandidaten.json").read_text()).items():
        c = f"lab.cam {x:.0f} {y:.0f} {z + 900:.0f} -89.9 {yaw:.1f}"
        run([f"lab.goto {x:.0f} {y:.0f} {z + 150:.0f} {yaw:.0f}", c]); wait(4 if math.dist(was, (x, y)) < 8000 else 14); run([c, "heist.hour 14"]); wait(1)
        was = (x, y)
        print(k, photo(f"kies_{k}"), flush=True)
    run(["lab.cam"])


def places():
    for car, (x, y, z, yaw, *_) in PLACES.items():
        a = math.radians(yaw)
        go = f"lab.goto {x + math.sin(a) * 260:.0f} {y - math.cos(a) * 260:.0f} {z + 150:.0f} {yaw + 90:.0f}"
        run([go]); wait(25); run([go]); day(14)
        for k, turn in (("a", 50), ("b", -50)):
            run([cam(x, y, z, yaw + turn, 850, 420), "heist.hour 14"]); wait(3)
            print(car, k, photo(f"plek_{car}_{k}"), flush=True)
        run(["lab.cam"])


def drive(n, m, night):
    a, b = (-1400, -170), (-2400, -60)
    L = math.dist(a, b)
    dx, dy = (b[0] - a[0]) / L, -(b[1] - a[1]) / L
    at, yaw = (L - 200) * 100, math.degrees(math.atan2(dy, dx))
    x, y = a[0] * 100 + dx * at, -a[1] * 100 + dy * at
    hour = 21.5 if night else 14
    run(["DestroyAll LabCar", f"lab.goto {x:.0f} {y:.0f} 130 {yaw:.2f}"]); day(hour)
    wait(45 if n == 0 else 5)      # the street loads late: put the player back on it
    run([f"lab.goto {x:.0f} {y:.0f} 130 {yaw:.2f}"]); wait(3)
    s0 = size()
    run([f"lab.car dw_{m}"]); wait(3)
    w = 100 * INFO[m]["half_track"] + 13 + 45
    run([f"lab.goto {x + dx * 830 + dy * w:.0f} {y + dy * 830 - dx * w:.0f} 130 {yaw + 90:.1f}"]); wait(2)
    s1 = get_in()
    r = dict(inside=s1 is not None)
    if s1 is None:
        return r
    if night:
        for _ in range(22 if n == 0 else 9):
            run([f"heist.hour {hour}"]); wait(1)
        r["photo"] = photo(f"{m}_nacht")
        gx, gy = x + dx * 800, y + dy * 800
        run([cam(gx, gy, 0, yaw + 30, 750, 130), f"heist.hour {hour}"]); wait(2)
        photo(f"{m}_nacht_voor")
        run(["lab.cam"]); hold([E], .3); wait(1.5)
        return r
    wait(2)
    line = r"km/h (\S+) pos \S+ \S+ (\S+) yaw \S+ pitch (\S+) roll (\S+) wheels (\d+)"
    r["rest"] = re.findall(line, text(s1))[-1:]
    s = size(); hold([W], 5); r["photo"] = photo(f"{m}_rijdt", (W,)); hold([W], 4); g = trace(s)
    s = size(); hold([S_], 3.2); br = trace(s); hold([SPACE], 1)
    s3 = size(); hold([W], 2); hold([W, D], 2.2); tu = trace(s3); hold([SPACE], 2.5); wait(1.5)
    go = next((q for q in g if q[-1] > 20), g[0])[0]
    for v in (50, 100):
        r[f"0-{v}"] = next((round(q[0] - go, 1) for q in g if q[-1] * .036 >= v), None)
    st = next((q for q in br if q[-1] < 20), br[-1])
    r.update(top_kmh=round(max(q[-1] for q in g) * .036), z=[min(q[4] for q in g), max(q[4] for q in g)], pitch=[min(q[9] for q in g), max(q[9] for q in g)],
             brake=[round(br[0][-1] * .036), round(st[-1] * .036), round(st[0] - br[0][0], 1)], turn_deg=round((tu[-1][8] - tu[0][8] + 180) % 360 - 180),
             fps=round(len(g) / sum(q[1] for q in g)), end=re.findall(line, text(s3))[-1:], sound=re.findall(r"\[car\] engine of .*", text(s0))[:2])
    hold([E], .3); wait(1.5)
    return r


def parked(m):
    """Out of the bay the way the place says (links, rechts, recht: 1 s straight on first); short, or the driver dies against a house. A parked car can be taken once per game."""
    x, y, z, yaw = PLACES[m][:4]
    a, w, way = math.radians(yaw), 100 * INFO[m]["half_track"] + 13 + 45, PLACES[m][4]
    go = f"lab.goto {x + math.sin(a) * w:.0f} {y - math.cos(a) * w:.0f} {z + 150:.0f} {yaw + 90:.0f}"
    run(["DestroyAll LabCar", go]); wait(25); run([go]); day(14); wait(2)
    for k, t in (("voor", 40), ("achter", 215)):
        run([cam(x, y, z, yaw + t, 720, 190), "heist.hour 14"]); wait(3)
        photo(f"park_{m}_{k}")
    run(["lab.cam", go]); wait(1)
    s0 = size()
    if get_in() is None:
        return "not in"
    s = size(); way == "recht" and hold([W], 1); hold([W, D if way == "rechts" else A_], 1.4); hold([W], .4); g = trace(s); photo(f"rand_{m}"); hold([SPACE], 1.5)
    r = dict(car=re.findall(r"\[lab\] car .*", text(s0))[:1], moved=re.findall(r"\[lab\] \S+ stands in .*", text(s0)), way=round(math.dist(g[0][2:4], g[-1][2:4]) / 100, 1),
             z=[min(q[4] for q in g), max(q[4] for q in g)], pitch=[min(q[9] for q in g), max(q[9] for q in g)], top_kmh=round(max(q[-1] for q in g) * .036))
    hold([E], .3); wait(1.5)
    return r


PLACES = {}
if {"plek", "park"} & set(STEPS):
    PLACES = {c: v for c, v in json.loads((ROOT / "assets/life/drissi_plekken.json").read_text()).items() if c in CARS}
res = json.loads((S / "rit.json").read_text()) if (S / "rit.json").exists() else {}
try:
    ok = run(["stat none"], 1500)
    print("game ready", ok, round(time.time() - t0), "s", flush=True)
    assert ok
    wait(20)
    if "kies" in STEPS:
        day(14)
        candidates()
    if "plek" in STEPS:
        places()
    todo = [(m, f, q) for q, f in ((False, "rijden"), (True, "nacht")) if f in STEPS for m in CARS]
    for n, (m, name, night) in enumerate(todo):
        res.setdefault(m, {})[name] = drive(n % len(CARS), m, night)
        print(m, name, res[m][name], flush=True)
        (S / "rit.json").write_text(json.dumps(res, indent=1))
    for m in CARS if "park" in STEPS else ():
        res.setdefault(m, {})["park"] = parked(m)
        print(m, "park", res[m]["park"], flush=True)
        (S / "rit.json").write_text(json.dumps(res, indent=1))
finally:
    if p.poll() is None:
        cmd.unlink(missing_ok=True)
        run(["quit"])
    try:
        p.wait(240)
        print("closed", p.returncode, flush=True)
        shutil.copy2(S / "GameUserSettings.ini", ini)
    except subprocess.TimeoutExpired:
        print("STILL OPEN after quit, not killed; GameUserSettings.ini not put back", flush=True)
