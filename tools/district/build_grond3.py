"""Export the new ground (grond3_mesh.py) per stad2 tile: unreal/export/stad2_grond/tile_<k>_grond.fbx + materials.json.

  python tools/district/build_grond3.py -- [--keys -6_-4,-5_-7] [--out unreal/export/stad2_grond]
Under it lies one plain asphalt sheet 6 cm down: if two surfaces ever leave a crack you see dark asphalt, not the void.
"""
import argparse
import json
import pathlib
import sys
import time

import bpy

ROOT = pathlib.Path(__file__).resolve().parents[2]
for sub in ("district", "street"):
    sys.path.insert(0, str(ROOT / "tools" / sub))
import export_ue  # noqa: E402
import grond3_mesh as gm  # noqa: E402

ST = ROOT / "assets" / "street" / "stad2"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keys", default="")
    ap.add_argument("--out", default=str(ROOT / "unreal" / "export" / "stad2_grond"))
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    cells, tiles = (json.loads((ST / f).read_text(encoding="utf-8")) for f in ("grond3.json", "tiles.json"))
    mossy = set(json.loads((ST / "districts.json").read_text(encoding="utf-8"))["binnenstad"])      # joints with moss, Rafi 12-12
    mats, t0, tris = {}, time.time(), 0
    keys = [k for k in a.keys.split(",") if k] or list(cells)
    for i, k in enumerate(keys):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        coll = bpy.context.scene.collection
        objs = gm.build(cells[k], coll, moss=k in mossy, seed=i)
        if not objs:
            continue
        objs.append(gm.surface("G3_onder", [(r, 0.0) for r in tiles[k]["land"]], -0.06, bpy.data.materials["Real_asphalt"], coll))
        lo, hi = tiles[k]["bounds"][:2], tiles[k]["bounds"][2:]
        for o in objs:                                          # keuring: nothing outside the tile, nothing at a strange height
            top = 3.5 if o.name in ("G3_palen", "G3_borden") else 0.2
            slack = 4 if o.name.startswith("G3_verf") else 0.8        # a line belongs to the tile of its middle
            for v in o.data.vertices:
                assert lo[0] - slack < v.co.x < hi[0] + slack and lo[1] - slack < v.co.y < hi[1] + slack and -0.5 < v.co.z < top, (k, o.name, tuple(v.co))
            for m in o.data.materials:
                mats[m.name] = export_ue.material_info(m)
        bpy.context.view_layer.update()
        name = f"tile_{k}_grond"
        tris += export_ue.export_group(name, export_ue.realize_all({name: objs})[name], out)
    old = json.loads((out / "materials.json").read_text()) if (out / "materials.json").exists() else {}
    (out / "materials.json").write_text(json.dumps(old | mats, indent=1))
    print(f"[grond3] {len(keys)} tiles, {tris:,} tris, {time.time() - t0:.0f} s, materials {sorted(mats)}")


main()
