"""Street renders of a built tile with the shop types (winkels.py), to check them in their real street before Unreal.

  blender -b --factory-startup -P tools/district/build_tile.py -- --name stad2 --tile K --out DIR --save
  blender -b --factory-startup -P tools/district/winkels_tile_review.py -- --tiles DIR --tile K [--samples 96]
Writes renders/stad/audit2/winkels/tegel_<K>_a.jpg and _b.jpg: eye level on the pavement opposite the busiest shop row,
looking both ways along it. Trees are Unreal instances (not in the tile .blend); the canal water is a plane.
"""
import argparse
import json
import pathlib
import random
import sys

import bpy
import numpy as np
from mathutils import Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "district"))
sys.path.insert(0, str(ROOT / "tools" / "lookdev"))
import plein  # noqa: E402  (puts tools/city, facade, ... on sys.path)
from polder2 import st  # noqa: E402
from cycles_gpu import use_gpu  # noqa: E402

OUT = ROOT / "renders" / "stad" / "audit2" / "winkels"


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--tiles", required=True)
    ap.add_argument("--tile", required=True)
    ap.add_argument("--samples", type=int, default=96)
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--views", help="write the two views (eye, target) to this json for Unreal and render nothing")
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    return ap.parse_args(argv)


def signs():
    """(centre, outward normal) of every shop name card."""
    out = []
    for o in bpy.data.objects:
        if o.type == "MESH" and o.name.endswith("_naam") and o.get("winkel"):
            mw = o.matrix_world
            c = sum((mw @ v.co for v in o.data.vertices), Vector()) / len(o.data.vertices)
            n = (mw.to_3x3() @ o.data.polygons[0].normal).normalized()
            out.append((c, Vector((n.x, n.y, 0)).normalized()))
    return out


def ground(sc, p):
    hit, loc, *_ = sc.ray_cast(bpy.context.evaluated_depsgraph_get(), Vector((p.x, p.y, p.z + 2)), Vector((0, 0, -1)))
    return loc.z if hit else p.z - 3.8


def main():
    a = parse()
    d = pathlib.Path(a.tiles)
    bpy.ops.wm.open_mainfile(filepath=str(d / f"tile_{a.tile}.blend"))
    sc = bpy.context.scene
    use_gpu(sc, "winkels")
    sc.render.engine = "CYCLES"
    sc.cycles.samples = a.samples
    sc.cycles.use_denoising = True
    sc.cycles.sample_clamp_indirect = 20.0
    sc.render.image_settings.file_format = "OPEN_EXR"
    sc.render.image_settings.color_depth = "32"
    sc.view_settings.view_transform = "Standard"
    for o in [o for o in sc.objects if o.type == "LIGHT"]:
        bpy.data.objects.remove(o)
    st._light(sc)
    scene = json.loads((ROOT / "assets" / "street" / "stad2" / "scene.json").read_text(encoding="utf-8"))
    tiles = json.loads((ROOT / "assets" / "street" / "stad2" / "tiles.json").read_text(encoding="utf-8"))
    m = plein.M()
    for i, poly in enumerate(tiles.get(a.tile, {}).get("water", [])):
        ring = [tuple(p[:2]) for p in poly[0]]
        plein.poly_face(f"WT_water_{i}", ring[:-1] if ring[0] == ring[-1] else ring, scene["water_z"], m["water"],
                        sc.collection)
    sg = signs()
    print(f"[winkels] {len(sg)} shop signs on tile {a.tile}", flush=True)
    c, n = max(sg, key=lambda s: sum((t[0] - s[0]).length < 25 and t[1].dot(s[1]) > 0.9 for t in sg))
    along = n.cross(Vector((0, 0, 1))).normalized()
    cams = [c + n * 6.0 - along * s * 14.0 for s in (1, -1)]
    rng = random.Random(3)
    for k, t in enumerate(json.loads((d / f"tile_{a.tile}.json").read_text(encoding="utf-8")).get("trees", [])):
        p = Vector(t["pos"][:2] + [c.z])
        if min(((p - q) - (p - q).project(c - q)).length if (p - q).dot(c - q) > 0 else (p - q).length for q in cams) < 4.0:
            continue     # a tree right in front of the lens: the review is about the shops
        try:            # the street trees as the scans Unreal swaps in (wereld_stadbomen)
            kind = ("linde", "rode_eik", "kastanje")[int(t["proto"]) % 3]   # shortcut: Unreal picks one species per street
            plein.p2.tree(kind, f"WT_boom{k}", tuple(t["pos"]), rng, sc.collection, rng.uniform(9.0, 13.0))
        except Exception as e:      # shortcut: an unknown proto just stays out of the review picture
            print(f"[winkels] tree {t.get('proto')}: {e}", flush=True)
    rx, ry = (int(v) for v in a.res.split("x"))
    sc.render.resolution_x, sc.render.resolution_y = rx, ry
    for tag, s in (("a", 1), ("b", -1)):
        cam = c + n * 6.0 - along * s * 14.0
        z = ground(sc, cam)
        tgt = c + along * s * 10.0 + n * 1.0
        name = f"tegel_{a.tile}_{tag}"
        st.camera(sc, name, (cam.x, cam.y, z + 1.65), (tgt.x, tgt.y, z + 2.6), 26)
        if a.views:              # the same views in Unreal (tools/unreal/shoot_wereld.py, LAB_VIEWS_JSON)
            f = pathlib.Path(a.views)
            v = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
            v[name] = [[cam.x, cam.y, z + 1.65], [tgt.x, tgt.y, z + 2.6]]
            f.write_text(json.dumps(v, indent=1), encoding="utf-8")
            continue
        st.render(sc, name, OUT, np.random.default_rng(7), a.look,       # eye/tgt: the same view in Unreal (shoot_wereld)
                  dict(view=name, tile=a.tile, eye=[cam.x, cam.y, z + 1.65], tgt=[tgt.x, tgt.y, z + 2.6]))


if __name__ == "__main__":
    main()
