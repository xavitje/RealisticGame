"""The nine cars for Unreal: assets/life/cars/<car>/{body,glass,wheel_l,wheel_r}.fbx + ui_*.png + car.json (hubs, materials).
UVs are the box projection in metres, so the scans of tex/ lie on it with a tiling per material; then tools/life/import_drissi.py.
The meshes stay whole: body and wheels are Nanite, only the see-through glass is a plain mesh of its own.

  python tools/drissi/naar_ue.py [car ...]      (python with bpy, numpy, scipy)
"""
import importlib, json, pathlib, sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bpy
import numpy as np
from PIL import Image
import bl, mats, shell
from surf import join, move, rot, Mesh

OUT = HERE.parents[1] / "assets" / "life" / "cars"
CARS = ["x1", "x1r", "ottocento", "orizzonte", "ala", "anima", "terra", "ritmo", "rossa"]
GLASS = ("glas", "glas_donker")
EMPTY = "paint2"      # the game repaints every slot with "paint" in its name


def split(m, glass):
    k = np.isin(m.M, GLASS) == glass
    return Mesh(m.V, m.N, m.F[k], m.M[k])


def box_uv(o):
    """Metres along the two axes a face looks along least; the pictures (ui_*) keep their own corners."""
    me = o.data
    n = len(me.polygons)
    co, vi, nm = np.zeros(len(me.vertices) * 3), np.zeros(n * 3, np.int32), np.zeros(n * 3)
    me.vertices.foreach_get("co", co); me.loops.foreach_get("vertex_index", vi); me.polygons.foreach_get("normal", nm)
    P, ax = co.reshape(-1, 3)[vi].reshape(n, 3, 3), np.abs(nm.reshape(-1, 3)).argmax(1)
    uv = np.stack([np.where(ax[:, None] == 0, P[..., 1], P[..., 0]), np.where(ax[:, None] == 2, P[..., 1], P[..., 2])], -1)
    slots = np.zeros(n, np.int32); me.polygons.foreach_get("material_index", slots)
    ui = np.array([m.name.startswith("ui_") for m in me.materials])[slots]
    lay = me.uv_layers.get("UVMap")
    if lay:
        old = np.zeros(n * 6); lay.data.foreach_get("uv", old)
        uv[ui] = old.reshape(n, 3, 2)[ui]
    else:
        assert not ui.any()
        lay = me.uv_layers.new(name="UVMap")
    lay.data.foreach_set("uv", uv.reshape(-1))


def export(mesh, path, M):
    o = bl.add(path.stem, mesh, M)
    box_uv(o)
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True); bpy.context.view_layer.objects.active = o
    # the axes of tools/life/prep_cars.py: nose +X, left = -Y in Unreal
    bpy.ops.export_scene.fbx(filepath=str(path), use_selection=True, apply_unit_scale=True, bake_space_transform=False, object_types={"MESH"},
                             mesh_smooth_type="FACE", path_mode="STRIP", embed_textures=False, axis_forward="X", axis_up="Z")
    return len(o.data.polygons), [m.name for m in o.data.materials]


def material(m):
    """What Unreal needs of a Blender material: the plain values (still on the sockets under the links) and its scan."""
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs
    v = lambda k: round(float(b[k].default_value), 4)
    r = dict(kleur=[round(c, 4) for c in b["Base Color"].default_value[:3]], metal=v("Metallic"), rough=v("Roughness"), coat=v("Coat Weight"), gloed=v("Emission Strength"))
    if r["gloed"]:
        r["licht"] = [round(c, 4) for c in b["Emission Color"].default_value[:3]]
    if m.name in mats.TEX:
        f, size, cd, rv, bump = mats.TEX[m.name]
        r.update(map=f, tegel=size, kleurdetail=cd, ruwdetail=rv, hoogte_mm=bump)
    return r


