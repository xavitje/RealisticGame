"""Drive a car round corners and junctions of the Wereld (rij along the street graph, right lane) and report bumps, jams and what is in the way.
  python tools/unreal/rij_route.py plan            only plan the rides and check that every point lies on a road
  python tools/unreal/rij_route.py <outdir> [name,name]   drive them in the running build of LAB_UEPROJ (-game window; keys are posted to that window)
The test keys can only be on or off, so the wheel is pulsed. The car starts 8 m along the first straight."""
import ctypes
import json
import math
import os
import pathlib
import re
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "city"), str(ROOT / "tools" / "people")]
import wegvrij  # noqa: E402

SPOTS = {"bocht_oost": (415, 418), "bocht_zuid": (369, -331), "oude_stad": (-776, 17), "gracht_west": (-544, -13), "gordel": (-40, -938),
         "gordel_oost": (214, -954), "stadshart": (-150, 547), "tuinstad_noord": (633, 630), "tuinstad_oost": (961, 380), "haven": (117, 760),
         "haven_west": (-150, 880), "bedrijven": (711, -470), "bedrijven_oost": (893, -753), "ring_zuid": (-560, -1007), "polder": (-1250, -285),
         "nieuwbouw": (-1550, -476)}
# in the car park (tools/buildings/parkeergarage.py, its own frame in m): (floor height, points).  The car starts 8 m along: not under the height bar (y -2), and within 9 m of the barrier (y 5). In and up the first ramp; down it and out; the barrier
GARAGE = {"garage_in": (0.0, [(2.8, -14.5), (2.8, 57)]), "garage_uit": (3.0, [(2.8, 64), (2.8, 19), (7.4, 9), (7.4, -5)]), "slagboom": (0.0, [(2.8, 4), (2.8, 14)]),
          # 31-12: from the street in and out again, both directions, on the right lane (the street before it: y -10.. -3)
          "straat_in_oost": (0.0, [(42, -5.2), (8, -5.2), (3.6, -2.5), (2.8, 3), (2.8, 40)]),
          "straat_in_west": (0.0, [(-10.3, 38), (-10.3, -2), (-7, -8), (-2, -8.4), (2, -5), (2.8, 1), (2.8, 40)]),
          "straat_uit_oost": (0.0, [(2.8, 50), (2.8, 19), (7.4, 9), (7.4, -2), (10, -7.5), (14, -8.6), (45, -8.6)]),
          "straat_uit_west": (0.0, [(2.8, 50), (2.8, 19), (7.4, 9), (7.4, -1), (4.5, -5), (0, -5.4), (-4.5, -4.5), (-6.7, 0), (-6.7, 35)])}
# Snelweg A over both joins between city and polder, right lane: (floor height, from, to; m along the plan line)
SNELWEG = {"snelweg_uit": (0.0, 32, 230), "snelweg_in": (0.5, 230, 32)}
REACH = 65          # m before and after the junction


def graph():
    t = (ROOT / "unreal/RealismLab/Source/RealismLab/LabRoads.inl").read_text(encoding="utf-8")
    a, b = t.split("RoadEdges")
    n = [tuple(map(int, m)) for m in re.findall(r"\{(-?\d+),(-?\d+)\}", a)]
    adj = {}
    for i, j in ((int(p), int(q)) for p, q in re.findall(r"\{(\d+),(\d+),\d+\}", b)):
        adj.setdefault(i, set()).add(j)
        adj.setdefault(j, set()).add(i)
    return n, adj


def arm(n, adj, i, j):
    """From node i over j, always the straightest way on, REACH m long."""
    pts, length = [n[i], n[j]], math.dist(n[i], n[j])
    while length < REACH:
        a, b = n[i], n[j]
        nxt = [k for k in adj[j] if n[k] not in pts]
        if not nxt:
            break
        h = math.atan2(b[1] - a[1], b[0] - a[0])
        k = min(nxt, key=lambda k: abs(math.remainder(math.atan2(n[k][1] - b[1], n[k][0] - b[0]) - h, math.tau)))
        length += math.dist(b, n[k])
        pts.append(n[k])
        i, j = j, k
    return pts, length


def resample(p, step=2.0):
    out, left = [p[0]], step
    for a, b in zip(p, p[1:]):
        d = math.dist(a, b)
        while d and left <= d:
            out.append((a[0] + (b[0] - a[0]) * left / d, a[1] + (b[1] - a[1]) * left / d))
            left += step
        left -= d
    return out


