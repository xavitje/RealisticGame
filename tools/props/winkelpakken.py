"""Full shelf metres of the packed goods in winkel_waren.py, wheels of cheese, wall photos and price cards, as props.
  blender -b --factory-startup -P tools/props/winkelpakken.py -- [names]     -> assets/props_ext/{vak,wand,prijs}_<name>/*.glb
Before: winkel_foto.py, winkel_etiket.py. The front is -y, the bottom centre at the origin (as winkelvakken.py)."""
import math
import pathlib
import random
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from winkel_waren import FOTOWAND, PRIJS, WAREN  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
EXT, ART = ROOT / "assets" / "props_ext", ROOT / "assets" / "props" / "winkel_art"


class Mesh:
    """Faces with uv and a material index, collected into one mesh."""
    def __init__(self):
        self.v, self.f, self.uv, self.mi, self.smooth = [], [], [], [], []

    def quad(self, pts, uvs, mi, m, smooth=False):
        k = len(self.v)
        self.v += [tuple(m @ Vector(p)) for p in pts]
        self.f.append(tuple(range(k, k + len(pts))))
        self.uv += uvs
        self.mi.append(mi)
        self.smooth.append(smooth)

    def surface(self, f, nu, nv, mi, m, uv=None):
        """f(u, v) with u to the right and v up as seen from outside; shared points, so it shades smoothly."""
        k = len(self.v)
        self.v += [tuple(m @ Vector(f(i / nu, j / nv))) for j in range(nv + 1) for i in range(nu + 1)]
        uv = uv or (lambda u, v: (u, v))
        for j in range(nv):
            for i in range(nu):
                c = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
                self.f.append(tuple(k + b * (nu + 1) + a for a, b in c))
                self.uv += [uv(a / nu, b / nv) for a, b in c]
                self.mi.append(mi)
                self.smooth.append(True)

    def object(self, name, mats):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        l = me.uv_layers.new(name="UVMap")
        l.data.foreach_set("uv", [c for p in self.uv for c in p])
        for m in mats:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", self.mi)
        me.polygons.foreach_set("use_smooth", self.smooth)
        me.update()
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)
        return o


