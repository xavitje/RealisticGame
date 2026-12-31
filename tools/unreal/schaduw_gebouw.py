"""30-12: the house tiles beside a building you can enter: photos inside and outside, noon and night, distance field on and off, in one -game; nothing saved.
  LAB_UEPROJ=<project with the Wereld> python tools/unreal/schaduw_gebouw.py <outdir> supermarkt_nb,kapper      -> photos and metingen.json (mean, share of near-black)"""
import json
import math
import os
import pathlib
import re
import subprocess
import sys
import time

from PIL import Image
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "people"), str(ROOT / "tools" / "city")]
from run_ue import front  # noqa: E402
import wegvrij  # noqa: E402

D = ROOT / "assets" / "street" / "stad2"
INSIDE = {"museum": [[-661.2, 135.3, 3.3], [-649.2, 177.1, 6.6]], "museum_winkel": [[-627.3, 124.2, 3.3], [-645.5, 120.2, 2.5]], "museum_west": [[-668.4, 197.8, 3.3], [-670.8, 179.7, 2.9]],
          "museum_oost": [[-629.2, 192.7, 3.3], [-631.6, 174.6, 2.9]], "museum_boven": [[-629.2, 192.7, 9.3], [-631.6, 174.6, 8.9]],          # the guards' rounds
          "basis": [[-643.4, 63.6, 2.25], [-637.7, 67.5, 1.8]], "theehuis": [[-700, -545, 1.9], [-712, -563, 2.2]]}          # the tea house has no rooms: from its lawn
HOURS = (12, 22)
PY = '''import unreal
n = 0
for c in unreal.ObjectIterator(unreal.StaticMeshComponent):
    if c.static_mesh and c.get_owner() and c.static_mesh.get_name() in {names}:
        c.set_editor_property("affect_distance_field_lighting", {on})
        n += 1
own = []
base = unreal.__dict__.setdefault("lab_bias", {{}})          # the saved correction of each volume (-1.5), kept while the game runs
for v in unreal.ObjectIterator(unreal.PostProcessVolume):          # the building's own exposure: LAB_BIAS=<building>:<stops>,... brighter while the field is off
    if "lab_own_{own}" in [str(t) for t in v.tags]:
        q = v.get_editor_property("settings")
        own.append((round(q.auto_exposure_min_brightness, 3), round(q.auto_exposure_max_brightness, 3), round(q.auto_exposure_bias, 2), q.override_auto_exposure_bias))
        q.set_editor_property("auto_exposure_bias", base.setdefault(v.get_path_name(), q.auto_exposure_bias) + {bias})
        v.set_editor_property("settings", q)
unreal.log_warning(f"[proef] {{n}} house tiles field {on}; {own} volumes (min, max, bias, used) {{own}} plus {bias}")
'''

CAM = """import json, math, unreal
w = unreal.find_object(None, "/Game/Maps/Wereld.Wereld")
own = lambda o: o and "lab_own_{own}" in [str(t) for t in o.tags]
R = []          # the building's own exposure volumes: its rooms (the plan is no help, two shops stand elsewhere)
for v in unreal.ObjectIterator(unreal.PostProcessVolume):
    if own(v):
        c, e = v.get_actor_bounds(False)
        R.append((c.x - e.x, c.y - e.y, c.x + e.x, c.y + e.y))
def free(a, d, n):          # cm without a hit from a in direction d, inside the room
    if not d[2]:
        far = [0]
        for q in R:
            if q[0] < a.x < q[2] and q[1] < a.y < q[3]:
                tx = ((q[2] if d[0] > 0 else q[0]) - a.x) / d[0] if abs(d[0]) > .01 else n
                ty = ((q[3] if d[1] > 0 else q[1]) - a.y) / d[1] if abs(d[1]) > .01 else n
                far.append(min(n, tx, ty))
        n = max(far)
        if n < 1:
            return 0
    b = unreal.Vector(a.x + d[0] * n, a.y + d[1] * n, a.z + d[2] * n)
    h = unreal.SystemLibrary.line_trace_single(w, a, b, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], unreal.DrawDebugTrace.NONE, True)
    return n if h is None else (h.to_tuple()[4] - a).length()
best, lamps = None, 0
for v in unreal.ObjectIterator(unreal.LightComponent):
    if not own(v.get_owner()):
        continue
    lamps += 1
    for dx, dy in ((0, 0), (120, 0), (-120, 0), (0, 120), (0, -120)):          # beside the lamp too: under it stands a table
        q = v.get_world_location() + unreal.Vector(dx, dy, -25)
        down = free(q, (0, 0, -1), 700)
        if not 140 < down < 700:
            continue
        e = unreal.Vector(q.x, q.y, q.z - down + 165)
        f = [free(e, (math.cos(i * math.pi / 8), math.sin(i * math.pi / 8), 0), 1800) for i in range(16)]
        k = max(range(16), key=lambda i: f[i] + f[i - 1] + f[(i + 1) % 16])
        score = f[k] + f[k - 1] + f[(k + 1) % 16]
        if min(f) > 40 and (best is None or score > best[0]):
            best = (score, [round(e.x), round(e.y), round(e.z), -4, round(k * 22.5, 1)])
open(r"{file}", "w").write(json.dumps(best and best[1]))
unreal.log_warning(f"[proef] {own}: {{lamps}} lamps, {{len(R)}} rooms, camera {{best}}")
"""


