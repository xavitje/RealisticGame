"""Niveau 8 (leven): plan everything that moves or stands in the district, as data (assets/life/<area>/life.json).

Unreal (tools/life/build_life.py) only places and animates what this file decides. Rules that keep the illusion:
- walkers on one lane all walk the same speed and direction, so nobody walks through anybody; lanes 0.9 m apart
- the same person (character) never twice in a row on a lane, and never two copies within CLONE_GAP of each other
- cars drive closed loops through the street network; loops share no street, and a time simulation shifts start
  times until no two cars come within 4 m of each other at any moment of the loop
- parked cars: one row on the water side of canal streets, clear of trees, lamps, bollards and crossings, with gaps
- nothing parks or drives outside the built district (Rafi 1-12: cars driving off the end of the map)
- birds where they really are: pigeons on wide pavements, ducks and coots along the quay walls, gulls over the water

  python tools/life/plan_life.py [--area grachtengordel_oost] [--seed 8]
"""
import argparse
import json
import math
import pathlib
import random

from PIL import Image, ImageDraw
from shapely.geometry import LineString, MultiPoint, Point, Polygon, box
from shapely.ops import unary_union
from shapely.affinity import rotate as srotate, translate as stranslate
from shapely.strtree import STRtree

ROOT = pathlib.Path(__file__).resolve().parents[2]
N_WALK, N_STAND, N_CARS_DRIVE = 120, 20, 10   # 160 people cost 11.7 ms of animation per frame (Play test 7)
START = (-11.0, 70.0)
# Rafi's boats (assets/fab/Boats, tools/life/prep_boats.py): rowing boats. None sail: a rowing boat moving with nobody
# in it would break the illusion more than an empty canal (the self-made sloep was too basic, Rafi 28-11).
BOAT_MODELS = ["roeiboot", "iddqd_a", "iddqd_b", "iddqd_c"]   # Boat.fbx left out: its textures come from the game Black Desert
N_SAILING = 0            # the PlayerStart on the Reguliersgracht quay (tools/unreal/build_district.py)
WALK_SPEED = (1.15, 1.55)        # m/s, Dutch pedestrians (Bosina & Weidmann 2017: mean ~1.34)
CAR_SPEED = 5.0                  # m/s = 18 km/h: canal streets are 30 km/h zones with parked cars and bikes
LANE_GAP = 8.0                   # m minimum between walkers on one lane
CLONE_GAP = 60.0                 # m: two copies of one character never closer than this (start positions)
CARS = ["volvo_s90", "volvo_s90", "volvo_s90", "kever", "busje", "busje", "vwbus", "audi_q8"]   # parked (brands kept: Rafi 28-11)
DRIVE_CARS = ["volvo_s90", "busje", "kever"]                                    # models with separate wheels
PEOPLE = ["Pieter", "Anne", "Pieter_Heist", "Anne_Heist", "Pieter_Undercover", "Anne_Undercover",
          "Daan", "Bram", "Henk", "Youssef", "Sem", "Sanne", "Lotte", "Fatima", "Ineke", "Mila"]


def poly(rings):
    p = Polygon(rings[0], [r for r in rings[1:] if len(r) >= 3])
    return p if p.is_valid else p.buffer(0)