def plan(spot):
    n, adj = graph()
    c = min(range(len(n)), key=lambda i: math.dist(n[i], spot))
    arms = sorted((arm(n, adj, c, j) for j in adj[c]), key=lambda a: -a[1])
    best = None
    for a, la in arms:
        for b, lb in arms:
            if a is b:
                continue
            ha, hb = (math.atan2(p[1] - n[c][1], p[0] - n[c][0]) for p in (resample(q)[min(9, len(resample(q)) - 1)] for q in (a, b)))
            turn = abs(math.remainder(ha + math.pi - hb, math.tau))
            score = min(la, REACH) + min(lb, REACH) + 40 * math.sin(min(turn, math.pi / 2)) - 200 * (turn > 2.3)       # long arms and a real corner
            if best is None or score > best[0]:
                best = (score, a, b)
    before, after = resample(best[1])[:REACH // 2 + 5], resample(best[2])[:REACH // 2 + 1]
    line = before[::-1][:-1] + after
    lane = []
    for i, (x, y) in enumerate(line):
        a, b = line[max(0, i - 2)], line[min(len(line) - 1, i + 2)]
        d = math.dist(a, b) or 1
        off = min(wegvrij.depth(x, y, 0)[0] / 2, 3.0)
        lane.append((x + (b[1] - a[1]) / d * off, y - (b[0] - a[0]) / d * off))
    return [tuple(sum(q[k] for q in lane[max(0, i - 2):i + 3]) / len(lane[max(0, i - 2):i + 3]) for k in (0, 1)) for i in range(len(lane))]


def snelweg(a, b):
    line = next(r["line"] for r in json.loads((ROOT / "assets/city/stadsplan_v2.json").read_text(encoding="utf-8"))["roads"] if r["kind"] == "snelweg")
    line = resample([tuple(p[:2]) for p in line])[min(a, b) // 2:max(a, b) // 2]
    line = line if a < b else line[::-1]
    return [(x + (q[1] - y) / math.dist((x, y), q) * 6.8, y - (q[0] - x) / math.dist((x, y), q) * 6.8) for (x, y), q in zip(line, line[1:])]


def garage(x, y):
    """City point of a point in the car park's frame, from its first barrier (local 5.098, 4.975)."""
    d = json.loads((ROOT / "unreal/export/parkeergarage/parkeergarage.json").read_text(encoding="utf-8"))
    (ox, oy, _), t = d["barriers"][0]["pos"], math.radians(d["yaw_deg"])
    x, y = x - 5.098, y - 4.975
    return ox + x * math.cos(t) - y * math.sin(t), oy + x * math.sin(t) + y * math.cos(t)


FALLEN = "D:/RG_scan/tools/unreal/gezakt.py"          # shortcut: fixed path, the game console takes no relative one


def main():
    if sys.argv[1] == "plan":
        for k, s in SPOTS.items():
            p = plan(s)
            bad = [q for q in p if wegvrij.depth(*q, 0)[0] < 0.3]
            print(k, f"{2 * len(p)} m", [tuple(map(round, q)) for q in p[::8]], "beside the road:", [tuple(map(round, q)) for q in bad][:6])
        return
    from run_ue import front
    out = pathlib.Path(sys.argv[1]).resolve()
    out.mkdir(exist_ok=True)
    names = sys.argv[2].split(",") if len(sys.argv) > 2 else list(SPOTS)
    cmd, log, u = out / "cmds.txt", out / "rij.log", ctypes.windll.user32
    cmd.unlink(missing_ok=True)
    proj = os.environ.get("LAB_UEPROJ", str(ROOT / "unreal" / "RealismLab"))
    ini = pathlib.Path(proj, "Saved/Config/WindowsEditor/GameUserSettings.ini")          # the test window writes its own size into it
    own = ini.read_bytes() if ini.exists() else None
    p = subprocess.Popen([r"C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe", proj + "/RealismLab.uproject", "/Game/Maps/Wereld", "-game",
                          "-windowed", "-ResX=1600", "-ResY=900", "-nosplash", "-LabNoMenu", "-LabHour=12", "-LabGod", "-LabCarTrace", f"-LabCmdFile={cmd}", f"-abslog={log}", *os.environ.get("LAB_ARGS", "").split()])
    print("pid", p.pid, flush=True)
    t0, held, hwnd = time.time(), set(), []

    def key(vk, down):
        if not hwnd:
            @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
            def f(h, _):
                q = ctypes.c_ulong()
                u.GetWindowThreadProcessId(ctypes.c_void_p(h), ctypes.byref(q))
                if q.value == p.pid and u.IsWindowVisible(ctypes.c_void_p(h)):
                    hwnd.append(h)
                return True
            u.EnumWindows(f, None)
        if down or vk in held:
            (held.add if down else held.discard)(vk)
            u.PostMessageW(ctypes.c_void_p(hwnd[0]), 0x100 if down else 0x101, vk, 1 | u.MapVirtualKeyW(vk, 0) << 16 | (0 if down else 0xC0000000))

    def wait(s):
        e = time.time() + s
        while time.time() < e and p.poll() is None:
            front(p.pid)
            time.sleep(1)

    def run(lines, limit=60):
        t = cmd.with_suffix(".tmp")
        t.write_text("\n".join(lines))
        t.replace(cmd)
        e = time.time() + limit
        while cmd.exists() and p.poll() is None and time.time() < e:
            front(p.pid)
            time.sleep(0.5)
        return not cmd.exists()

    class Trace:
        def __init__(self):
            self.f, self.rest = open(log, encoding="utf-8", errors="replace"), ""
            self.f.seek(0, 2)

        def new(self):
            x = self.rest + self.f.read()
            x, _, self.rest = x.rpartition("\n")
            return [[float(v) for v in m.split()] for m in re.findall(r"\[trace\] ([-0-9. ]+)", x)]

    result = {}
    try:
        assert run(["stat none"], 1500), "the game never took the commands"
        print("game ready", round(time.time() - t0), "s", flush=True)
        wait(15)
        for name in names:
            floor, pts = GARAGE.get(name, (0.0, None))
            if name in SNELWEG:
                floor = SNELWEG[name][0]
            path = [(x, -y) for x, y in (snelweg(*SNELWEG[name][1:]) if name in SNELWEG else resample([garage(*q) for q in pts]) if pts else plan(SPOTS[name]))]  # Unreal: y south, metres
            z = 130 + floor * 100
            (x, y), (bx, by) = path[0], path[4]
            d = math.dist(path[0], path[4])
            dx, dy = (bx - x) / d, (by - y) / d
            yaw = math.degrees(math.atan2(dy, dx))
            for s in (25, 12):                      # far away the first jump can fall through a street that is not loaded yet
                run([f"lab.goto {x * 100:.0f} {y * 100:.0f} {z:.0f} {yaw:.2f}"])
                wait(s)
            run(["lab.car taxi"])
            wait(3)
            run([f"lab.goto {x * 100 + dx * 800 + dy * 170:.0f} {y * 100 + dy * 800 - dx * 170:.0f} {z:.0f} {yaw + 90:.1f}"])
            wait(3)
            if name == "slagboom":                  # from the street: down, up for a driver, and on its way down in slow motion
                (cx, cy), (tx, ty) = garage(3.0, -3.5), garage(3.4, 4.975)
                cam = f"lab.cam {cx * 100:.0f} {-cy * 100:.0f} 175 -2 {math.degrees(math.atan2(cy - ty, tx - cx)):.1f}"

                def shot(n):
                    run([cam, f'HighResShot 1600x900 filename="{(out / n).as_posix()}"'])

                run([cam])
                wait(15)
                shot("slagboom_dicht.png")
                wait(4)
            tr = Trace()
            for _ in range(8):                      # E is ignored while the start cover is up
                key(0x45, 1), time.sleep(0.3), key(0x45, 0)
                wait(3)
                if tr.new():
                    break
            else:
                print(name, "NOT IN THE CAR", flush=True)
                continue
            if name == "slagboom":
                run([cam])
                wait(4)
                shot("slagboom_open.png")
                wait(4)
                key(0x45, 1), time.sleep(0.3), key(0x45, 0)
                time.sleep(1.5)
                run(["slomo 0.05"])
                for k in range(12):
                    shot(f"slagboom_{k:02d}.png")
                    time.sleep(2.5)
                run(["slomo 1"])
                print(name, "photos", flush=True)
                continue
            if os.environ.get("LAB_CSV"):           # per frame times of every thread: Saved/Profiling/CSV
                run(["csvprofile start"])
            rows, i, acc, slow, end, how = [], 0, 0.0, 0.0, time.time() + 75, "time"
            last = time.time()
            while time.time() < end and p.poll() is None:
                rows += tr.new()
                now, step = time.time(), time.time() - last
                last = now
                if rows:
                    r = rows[-1]
                    px, py, hd, v = r[2] / 100, r[3] / 100, math.radians(r[8]), r[11] / 100
                    i = min(range(i, min(i + 12, len(path))), key=lambda k: math.dist(path[k], (px, py)))
                    if i >= len(path) - 4:
                        how = "arrived"
                        break
                    ahead = path[min(len(path) - 1, i + 2 + int(max(v, 2) * 0.35))]
                    err = math.remainder(math.atan2(ahead[1] - py, ahead[0] - px) - hd, math.tau)
                    far = path[min(len(path) - 1, i + 8)]
                    bend = abs(math.remainder(math.atan2(far[1] - py, far[0] - px) - hd, math.tau))
                    want = 4.0 if max(bend, abs(err)) > 0.25 else 8.0
                    key(0x57, 1) if v < want else key(0x57, 0)
                    key(0x53, 1) if v > want + 1.5 else key(0x53, 0)
                    acc = max(-1.0, min(1.0, acc + max(-1.0, min(1.0, err * 2.2))))            # pulses: on when the wanted steering adds up
                    s = (acc > 0.5) - (acc < -0.5)
                    acc -= s
                    key(0x44, s > 0), key(0x41, s < 0)
                    slow = slow + step if v < 0.4 else 0.0
                    if slow > 6:
                        how = "STUCK"
                        break
                time.sleep(0.05)
            for k in (0x57, 0x53, 0x44, 0x41):
                key(k, 0)
            if os.environ.get("LAB_CSV"):
                run(["csvprofile stop"])
            if how != "arrived":
                run([f'HighResShot 1600x900 filename="{(out / (name + ".png")).as_posix()}"'])
                wait(4)
            key(0x20, 1), time.sleep(2.5), key(0x20, 0)
            key(0x45, 1), time.sleep(0.3), key(0x45, 0)
            wait(2)
            q = rows[::1]
            side = [min(math.dist(c, (r[2] / 100, r[3] / 100)) for c in path) for r in q]
            # a kerb or a gap: the height jumps within a metre and the speed drops at once when something is hit
            bumps, hits = [], []
            for a, b, c in zip(q, q[3:], q[6:]):
                if math.dist(a[2:4], c[2:4]) < 150 and abs(c[4] - 2 * b[4] + a[4]) > 4 and (not bumps or math.dist(bumps[-1][:2], (b[2] / 100, -b[3] / 100)) > 3):
                    bumps.append((round(b[2] / 100, 1), round(-b[3] / 100, 1), round(c[4] - 2 * b[4] + a[4], 1)))
                if a[11] - c[11] > 200 and (not hits or math.dist(hits[-1][:2], (b[2] / 100, -b[3] / 100)) > 3):
                    hits.append((round(b[2] / 100, 1), round(-b[3] / 100, 1), round((a[11] - c[11]) / 100, 1)))
            dt = sorted(r[1] for r in q)
            result[name] = dict(how=how, fps=round(len(dt) / sum(dt)) if dt else None, low=round(1 / dt[int(len(dt) * 0.99)]) if dt else None, of=len(path) * 2, at=i * 2, pos=[round(q[-1][2] / 100, 1), round(-q[-1][3] / 100, 1)] if q else None, side=round(max(side, default=0), 1),
                                z=[round(min(r[4] for r in q)), round(max(r[4] for r in q))] if q else None, bumps=bumps, hits=hits)
            print(name, json.dumps(result[name]), flush=True)
            run([f"py {FALLEN}"])
            print("  slow frames (ms, x, y):", [(round(r[1] * 1000), round(r[2] / 100), round(-r[3] / 100)) for r in q if r[1] > 0.033], flush=True)
    finally:
        if p.poll() is None:
            p.kill()
            p.wait()
        if own:
            ini.write_bytes(own)
        (out / "ritten.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
        print("closed after", round(time.time() - t0), "s")


if __name__ == "__main__":
    main()