def hull(P, half):
    """Two boxes for the physics, as collision() of autos_ombouwen.py: the lower body from 28 cm up (clear of kerbs, without the mirrors), the cabin above it."""
    lo, hi = P.min(0), P.max(0)
    mid = lo[2] + (hi[2] - lo[2]) * .6
    up = P[P[:, 2] > mid + .08]
    a, b, w = np.percentile(up, 3, axis=0), np.percentile(up, 97, axis=0), half + .13
    return [[round(float(v), 3) for v in q] for q in ((lo[0], hi[0], -w, w, max(lo[2], .28), mid), (a[0], b[0], max(a[1], -w), min(b[1], w), mid + .005, hi[2]))]


def run(car):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    C = importlib.import_module(car)
    P = shell.build(C)
    M = mats.make(**C.SPEC["kleur"])
    M["lak_cabine"] = M.pop(EMPTY); M["lak_cabine"].name = "lak_cabine"
    whole = join(*P.values())
    whole.M = np.where(whole.M == EMPTY, "lak_cabine", whole.M)
    w = C.wheels()
    d = OUT / f"dw_{car}"
    d.mkdir(parents=True, exist_ok=True)
    parts = dict(body=split(whole, False), glass=split(whole, True), wheel_l=w, wheel_r=move(w, rot("z", 180)))
    assert not np.isin(w.M, GLASS).any() and abs(w.V[:, [0, 2]].max() - C.R) < .01, "wheel: origin not in the hub"
    lean, slots = {}, set()
    for k, m in parts.items():
        lean[k], s = export(m, d / f"{k}.fbx", M)
        slots |= set(s)
    lo, hi = whole.V[np.unique(whole.F)].min(0), whole.V[np.unique(whole.F)].max(0)
    assert abs(lo[1] + hi[1]) < .05 and lo[2] > 0 and hi[2] - lo[2] < 2.2, (lo, hi)
    for f in d.glob("ui_*.png"):
        f.unlink()
    info = dict(car=f"dw_{car}", size=[round(float(x), 3) for x in hi - lo], min_z=round(float(lo[2]), 3), hubs=list(C.HUBS), half_track=C.HALF, wheel_radius=C.R, botsing=hull(whole.V[np.unique(whole.F)], C.HALF), tris=lean, materials={})
    for s in sorted(slots):
        if s in GLASS:
            info["materials"][s] = dict(doorlaat=.80 if s == "glas" else .30)
        else:
            info["materials"][s] = material(M[s])
            if s.startswith("ui_"):
                im = next(n for n in M[s].node_tree.nodes if n.type == "TEX_IMAGE").image.filepath
                pic = Image.open(bpy.path.abspath(im)).convert("RGBA")      # powers of two: only those get mipmaps
                pic.resize([min(1024, 2 ** round(np.log2(q))) for q in pic.size], Image.LANCZOS).save(d / f"{s}.png")
    (d / "car.json").write_text(json.dumps(info, indent=1))
    print(f"[drissi] {car} {info['size']} {lean} {len(slots)} slots", flush=True)


def normals():
    """tex/<map>.png holds a height in B: a normal map for a 1 m tile with 1 mm of relief per unit; Unreal scales it (hoogte_mm / tegel)."""
    for f in sorted((HERE / "tex").glob("*.png")):
        if f.stem.endswith("_n"):
            continue
        h = np.asarray(Image.open(f).convert("RGB"), float)[..., 2] / 255
        k = h.shape[0] * .001 * SCALE
        x, y = (np.roll(h, 1, 1) - np.roll(h, -1, 1)) / 2 * k, (np.roll(h, 1, 0) - np.roll(h, -1, 0)) / 2 * k
        n = np.stack([x, y, np.ones_like(h)], -1)                      # green down the image, as Unreal wants it
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        Image.fromarray(np.round((n * .5 + .5) * 255).astype("uint8")).save(f.with_name(f.stem + "_n.png"))
        print(f.stem, "steepest slope %.2f" % np.percentile(np.hypot(x, y), 99))


SCALE = 4.0      # so 8 bits are used well; import_drissi.py divides by it again

if __name__ == "__main__":
    if sys.argv[1:] == ["normals"]:
        normals()
    else:
        for c in sys.argv[1:] or CARS:
            run(c)