def views(name):
    """[inside, outside]: along the long side of the building; from the road on its shady (north) side, nothing in between"""
    base = re.sub("^museum_.*", "museum", name)
    plan = json.loads((ROOT / "assets/city/stadsplan_v2.json").read_text(encoding="utf-8"))
    house = Polygon(next(b["poly"] for b in plan["buildings"] if b["id"] == base))
    r = list(house.minimum_rotated_rectangle.exterior.coords)
    a, b, c = r[0], r[1], r[2]
    if math.dist(a, b) < math.dist(b, c):
        a, b, c = b, c, r[3]
    m, u = house.centroid, ((b[0] - a[0]) * 0.28, (b[1] - a[1]) * 0.28)
    inside = INSIDE.get(name) or [[m.x + u[0], m.y + u[1], 1.75], [m.x - u[0], m.y - u[1], 1.4]]
    ground = json.loads((D / "grond3.json").read_text())
    ground = ground.get("tiles", ground)
    road = unary_union([p for t in ground.values() for n in ("asphalt", "red", "brick", "mid", "walk") for e in t.get(n, [])
                        if (p := Polygon(*((e[0][0], e[0][1:]) if isinstance(e[0][0][0], list) else (e[0], e[1:]))).buffer(0)).distance(house) < 25])
    best = None
    for d in (14, 11, 17, 8):
        for deg in range(0, 360, 10):
            q = house.exterior.interpolate(house.exterior.project(Point(m.x + 90 * math.cos(math.radians(deg)), m.y + 90 * math.sin(math.radians(deg)))))
            p = Point(q.x + d * math.cos(math.radians(deg)), q.y + d * math.sin(math.radians(deg)))
            if road.contains(p.buffer(1)) and road.buffer(0.3).union(house).buffer(0.2).contains(LineString([p, q])):
                s = math.sin(math.radians(deg))
                if best is None or s > best[0]:
                    best = (s, [[p.x, p.y, 1.9], [q.x, q.y, 2.2]])
        if best:
            break
    return {"binnen": inside, **({"buiten": best[1]} if best else {})}


