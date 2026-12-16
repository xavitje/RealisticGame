"""The street trees before the museum stood 1-2 m from its front (crown radius 5-8 m): branches grew through the wall into the
rooms (seen at camera 1, 16-12). They move over the road to the canal side, as Amsterdam quays have them.
Tile json too, so a rerun of wereld_stadbomen.py keeps the new spots. Saves only these trees.

  python tools/unreal/run_ue.py museumbomen "Museumbomen" "bomen" "--args=-ExecutePythonScript=<repo>/tools/unreal/wereld_museumbomen.py"
"""
import json
import os
import pathlib
import sys

import unreal

for k in ("LAB_NO_AUTORUN", "LAB_WORLD_LIB", "LAB_CITY_LIB", "LAB_BASIS_LIB"):
    os.environ[k] = "1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "unreal"), str(ROOT / "tools" / "buildings")]
import build_world_city as bwc  # noqa: E402
import museum_heist  # noqa: E402

KEY, Y = "-7_1", -9.3          # local m: the quay wall is at y = -10.3
f = museum_heist.to_city()
o, x, y = f(0, 0), f(1, 0), f(0, 1)
ux, uy = (x[0] - o[0], x[1] - o[1]), (y[0] - o[0], y[1] - o[1])


def moved(px, py):
    """The city spot on the canal side for a tree close to the front; None for the others."""
    dx, dy = px - o[0], py - o[1]
    lx, ly = dx * ux[0] + dy * ux[1], dx * uy[0] + dy * uy[1]
    return f(lx, Y) if -6 < lx < 70 and -5 < ly < 5 else None


assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
bwc.load_all()
done = []
for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
    if a.get_actor_label().startswith(f"Stad2_{KEY}_boom"):
        p = a.get_actor_location()
        q = moved(p.x / 100, -p.y / 100)
        if q:
            a.set_actor_location(unreal.Vector(q[0] * 100, -q[1] * 100, p.z), False, True)
            done.append(a)
assert done, "no trees at the front (already moved?)"
unreal.EditorLoadingAndSavingUtils.save_packages([a.get_package() for a in done], False)
tile = ROOT / "unreal" / "export" / "stad2" / f"tile_{KEY}.json"
d = json.loads(tile.read_text(encoding="utf-8"))
for t in d["trees"]:
    q = moved(*t["pos"][:2])
    if q:
        t["pos"][:2] = q[:2]
tile.write_text(json.dumps(d), encoding="utf-8")
unreal.log_warning(f"[museumbomen] moved {len(done)}: {[a.get_actor_label() for a in done]}")
unreal.SystemLibrary.quit_editor()
