"""Layout rules for the window rooms (Rafi 10-12, v4): automatic checks on every room variant.

Works on plain footprints so it runs without Blender: an item is (name, x0, y0, z0, x1, y1, z1) in room metres
(x across the window, -W/2..W/2; y from the window 0 to the back wall D; z up). interior_v2.py gathers them from the scene.

Checks (each returns a list of readable problems):
- floating: everything stands on the floor, on something else, hangs from the ceiling or has its back against a wall
- overlap: two pieces of furniture standing in each other (chairs tucked under a table/desk are allowed)
- door: nothing stands in the doorway or in the door's swing
- path: a walking route of at least PATH m wide from the door to the front of the room (by the window)
- seats (v4b): every chair stands at a table/desk (one in front of it) or with its back to a wall; none faces the window
  unless a desk is in front of it (a desk under the window). Chairs come as (name, x, y, rot) with put()'s rot:
  0 = the sitter faces the window (-y), 90 = faces +x (measured on the chair models)
Run directly for the self-test: python tools/room/layout_check.py
"""
import math
from collections import deque

PATH = 0.8          # clear walking width (m)
FURN_H = 0.25       # lower things (rugs, cables, skirting, shoes) do not count as furniture
GRID = 0.05
SEAT = ("chair", "stoel", "stool", "ottoman", "kruk_")
TABLE = ("table", "tafel", "desk", "bureau", "blad")
# parts of one piece of furniture: they may overlap each other
GROUPS = dict(bed=("bedframe", "hoofdbord", "matras", "dekbed", "kussen", "omslag"),
              bureau=("bureaublad", "poot", "blad"),
              keuken=("onder", "blad", "tegels", "boven", "koelkast", "greep", "spoelbak", "kookplaat", "afzuigkap", "schoorsteen"),
              kast=("kledingkast", "naad", "kastgreep"),
              deur=("deurblad", "paneel", "kruk", "arch_"),
              trap=("trede", "spijl"))
SKIP = ("deurblad", "paneel", "kruk", "arch_", "sk_", "lam_", "bw", "sw", "floor", "ceiling", "voorgevel", "rail", "gordijn",
        "kabel", "kleed", "t_x", "t_y", "contact", "schak")


def group(name):
    n = name.lower()
    return next((g for g, ps in GROUPS.items() if any(n.startswith(p) for p in ps)), n)


def inside(it, W, D):
    cx, cy = (it[1] + it[4]) / 2, (it[2] + it[5]) / 2
    return -W / 2 < cx < W / 2 and 0 < cy < D


def xy_overlap(a, b):
    return max(0.0, min(a[4], b[4]) - max(a[1], b[1])) * max(0.0, min(a[5], b[5]) - max(a[2], b[2]))


def area(a):
    return (a[4] - a[1]) * (a[5] - a[2])


def floating(items, W, D, H, tol=0.03):
    bad = []
    for it in items:
        n, x0, y0, z0, x1, y1, z1 = it
        if z0 <= tol or z1 >= H - tol:                     # on the floor / hangs from the ceiling
            continue
        if x0 <= -W / 2 + 0.04 or x1 >= W / 2 - 0.04 or y1 >= D - 0.04 or y0 <= 0.2:   # back against a wall
            continue
        g = (n, x0 - 0.012, y0 - 0.012, z0, x1 + 0.012, y1 + 0.012, z1)     # fixed to a neighbour's face (a handle, a rib)
        if any(o is not it and xy_overlap(g, o) > 0 and o[3] < z0 <= o[6] + tol for o in items):
            continue
        if any(o is not it and xy_overlap(g, o) > 0 and abs(o[3] - z1) <= tol for o in items):    # hangs from it (bulb, cord)
            continue
        bad.append(f"zweeft: {n} (onderkant {z0:.2f} m)")
    return bad


def furniture(items):
    return [it for it in items if it[6] - it[3] >= FURN_H and it[3] <= 0.03 and area(it) >= 0.04
            and not it[0].lower().startswith(SKIP)]


def overlap(items, ratio=0.25):
    f = furniture(items)
    bad = []
    for i, a in enumerate(f):
        for b in f[i + 1:]:
            if group(a[0]) == group(b[0]):
                continue
            na, nb = a[0].lower(), b[0].lower()
            if (any(s in na for s in SEAT) and any(t in nb for t in TABLE)) or (any(s in nb for s in SEAT) and any(t in na for t in TABLE)):
                continue
            o = xy_overlap(a, b)
            if o > ratio * min(area(a), area(b)):
                bad.append(f"overlap: {a[0]} en {b[0]} ({o:.2f} m2)")
    return bad


def door_zone(door, W, D):
    """The doorway plus the leaf's swing (or a step in front of an open doorway)."""
    where, a, b = door
    depth = max(b - a, 0.9)
    if where == "back":
        return (a, D - depth, b, D)
    s = 1 if where == "right" else -1
    return tuple(sorted((s * W / 2, s * (W / 2 - depth)))[:1]) + (a,) + tuple(sorted((s * W / 2, s * (W / 2 - depth)))[1:]) + (b,)


def door_free(items, door, W, D):
    x0, y0, x1, y1 = door_zone(door, W, D)
    z = ("zone", x0, y0, 0, x1, y1, 2)
    return [f"deur geblokkeerd door {it[0]}" for it in furniture(items) if xy_overlap(it, z) > 0.01]


