"""Review renders of Snelweg A (stadsaudit 09-12) before anything goes to Unreal: the first 700 m from Knooppunt
Havenstad into the polder, built as polder_full.build_roads builds it (asphalt, verges, snelweg.dress), with the
road-side ditches and pasture either side.

Run: blender -b --factory-startup -P tools/district/snelweg_review.py -- [--samples 96] [--res 1920x1080] [--views ...]
Writes renders/stad/audit2/snelweg/<view>.jpg.
"""
import argparse
import pathlib
import random
import sys

import bpy  # noqa: F401,I001
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "district"))
import snelweg as sw  # noqa: E402  (puts tools/city on sys.path)
import polder_full as pf  # noqa: E402
import polder2 as p2  # noqa: E402
from polder2 import st, HALF  # noqa: E402

OUT = ROOT / "renders" / "stad" / "audit2" / "snelweg"
LEN = 720.0
Z = 0.5


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=96)
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--views", default="rijden,berm,portaal")
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    return ap.parse_args(argv)


def offset_line(path, off, s0, s1, step=4.0):
    return [sw.P(path, s, off, 0)[:2] for s in path.stations(s0, s1, step)]


def build(sc):
    coll = sc.collection
    m = pf.materials()
    full = sw.Path(sw.snelweg_line())
    line = offset_line(full, 0.0, 0.0, LEN, 2.0)
    out = {k: [] for k in ("asphalt", "verges", "banks", "water", "ditch_lines")}
    # the road as polder_full.build_roads sweeps it (its add_corridor bookkeeping needs the whole polder world)
    pf.sweep("RV_weg", line, [(-11.0, Z), (11.0, Z)], m["zoab"], coll, 25.0)
    for s in (-1, 1):
        pr = [(s * 11.0, Z), (s * 11.5, Z - 0.03), (s * 17.0, 0.0)]
        pf.sweep(f"RV_berm{s}", line, pr if s > 0 else pr[::-1], m["berm"], coll, 4.0)
    sw.dress(line, Z, coll)
    path = sw.Path(line)
    c = 17.0 + HALF                                            # ditch centre: verge foot + half its width
    for side in (-1, 1):
        dl = offset_line(path, side * c, 0.0, LEN)
        pf.ditch_run(f"RV_sloot{side}", dl, [1.0] * len(dl), 4.0, coll, m, out)
        lo, hi = (c + HALF, 400.0) if side > 0 else (-400.0, -c - HALF)
        pf.sweep(f"RV_wei{side}", line, [(lo, 0.0), (hi, 0.0)], m["wei"], coll, 8.0)
        lo, hi = (400.0, 3000.0) if side > 0 else (-3000.0, -400.0)
        pf.sweep(f"RV_ver{side}", line, [(lo, 0.0), (hi, 0.0)], m["ver"], coll, 20.0)
    # windbreaks of Italian poplars on field edges (as the polder): one across the fields, one along a far ditch
    rng = random.Random(11)
    rows = [[sw.P(path, 250.0, o, 0) for o in range(32, 260, 7)], [sw.P(path, 470.0, -o, 0) for o in range(32, 200, 7)],
            [sw.P(path, s_, -165.0, 0) for s_ in range(0, 720, 8)], [sw.P(path, s_, 240.0, 0) for s_ in range(300, 720, 8)]]
    for k, row in enumerate(rows):
        for j, p in enumerate(row):
            if rng.random() < 0.08:                     # a gap where one has gone
                continue
            p2.tree("italiaanse_populier", f"RV_pop{k}_{j}", p, rng, coll, rng.uniform(19.0, 24.0))
    return path


