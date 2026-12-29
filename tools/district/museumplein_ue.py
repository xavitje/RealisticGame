"""The Museumplein (museumplein.py, renders approved by Rafi 26-12) for Unreal, as a pseudo tile like rand_items.py:
unreal/export/stad2/tile_museumplein{,_props,_riet,_etalage}.fbx + .json. The game grows the lawn blades itself (polder_pcg).
  blender -b --factory-startup -P tools/district/museumplein_ue.py
Then: the four tiles of museumplein.TILES again (build_tile.py), build_district.py and wereld_stad2.py with LAB_KEYS,
wereld_stadbomen.py, wereld_museumbomen.py, wereld_straatlicht.py."""
import json
import math
import pathlib
import random
import re
import sys

import bpy

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "district"), str(ROOT / "tools" / "street")]
import export_ue  # noqa: E402
import museumplein as mp  # noqa: E402
import tile_guard  # noqa: E402
from plein import bs  # noqa: E402

K = "tile_museumplein"
PAVING = ("MP_plein", "MP_rijloper", "MP_hardsteen", "MP_rand", "MP_gazon")
out = ROOT / "unreal" / "export" / "stad2"


def main():
    mp.check()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    coll = bpy.data.collections.new("Museumplein")
    bpy.context.scene.collection.children.link(coll)
    trees = []
    scan, mp.scan = mp.scan, lambda *a: None                # the statue is a prop that is in the project already
    mp.build(coll, random.Random(26), trees)
    mp.scan = scan
    for o in [o for o in coll.all_objects if re.match(r"MP_gazon_\w+_z\d", o.name)]:
        bpy.data.objects.remove(o)
    m = mp.materials()
    grass = bs.lib("gras", "Real_grass", dirt=0.2)
    for o in coll.all_objects:
        if o.name.startswith("MP_gazon") and "_gras" in o.name:
            o.data.materials[0] = grass
        if o.name.startswith("MP_plein"):                   # the 45 degrees of keper_mat's Mapping node, in the UVs
            for uv in o.data.uv_layers.active.data:
                u, v = uv.uv
                uv.uv = ((u - v) * math.sqrt(0.5), (u + v) * math.sqrt(0.5))
    for key, tint in (("keper", None), ("rijloper", (0.50, 0.47, 0.46))):
        m[key]["tex"] = "museum_keper"
        if tint:
            n = m[key].node_tree.nodes.new("ShaderNodeRGB")
            n.name, n.outputs[0].default_value = "knob_color", (*tint, 1)
    m["water"].name = "Canal_water"
    for key in ("blad", "bloem0", "bloem1", "bloem2", "bloem3"):
        m[key]["plant"] = 1                                 # two-sided

    def group(o):
        mats = {x.name for x in o.data.materials if x}
        if mats & {"Canal_water", "MP_schuim"}:
            return K + "_etalage"                           # no Nanite (translucent / thin), no collision
        if "MP_blad" in mats:
            return K + "_riet"                              # tulips: no Nanite, LODs, no collision
        return K if o.name.startswith(PAVING) else K + "_props"
    groups = {}
    for o in coll.all_objects:
        if o.type in ("MESH", "CURVE", "FONT"):
            groups.setdefault(group(o), []).append(o)
    real = export_ue.realize_all(groups)
    xs, ys = zip(*mp.SQUARE)
    bad = tile_guard.check("museumplein", (min(xs), min(ys), max(xs), max(ys)), real)
    assert not bad, bad
    tris, used = {}, set()
    for g, items in real.items():
        names = {x.name for me, _ in items for x in me.materials if x}
        assert len(names) <= 60, (g, len(names))            # Nanite takes 64 sections
        used |= names
        tris[g] = export_ue.export_group(g, items, out, {n: n for n in names})
    x, y = mp.STATUE
    rng = random.Random(5)
    info = dict(tile="museumplein", district="binnenstad", species="linde", triangles=tris,
                trees=[dict(pos=(*t, mp.Z - 0.05), proto=0, yaw=rng.uniform(0, 360), height=rng.uniform(9.0, 11.5)) for t in trees],
                props=[dict(name="apollo", pos=(x, y, mp.Z + 1.92), yaw=200.0, height=2.6)],
                lamps=mp.lamps(), square=mp.SQUARE,
                materials={n: export_ue.material_info(bpy.data.materials[n]) for n in sorted(used)})
    (out / f"{K}.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    for n, i in info["materials"].items():
        print("[museumplein]", n, i, flush=True)
    print(f"[museumplein] {tris}, {len(trees)} trees", flush=True)


main()
