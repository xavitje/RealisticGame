"""Keuring of a city tile's geometry before it goes to Unreal (Rafi 03-12: stop at once when a tile is off).

Flags, per mesh: vertices far outside the tile, stray geometry at the origin, and spikes (one edge rising or falling
more than SPIKE_DZ metres, or anything above MAX_Z / below MIN_Z). One bad vertex stretches the Nanite bounds of the
whole tile mesh: that gave the dark block, the shards and the sawtooth row in the binnenstad (03-12).

In build_tile.py:  problems = tile_guard.check(key, bounds, realized)  -> the build stops when the list is not empty.
Standalone, on exported tiles (PC):
  blender -b --factory-startup -P tools/district/tile_guard.py -- EXPORT_DIR [district|tile keys ...]
  reads tile_<k>.fbx / _props / _float / _riet .fbx and assets/street/stad2/tiles.json, prints one line per problem and
  writes EXPORT_DIR/guard_report.json (not tile_*.json: build_district and others read every tile_*.json as a tile).
"""
import json
import pathlib
import sys

import numpy as np

OUTSIDE = 50.0     # m a building, bridge or tram piece (<= 90 m, built in the tile of its midpoint) may reach past its cell
ORIGIN = 3.0       # m: geometry this close to 0,0 in a tile that is nowhere near it was left unplaced
SPIKE_DZ = 30.0    # m: no edge of a house, quay or prop rises this much (the gevel spikes were ~35 m)
MAX_Z, MIN_Z = 45.0, -20.0


def _arrays(me, mw):
    n = len(me.vertices)
    co = np.empty(n * 3, dtype=np.float64)
    me.vertices.foreach_get("co", co)
    co = co.reshape(n, 3) @ np.array(mw)[:3, :3].T + np.array(mw)[:3, 3]
    ed = np.empty(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get("vertices", ed)
    return co, ed.reshape(-1, 2)


def check_mesh(name, co, ed, bounds):
    x0, y0, x1, y1 = bounds
    out = []
    far = (co[:, 0] < x0 - OUTSIDE) | (co[:, 0] > x1 + OUTSIDE) | (co[:, 1] < y0 - OUTSIDE) | (co[:, 1] > y1 + OUTSIDE)
    if far.any():
        p = co[far][0]
        out.append(f"{name}: {int(far.sum())} vertices > {OUTSIDE:.0f} m outside the tile, e.g. ({p[0]:.1f}, {p[1]:.1f}, {p[2]:.1f})")
    near_tile = x0 - 50 < 0 < x1 + 50 and y0 - 50 < 0 < y1 + 50
    at0 = (np.abs(co[:, 0]) < ORIGIN) & (np.abs(co[:, 1]) < ORIGIN)
    if at0.any() and not near_tile:
        out.append(f"{name}: {int(at0.sum())} vertices at the origin (unplaced geometry)")
    hz = (co[:, 2] > MAX_Z) | (co[:, 2] < MIN_Z)
    if hz.any():
        p = co[hz][np.argmax(np.abs(co[hz][:, 2]))]
        out.append(f"{name}: {int(hz.sum())} vertices beyond z {MIN_Z:.0f}..{MAX_Z:.0f}, e.g. ({p[0]:.1f}, {p[1]:.1f}, {p[2]:.1f})")
    if len(ed):
        dz = np.abs(co[ed[:, 0], 2] - co[ed[:, 1], 2])
        sp = dz > SPIKE_DZ
        if sp.any():
            a, b = co[ed[sp][np.argmax(dz[sp])]]
            out.append(f"{name}: {int(sp.sum())} spike edges (> {SPIKE_DZ:.0f} m), e.g. ({a[0]:.1f}, {a[1]:.1f}, {a[2]:.1f})"
                       f" -> ({b[0]:.1f}, {b[1]:.1f}, {b[2]:.1f})")
    return out


def check(key, bounds, realized):
    """realized: {group: [(mesh, matrix)]} from export_ue.realize_all (meshes not yet transformed)."""
    out = []
    for g, items in realized.items():
        for me, mw in items:
            co, ed = _arrays(me, mw)
            out += [f"{key} {g} {p}" for p in check_mesh(me.name, co, ed, bounds)]
    return out


def self_test():
    sq = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], float) + [500, 500, 0]
    ed = np.array([[0, 1], [1, 2], [2, 3], [3, 0]])
    assert not check_mesh("ok", sq, ed, (450, 450, 550, 550))
    bad = np.vstack([sq, [[0, 0, 0], [500, 500, 40]]])
    msgs = check_mesh("bad", bad, np.vstack([ed, [[0, 5]]]), (450, 450, 550, 550))
    assert any("outside" in m for m in msgs) and any("origin" in m for m in msgs) and any("spike" in m for m in msgs), msgs


def main(argv):
    import bpy
    root = pathlib.Path(__file__).resolve().parents[2]
    exp = pathlib.Path(argv[0])
    tiles = json.loads((root / "assets" / "street" / "stad2" / "tiles.json").read_text(encoding="utf-8"))
    dist = json.loads((root / "assets" / "street" / "stad2" / "districts.json").read_text(encoding="utf-8"))
    keys = []
    for a in argv[1:] or sorted(tiles):
        keys += dist[a] if a in dist else [a]
    report = {}
    for k in keys:
        for f in sorted(exp.glob(f"tile_{k}.fbx")) + sorted(exp.glob(f"tile_{k}_*.fbx")):
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.ops.import_scene.fbx(filepath=str(f))
            for o in bpy.data.objects:
                if o.type == "MESH":
                    co, ed = _arrays(o.data, o.matrix_world)
                    for p in check_mesh(f.stem, co, ed, tiles[k]["bounds"]):
                        print("[guard]", p, flush=True)
                        report.setdefault(k, []).append(p)
    (exp / "guard_report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(f"[guard] {len(keys)} tiles, {len(report)} with problems: {sorted(report)}", flush=True)


if __name__ == "__main__":
    self_test()
    if "--" in sys.argv:
        main(sys.argv[sys.argv.index("--") + 1:])