def blade_material():
    """Grass v2 blades (gras_zode.py vertex colours: R height, G per blade, B dry) for Cycles."""
    m = bpy.data.materials.new("RV_grasblad")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    col = nt.nodes.new("ShaderNodeVertexColor")
    col.layer_name = "Col"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(col.outputs["Color"], sep.inputs[0])
    hue = nt.nodes.new("ShaderNodeMix")
    hue.data_type = "RGBA"
    hue.inputs[6].default_value, hue.inputs[7].default_value = (0.10, 0.20, 0.035, 1), (0.20, 0.30, 0.06, 1)
    nt.links.new(sep.outputs[1], hue.inputs[0])
    dry = nt.nodes.new("ShaderNodeMix")
    dry.data_type = "RGBA"
    dry.inputs[7].default_value = (0.42, 0.37, 0.18, 1)
    nt.links.new(hue.outputs[2], dry.inputs[6])
    nt.links.new(sep.outputs[2], dry.inputs[0])
    ao = nt.nodes.new("ShaderNodeMix")                      # darker at the base of the sward
    ao.data_type = "RGBA"
    ao.inputs[6].default_value = (0.03, 0.05, 0.015, 1)
    nt.links.new(dry.outputs[2], ao.inputs[7])
    nt.links.new(sep.outputs[0], ao.inputs[0])
    nt.links.new(ao.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.55
    return m


def blades(coll, path, cams, rng):
    """The approved grass v2 tussock patches (kind weide, as on the polder verges) within 40 m of each camera, on the
    verges and the pasture, not on the road, the ditch or under the guardrail posts."""
    src = (ROOT / "tools" / "city" / "gras_zode.py").read_text(encoding="utf-8").rsplit("main()", 1)[0]
    ns = {"__file__": str(ROOT / "tools" / "city" / "gras_zode.py")}
    exec(compile(src, "gras_zode.py", "exec"), ns)
    mat = blade_material()
    c = 17.0 + HALF
    pts = [[], [], []]
    for loc, _tgt, _f in cams:
        lx, ly = loc[0], loc[1]
        for s in range(0, int(path.L), 2):
            p, _n, _t = path.at(float(s))
            if (p[0] - lx) ** 2 + (p[1] - ly) ** 2 > 60.0 ** 2:
                continue
            for _ in range(1300):
                ss, off = s + rng.uniform(0, 2.0), rng.uniform(-60.0, 60.0)
                a = abs(off)
                if a < 11.6 or abs(a - c) < HALF + 0.2:
                    continue
                q = sw.P(path, ss, off, 0)
                if (q[0] - lx) ** 2 + (q[1] - ly) ** 2 > 40.0 ** 2:
                    continue
                z = Z - 0.03 - (a - 11.5) / 5.5 * (Z - 0.03) if a < 17.0 else 0.0
                pts[rng.randrange(3)].append((q[0], q[1], z))
    for v in range(3):
        o, _ = ns["patch"]("weide", v)
        o.data.materials.append(mat)
        for c_ in o.users_collection:
            c_.objects.unlink(o)
        coll.objects.link(o)
        me = bpy.data.meshes.new(f"RV_grasp{v}")
        me.from_pydata(pts[v], [], [])
        holder = bpy.data.objects.new(f"RV_gras{v}", me)
        coll.objects.link(holder)
        holder.instance_type = "VERTS"
        o.parent = holder
    print(f"[review] grass patches: {sum(len(p) for p in pts)}", flush=True)


def views(path):
    def P(s, off, z):
        return sw.P(path, s, off, Z + z)
    return dict(
        # driver on the inbound carriageway (lane 2), towards the city: the ANWB portal, the matrix portal behind it
        rijden=(P(500.0, 6.75, 1.25), P(300.0, 4.5, 4.2), 40),
        # on the outbound hard shoulder by the guardrail: posts, spacers, reflector, the 31,2 hectometre plate
        berm=(P(212.0, -10.1, 0.75), P(190.0, -11.5, 0.5), 28),
        # from the pasture beside the road: the portal over both carriageways, the ditch, the verges
        portaal=(P(368.0, -31.0, 2.2), P(328.0, 0.0, 5.5), 24),
    )


def main():
    a = parse()
    OUT.mkdir(parents=True, exist_ok=True)
    sc = st.setup(a)
    path = build(sc)
    rx, ry = (int(v) for v in a.res.split("x"))
    sc.render.resolution_x, sc.render.resolution_y = rx, ry
    vs = views(path)
    blades(sc.collection, path, [vs[v] for v in a.views.split(",")], random.Random(3))
    for v in a.views.split(","):
        loc, tgt, f = vs[v]
        st.camera(sc, v, loc, tgt, f)
        st.render(sc, v, OUT, np.random.default_rng(7), a.look, dict(view=v))


if __name__ == "__main__":
    random.seed(5)
    main()
