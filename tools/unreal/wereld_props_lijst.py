"""30-12: read only: where do the loose things in SM_tile_<k>_props stand? Per tile the parked bicycles (x, y, angle; m, city) and per material slot a sample of its
faces below 1.6 m. tools/city/fiets_plan.py holds that against the roads.   LAB_KAART=0 LAB_KETEN=wereld_props_lijst LAB_UIT=<json> [LAB_KEYS=]"""
import json
import math
import os
import pathlib

import unreal

HERE = pathlib.Path(__file__).resolve().parent
exec((HERE / "wereld_palen.py").read_text(encoding="utf-8").rsplit("clear(os.environ", 1)[0])
D, out = "/Game/Stad2Tegels/Meshes", {}
keys = [k for k in os.environ.get("LAB_KEYS", "").split(",") if k]
names = sorted(str(a.asset_name) for a in unreal.AssetRegistryHelpers.get_asset_registry().get_assets_by_path(D))
for j, name in enumerate(n for n in names if n.endswith("_props") and (not keys or n[8:-6] in keys)):
    sm, dm = load(f"{D}/{name}")
    bikes, slots = [], {}
    for i, m in enumerate(sm.static_materials):
        slot = str(m.material_slot_name)
        rubber = slot.startswith(("Prop_rubber", "AK_rooster"))           # in 182 tiles the tyres share the paint of the grates
        n = len(pick(SEL.convert_mesh_selection_to_index_array(dm, pick(SEL.select_mesh_elements_by_material_id(dm, i, TRI), unreal.GeometryScriptMeshSelection)), unreal.Array))
        p = list(middles(dm, [i], 3 if rubber else max(1, n // 3000)))
        slots[slot] = [n, [[round(v, 2) for v in f[1:4]] for f in p if f[3] < 1.6]]
        for g in clusters(p) if rubber else ():
            low = [f for f in g if f[3] < 0.12]
            if low and max(f[3] for f in g) > 0.5:
                a, b = max(((a, b) for a in low[::4] for b in low[::4]), key=lambda c: math.dist(c[0][1:3], c[1][1:3]))
                bikes.append([round((a[1] + b[1]) / 2, 3), round((a[2] + b[2]) / 2, 3), round(math.atan2(b[2] - a[2], b[1] - a[1]), 4), round(math.dist(a[1:3], b[1:3]), 2)])
    out[name[8:-6]] = {"bikes": bikes, "slots": slots}
    if j % 10 == 9:
        unreal.SystemLibrary.collect_garbage()
pathlib.Path(os.environ["LAB_UIT"]).write_text(json.dumps(out))
unreal.log_warning(f"[palen] {len(out)} props meshes, {sum(len(v['bikes']) for v in out.values())} things on tyres")
