"""Review renders of the Museumplein proposal (museumplein.py) in its real surroundings, before Unreal.
Tiles: stad2 -8_0, -8_1, -7_0, -7_1 as .blend (build_tile.py --save), each joined into one mesh with the old lamps on the
square taken out. Run: blender -b --factory-startup -P tools/district/museumplein_review.py -- --tiles DIR --out DIR"""
import argparse
import math
import pathlib
import random
import sys

import bmesh
import bpy
import mathutils
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "district"), str(ROOT / "tools" / "lookdev")]
import json  # noqa: E402
import museumplein as mp  # noqa: E402
from plein import bs, sp  # noqa: E402
from polder2 import st  # noqa: E402
from cycles_gpu import use_gpu  # noqa: E402

VIEWS = dict(
    rafi=((-757.0, 37.0, 1.75), (-722.0, 100.0, 4.0), 24),            # where Rafi stood
    vijver=((-734.0, 33.5, 1.7), (-734.0, 90.0, 3.0), 26),
    fontein=((-748.5, 117.0, 1.7), (-722.0, 100.5, 2.2), 24),
    terras=((-770.0, 73.0, 1.7), (-778.5, 96.0, 2.4), 24),
    museum=((-739.5, 133.2, 1.7), (-704.0, 141.5, 4.6), 22),
    overzicht=((-762.0, 24.0, 24.0), (-738.0, 92.0, 0.0), 24),
)


def water(sc, m):
    s = json.loads((ROOT / "assets" / "street" / "stad2" / "scene.json").read_text(encoding="utf-8"))
    t = json.loads((ROOT / "assets" / "street" / "stad2" / "tiles.json").read_text(encoding="utf-8"))
    for k in ("-7_0", "-7_1", "-8_0", "-8_1"):
        for i, poly in enumerate(t[k].get("water", [])):
            ring = [tuple(p[:2]) for p in poly[0]]
            mp.pl.poly_face(f"ST_water_{k}_{i}", ring[:-1] if ring[0] == ring[-1] else ring, s["water_z"], m["water"], sc.collection)


def scan_mat(name, tex, size, tint):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt, d = m.node_tree, ROOT / "assets" / "textures" / tex
    b, uv, mp_, mix = nt.nodes["Principled BSDF"], nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeMapping"), \
        nt.nodes.new("ShaderNodeMix")
    mp_.inputs["Scale"].default_value = (1 / size, 1 / size, 1 / size)
    nt.links.new(uv.outputs["UV"], mp_.inputs[0])
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(str(next(d.glob("*_diff_*"))))
    nt.links.new(mp_.outputs[0], t.inputs[0])
    mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
    mix.inputs[0].default_value = 1.0
    mix.inputs[7].default_value = (*tint, 1)
    nt.links.new(t.outputs[0], mix.inputs[6])
    nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.8
    return m


def museum(sc):
    """The museum as it stands in the game: its export with the materials of museum.json."""
    d = ROOT / "unreal" / "export" / "museum"
    mats = json.loads((d / "museum.json").read_text(encoding="utf-8"))["materials"]
    for f in ("museum", "museum_glas"):
        old = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=str(d / f"{f}.fbx"))
        for o in set(bpy.data.objects) - old:
            for sl in getattr(o, "material_slots", ()):
                q = mats.get(sl.material.name.split(".")[0], {})
                pr = q.get("params", {})
                if "tex" in pr:
                    sl.material = scan_mat("MR_" + sl.material.name, pr["tex"], pr["size_u"], pr["tint"])
                elif "glas" in sl.material.name:
                    sl.material = bs.simple("MR_glas", (0.02, 0.03, 0.035), 0.05)
                elif "color" in pr:
                    sl.material = bs.simple("MR_" + sl.material.name, pr["color"], pr["roughness"], metallic=pr["metallic"])


def houses(sc):
    """The rest of the city within 500 m as plain houses (their real outlines), so no view ends in an empty horizon."""
    s = json.loads((ROOT / "assets" / "street" / "stad2" / "scene.json").read_text(encoding="utf-8"))["buildings"]
    t = json.loads((ROOT / "assets" / "street" / "stad2" / "tiles.json").read_text(encoding="utf-8"))
    own = {b for k in ("-7_0", "-7_1", "-8_0", "-8_1") for b in t[k]["buildings"]}
    rng, bms = random.Random(4), [bmesh.new() for _ in range(6)]
    for i, b in enumerate(s):
        if i in own or not b.get("walls"):
            continue
        x, y = b["walls"][0][0][:2]
        if abs(x + 740) > 500 or abs(y - 92) > 500 or (-692 < x < -612 and 110 < y < 238):
            continue
        for q, polys in ((rng.randrange(5), b["walls"]), (5, b.get("roof") or [])):
            for poly in polys:
                try:
                    bms[q].faces.new([bms[q].verts.new(p) for p in poly])
                except ValueError:
                    pass
    cols = ((0.30, 0.11, 0.07), (0.12, 0.08, 0.06), (0.55, 0.50, 0.42), (0.22, 0.08, 0.06), (0.34, 0.24, 0.16), (0.20, 0.09, 0.06))
    for q, bm in enumerate(bms):
        bs.uv_world(bm)
        m = bs.simple(f"Ver_{q}", cols[q], 0.85, noise=0.2, scale=2.0)
        if q < 5:
            windows(m, cols[q])
        bs.mesh_obj(f"Ver_{q}", bm, m, sc.collection)
    g = bs.simple("Ver_grond", (0.16, 0.15, 0.14), 0.9)
    bs.slab("Ver_grond", (-4000, -4000, -3.2), (3000, 4000, -3.0), g, coll=sc.collection)
    for x0, x1, y0, y1 in ((-1300, -800, -500, 700), (-800, -600, 200, 700), (-800, -600, -500, 0)):
        bs.slab(f"Ver_straat{x0}{y0}", (x0, y0, -0.2), (x1, y1, -0.03), g, coll=sc.collection)