def main():
    out, names = pathlib.Path(sys.argv[1]).resolve(), sys.argv[2].split(",")
    out.mkdir(parents=True, exist_ok=True)
    stay = json.loads((D / "schaduw_tegels.json").read_text(encoding="utf-8"))
    stay = {**stay["blijft"], **stay.get("proef", {})}
    work = {n: (sorted(k for k, v in stay.items() if re.sub("^museum_.*", "museum", n) in v), views(n)) for n in names}
    print(json.dumps(work), flush=True)
    if "--plan" in sys.argv:
        return
    proj = os.environ["LAB_UEPROJ"]
    ini = pathlib.Path(proj, "Saved/Config/WindowsEditor/GameUserSettings.ini")
    own = ini.read_bytes()
    cmd, log = out / "cmds.txt", out / "proef.log"
    cmd.unlink(missing_ok=True)
    p = subprocess.Popen([r"C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe", f"{proj}/RealismLab.uproject", "/Game/Maps/Wereld", "-game", "-windowed",
                          "-ResX=1600", "-ResY=900", "-nosplash", "-LabNoMenu", "-LabHour=12", "-LabGod", f"-LabCmdFile={cmd}", f"-abslog={log}"])
    print("pid", p.pid, flush=True)

    def wait(s):
        e = time.time() + s
        while time.time() < e and p.poll() is None:
            front(p.pid)
            time.sleep(2)

    def run(lines, limit=90):
        t = cmd.with_suffix(".tmp")
        t.write_text("\n".join(lines))
        t.replace(cmd)
        e = time.time() + limit
        while cmd.exists() and p.poll() is None and time.time() < e:
            front(p.pid)
            time.sleep(1)
        return not cmd.exists()

    res = {}
    seen = out / "camera.py"
    feet = out / "speler.py"
    feet.write_text('import unreal\nw = unreal.find_object(None, "/Game/Maps/Wereld.Wereld")\np = unreal.GameplayStatics.get_player_controller(w, 0).get_controlled_pawn()\n'
                    f'open(r"{(out / "speler_z.txt").as_posix()}", "w").write(str(p.get_actor_location().z))\n')
    seen.write_text('import unreal\nw = unreal.find_object(None, "/Game/Maps/Wereld.Wereld")\nt = unreal.GameplayStatics.get_player_controller(w, 0).get_view_target()\n'
                    'unreal.log_warning("[proef] VIEW " + ("ok" if isinstance(t, unreal.CameraActor) else "WRONG: " + t.get_name()))\n')
    try:
        assert run(["stat none", "showhud"], 1500), "the game never took the commands"
        wait(15)
        for n, (tiles, vs) in work.items():
            fs = {}
            for on in (True, False):
                f = fs[on] = out / f"{n}_{on}.py"
                f.write_text(PY.format(names=[f"SM_tile_{k}" for k in tiles], on=on, own=n, bias=0.0 if on else float(dict(q.split(":") for q in os.environ.get("LAB_BIAS", "").split(",") if q).get(n, 0))))
            for v, ((x, y, z), (a, b, c)) in vs.items():
                if v not in os.environ.get("LAB_VIEWS", v).split(","):
                    continue
                dx, dy = a - x, -(b - y)
                h, yaw = math.hypot(dx, dy), math.degrees(math.atan2(dy, dx))
                cam = [f"lab.cam {x * 100:.0f} {-y * 100:.0f} {z * 100:.0f} {math.degrees(math.atan2(c - z, h)):.1f} {yaw:.1f}", "lab.Rain 0", "lab.Wet 0"]
                # the player waits in the street outside: inside they fell through floors, and at the camera it looked out of the inside of their head
                (px, py, pz), _ = vs.get("buiten", vs[v])
                px, py = wegvrij.free(px, py, 1.0, lambda a, b: wegvrij.dry(a, b, 0.6)) or (px, py)          # not on the road: a car knocks them down and the view jumps to them
                for _ in range(8):          # a jump can fall through a street that is not loaded yet: again until they stand on it (in the water the view jumps to them)
                    run([f"lab.goto {px * 100:.0f} {-py * 100:.0f} {pz * 100 - 40:.0f} {yaw:.1f}"])
                    wait(15)
                    run([f"py {feet.as_posix()}"])
                    wait(2)
                    if float((out / "speler_z.txt").read_text()) > 0:
                        break
                else:
                    print(n, "THE PLAYER KEEPS FALLING THROUGH THE STREET", flush=True)
                if v == "binnen" and n not in INSIDE:          # a free spot under one of its lamps, with the longest view
                    (out / f"{n}_cam.py").write_text(CAM.format(own=n, file=(out / f"{n}_cam.json").as_posix()))
                    for _ in range(8):          # the shop is loaded later than its street
                        run([f"py {(out / f'{n}_cam.py').as_posix()}"])
                        wait(5)
                        if spot := json.loads((out / f"{n}_cam.json").read_text()):
                            cam[0] = "lab.cam " + " ".join(map(str, spot))
                            break
                    else:
                        print(n, "NO FREE SPOT", flush=True)
                for hour in HOURS:
                    for on, tag in ((None, "nu"),) if os.environ.get("LAB_NU") else ((True, "voor"), (False, "na"), (True, "weer")):          # "weer": is a difference the setting, or the wait after the clock jump?
                        if tag == "weer" and not os.environ.get("LAB_WEER"):
                            continue
                        run([*([] if on is None else [f"py {fs[on].as_posix()}"]), f"heist.hour {hour}", *cam])          # LAB_NU: as saved
                        wait(35 if tag == "voor" else 28)
                        run([f"heist.hour {hour}", cam[0]])
                        wait(2)
                        run([f"py {seen.as_posix()}"])
                        f = out / f"{n}_{v}_{hour}_{tag}.png"
                        f.unlink(missing_ok=True)
                        run([f'HighResShot 1600x900 filename="{f.as_posix()}"'])
                        wait(6)
                        if f.exists():
                            px = list(Image.open(f).convert("L").resize((480, 270)).tobytes())
                            res[f.stem] = (round(sum(px) / len(px), 1), round(100 * sum(q < 8 for q in px) / len(px), 1))
                    q = [res.get(f"{n}_{v}_{hour}_{s}") for s in ("voor", "na")]
                    print(n, v, hour, "mean, near-black %: on, off", res.get(f"{n}_{v}_{hour}_nu", ""), *q, f"{100 * (q[1][0] / max(q[0][0], 0.1) - 1):+.0f}%" if all(q) else "", flush=True)
                if not os.environ.get("LAB_NU"):
                    run([f"py {fs[True].as_posix()}"])
    finally:
        if p.poll() is None:
            p.kill()
            p.wait()
        ini.write_bytes(own)
        (out / "metingen.json").write_text(json.dumps(res, indent=1))
        print("closed;", sorted(set(re.findall(r"\[proef\].*|LogPython: Error.*", log.read_text(errors="replace"))))[:20])


if __name__ == "__main__":
    main()