def walk(items, door, W, D, front=1.5):
    """BFS over a 5 cm grid; obstacles and walls grow by half the path width. From the door to y < front."""
    r = PATH / 2
    nx, ny = int(W / GRID), int(D / GRID)
    obst = furniture(items)

    def free(i, j):
        x, y = -W / 2 + (i + 0.5) * GRID, (j + 0.5) * GRID
        if x < -W / 2 + r or x > W / 2 - r or y > D - r or y < 0.1:
            return False
        return not any(o[1] - r < x < o[4] + r and o[2] - r < y < o[5] + r for o in obst)

    where, a, b = door
    if where == "back":
        starts = [(i, int((D - r - 0.01) / GRID)) for i in range(nx) if a + r <= -W / 2 + (i + 0.5) * GRID <= b - r]
    else:
        i = int((W - r) / GRID) - 1 if where == "right" else int(r / GRID) + 1     # first column clear of the side wall
        starts = [(i, j) for j in range(ny) if a + r <= (j + 0.5) * GRID <= b - r]
    starts = [p for p in starts if free(*p)]
    if not starts:
        return ["looppad: direct achter de deur is geen 80 cm vrij"]
    seen, q = set(starts), deque(starts)
    while q:
        i, j = q.popleft()
        if (j + 0.5) * GRID < front:
            return []
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            p = (i + di, j + dj)
            if 0 <= p[0] < nx and 0 <= p[1] < ny and p not in seen and free(*p):
                seen.add(p)
                q.append(p)
    return [f"looppad: geen 80 cm brede route van de deur naar het raam ({len(seen)} cellen bereikbaar)"]


def seat(name):
    n = name.lower()
    return any(k in n for k in ("chair", "stoel"))


def seats(chairs, items, W, D, reach=0.9, wall=0.35):
    out = []
    tables = [it for it in items if 0.3 <= it[6] <= 1.1 and area(it) >= 0.1 and not seat(it[0])      # also a desk top on legs
              and not any(k in it[0].lower() for k in ("bed", "sofa", "kledingkast", "kleed"))]
    for name, x, y, rot in chairs:
        fx, fy = math.sin(math.radians(rot)), -math.cos(math.radians(rot))
        at = any(t[1] <= x + fx * d <= t[4] and t[2] <= y + fy * d <= t[5] for t in tables for d in (0.3, 0.45, 0.6, 0.75, reach))
        bx, by = x - fx * wall, y - fy * wall
        back = abs(bx) >= W / 2 or by <= 0 or by >= D
        if fy < -0.7 and not at:
            out.append(f"{name} kijkt naar het raam zonder bureau ervoor")
        elif not at and not back:
            out.append(f"{name} staat los in de kamer (geen tafel ervoor, rug niet tegen de muur)")
    return out


def check(items, door, W, D, H):
    items = [it for it in items if inside(it, W, D)]
    return dict(zwevend=floating(items, W, D, H), overlap=overlap(items), deur=door_free(items, door, W, D),
                looppad=walk(items, door, W, D))


if __name__ == "__main__":      # self-test on hand-made rooms
    W, D, H = 3.4, 4.5, 2.6
    sofa = ("sofa", -1.7, 1.0, 0, -0.8, 3.0, 0.8)
    table = ("coffee_table", -0.6, 1.6, 0, 0.0, 2.4, 0.45)
    ok = check([sofa, table, ("tv_cabinet", 1.2, 1.6, 0, 1.7, 2.4, 0.5), ("tv", 1.4, 1.7, 0.5, 1.6, 2.3, 1.1)], ("back", -1.45, -0.57), W, D, H)
    assert not any(ok.values()), ok
    r = check([sofa, ("vase", 0.0, 2.0, 1.2, 0.2, 2.2, 1.5)], ("back", -1.45, -0.57), W, D, H)
    assert r["zwevend"] and not r["overlap"], r
    r = check([sofa, ("armchair", -1.2, 2.0, 0, -0.4, 2.8, 0.9)], ("back", -1.45, -0.57), W, D, H)
    assert r["overlap"], r
    r = check([("bed", -1.5, 3.4, 0, -0.5, 4.4, 0.5)], ("back", -1.45, -0.57), W, D, H)
    assert r["deur"] and r["looppad"], r
    r = check([("desk_l", -1.7, 1.0, 0, -0.2, 1.8, 0.75), ("desk_r", -0.25, 1.0, 0, 1.7, 1.8, 0.75)], ("back", -1.45, -0.57), W, D, H)
    assert r["looppad"] and not r["deur"], r            # a wall of desks across the room: no way to the window
    assert check([("kast", 1.0, 3.0, 0, 1.7, 4.4, 2.0)], ("right", 3.3, 4.2), W, D, H)["deur"]
    assert not check([("kast", -1.7, 3.0, 0, -1.0, 4.4, 2.0)], ("right", 3.3, 4.2), W, D, H)["looppad"]
    assert not check([("chair", -0.3, 1.0, 0, 0.3, 1.5, 0.9), ("dining_table", -0.6, 1.3, 0, 0.6, 2.2, 0.75)], ("left", 3.3, 4.2), W, D, H)["overlap"]
    t = [("dining_table", -0.6, 1.3, 0, 0.6, 2.2, 0.75)]
    assert not seats([("chair", 0.0, 1.0, 180)], t, W, D)                     # at the table, facing it (+y)
    assert seats([("chair", 0.0, 1.0, 0)], t, W, D)                           # same spot, facing the window
    assert not seats([("chair", 1.4, 0.5, -90)], [], W, D)                    # against the right wall, facing into the room
    assert seats([("chair", -0.2, 0.9, 20)], [], W, D)                        # loose in the middle
    print("layout_check self-test ok")