def windows(m, rgb):
    """A window every 2 m and 3 m of storey, drawn on the wall's own metres."""
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    sep, uv = N.new("ShaderNodeSeparateXYZ"), N.new("ShaderNodeTexCoord")
    L.new(uv.outputs["UV"], sep.inputs[0])

    def op(kind, a, b=0.0):
        n = N.new("ShaderNodeMath")
        n.operation = kind
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                L.new(v, n.inputs[i])
        return n.outputs[0]
    u, v = (op("FRACT", op("DIVIDE", sep.outputs[i], d)) for i, d in ((0, 2.1), (1, 3.1)))
    mask = op("MULTIPLY", op("GREATER_THAN", u, 0.5), op("MULTIPLY", op("GREATER_THAN", v, 0.3), op("LESS_THAN", v, 0.85)))
    mix = N.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    L.new(mask, mix.inputs[0])
    mix.inputs[6].default_value, mix.inputs[7].default_value = (*rgb, 1), (0.03, 0.035, 0.04, 1)
    L.new(mix.outputs[2], N["Principled BSDF"].inputs["Base Color"])


def evening(sc):
    """Just after sunset: a deep blue sky, the lamps and the cafes on."""
    st.SUN["sun_el"] = -3.0
    for o in [o for o in sc.objects if o.type == "LIGHT"]:
        bpy.data.objects.remove(o)
    bg = next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND")
    for link in list(bg.inputs[0].links):
        sc.world.node_tree.links.remove(link)
    bg.inputs[0].default_value, bg.inputs[1].default_value = (0.10, 0.17, 0.38, 1), 0.10
    d = bpy.data.lights.new("lamp", "POINT")
    d.energy, d.color, d.shadow_soft_size = 160.0, (1.0, 0.72, 0.42), 0.14
    for i, (x, y) in enumerate(mp.lamps()):
        o = bpy.data.objects.new(f"Lamp{i}", d)
        o.location = (x, y, mp.Z + 4.15)
        sc.collection.objects.link(o)
    c = bpy.data.lights.new("cafe", "AREA")          # the cafe fronts and the string of light under the parasols
    c.energy, c.color, c.shape, c.size, c.size_y = 260.0, (1.0, 0.66, 0.34), "RECTANGLE", 15.0, 0.5
    for x, y, a in ((-785.5, 50.0, 0.0), (-781.6, 85.0, 0.0), (-776.0, 131.0, 0.0), (-739.5, 148.6, -1.571)):
        o = bpy.data.objects.new("Cafe", c)
        o.location, o.rotation_euler = (x, y, 3.0), (0.0, -1.0, a + mp.TILT)
        o.rotation_euler = (mathutils.Vector((math.cos(a + mp.TILT), math.sin(a + mp.TILT), -0.8))).to_track_quat("-Z", "Z").to_euler()
        sc.collection.objects.link(o)
    w = bpy.data.lights.new("water", "POINT")        # lit jets
    w.energy, w.color, w.shadow_soft_size = 9.0, (0.75, 0.88, 1.0), 0.1
    for x, y, z in [(-734.0, 42.0 + i * 28.0 / 6, mp.Z + 0.6) for i in range(7)] + [(*mp.FOUNTAIN, mp.Z + 3.4)]:
        o = bpy.data.objects.new("Straal", w)
        o.location = (x + 0.7, y, z)
        o.visible_camera = o.visible_glossy = False
        sc.collection.objects.link(o)
    pole = bpy.data.materials.new("lampglas")
    pole.use_nodes = True
    e = pole.node_tree.nodes["Principled BSDF"].inputs
    e["Emission Color"].default_value, e["Emission Strength"].default_value = (1.0, 0.72, 0.42, 1), 14.0
    for i, (x, y) in enumerate(mp.lamps()):
        h = bpy.data.objects.get(f"MP_lamp{i}_head")
        if h:
            h.visible_shadow = False
        bs.lathe(f"Bol{i}", [(0, 0), (0.15, 0.02), (0.205, 0.3), (0, 0.31)], pole, (x, y, mp.Z + 4.39), segs=16, coll=sc.collection)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tiles", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--samples", type=int, default=128)
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--views", default=",".join(VIEWS))
    ap.add_argument("--avond", default="")
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
    mp.check()
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    for f in sorted(pathlib.Path(a.tiles).glob("*.blend")):
        with bpy.data.libraries.load(str(f)) as (src, dst):
            dst.objects = src.objects
        for o in dst.objects:
            sc.collection.objects.link(o)
    coll = bpy.data.collections.new("Museumplein")
    mp.build(coll, random.Random(26))
    sc.collection.children.link(coll)
    use_gpu(sc, "museumplein")
    sc.render.engine = "CYCLES"
    sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.sample_clamp_indirect = a.samples, True, 20.0
    sc.render.image_settings.file_format, sc.render.image_settings.color_depth = "OPEN_EXR", "32"
    sc.view_settings.view_transform = "Standard"
    st._light(sc)
    water(sc, mp.materials())
    museum(sc)
    houses(sc)
    sc.render.resolution_x, sc.render.resolution_y = (int(v) for v in a.res.split("x"))
    for suffix, names in (("", a.views), ("_avond", a.avond)):
        if suffix and names:
            evening(sc)
        for v in [v for v in names.split(",") if v]:
            st.camera(sc, v, *VIEWS[v])
            st.render(sc, v + suffix, out, np.random.default_rng(7), "AgX - Medium High Contrast", dict(view=v),
                      -1.2 if suffix else 0.0)


if __name__ == "__main__":
    main()