def resample(line, step):
    n = max(2, int(line.length // step))
    return [list(line.interpolate(i * line.length / n).coords[0]) for i in range(n + 1)]


# ----------------------------------------------------------------------------------------------------------- walkers
def plan_walkers(lanes, rng, people):
    # busier around the Reguliersgracht where the player starts (one sequence for the whole district cannot spawn
    # people around the player, and 1000+ MetaHumans would not run): x6 within 300 m of the start
    def near(l):
        cx = sum(p[0] for p in l["pts"]) / len(l["pts"])
        cy = sum(p[1] for p in l["pts"]) / len(l["pts"])
        return math.hypot(cx - START[0], cy - START[1]) < 300.0
    weights = [l["length"] * (6.0 if near(l) else 1.0) for l in lanes]
    out, used = [], {i: [] for i in range(len(lanes))}
    lane_speed = {i: round(rng.uniform(*WALK_SPEED), 2) for i in range(len(lanes))}
    lane_dir = {i: rng.choice((1, -1)) for i in range(len(lanes))}
    starts = []                                            # (x, y, person) for the clone check
    tries = 0
    while len(out) < N_WALK and tries < 20000:
        tries += 1
        i = rng.choices(range(len(lanes)), weights)[0]
        L = lanes[i]["length"]
        if len(used[i]) >= L // (LANE_GAP * 2.5):         # at most one walker per ~20 m of lane: busy, not packed
            continue
        s = rng.uniform(0, L)
        if any(min(abs(s - u), L - abs(s - u)) < LANE_GAP for u in used[i]):
            continue
        k = int(s / L * len(lanes[i]["pts"])) % len(lanes[i]["pts"])
        x, y = lanes[i]["pts"][k]
        choice = [p for p in people if all(math.hypot(x - a, y - b) > CLONE_GAP or q != p for a, b, q in starts)]
        if not choice:
            continue
        p = rng.choice(choice)
        used[i].append(s)
        starts.append((x, y, p))
        out.append(dict(person=p, lane=i, start=round(s, 2), speed=lane_speed[i], dir=lane_dir[i]))
    return out


def plan_standers(lanes, walk, rng, people, walkers, lanes_geom):
    """People standing still: looking in a window, waiting, talking (idle anims), at the facade side of the pavement."""
    out = []
    facade = lanes
    while len(out) < N_STAND:
        l = rng.choice(facade)
        k = rng.randrange(len(l["pts"]))
        x, y = l["pts"][k]
        x2, y2 = l["pts"][(k + 1) % len(l["pts"])]
        yaw = math.degrees(math.atan2(y2 - y, x2 - x))
        # face the facade: the side of the lane outside the walkable area
        nx, ny = -(y2 - y), (x2 - x)
        n = math.hypot(nx, ny) or 1
        side = 1 if walk.contains(Point(x + nx / n * 1.4, y + ny / n * 1.4)) else -1
        x, y = x + side * nx / n * 1.4, y + side * ny / n * 1.4    # on the pavement by the facade: off the walking lane
        if lanes_geom.distance(Point(x, y)) < 0.45 or not walk.contains(Point(x, y)):
            continue
        out.append(dict(person=rng.choice(people), x=round(x, 2), y=round(y, 2), yaw=round(yaw + 90 * side, 1),
                        anim=rng.choice(["idle", "idle", "window", "phone"])))
    return out


# -------------------------------------------------------------------------------------------------------------- roads
def road_graph(roads):
    """Nodes = road ends and shared vertices (snapped at 2 m); edges carry the polyline. Car roads only."""
    car_kinds = {"residential", "unclassified", "tertiary", "service"}
    nodes, edges = [], []

    def node(p):
        for i, q in enumerate(nodes):
            if math.hypot(p[0] - q[0], p[1] - q[1]) < 2.0:
                return i
        nodes.append(p)
        return len(nodes) - 1

    for r in roads:
        if r["kind"] not in car_kinds or len(r["line"]) < 2:
            continue
        a, b = node(r["line"][0]), node(r["line"][-1])
        if a != b:
            edges.append(dict(a=a, b=b, line=r["line"], width=r["width"], bridge=r["bridge"], name=r.get("name", "")))
    return nodes, edges


def find_cycles(nodes, edges, rng, n, min_len=500.0):
    """Edge-disjoint closed loops via random walks with loop erasure."""
    adj = {}
    for k, e in enumerate(edges):
        adj.setdefault(e["a"], []).append((k, e["b"]))
        adj.setdefault(e["b"], []).append((k, e["a"]))
    free = set(range(len(edges)))
    cycles = []
    for _ in range(4000):
        if len(cycles) >= n:
            break
        start = rng.choice(list(adj))
        path, seen, cur, prev = [], {start: 0}, start, None
        for _ in range(400):
            opts = [(k, m) for k, m in adj.get(cur, []) if k in free and k != prev]
            if not opts:
                break
            k, m = rng.choice(opts)
            path.append((k, cur, m))
            prev, cur = k, m
            if cur in seen:
                loop = path[seen[cur]:]
                pts = []
                for kk, u, v in loop:
                    line = edges[kk]["line"] if edges[kk]["a"] == u else edges[kk]["line"][::-1]
                    pts += line if not pts else line[1:]
                ls = LineString(pts)
                if ls.length >= min_len:
                    cycles.append(dict(edges=[kk for kk, _, _ in loop], pts=pts, length=ls.length))
                    free -= {kk for kk, _, _ in loop}
                break
            seen[cur] = len(path)
    return cycles


def keep_off_lanes(pts, lanes_geom, clear=1.35):
    """Push loop points sideways away from the walking lanes (narrow streets) so cars pass walkers, never through them."""
    from shapely.ops import nearest_points
    out = []
    for x, y in resample(LineString(pts), 1.0):
        p = Point(x, y)
        d = lanes_geom.distance(p)
        if 0 < d < clear:
            q = nearest_points(lanes_geom, p)[0]
            k = (clear - d) / d
            x, y = x + (x - q.x) * k, y + (y - q.y) * k
        out.append([round(x, 2), round(y, 2)])
    return out


def plan_drivers(cycles, rng, lanes_geom):
    cars = []
    for c in cycles:
        c["pts"] = keep_off_lanes(c["pts"], lanes_geom)
        L = LineString(c["pts"]).length
        cars.append(dict(car=rng.choice(DRIVE_CARS), loop=c["pts"], length=round(L, 1), speed=CAR_SPEED,
                         start=rng.uniform(0, L), paint=rng.randrange(8)))
    # time simulation: no two cars within 4 m at any moment of the longest loop period
    lines = [LineString(c["loop"]) for c in cars]
    T = max(c["length"] for c in cars) / CAR_SPEED
    for _ in range(60):
        bad = None
        for t in [i * 0.5 for i in range(int(T * 2))]:
            ps = [lines[i].interpolate((cars[i]["start"] + CAR_SPEED * t) % cars[i]["length"]) for i in range(len(cars))]
            for i in range(len(ps)):
                for j in range(i + 1, len(ps)):
                    if ps[i].distance(ps[j]) < 4.0:
                        bad = j
                        break
                if bad is not None:
                    break
            if bad is not None:
                break
        if bad is None:
            break
        cars[bad]["start"] = rng.uniform(0, cars[bad]["length"])
    else:
        raise SystemExit("could not separate the driving cars in time")
    for c in cars:
        c["start"] = round(c["start"], 2)
    return cars


CAR_LEN = {n: json.loads((ROOT / "assets" / "life" / "cars" / n / "car.json").read_text())["size"][0] for n in set(CARS)}


def plan_parked(edges, water, obstacles, walk, lanes_geom, built, rng):
    """Rafi 1-12: "teveel auto's ... allemaal lijnen helemaal vol" and vans over each other: each car its own length
    plus a real gap (0.8-2.5 m), whole stretches left free, and only where the district is built (no rows running
    off the end of the map)."""
    tree = STRtree(obstacles)
    walk_in = walk.buffer(-0.2)
    from shapely.prepared import prep
    water_p, walk_p, built_p = prep(water), prep(walk_in), prep(built)
    out = []
    for e in edges:
        if e["bridge"] or e["width"] < 6.0:          # narrower: no room to pass a parked row
            continue
        line = LineString(e["line"])
        if line.length < 15:
            continue
        sides = []
        for sgn in (1, -1):
            off = line.parallel_offset(e["width"] / 2 - 0.95, "left" if sgn > 0 else "right")
            if off.is_empty or off.geom_type != "LineString":
                continue
            if water_p.intersects(off.buffer(9.0)):          # canal street: the parking row is on the water side
                sides.append(off)
        for off in sides:
            d = 7.0                                # keep clear of the junction
            while d < off.length - 7.0:
                if rng.random() < 0.08:            # now and then a long free stretch (loading place, bikes, nothing)
                    d += rng.uniform(12.0, 30.0)
                    continue
                car = rng.choice(CARS)
                half = CAR_LEN[car] / 2
                p = off.interpolate(d + half)
                q = off.interpolate(min(d + half + 1.0, off.length))
                yaw = math.degrees(math.atan2(q.y - p.y, q.x - p.x))
                fp = srotate(box(-half, -0.98, half, 0.98), yaw, origin=(0, 0))
                fp = stranslate(fp, p.x, p.y)
                hit = [obstacles[i] for i in tree.query(fp.buffer(0.35))]
                if d + 2 * half < off.length - 7.0 and rng.random() < 0.6 and built_p.contains(p)                         and not any(fp.buffer(0.35).intersects(h) for h in hit)                         and not water_p.intersects(fp) and not walk_p.intersects(fp) and lanes_geom.distance(fp) > 0.6:
                    out.append(dict(car=car, x=round(p.x, 2), y=round(p.y, 2), yaw=round(yaw + rng.choice((0, 180)), 1),
                                    paint=rng.randrange(8)))
                    d += 2 * half + rng.uniform(0.8, 2.5)
                else:
                    d += rng.uniform(3.0, 6.0)         # a free space
    return out


# -------------------------------------------------------------------------------------------------------------- boats
def plan_boats(water, roads, rng):
    """Moored sloepen along the quay walls (as on every canal) and a few sailing ones on the wide canals."""
    bridges = unary_union([LineString(r["line"]).buffer(r["width"] / 2 + 4.0) for r in roads if r["bridge"]])
    moored, sailing = [], []
    edge = water.buffer(-1.4)
    for g in getattr(edge, "geoms", [edge]):
        ring = g.exterior
        d = 4.0
        while d < ring.length - 4.0:
            p, q = ring.interpolate(d), ring.interpolate(d + 1.0)
            if not bridges.contains(p) and rng.random() < 0.45:
                yaw = math.degrees(math.atan2(q.y - p.y, q.x - p.x)) + rng.choice((0, 180))
                moored.append(dict(x=round(p.x, 2), y=round(p.y, 2), yaw=round(yaw, 1), paint=rng.randrange(8),
                                   model=rng.choice(BOAT_MODELS)))
            d += 8.5
    wide = water.buffer(-8.0)
    rings = [g.exterior for g in getattr(wide, "geoms", [wide]) if not g.is_empty and g.exterior.length > 300]
    for ring in rings[:N_SAILING]:
        pts = resample(ring, 3.0)
        sailing.append(dict(loop=[[round(x, 2), round(y, 2)] for x, y in pts], length=round(ring.length, 1),
                            speed=1.6, start=round(rng.uniform(0, ring.length), 1), paint=rng.randrange(8)))
    return dict(moored=moored, sailing=sailing)


# -------------------------------------------------------------------------------------------------------------- birds
def plan_birds(walk, water, lanes_geom, lanes, car_lines, parked_geom, rng):
    birds = dict(pigeons=[], ducks=[], gulls=[])
    # pigeons: groups of 3-7 in the street, 1.6-2.6 m beyond a walking lane, clear of cars and water
    tries = 0
    while len(birds["pigeons"]) < 14 and tries < 5000:
        tries += 1
        l = rng.choice(lanes)
        k = rng.randrange(len(l["pts"]))
        (x, y), (x2, y2) = l["pts"][k], l["pts"][(k + 1) % len(l["pts"])]
        nx, ny = -(y2 - y), (x2 - x)
        n = math.hypot(nx, ny) or 1
        d = rng.uniform(1.6, 2.6)
        side = -1 if walk.contains(Point(x + nx / n, y + ny / n)) else 1      # away from the block
        x, y = x + side * nx / n * d, y + side * ny / n * d
        pt = Point(x, y)
        if water.distance(pt) < 1.5 or car_lines.distance(pt) < 2.0 or parked_geom.distance(pt) < 1.2                 or lanes_geom.distance(pt) < 1.4:
            continue
        g = []
        for _ in range(rng.randint(3, 7)):
            a, r = rng.uniform(0, 2 * math.pi), rng.uniform(0, 0.8)
            g.append([round(x + r * math.cos(a), 2), round(y + r * math.sin(a), 2), round(rng.uniform(0, 360), 1)])
        birds["pigeons"].append(g)
    # ducks and coots: small groups drifting on a 3-6 m loop, 1.5-4 m from the quay wall
    edge = water.buffer(-2.5)
    ring_pts = [p for g in getattr(edge, "geoms", [edge]) for p in resample(g.exterior, 1.0)]
    for _ in range(18):
        x, y = rng.choice(ring_pts)
        birds["ducks"].append(dict(kind=rng.choice(("mallard", "mallard", "coot")), x=round(x, 2), y=round(y, 2),
                                   n=rng.randint(1, 4), radius=round(rng.uniform(2.0, 4.0), 1),
                                   period=round(rng.uniform(70, 140), 1)))
    # gulls: circling over the water, 12-35 m up
    wide = water.buffer(-8)
    wpts = [p for g in getattr(wide, "geoms", [wide]) if not g.is_empty for p in resample(g.exterior, 5.0)]
    for _ in range(9):
        x, y = rng.choice(wpts)
        birds["gulls"].append(dict(x=round(x, 2), y=round(y, 2), z=round(rng.uniform(12, 35), 1),
                                   radius=round(rng.uniform(15, 45), 1), period=round(rng.uniform(20, 40), 1),
                                   dir=rng.choice((1, -1))))
    return birds


def height_lookup(out_dir):
    """z (m) of the walkable surface at (x, y) from tools/life/heights.py; None over water / unknown."""
    import numpy as np
    meta = json.loads((out_dir / "heights.json").read_text())
    H = np.load(out_dir / "heights.npy")

    def z(x, y):
        i = int((x - meta["x0"]) / meta["step"])
        j = int((y - meta["y0"]) / meta["step"])
        for r in range(0, 4):                       # nearest known cell within 1.5 m (kerbs, cell edges)
            win = H[max(0, j - r):j + r + 1, max(0, i - r):i + r + 1]
            ok = win[np.isfinite(win)]
            if ok.size:
                return round(float(np.median(ok)), 3)
        return None
    return z


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--area", default="grachtengordel_oost")
    ap.add_argument("--seed", type=int, default=8)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    s = json.loads((ROOT / "assets" / "street" / a.area / "scene.json").read_text(encoding="utf-8"))
    out_dir = ROOT / "assets" / "life" / a.area
    lanes = json.loads((out_dir / "lanes.json").read_text())["lanes"]
    import sys
    sys.path.insert(0, str(pathlib.Path(__file__).parent))
    from paths import walkable
    walk = walkable(s)
    water = unary_union([poly(w) for w in s["water"]])
    pts = s["trees"] + s["added"]["trees"] + s["added"]["lamps"] + s["added"]["posts"] + s["lamps"] + s["bollards"]
    obstacles = [Point(p[:2]).buffer(0.25) for p in pts]
    lanes_geom = unary_union([LineString(l["pts"] + l["pts"][:1]) for l in lanes])

    import time
    t0 = time.time()
    tick = lambda what: print(f"  {what}: {time.time() - t0:.0f} s", flush=True)
    walkers = plan_walkers(lanes, rng, PEOPLE); tick("walkers")
    standers = plan_standers(lanes, walk, rng, PEOPLE, walkers, lanes_geom); tick("standers")
    # where the district is really built (the map ends in an empty plane): nothing parks or drives outside it
    built = unary_union([Polygon([p[:2] for p in f]).buffer(0) for b in s["buildings"] for f in (b.get("roof") or []) if len(f) > 2]).buffer(30.0)
    nodes, edges = road_graph(s["roads"])
    cycles = find_cycles(nodes, edges, rng, N_CARS_DRIVE)
    cycles = [cy for cy in cycles if all(built.contains(Point(x, y)) for x, y in cy["pts"])]; tick("cycles")
    drivers = plan_drivers(cycles, rng, lanes_geom); tick("drivers")
    parked = plan_parked(edges, water, obstacles, walk, lanes_geom, built, rng); tick("parked")
    car_lines = unary_union([LineString(c["loop"]) for c in drivers])
    parked_geom = MultiPoint([(c["x"], c["y"]) for c in parked]).buffer(2.4)
    birds = plan_birds(walk, water, lanes_geom, lanes, car_lines, parked_geom, rng); tick("birds")

    # self-checks (the illusion list): standers off the lanes, parked cars not on top of each other
    close = [st for st in standers if lanes_geom.distance(Point(st["x"], st["y"])) < 0.45]
    assert not close, f"{len(close)} standing people on a walking lane"
    fps = [stranslate(srotate(box(-CAR_LEN[c["car"]] / 2, -0.9, CAR_LEN[c["car"]] / 2, 0.9), c["yaw"], origin=(0, 0)), c["x"], c["y"]) for c in parked]
    overl = sum(1 for i in range(len(fps)) for j in range(i + 1, min(i + 4, len(fps))) if fps[i].intersects(fps[j]))
    assert overl == 0, f"{overl} parked cars overlap"
    cl = unary_union([LineString(c["loop"]) for c in drivers])
    near = sum(1 for l in lanes for p in l["pts"][::2] if cl.distance(Point(p)) < 1.25)
    assert near < 20, f"{near} lane points within 1.25 m of a driving car's path"
    boats = plan_boats(water, s["roads"], rng)
    print(f"boats: {len(boats['moored'])} moored, {len(boats['sailing'])} sailing")
    hz = height_lookup(out_dir)
    lane_z = {}
    for w in walkers:
        if w["lane"] not in lane_z:
            lane_z[w["lane"]] = [hz(x, y) for x, y in lanes[w["lane"]]["pts"]]
    for st in standers:
        st["z"] = hz(st["x"], st["y"])
    for c in parked:
        c["z"] = hz(c["x"], c["y"])
    for c in drivers:
        c["loop_z"] = [hz(x, y) for x, y in c["loop"]]
    for g in birds["pigeons"]:
        for p in g:
            p.append(hz(p[0], p[1]))
    missing = sum(1 for zs in lane_z.values() for v in zs if v is None)
    print(f"heights: {missing} lane points without a surface below")
    life = dict(area=a.area, boats=boats, water_z=s["water_z"], lane_z={str(k): v for k, v in lane_z.items()}, walkers=walkers, standers=standers, drivers=drivers, parked=parked, birds=birds,
                people=PEOPLE, cars=sorted(set(CARS + DRIVE_CARS)))
    (out_dir / "life.json").write_text(json.dumps(life), encoding="utf-8")

    # check image (1 px = 0.5 m)
    allx = [p[0] for l in lanes for p in l["pts"]]
    ally = [p[1] for l in lanes for p in l["pts"]]
    x0, y0, sc = min(allx) - 20, max(ally) + 20, 2.0
    im = Image.new("RGB", (int((max(allx) - x0 + 20) * sc), int((y0 - min(ally) + 20) * sc)), "white")
    dr = ImageDraw.Draw(im)
    tr = lambda p: ((p[0] - x0) * sc, (y0 - p[1]) * sc)
    for g in getattr(water, "geoms", [water]):
        dr.polygon([tr(p) for p in g.exterior.coords], fill=(170, 200, 230))
    for g in getattr(walk, "geoms", [walk]):
        dr.polygon([tr(p) for p in g.exterior.coords], fill=(215, 215, 215))
    for c in drivers:
        dr.line([tr(p) for p in c["loop"]], fill=(230, 120, 0), width=2)
    for f in fps:
        dr.polygon([tr(p) for p in f.exterior.coords], fill=(90, 90, 90))
    for w in walkers:
        l = lanes[w["lane"]]
        k = int(w["start"] / l["length"] * len(l["pts"])) % len(l["pts"])
        x, y = tr(l["pts"][k])
        dr.ellipse([x - 3, y - 3, x + 3, y + 3], fill=(200, 0, 0))
    for st in standers:
        x, y = tr((st["x"], st["y"]))
        dr.ellipse([x - 3, y - 3, x + 3, y + 3], fill=(150, 0, 150))
    for g in birds["pigeons"]:
        for p in g:
            x, y = tr(p)
            dr.point((x, y), fill=(0, 120, 0))
    for d in birds["ducks"]:
        x, y = tr((d["x"], d["y"]))
        dr.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(0, 90, 0))
    im.save(out_dir / "life_check.png")
    print(f"walkers {len(walkers)}, standers {len(standers)}, driving cars {len(drivers)} "
          f"(loops {[int(c['length']) for c in drivers]} m), parked {len(parked)}, pigeon groups {len(birds['pigeons'])}, "
          f"duck groups {len(birds['ducks'])}, gulls {len(birds['gulls'])}")


if __name__ == "__main__":
    main()
