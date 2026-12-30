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

D = ROOT / "assets" / "street" / "stad2"
INSIDE = {"museum": [[-661.2, 135.3, 3.3], [-649.2, 177.1, 6.6]], "museum_winkel": [[-627.3, 124.2, 3.3], [-645.5, 120.2, 2.5]], "basis": [[-643.4, 63.6, 2.25], [-637.7, 67.5, 1.8]]}
HOURS = (12, 22)
PY = '''import unreal
n = 0
for c in unreal.ObjectIterator(unreal.StaticMeshComponent):
    if c.static_mesh and c.get_owner() and c.static_mesh.get_name() in {names}:
        c.set_editor_property("affect_distance_field_lighting", {on})
        n += 1
unreal.log_warning(f"[proef] {{n}} house tiles field {on}")
'''


def views(name):
    """[inside, outside]: along the long side of the building; from the road on its shady (north) side, nothing in between"""
    base = name.replace("museum_winkel", "museum")
    plan = json.loads((ROOT / "assets/city/stadsplan_v2.json").read_text(encoding="utf-8"))
    house = Polygon(next(b["poly"] for b in plan["buildings"] if b["id"] == base))
    r = list(house.minimum_rotated_rectangle.exterior.coords)
    a, b, c = r[0], r[1], r[2]
    if math.dist(a, b) < math.dist(b, c):
        a, b, c = b, c, r[3]
    m, u = house.centroid, ((b[0] - a[0]) * 0.36, (b[1] - a[1]) * 0.36)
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
    work = {n: (sorted(k for k, v in stay.items() if n.replace("museum_winkel", "museum") in v), views(n)) for n in names}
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
    try:
        assert run(["stat none", "showhud"], 1500), "the game never took the commands"
        wait(15)
        for n, (tiles, vs) in work.items():
            fs = {}
            for on in (True, False):
                f = fs[on] = out / f"{n}_{on}.py"
                f.write_text(PY.format(names=[f"SM_tile_{k}" for k in tiles], on=on))
            for v, ((x, y, z), (a, b, c)) in vs.items():
                dx, dy = a - x, -(b - y)
                h, yaw = math.hypot(dx, dy), math.degrees(math.atan2(dy, dx))
                cam = [f"lab.cam {x * 100:.0f} {-y * 100:.0f} {z * 100:.0f} {math.degrees(math.atan2(c - z, h)):.1f} {yaw:.1f}", "lab.Rain 0", "lab.Wet 0"]
                run([f"lab.goto {x * 100:.0f} {-y * 100:.0f} {z * 100 - 40:.0f} {yaw:.1f}"])
                wait(20)
                for hour in HOURS:
                    for on in (True, False):
                        run([f"py {fs[on].as_posix()}", f"heist.hour {hour}", *cam])
                        wait(45 if on else 35)
                        run([f"heist.hour {hour}"])
                        wait(2)
                        f = out / f"{n}_{v}_{hour}_{'voor' if on else 'na'}.png"
                        f.unlink(missing_ok=True)
                        run([f'HighResShot 1600x900 filename="{f.as_posix()}"'])
                        wait(6)
                        if f.exists():
                            px = list(Image.open(f).convert("L").resize((480, 270)).tobytes())
                            res[f.stem] = (round(sum(px) / len(px), 1), round(100 * sum(q < 8 for q in px) / len(px), 1))
                    q = [res.get(f"{n}_{v}_{hour}_{s}") for s in ("voor", "na")]
                    print(n, v, hour, "mean, near-black %:", *q, f"{100 * (q[1][0] / max(q[0][0], 0.1) - 1):+.0f}%" if all(q) else "", flush=True)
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
