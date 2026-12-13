"""Museum heist layout (Rafi 12-12, step 1): the night guards' rounds, in museum-local metres (museum.py: x west -> east
along the canal front 0..64, y front 0 -> back 100, z: ground floor PL = 1.6, first floor F1 = 7.6).

Plain python (no Blender): tools/unreal/wereld_heist.py turns the points into city/Unreal coordinates with the same
frame as museum.py export (stadsplan_v2.json plot: front-left corner + angle of the front).

The guards keep to the corridors and look into each room from its doorway: the room centres are full of plinths and
cases. Each point: (x, y, wait seconds).
"""
import json
import math
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
G0, U0 = 1.6, 7.6                       # floors (museum.py PL, F1)
XC_W, XC_E = 12.25, 51.75               # side corridor centre lines (museum.py (XW+WI0)/2, (WI1+XE)/2)
ROOM_Y = (78.0, 59.75, 40.25, 22.0)     # side-wing room centres, back to front (museum.py YS)


def wing_round(xc, look):
    """Down a side corridor, a look into each room from its doorway, to the front end and back."""
    pts = [(xc, 85.0, 0.0)]
    for y in ROOM_Y:
        pts += [(xc, y, 0.0), (look, y, 5.0), (xc, y, 0.0)]
    pts += [(xc, 15.0, 3.0), (xc, 85.0, 0.0)]
    return pts


GUARDS = [
    # ground floor west (Egypt): a coffee in the canteen, through the staff door, the corridor. The canteen is closed
    # to the back corridor (13-12 test: he walked into its east wall), so his round starts and ends inside it, clear of
    # the plant (13.0, 88.2), the tables and the swing of the door leaf (hinge 11.7, 86.45)
    dict(name="west", floor=G0, body="Henk", points=[(XC_W, 88.2, 6.0)] + wing_round(XC_W, 10.0)),
    # ground floor east (Greeks / Romans): starts by the security room, a look at the depot door on the way back
    dict(name="oost", floor=G0, body="Bram", points=[(58.5, 89.0, 4.0), (XC_E, 88.3, 0.0)]
         + wing_round(XC_E, 54.0) + [(XC_E, 88.3, 0.0), (44.0, 89.0, 3.0), (XC_E, 88.3, 0.0)]),
    # the hall: round under the galleries, two stops looking at the treasury and the café
    dict(name="hal", floor=G0, body="Daan", points=[(16.0, 16.0, 3.0), (48.0, 16.0, 3.0), (48.0, 40.0, 0.0), (40.5, 40.0, 4.0),
                                                     (48.0, 40.0, 0.0), (48.0, 84.0, 3.0), (16.0, 84.0, 3.0), (16.0, 40.0, 0.0),
                                                     (23.5, 40.0, 4.0), (16.0, 40.0, 0.0)]),
    # first floor east wing: the masterpieces (Rafi's choice), corridor and doorways
    dict(name="meesterwerken", floor=U0, body="Sem", points=[(XC_E, 84.0, 3.0)] + wing_round(XC_E, 54.0)[1:]),
    # step 2: the man at the monitors in the security room (SE corner), behind the two chairs, facing the screens
    dict(name="monitoren", floor=G0, body="Youssef", monitors=True, points=[(60.6, 95.65, 45.0), (61.0, 95.65, 45.0)]),
]
RECORDER = (62.8, 95.7, G0 + 0.8)       # the monitor desk (museum.py Sec_desk): E switches the camera feed off


def to_city():
    """(x, y) museum-local -> city metres, as museum.py export()."""
    plan = json.loads((ROOT / "assets" / "city" / "stadsplan_v2.json").read_text(encoding="utf-8"))
    poly = next(p["poly"] for p in plan["buildings"] if p["id"] == "museum")
    (fx, fy), (rx, ry) = poly[1], poly[2]
    th = math.atan2(ry - fy, rx - fx)
    c, s = math.cos(th), math.sin(th)
    return lambda x, y: (fx + c * x - s * y, fy + s * x + c * y)


def routes():
    """[{name, body, points: [(x, y, z) city m], wait: [s]}]"""
    f = to_city()
    out = []
    for g in GUARDS:
        pts = [(*f(x, y), g["floor"]) for x, y, _ in g["points"]]
        out.append(dict(name=g["name"], body=g["body"], points=pts, wait=[w for *_, w in g["points"]],
                        monitors=g.get("monitors", False)))
    return out


def recorder():
    f = to_city()
    return (*f(RECORDER[0], RECORDER[1]), RECORDER[2])


if __name__ == "__main__":
    for r in routes():
        print(r["name"], len(r["points"]), [tuple(round(v, 1) for v in p) for p in r["points"][:3]])
