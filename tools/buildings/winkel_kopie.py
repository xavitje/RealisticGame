"""A shop that is in the game already on a second plot of the plan, with the same mesh (no extra video memory): the same json with
every point turned and moved to the other plot. Rafi 27-12: the supermarket of the new district was a car repair hall.
  python tools/buildings/winkel_kopie.py supermarkt supermarkt_nb   -> unreal/export/supermarkt_nb/supermarkt_nb.json
Then: LAB_OWN=supermarkt_nb wereld_own.py"""
import json
import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]


def main(src, dst):
    plan = json.loads((ROOT / "assets" / "city" / "stadsplan_v2.json").read_text(encoding="utf-8"))
    A, B = (next(b["poly"] for b in plan["buildings"] if b["id"] == i) for i in (src, dst))
    d = json.loads((ROOT / "unreal" / "export" / src / f"{src}.json").read_text(encoding="utf-8"))
    mid = lambda p: ((p[1][0] + p[2][0]) / 2, (p[1][1] + p[2][1]) / 2)          # noqa: E731  the front is poly[1] - poly[2]
    ang = lambda p: math.atan2(p[2][1] - p[1][1], p[2][0] - p[1][0])            # noqa: E731
    assert math.dist(B[1], B[2]) >= math.dist(A[1], A[2]) and math.dist(B[1], B[0]) >= math.dist(A[1], A[0]), "the plot is too small"
    t, (ax, ay), (bx, by) = ang(B) - ang(A), mid(A), mid(B)
    c, s, yaw = math.cos(t), math.sin(t), math.degrees(t)

    def at(p):
        x, y = p[0] - ax, p[1] - ay
        return [round(bx + c * x - s * y, 4), round(by + s * x + c * y, 4), *p[2:]]
    d["mesh"], d["mesh_at"] = src, [*at((0.0, 0.0, 0.0)), yaw]
    d["yaw_deg"] += yaw
    for p in d["props"]:
        p["pos"], p["yaw"] = at(p["pos"]), p["yaw"] + yaw
    for r in d["exposure_rooms"]:
        r["centre"] = at(r["centre"])
    d["lamps"] = [at(p) for p in d["lamps"]]
    d["lamp_label"] = f"{dst.capitalize()}_Lamp"
    w = d["winkel"]
    for k in ("kassier", "kassa", "klant", "midden", "deur"):
        w[k] = at(w[k])
    for t in w.get("meer_kassas", []):
        t.update({k: at(t[k]) for k in ("kassier", "kassa", "klant")})
    w["kassier_yaw"] += yaw
    w["eten"] = [[at(q), n] for q, n in w.get("eten", [])]
    # the shop stands inside its new plot, its door on the front line
    ux, uy = math.cos(ang(B)), math.sin(ang(B))
    off = -(w["deur"][0] - bx) * uy + (w["deur"][1] - by) * ux
    assert abs(off) < 0.1, f"the door is {off:.2f} m off the front"
    out = ROOT / "unreal" / "export" / dst
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{dst}.json").write_text(json.dumps(d, indent=1), encoding="utf-8")
    print(f"[kopie] {src} -> {dst}: turned {yaw:.1f} deg, middle {w['midden']}, door {w['deur']}")


main(*sys.argv[1:3])
