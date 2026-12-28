"""28-12: bicycles on the road of bridge 10: finds the parked bicycles (two tyres) near its line in every mesh round it.
LAB_KAART=0 LAB_KETEN=brug10_fiets [LAB_FIETS=weg]   default: only count"""
import json
import math
import os
import pathlib

import unreal

HERE = pathlib.Path(__file__).resolve().parent
exec((HERE / "wereld_palen.py").read_text(encoding="utf-8").rsplit("clear(os.environ", 1)[0])
(ax, ay), (bx, by) = json.loads((ROOT / "assets/street/stad2/bruggen.json").read_text(encoding="utf-8"))[9]["line"]
L = math.dist((ax, ay), (bx, by))
ux, uy = (bx - ax) / L, (by - ay) / L
seen = set()
for path in [f"/Game/Stad2Tegels/Meshes/SM_tile_{k}{e}" for k in ("-5_-1", "-5_-2", "-6_-1", "-6_-2") for e in ("", "_props", "_float")] + \
        [f"/Game/Wijk/Meshes/{p}{k}{e}" for k in ("-5_-1", "-5_-2") for p in ("SM_tile_", "Tile_", "Wijk_") for e in ("", "_float", "_props")]:
    if not unreal.EditorAssetLibrary.does_asset_exist(path):
        continue
    sm, dm = load(path)
    slots, boxes = [str(m.material_slot_name) for m in sm.static_materials], []
    names = [s + " " + (m.material_interface.get_name() if m.material_interface else "") for s, m in zip(slots, sm.static_materials)]
    rub = [i for i, n in enumerate(names) if "rubber" in n.lower()]
    for g in clusters(list(middles(dm, rub, 1))):
        low = [f for f in g if f[3] < 0.12]
        if not low:
            continue
        p, q = max(((p, q) for p in low[::4] for q in low[::4]), key=lambda c: math.dist(c[0][1:3], c[1][1:3]))
        x, y, d = (p[1] + q[1]) / 2, (p[2] + q[2]) / 2, math.dist(p[1:3], q[1:3])
        s, w = (x - ax) * ux + (y - ay) * uy, (y - ay) * ux - (x - ax) * uy
        if -12 < s < L + 12 and abs(w) < 4.2 and 0.9 < d < 2.2:
            boxes.append((x, y, math.atan2(q[2] - p[2], q[1] - p[1])))
            unreal.log_warning(f"[fiets] {path}: at {x:.1f},{y:.1f}, {s:.1f} m along and {w:.1f} m beside the bridge line, length {d:.2f}")
    unreal.log_warning(f"[fiets] {path}: {len(rub)} rubber slots, {len(boxes)} on the line")
    if boxes and os.environ.get("LAB_FIETS") == "weg":
        def on(f):
            return f[3] < 1.3 and any(abs((f[1] - x) * math.cos(a) + (f[2] - y) * math.sin(a)) < 1.05
                                      and abs((f[2] - y) * math.cos(a) - (f[1] - x) * math.sin(a)) < 0.45 for x, y, a in boxes)
        gone = [f for f in middles(dm, range(len(slots))) if on(f)]
        count = collections.Counter(names[f[4]] for f in gone)
        unreal.log_warning(f"[fiets] in the boxes: {dict(count)}")
        gone = [f for f in gone if slots[f[4]].startswith(("Prop_", "Bike_"))]        # these tiles hold the old street too: that stays
        assert 0 < len(gone) < 40000, len(gone)
        remove(path, sm, dm, slots, [f[0] for f in gone])
        ne = sm.get_editor_property("nanite_settings")
        unreal.log_warning(f"[fiets] nanite {ne.get_editor_property('enabled')}, lods {sm.get_num_lods()}")
