"""Read only: which actors stand near a point of the Wereld. LAB_PUNT="x,y,radius[;x,y,radius...]" (m)."""
import collections
import os
import pathlib
import re
import sys

import unreal

for v in ("LAB_NO_AUTORUN", "LAB_WORLD_LIB", "LAB_CITY_LIB"):
    os.environ[v] = "1"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "unreal"))
import build_world_city as bwc  # noqa: E402

SPOTS = [tuple(map(float, s.split(","))) for s in os.environ["LAB_PUNT"].split(";")]
assert bwc.les.load_level(bwc.MAP)
bwc.load_all()
kinds = collections.Counter()
for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
    name = a.get_actor_label()
    kinds[re.sub(r"-?\d+", "#", name)] += 1
    o, e = a.get_actor_bounds(False)
    for X, Y, R in SPOTS:
        dx, dy = max(0, abs(o.x / 100 - X) - e.x / 100), max(0, abs(-o.y / 100 - Y) - e.y / 100)
        if dx * dx + dy * dy >= R * R or max(e.x, e.y) >= 30000:
            continue
        p = a.get_actor_location()
        unreal.log_warning(f"[kijk] ({X:.0f},{Y:.0f}) {name} {a.get_class().get_name()} at {p.x / 100:.1f},{-p.y / 100:.1f} box {o.x / 100:.0f},{-o.y / 100:.0f} +- {e.x / 100:.0f},{e.y / 100:.0f} hidden {a.get_editor_property('hidden')}")
for k, n in kinds.most_common(60):
    unreal.log_warning(f"[kijk] soort {k}: {n}")
unreal.SystemLibrary.quit_editor()
