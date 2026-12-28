"""28-12: parked bicycles and flowers that ended up on a carriageway of the plan go out of the props mesh of their tile. Only counts, unless LAB_FIETS=weg.
Undo: put SM_tile_<k>_props.uasset back from D:/RG_backup/wegen_2812/tegels.   LAB_KAART=0 LAB_KETEN=wereld_fiets_vrij"""
import math
import os
import pathlib
import sys

import unreal

HERE = pathlib.Path(__file__).resolve().parent
exec((HERE / "wereld_palen.py").read_text(encoding="utf-8").rsplit("clear(os.environ", 1)[0])
sys.path.insert(0, str(HERE.parents[1] / "tools" / "city"))
import wegvrij  # noqa: E402

for k, bikes in {"3_-4": [(369.4, -324.1), (344.4, -385.9)], "0_-5": [(49.8, -487.0), (97.4, -493.7)]}.items():
    path = f"/Game/Stad2Tegels/Meshes/SM_tile_{k}_props"
    sm, dm = load(path)
    slots = [str(m.material_slot_name) for m in sm.static_materials]
    faces = [f for f in middles(dm, range(len(slots))) if f[3] > 0.02]
    gone = set()
    for x, y in bikes:
        near = [f for f in faces if slots[f[4]].startswith("Bike_") and math.dist(f[1:3], (x, y)) < 1.5]
        if not near:
            unreal.log_warning(f"[lagen] {k}: no bicycle at {x},{y}")
            continue
        name = collections.Counter(slots[f[4]] for f in near).most_common(1)[0][0]
        own = [f for f in near if slots[f[4]] == name]         # one paint is on several bicycles of the tile
        cx, cy = (sum(f[i] for f in own) / len(own) for i in (1, 2))
        a = 0.5 * math.atan2(2 * sum((f[1] - cx) * (f[2] - cy) for f in own), sum((f[1] - cx) ** 2 - (f[2] - cy) ** 2 for f in own))
        box = [f for f in faces if f[3] < 1.4 and not slots[f[4]].startswith("celandine") and abs((f[1] - cx) * math.cos(a) + (f[2] - cy) * math.sin(a)) < 1.3
               and abs((f[2] - cy) * math.cos(a) - (f[1] - cx) * math.sin(a)) < 0.6]
        unreal.log_warning(f"[lagen] {k}: {name} at {cx:.1f},{cy:.1f}, {wegvrij.depth(cx, cy, 0.0)[0]:.2f} m on the road: {dict(collections.Counter(slots[f[4]] for f in box))}")
        assert 3320 <= len(box) <= 3332, len(box)            # every bicycle is the same model (a few faces lie under the ground): exactly one, whole
        gone |= {f[0] for f in box}
    plants = [f[0] for f in faces if slots[f[4]].startswith("celandine") and wegvrij.depth(f[1], f[2], 0.0)[0] > 0.15]
    unreal.log_warning(f"[lagen] {k}: {len(plants)} flower faces on the road, {len(gone)} bicycle faces, of {len(faces)}")
    gone = sorted(gone | set(plants))
    if os.environ.get("LAB_FIETS") == "weg":
        assert 0 < len(gone) < 60000, len(gone)
        remove(path, sm, dm, slots, gone)
        assert sm.get_editor_property("nanite_settings").get_editor_property("enabled"), k