def mat(name, rgb=(1, 1, 1), rough=0.4, img=None, metallic=0.0, emit=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = rough, metallic
    if img:
        t = m.node_tree.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(str(ART / img))
        m.node_tree.links.new(t.outputs[0], b.inputs["Base Color"])
    return m


def hexrgb(h):
    return tuple((int(h[i:i + 2], 16) / 255) ** 2.2 for i in (1, 3, 5))


def box(g, w, d, h, m):
    x, y, fu = w / 2, d / 2, w / (w + d)
    b = 0.0015                                       # the glued edges are a little round: a small bevel catches the light
    P = lambda sx, sy, z: (sx * x, sy * y, z)        # noqa: E731
    for s in (1, -1):                                # front (-y), then the back with the same print
        r = m @ Matrix.Rotation(0.0 if s == 1 else math.pi, 4, "Z")
        g.quad([(-x + b, -y, b), (x - b, -y, b), (x - b, -y, h - b), (-x + b, -y, h - b)], [(0, 0), (fu, 0), (fu, 1), (0, 1)], 0, r)
        g.quad([(x, -y + b, b), (x, y - b, b), (x, y - b, h - b), (x, -y + b, h - b)], [(fu, 0), (1, 0), (1, 1), (fu, 1)], 0, r)
        g.quad([(x - b, -y, b), (x, -y + b, b), (x, -y + b, h - b), (x - b, -y, h - b)], [(fu, 0)] * 2 + [(fu, 1)] * 2, 0, r)
        g.quad([(-x + b, -y, h - b), (x - b, -y, h - b), (x - b, -y + b, h), (-x + b, -y + b, h)], [(0, 0.99), (fu, 0.99), (fu, 1), (0, 1)], 0, r)
    g.quad([P(-1, -1, h), P(1, -1, h), P(1, 1, h), P(-1, 1, h)], [(0.02, 0.93), (fu * 0.98, 0.93), (fu * 0.98, 0.995), (0.02, 0.995)], 0, m @ Matrix.Translation((0, 0, -0.0002)))


def bag(g, w, d, h, m, rng):
    ph = [rng.uniform(0, 6.28) for _ in range(6)]
    for s in (1, -1):
        def f(u, v, s=s):
            e = max(0.0, 1 - abs(2 * v - 1) ** 5) ** 0.75 * max(0.0, 1 - abs(2 * u - 1) ** 3.2) ** 0.6     # flat at the seams
            wob = 0.05 * math.sin(9 * u + ph[0]) * math.sin(7 * v + ph[1]) + 0.035 * math.sin(23 * u + ph[2]) * abs(2 * v - 1) ** 3
            x = (u - 0.5) * w * (1 - 0.06 * math.sin(math.pi * v))
            crimp = 0.0012 * math.sin(150 * u) if min(v, 1 - v) < 0.05 else 0.0
            return s * x, -s * (d / 2 * e * (1 + wob) + 0.0004) + crimp, v * h
        g.surface(f, 26, 26, 0, m)


def lathe(g, prof, mi, m, seg=28, uv=None):
    """prof: (r, z) from bottom to top."""
    n = len(prof) - 1
    def f(u, v):
        r, z = prof[round(v * n)]
        t = u * 2 * math.pi - math.pi / 2 - 0.37 * math.pi          # the middle of the label's front (0.185 of the turn) faces -y
        return r * math.cos(t), r * math.sin(t), z
    g.surface(f, seg, n, mi, m, uv)


def bottle(g, d, h, m):
    r = d / 2
    lathe(g, [(r * 0.55, 0.004), (r * 0.86, 0.0), (r * 0.98, h * 0.03), (r, h * 0.07), (r * 0.97, h * 0.13), (r, h * 0.17), (r * 0.97, h * 0.22), (r * 0.985, h * 0.24)], 1, m)
    lathe(g, [(r * 0.985, h * 0.24), (r * 0.985, h * 0.60)], 0, m)
    lathe(g, [(r * 0.985, h * 0.60), (r, h * 0.62), (r * 0.99, h * 0.68), (r * 0.90, h * 0.76), (r * 0.70, h * 0.84), (r * 0.42, h * 0.90), (r * 0.31, h * 0.93), (r * 0.30, h * 0.945)], 1, m)
    lathe(g, [(r * 0.36, h * 0.94), (r * 0.36, h * 0.995), (r * 0.33, h), (0.0002, h)], 2, m)


def jar(g, d, h, m):
    r = d / 2
    lathe(g, [(r * 0.8, 0.003), (r * 0.94, 0.0), (r, h * 0.05), (r, h * 0.13)], 1, m)
    lathe(g, [(r, h * 0.13), (r, h * 0.75)], 0, m)
    lathe(g, [(r, h * 0.75), (r * 0.97, h * 0.80), (r * 0.87, h * 0.85), (r * 0.86, h * 0.87)], 1, m)
    lathe(g, [(r * 0.91, h * 0.86), (r * 0.91, h * 0.98), (r * 0.88, h), (r * 0.70, h * 0.992), (0.0002, h * 0.99)], 2, m)


def tub(g, d, h, m):
    r = d / 2
    lathe(g, [(r * 0.80, 0.0), (r * 0.95, h * 0.95)], 0, m)
    lathe(g, [(r * 0.97, h * 0.93), (r, h * 0.95), (r, h * 0.99), (r * 0.96, h), (r * 0.90, h * 0.985), (0.0002, h * 0.985)], 2, m)


def save(o, name):
    lo = min(v.co.z for v in o.data.vertices)
    o.data.transform(Matrix.Translation((0, 0, -lo)))
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    d = EXT / name
    d.mkdir(exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(d / f"{name}.glb"), use_selection=True, export_format="GLB", export_image_format="JPEG", export_animations=False)
    print(f"[pak] {name}: {len(o.data.polygons)} faces {(d / f'{name}.glb').stat().st_size / 1e6:.1f} MB", flush=True)


def ware(n):
    kind, (w, d, h), _, _, top, low, col, _, (nx, ny, nz) = WAREN[n]
    g, rng = Mesh(), random.Random(n)
    for iz in range(nz):
        for ix in range(nx):
            for iy in range(ny):
                if iy == 0 and iz == nz - 1 and rng.random() < 0.07:
                    continue                          # one has been bought
                x = -0.49 + 0.98 * (ix + 0.5) / nx
                y = -0.20 + d / 2 + iy * min(0.40 / ny, d * 1.05) + rng.uniform(0, 0.006)
                m = Matrix.Translation((x + rng.gauss(0, 0.002), y, iz * h)) @ Matrix.Rotation(rng.gauss(0, 0.035 if kind in ("box", "bag") else 0.22), 4, "Z")
                if kind == "box":
                    box(g, w, d, h, m)
                elif kind == "bag":
                    bag(g, w, d, h, m @ Matrix.Rotation(rng.gauss(-0.05, 0.03), 4, "X"), rng)
                else:
                    dict(bottle=bottle, jar=jar, tub=tub)[kind](g, w, h, m)
    drink = dict(cola=(0.035, 0.010, 0.004), sinas=(0.75, 0.22, 0.01), limo=(0.30, 0.48, 0.06), water=(0.55, 0.72, 0.82), appelmoes=(0.72, 0.52, 0.18),
                 jam=(0.22, 0.01, 0.02), zilveruitjes=(0.66, 0.62, 0.40)).get(n, (0.8, 0.8, 0.8))
    save(g.object(f"vak_{n}", [mat(f"L_{n}", rough=0.22 if kind == "bag" else 0.42, img=f"etiket_{n}.jpg"), mat(f"D_{n}", drink, 0.06),
                               mat(f"C_{n}", hexrgb(col) if sum(hexrgb(col)) < 2.4 else hexrgb(low), 0.35)][:1 if kind in ("box", "bag") else 3]), f"vak_{n}")


def cheese(n, rind, body):
    """Wheels in stacks of two and three with a cut one in front."""
    g, rng = Mesh(), random.Random(n)
    R, H = 0.155, 0.095
    prof = [(0.0002, 0.0)] + [(R - 0.028 * abs(2 * i / 10 - 1) ** 3, H * i / 10) for i in range(11)] + [(0.0002, H)]
    for x, y, k in ((-0.33, 0.03, 3), (0.0, 0.03, 3), (0.33, 0.03, 2)):
        for i in range(k):
            m = Matrix.Translation((x + rng.gauss(0, 0.004), y + rng.gauss(0, 0.004), i * H)) @ Matrix.Rotation(rng.uniform(0, 6), 4, "Z")
            if i < k - 1 or x == 0.0:
                lathe(g, prof, 0, m, 48)
            else:                                     # the top one is cut: three quarters of it, the inside shows
                a0, a1 = -0.9, 3.9
                m = Matrix.Translation((x, y, i * H))
                g.surface(lambda u, v: (prof[1 + round(v * 10)][0] * math.cos(a0 + (a1 - a0) * u), prof[1 + round(v * 10)][0] * math.sin(a0 + (a1 - a0) * u), H * v), 36, 10, 0, m)
                g.surface(lambda u, v: (prof[11][0] * (1 - v) * math.cos(a0 + (a1 - a0) * u), prof[11][0] * (1 - v) * math.sin(a0 + (a1 - a0) * u), H), 36, 2, 0, m)
                for t, s in ((a0, 1), (a1, -1)):
                    g.surface(lambda u, v: (prof[1 + round(v * 10)][0] * (u if s == 1 else 1 - u) * math.cos(t), prof[1 + round(v * 10)][0] * (u if s == 1 else 1 - u) * math.sin(t), H * v), 4, 10, 1, m)
    save(g.object(n, [mat(f"{n}_korst", rind, 0.32), mat(f"{n}_kaas", body, 0.5)]), n)


def trolley():
    """A shopping trolley of steel wire: basket tapering to the front, frame, child seat, four castors, red handle."""
    g = Mesh()

    def rod(p, q, r, mi=0, seg=8):
        p, q = Vector(p), Vector(q)
        m = Matrix.Translation(p) @ (q - p).to_track_quat("Z", "Y").to_matrix().to_4x4()
        h = (q - p).length
        g.surface(lambda u, v: (r * math.cos(u * 6.28318), r * math.sin(u * 6.28318), h * v), seg, 1, mi, m)
    # basket corners: y from the front (-0.45) to the handle (+0.40); z 0.52 below, 0.98 on top
    lerp = lambda a, b, t: a + (b - a) * t      # noqa: E731
    W = lambda y, z: lerp(0.17, 0.27, (y + 0.45) / 0.85) * lerp(0.88, 1.0, (z - 0.52) / 0.46)      # noqa: E731
    zb = lambda y: 0.52 + 0.06 * (0.40 - y) / 0.85      # noqa: E731
    zt = lambda y: 0.92 + 0.06 * (y + 0.45) / 0.85      # noqa: E731
    for i in range(25):
        y = -0.45 + 0.85 * i / 24
        r = 0.0022 if i % 24 else 0.005
        a, c = zb(y), zt(y)
        rod((-W(y, a), y, a), (W(y, a), y, a), r)
        for s in (-1, 1):
            rod((s * W(y, a), y, a), (s * W(y, c), y, c), r)
    for k in range(9):
        t = k / 8
        for s in (-1, 1):
            r = 0.005 if k == 8 else 0.0024
            rod((s * W(-0.45, lerp(zb(-0.45), zt(-0.45), t)), -0.45, lerp(zb(-0.45), zt(-0.45), t)), (s * W(0.40, lerp(zb(0.40), zt(0.40), t)), 0.40, lerp(zb(0.40), zt(0.40), t)), r)
        for y in (-0.45, 0.40):
            z = lerp(zb(y), zt(y), t)
            rod((-W(y, z), y, z), (W(y, z), y, z), 0.0024 if k < 8 else 0.005)
    for i in range(13):
        x = (i / 12 - 0.5) * 2
        rod((x * W(-0.45, zb(-0.45)), -0.45, zb(-0.45)), (x * W(0.40, zb(0.40)), 0.40, zb(0.40)), 0.0022)
        for y in (-0.45, 0.40):
            rod((x * W(y, zb(y)), y, zb(y)), (x * W(y, zt(y)), y, zt(y)), 0.0022)
    for s in (-1, 1):
        rod((s * 0.24, 0.40, 0.98), (s * 0.24, 0.50, 1.02), 0.010)
        rod((s * 0.24, 0.42, 0.55), (s * 0.24, 0.42, 0.99), 0.011)
        rod((s * 0.24, 0.42, 0.55), (s * 0.24, 0.36, 0.16), 0.011)
        rod((s * 0.24, 0.36, 0.16), (s * 0.17, -0.42, 0.14), 0.011)
        rod((s * 0.24, 0.42, 0.55), (s * 0.15, -0.30, 0.56), 0.009)
        for x, y in ((s * 0.24, 0.36), (s * 0.17, -0.40)):
            rod((x, y, 0.16), (x, y + 0.02, 0.07), 0.013)
            rod((x - 0.013, y + 0.025, 0.055), (x + 0.013, y + 0.025, 0.055), 0.055, 1, 24)
            for q in (-0.013, 0.013):
                g.surface(lambda u, v, x=x, y=y, q=q: (x + q, y + 0.025 + 0.055 * v * math.cos(u * 6.28318 * (1 if q < 0 else -1)), 0.055 + 0.055 * v * math.sin(u * 6.28318 * (1 if q < 0 else -1))), 24, 1, 1, Matrix.Identity(4))
    rod((-0.27, 0.50, 1.02), (0.27, 0.50, 1.02), 0.016, 2, 16)
    rod((-0.24, 0.36, 0.16), (0.24, 0.36, 0.16), 0.009)
    rod((-0.17, -0.42, 0.14), (0.17, -0.42, 0.14), 0.009)
    save(g.object("winkelwagen", [mat("wagen_staal", (0.62, 0.63, 0.65), 0.25, metallic=1.0), mat("wagen_rubber", (0.03, 0.03, 0.03), 0.6), mat("wagen_greep", (0.50, 0.02, 0.02), 0.35)]), "winkelwagen")


def panel(name, w, h, img, frame, both=False):
    g, I = Mesh(), Matrix.Identity(4)
    x, t = w / 2, 0.012
    for s in ((1, -1) if both else (1,)):
        r = I if s == 1 else Matrix.Rotation(math.pi, 4, "Z")
        g.quad([(-x, -t, 0), (x, -t, 0), (x, -t, h), (-x, -t, h)], [(0, 0), (1, 0), (1, 1), (0, 1)], 0, r)
    e = 0.02
    for lo, hi in (((-x - e, -t - 0.004, -e), (x + e, t + 0.004, 0)), ((-x - e, -t - 0.004, h), (x + e, t + 0.004, h + e)),
                   ((-x - e, -t - 0.004, 0), (-x, t + 0.004, h)), ((x, -t - 0.004, 0), (x + e, t + 0.004, h))) + ((() if both else (((-x, 0, 0), (x, t, h)),))):
        c = [(a, b, z) for z in (lo[2], hi[2]) for a, b in ((lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1]))]
        for q in ((0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7), (3, 2, 1, 0)):
            g.quad([c[i] for i in q], [(0, 0)] * 4, 1, I)
    save(g.object(name, [mat(f"{name}_foto", rough=0.35, img=img), mat(f"{name}_lijst", frame, 0.45)]), name)


if __name__ == "__main__":
    jobs = {f"vak_{n}": (lambda n=n: ware(n)) for n in WAREN}
    jobs["vak_kaas"] = lambda: cheese("vak_kaas", (0.78, 0.36, 0.03), (0.86, 0.55, 0.14))
    jobs["vak_kaas_rood"] = lambda: cheese("vak_kaas_rood", (0.42, 0.015, 0.012), (0.88, 0.62, 0.22))
    jobs |= {f"wand_{n}": (lambda n=n: panel(f"wand_{n}", 2.4, 1.2, f"wand_{n}.jpg", (0.20, 0.10, 0.045))) for n in FOTOWAND}
    jobs |= {f"prijs_{n}": (lambda n=n: panel(f"prijs_{n}", 0.45, 0.60, f"prijs_{n}.jpg", (0.03, 0.03, 0.03), True)) for n in PRIJS}
    jobs["winkelwagen"] = trolley
    for n in (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []) or jobs:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        jobs[n]()
