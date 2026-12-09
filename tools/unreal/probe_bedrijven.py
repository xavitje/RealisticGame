"""Bedrijventerrein in /Game/Maps/Wereld (09-12): what lies under the streets? In -game a teleport onto a bedrijven
street landed the player in water. Lists the water planes (tag lab_water / M_Water) and other actors whose bounds
cover the district, and line-traces down at sample points (the hits from top to bottom, with what collides).

Run: LAB_UEPROJ=... python tools/unreal/run_ue.py probe_bedr "Probe" "bedrijven" --timeout 900 "--args=-ExecutePythonScript=D:/RG_x/tools/unreal/probe_bedrijven.py"
Writes Saved/probe_bedrijven.json in the project.
"""
import json
import os
import pathlib
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = "1"
os.environ["LAB_WORLD_LIB"] = "1"
os.environ["LAB_CITY_LIB"] = "1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import build_world_city as bwc  # noqa: E402

eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
plan = json.loads((ROOT / "assets" / "city" / "stadsplan_v2.json").read_text(encoding="utf-8"))
poly = next(d["poly"][0] for d in plan["districts"] if d["id"] == "bedrijven")
xs, ys = [p[0] for p in poly], [p[1] for p in poly]
box = (min(xs) * 100, max(xs) * 100, -max(ys) * 100, -min(ys) * 100)
# street midpoints in the district: sample points
pts = []
for r in plan["roads"]:
    for (x0, y0), (x1, y1) in zip(r["line"], r["line"][1:]):
        x, y = (x0 + x1) / 2, (y0 + y1) / 2
        if box[0] <= x * 100 <= box[1] and box[2] <= -y * 100 <= box[3]:
            pts.append((x, y, r["kind"]))
pts = pts[::max(1, len(pts) // 25)][:25]

assert bwc.les.load_level(bwc.MAP)
world = unreal.EditorLevelLibrary.get_editor_world()
water, big = [], []
for a in eas.get_all_level_actors():
    o, e = a.get_actor_bounds(False)
    if o.x + e.x < box[0] or o.x - e.x > box[1] or o.y + e.y < box[2] or o.y - e.y > box[3]:
        continue
    lab = a.get_actor_label()
    if "lab_water" in [str(t) for t in a.tags] or "water" in lab.lower() or "Water" in a.get_class().get_name():
        water.append(dict(label=lab, cls=a.get_class().get_name(), z=round(o.z), ext=[round(e.x), round(e.y), round(e.z)],
                          at=[round(o.x), round(o.y)], hidden=a.is_hidden_ed()))
    elif e.x > 3000 and e.y > 3000 and not lab.startswith("Stad2_"):
        big.append(dict(label=lab, cls=a.get_class().get_name(), z=round(o.z), ext=[round(e.x), round(e.y), round(e.z)]))
hits = []
for x, y, kind in pts:
    s, t = unreal.Vector(x * 100, -y * 100, 5000), unreal.Vector(x * 100, -y * 100, -2000)
    res = unreal.SystemLibrary.line_trace_multi(world, s, t, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [],
                                                unreal.DrawDebugTrace.NONE, True)
    hs = []
    for h in res or []:
        tup = h.to_tuple()
        loc, act = tup[4], tup[9]
        hs.append([round(loc.z), act.get_actor_label() if act else None])
    hits.append(dict(at=[round(x, 1), round(y, 1)], kind=kind, hits=hs))
out = dict(box=box, water=water, big=big, hits=hits)
(pathlib.Path(unreal.Paths.project_saved_dir()) / "probe_bedrijven.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
unreal.log_warning(f"[probe] {len(water)} water actors, {len(big)} big actors, {len(hits)} traces")
unreal.SystemLibrary.quit_editor()
