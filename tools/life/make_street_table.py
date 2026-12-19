"""The Wereld's street names for the game (the plan board says where the getaway car stands), from the same data as
make_world_map.py: every named road as straight pieces, in Unreal metres (x east, y south).

  python tools/life/make_street_table.py   -> unreal/RealismLab/Source/RealismLab/LabStreets.inl
"""
import json
import math
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
PLAN = json.loads((ROOT / "assets" / "city" / "stadsplan_v2.json").read_text(encoding="utf-8"))
SC = json.loads((ROOT / "assets" / "street" / "grachtengordel_oost" / "scene.json").read_text(encoding="utf-8"))


def simple(p, tol=3.0):
    """Douglas-Peucker: the same line within tol metres."""
    if len(p) < 3:
        return p
    a, b = p[0], p[-1]
    n = math.dist(a, b)
    d = [abs((b[0] - a[0]) * (a[1] - q[1]) - (a[0] - q[0]) * (b[1] - a[1])) / n if n > 1 else math.dist(a, q) for q in p[1:-1]]
    if max(d) < tol:
        return [a, b]
    i = d.index(max(d)) + 1
    return simple(p[:i + 1], tol)[:-1] + simple(p[i:], tol)


names, pieces = [], []
for road in PLAN["roads"] + SC["roads"]:
    n = (road.get("name") or "").split(" (")[0]
    if not n or n.lower().startswith(("afrit", "rondom")):
        continue
    if n not in names:
        names.append(n)
    q = simple([r[:2] for r in road["line"]])
    pieces += [(names.index(n), round(a[0]), round(-a[1]), round(b[0]), round(-b[1])) for a, b in zip(q, q[1:])]
assert names and all(abs(v) < 32768 for p in pieces for v in p)

out = ["// made by tools/life/make_street_table.py: street names and {name, x0, y0, x1, y1} in Unreal metres",
       "static const TCHAR* const LabStreetNames[] = {"]
out += ["\tTEXT(%s)," % json.dumps(n, ensure_ascii=False) for n in names]
out += ["};", "static const int16 LabStreetPieces[][5] = {"]
out += ["\t" + " ".join("{%d,%d,%d,%d,%d}," % p for p in pieces[i:i + 6]) for i in range(0, len(pieces), 6)]
out += ["};", ""]
(ROOT / "unreal" / "RealismLab" / "Source" / "RealismLab" / "LabStreets.inl").write_text("\n".join(out), encoding="utf-8-sig", newline="\n")
print(len(names), "streets,", len(pieces), "pieces")
