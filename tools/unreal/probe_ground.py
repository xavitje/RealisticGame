"""Read-only probe (saves nothing): what lies under the parking garage in /Game/Maps/Wereld. For points in the garage's
own frame (metres; origin the front-left corner poly[1] of 'parkeergarage' in assets/city/stadsplan_v2.json, x along the
front, y into the depth) a line trace straight down from z +3000 to -500 cm, ignoring the garage actor and its props
(tag lab_own_parkeergarage). Logs hit z (cm) and the hit actor + component.
  python tools/unreal/run_ue.py probe_ground "Probe grond" "parkeergarage" --timeout 1800 "--args=-ExecutePythonScript=<repo>/tools/unreal/probe_ground.py"
"""
import json
import math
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

NAME = "parkeergarage"
TAG = f"lab_own_{NAME}"
PTS = [(22, 35), (12, 10), (3, 1), (3, -2), (3, -6), (40, -2), (22, 72)]
L = lambda s: unreal.log_warning("[probe] " + s)  # noqa: E731


def main():
    plan = json.loads((ROOT / "assets" / "city" / "stadsplan_v2.json").read_text(encoding="utf-8"))
    poly = next(p["poly"] for p in plan["buildings"] if p["id"] == NAME)
    (fx, fy), (rx, ry) = poly[1], poly[2]
    th = math.atan2(ry - fy, rx - fx)
    assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
    bwc.load_all()
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    own = [a for a in eas.get_all_level_actors() if a.actor_has_tag(TAG) or a.get_actor_label() == NAME.capitalize()]
    for a in own:
        if a.get_actor_label() == NAME.capitalize():
            o, e = a.get_actor_bounds(False)
            L(f"garage actor {a.get_actor_label()} at {a.get_actor_location()}, bounds z {o.z - e.z:.1f}..{o.z + e.z:.1f} cm")
    L(f"frame: front-left ({fx:.3f}, {fy:.3f}) m, theta {math.degrees(th):.3f} deg, ignoring {len(own)} own actors")
    for lx, ly in PTS:
        cx = fx + lx * math.cos(th) - ly * math.sin(th)
        cy = fy + lx * math.sin(th) + ly * math.cos(th)
        ux, uy = cx * 100.0, -cy * 100.0
        hits = unreal.SystemLibrary.line_trace_multi(world, unreal.Vector(ux, uy, 3000), unreal.Vector(ux, uy, -500),
                                                     unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, own,
                                                     unreal.DrawDebugTrace.NONE, True)
        out = []
        for h in hits or []:
            t = h.to_tuple()
            a, c = t[9], t[10]
            out.append(f"z {t[4].z:.1f} {a.get_actor_label() if a else '?'}/{c.get_name() if c else '?'}")
        L(f"local ({lx}, {ly}) city ({cx:.2f}, {cy:.2f}) ue ({ux:.0f}, {uy:.0f}): {len(out)} hits {out}")


main()
unreal.SystemLibrary.quit_editor()
