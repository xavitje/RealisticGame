"""The crew's plan board: a 120 x 90 cm cork board with the museum plans (A1), photos, sticky notes, push pins and string.

Images: planbord_tex.py. build() hangs it on a wall that faces -y; used by tools/buildings/basis.py --planbord.
Places on the board are in cm from the lower left corner of the cork (116 x 86). The plan's lower left corner is PLAN, so a
marker of planbord.json goes at PLAN + its "cm". The strip FREE is kept empty for the game's own notes.
"""
import math
import pathlib
import random
import sys

import bpy
from mathutils import Matrix, Vector

TEX = pathlib.Path(__file__).resolve().parents[2] / "assets" / "props" / "planbord"
W, H, FR, DEEP = 120.0, 90.0, 2.0, 1.9            # outside size, frame width, frame depth (cm)
CW, CH, CORK = W - 2 * FR, H - 2 * FR, 1.1        # cork size, its face above the wall
PLAN = (2.6, 24.6)
FREE = (62.0, 2.0, 112.0, 22.0)
RED, BLUE, YELLOW, GREEN, WHITE = (0.55, 0.012, 0.01), (0.01, 0.06, 0.42), (0.80, 0.50, 0.01), (0.01, 0.22, 0.05), (0.75, 0.74, 0.70)


GAME = None                 # --export: the folder with the images for Unreal (planbord_tex.py game())


def image_mat(name, file, rough, bump=None, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(str((GAME or TEX) / file), check_existing=True)
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = 0.12
    if bump and GAME:                          # glTF has no height, only a normal map
        h = nt.nodes.new("ShaderNodeTexImage")
        h.image = bpy.data.images.load(str(GAME / "kurk_normaal.png"), check_existing=True)
        h.image.colorspace_settings.name = "Non-Color"
        n = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(h.outputs["Color"], n.inputs["Color"])
        nt.links.new(n.outputs["Normal"], b.inputs["Normal"])
    elif bump:
        h = nt.nodes.new("ShaderNodeTexImage")
        h.image = bpy.data.images.load(str(TEX / bump), check_existing=True)
        h.image.colorspace_settings.name = "Non-Color"
        n = nt.nodes.new("ShaderNodeBump")
        n.inputs["Distance"].default_value = 0.0007
        nt.links.new(h.outputs["Color"], n.inputs["Height"])
        nt.links.new(n.outputs["Normal"], b.inputs["Normal"])
    return m


def plain_mat(name, rgb, rough, metallic=0.0, sub=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Subsurface Weight"].default_value = sub
    b.inputs["Subsurface Scale"].default_value = 0.002
    return m


def pine():
    """Lacquered pine: the grain runs along u (cm) of each frame piece."""
    if GAME:
        return image_mat("Planbord_grenen", "grenen.png", 0.42)
    m = bpy.data.materials.new("Planbord_grenen")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    uv, mp = nt.nodes.new("ShaderNodeUVMap"), nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.05, 1.6, 1.0)
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Distortion"].default_value = 1.6, 8.0, 0.5
    r = nt.nodes.new("ShaderNodeValToRGB")
    r.color_ramp.elements[0].position, r.color_ramp.elements[0].color = 0.35, (0.36, 0.19, 0.075, 1)
    r.color_ramp.elements[1].position, r.color_ramp.elements[1].color = 0.62, (0.62, 0.41, 0.20, 1)
    bu = nt.nodes.new("ShaderNodeBump")
    bu.inputs["Distance"].default_value, bu.inputs["Strength"].default_value = 0.0002, 0.5
    for a, c in ((uv.outputs[0], mp.inputs[0]), (mp.outputs[0], n.inputs[0]), (n.outputs[0], r.inputs[0]),
                 (r.outputs[0], b.inputs["Base Color"]), (n.outputs[0], bu.inputs["Height"]), (bu.outputs[0], b.inputs["Normal"])):
        nt.links.new(a, c)
    b.inputs["Roughness"].default_value = 0.42
    return m


class Board:
    """Puts meshes given in board cm (u right, v up, w off the wall) on the wall."""
    def __init__(self, coll, centre, wall_y):
        cx, cz = centre
        self.coll, self.objs = coll, []
        self.at = lambda u, v, w: Vector((cx + (u - CW / 2) / 100, wall_y - w / 100, cz + (v - CH / 2) / 100))

    def mesh(self, name, verts, faces, mat, uvs=None, smooth=True):
        me = bpy.data.meshes.new(name)
        me.from_pydata([self.at(*v) for v in verts], [], faces)
        if uvs:
            lay = me.uv_layers.new(name="UVMap")
            for lo in me.loops:
                lay.data[lo.index].uv = uvs[lo.vertex_index]
        me.materials.append(mat)
        me.shade_smooth() if smooth else me.shade_flat()
        o = bpy.data.objects.new(name, me)
        self.coll.objects.link(o)
        self.objs.append(o)
        return o

    def sheet(self, name, mat, w, h, u, v, rot, lift, n=(48, 48)):
        """A sheet of paper with centre (u, v), turned rot degrees; lift(s, t) = height above the cork in cm (s, t 0..1)."""
        c, s_ = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        vs, uv, fs = [], [], []
        for j in range(n[1] + 1):
            for i in range(n[0] + 1):
                s, t = i / n[0], j / n[1]
                x, y = (s - 0.5) * w, (t - 0.5) * h
                vs.append((u + c * x - s_ * y, v + s_ * x + c * y, CORK + lift(s, t)))
                uv.append((s, t))
        k = n[0] + 1
        for j in range(n[1]):
            for i in range(n[0]):
                a = j * k + i
                fs.append((a, a + 1, a + k + 1, a + k))
        return self.mesh(name, vs, fs, mat, uv)

    def pin(self, u, v, mat, steel, rng, base=0.05):
        """A push pin (lathe), a little askew. Returns where string is tied: round its waist."""
        tilt = Matrix.Rotation(math.radians(rng.uniform(3, 13)), 3, Vector((math.cos(a := rng.uniform(0, 6.28)), math.sin(a), 0)))

        def lathe(name, prof, m):
            seg = 28
            vs = [tilt @ Vector((r * math.cos(q * 2 * math.pi / seg), r * math.sin(q * 2 * math.pi / seg), z))
                  for r, z in prof for q in range(seg)]
            fs = [(i * seg + q, i * seg + (q + 1) % seg, (i + 1) * seg + (q + 1) % seg, (i + 1) * seg + q)
                  for i in range(len(prof) - 1) for q in range(seg)]
            self.mesh(name, [(u + p.x, v + p.y, CORK + base + p.z) for p in vs], fs, m)
        lathe("Punaise_naald", [(0.055, -0.5), (0.055, 0.32)], steel)
        lathe("Punaise", [(0.0, 0.26), (0.42, 0.27), (0.47, 0.31), (0.47, 0.37), (0.42, 0.42), (0.27, 0.47), (0.22, 0.58), (0.21, 0.85),
                          (0.24, 1.05), (0.33, 1.15), (0.40, 1.19), (0.42, 1.24), (0.40, 1.30), (0.33, 1.33), (0.0, 1.34)], mat)
        p = tilt @ Vector((0, 0, 0.7))
        return u + p.x, v + p.y, CORK + base + p.z

    def string(self, a, b, mat, sag, rng):
        """Two-ply cotton string between two pins, tied round both, with loose ends."""
        a, b = Vector(a), Vector(b)
        path = []
        ab = (b - a).normalized()
        ang = math.atan2(ab.y, ab.x)
        for i in range(60):                                     # two turns round pin a, leaving on its side
            t = ang - math.pi / 2 - (59 - i) / 59 * 4 * math.pi
            path.append(a + Vector((0.28 * math.cos(t), 0.28 * math.sin(t), -0.1 + 0.2 * i / 59)))
        for i in range(1, 160):
            t = i / 160
            p = a.lerp(b, t) + Vector((ab.y, -ab.x, 0)) * 0.28
            p.y -= sag * 4 * t * (1 - t)
            path.append(p)
        for i in range(60):
            t = ang - math.pi / 2 + i / 59 * 4 * math.pi
            path.append(b + Vector((0.28 * math.cos(t), 0.28 * math.sin(t), 0.1 - 0.2 * i / 59)))
        e = path[-1].copy()
        for i in range(1, 25):                                  # the loose end hangs down
            path.append(e + Vector((0.35 * math.sin(i / 7.0), -0.11 * i, -0.45 * min(1, i / 12))))
        fine, dist = [], 0.0
        for p, q in zip(path, path[1:]):
            k = max(1, int((q - p).length / 0.06))
            for i in range(k):
                fine.append((p.lerp(q, i / k), (q - p).normalized(), dist + (q - p).length * i / k))
            dist += (q - p).length
        cu = bpy.data.curves.new("Touw", "CURVE")
        cu.dimensions, cu.bevel_depth, cu.bevel_resolution = "3D", 0.00052, 3
        for ply in (0.0, math.pi):
            sp = cu.splines.new("POLY")
            sp.points.add(len(fine) - 1)
            for pt, (p, d, s) in zip(sp.points, fine):
                n1 = d.cross(Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))).normalized()
                n2, t = d.cross(n1), ply + s * 2 * math.pi / 0.42
                q = p + (n1 * math.cos(t) + n2 * math.sin(t)) * 0.042
                pt.co = (*self.at(*q), 1.0)
        cu.materials.append(mat)
        o = bpy.data.objects.new("Touw", cu)
        self.coll.objects.link(o)
        self.objs.append(o)


def build(coll, centre, wall_y):
    """centre = (x, z) of the board in scene metres, wall_y = the wall's face; the board looks to -y."""
    rng = random.Random(40)
    b = Board(coll, centre, wall_y)
    # cork, and a mitred frame with a rounded inner edge (profile: distance in from the outside, height off the wall)
    b.mesh("Kurk", [(0, 0, CORK), (CW, 0, CORK), (CW, CH, CORK), (0, CH, CORK)], [(0, 1, 2, 3)],
           image_mat("Planbord_kurk", "kurk.png", 0.85, "kurk_hoogte.png"), [(0, 0), (CW / 60, 0), (CW / 60, CH / 45), (0, CH / 45)])
    wood = pine()
    prof = [(0.0, 0.0), (0.0, DEEP - 0.25), (0.08, DEEP - 0.08), (0.25, DEEP), (FR - 0.45, DEEP), (FR - 0.15, DEEP - 0.12), (FR, DEEP - 0.4), (FR, 0.9)]
    corners = [(-FR, -FR, 1, 1), (CW + FR, -FR, -1, 1), (CW + FR, CH + FR, -1, -1), (-FR, CH + FR, 1, -1)]
    for s in range(4):
        (u0, v0, du0, dv0), (u1, v1, du1, dv1) = corners[s], corners[(s + 1) % 4]
        vs = [(u0 + du0 * i, v0 + dv0 * i, w) for i, w in prof] + [(u1 + du1 * i, v1 + dv1 * i, w) for i, w in prof]
        n, ln = len(prof), math.hypot(u1 - u0, v1 - v0)
        run = [0.0]
        for (i0, w0), (i1, w1) in zip(prof, prof[1:]):
            run.append(run[-1] + math.hypot(i1 - i0, w1 - w0))
        uv = [(i + 31 * s, r + 7 * s) for (i, _), r in zip(prof, run)] + [(ln - i + 31 * s, r + 7 * s) for (i, _), r in zip(prof, run)]
        o = b.mesh(f"Lijst{s}", vs, [(i, i + n, i + n + 1, i + 1) for i in range(n - 1)], wood, uv, smooth=False)
        o.data.polygons.foreach_set("use_smooth", [i not in (0, 3) for i in range(n - 1)])

    steel = plain_mat("Planbord_staal", (0.6, 0.6, 0.62), 0.25, 1.0)
    plastic = {k: plain_mat(f"Planbord_punaise_{k}", c, 0.22, 0.0, 0.1) for k, c in
               dict(rood=RED, blauw=BLUE, geel=YELLOW, groen=GREEN, wit=WHITE).items()}
    cotton = plain_mat("Planbord_touw", (0.42, 0.015, 0.012), 0.95)

    def pin(u, v, col, base=0.05):
        return b.pin(u, v, plastic[col], steel, rng, base)

    # the A1 print: folded to A4 before, so it keeps a soft zigzag; pinned at the corners and halfway the top
    def folded(s, t):
        def zig(x, n):
            f = abs((x * n) % 2 - 1)                             # 1 at the even folds, 0 at the odd ones
            return f * f * (3 - 2 * f) * 0.35 + f * 0.65
        held = min(1.0, 14 * min(math.hypot((s - a) * 1.41, t - c) for a, c in ((0.015, 0.02), (0.985, 0.02), (0.015, 0.98), (0.985, 0.98), (0.5, 0.98))))
        return 0.03 + held * (0.42 * (1 - zig(s, 4)) + 0.30 * zig(t, 2) + 0.05 * math.sin(5 * s + 3 * t) ** 2)
    pw, ph = 84.1, 59.4
    b.sheet("Plattegrond", image_mat("Planbord_plattegrond", "plattegrond.png", 0.75), pw, ph, PLAN[0] + pw / 2, PLAN[1] + ph / 2, 0.0, folded, (168, 120))
    for du, dv, c in ((1.2, 1.1, "wit"), (pw - 1.2, 1.1, "rood"), (1.3, ph - 1.2, "blauw"), (pw - 1.2, ph - 1.1, "wit"), (pw / 2, ph - 0.7, "geel")):
        pin(PLAN[0] + du, PLAN[1] + dv, c)

    # photo prints: pinned at the top, the lower edge curls off the board
    def curl(amount, base=0.05, side=0.0):
        return lambda s, t: base + amount * (1 - t) ** 2 * (1 + side * (s - 0.5)) + 0.12 * (2 * s - 1) ** 2
    pins = {}
    for k, u, v, rot, w, h, am, base, col in (
            ("ingang", 13.0, 12.6, -2.5, 15, 10, 0.9, 0.05, "rood"), ("gracht", 28.6, 11.4, 3.0, 15, 10, 0.7, 0.18, "blauw"),
            ("laadperron", 101.6, 78.2, -1.5, 15, 10, 0.8, 0.05, "rood"), ("dienstdeur", 102.8, 66.6, 2.5, 15, 10, 1.0, 0.05, "groen"),
            ("bewaker1", 95.2, 52.4, 2.0, 10, 13, 0.9, 0.05, "wit"), ("bewaker2", 107.0, 51.0, -3.5, 10, 13, 1.2, 0.05, "geel")):
        b.sheet(f"Foto_{k}", image_mat(f"Planbord_foto_{k}", f"foto_{k}.png", 0.28, coat=0.5), w, h, u, v, rot, curl(am, base, rng.uniform(-0.8, 0.8)))
        r = math.radians(rot)
        pins[k] = pin(u - math.sin(r) * (h / 2 - 0.7), v + math.cos(r) * (h / 2 - 0.7), col, base)

    # sticky notes: glued along the top, the rest stands off; one sits on the print
    for k, u, v, rot, base in (("kroon", PLAN[0] + 78.0, PLAN[1] + 31.5, -3.0, 0.75), ("auto", 42.6, 13.2, 4.0, 0.03), ("dicht", 51.8, 12.0, -3.5, 0.03),
                               ("bewaker", 97.2, 37.4, -2.5, 0.03), ("camera", 107.4, 36.4, 5.0, 0.03)):
        b.sheet(f"Geeltje_{k}", image_mat(f"Planbord_geeltje_{k}", f"geeltje_{k}.png", 0.8), 7.6, 7.6, u, v, rot,
                lambda s, t, q=rng.uniform(-0.5, 0.5), g=base: g + 1.1 * max(0.0, 0.8 - t) ** 1.8 * (1 + q * (2 * s - 1)))

    # string from a photo to its place on the plan (museum-local metres / 2 = cm: planbord_tex.py ORG["bg"])
    spot = [pin(PLAN[0] + 2.6 + x / 2, PLAN[1] + 4.6 + y / 2, "rood", 0.5) for x, y in ((32.0, -2.0), (32.0, 101.5))]
    b.string(pins["ingang"], spot[0], cotton, 0.25, rng)
    b.string(pins["laadperron"], spot[1], cotton, 0.9, rng)
    for i, c in enumerate(("rood", "blauw", "geel", "groen", "wit", "rood", "blauw")):       # spare pins, for the game's markers
        pin(112.6 - (i % 2) * 2.0 + rng.uniform(-0.4, 0.4), 4.0 + i * 1.9, c)
    return b.objs


def export():
    """glb files for Unreal in unreal/export/planbord/props: the board (origin in the middle of the cork, on the wall), a
    push pin, 1 cm of string and the game's sticky notes (planbord_tex.py game()). tools/unreal/wereld_planbord.py."""
    global GAME
    out = pathlib.Path(__file__).resolve().parents[2] / "unreal" / "export" / "planbord"
    GAME = out / "tex"
    (out / "props").mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    coll = bpy.context.scene.collection

    def save(name, objs):
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.object.convert(target="MESH")                # the string is a curve
        for o in bpy.context.selected_objects:
            for uv in o.data.uv_layers:
                if name == "planbord" and o.name.startswith("Lijst"):      # frame uv is in cm: 1 m of grain, 25 cm across
                    for d in uv.data:
                        d.uv = (d.uv[0] / 100, d.uv[1] / 25)
        if len(objs) > 1:
            bpy.ops.object.join()
        o = bpy.context.view_layer.objects.active
        o.name = o.data.name = name
        bpy.ops.export_scene.gltf(filepath=str(out / "props" / f"{name}.glb"), export_format="GLB", use_selection=True)
        print(f"[planbord] {name}: {len(o.data.polygons)} faces, {len(o.data.materials)} materials, {[round(v, 3) for v in o.dimensions]}", flush=True)
        bpy.data.objects.remove(o)

    save("planbord", build(coll, (0.0, 0.0), 0.0))
    b = Board(coll, (0.0, 0.0), 0.0)
    mid = (CW / 2, CH / 2)
    b.pin(*mid, plain_mat("Planbord_spel_punaise", RED, 0.22), plain_mat("Planbord_spel_naald", (0.6, 0.6, 0.62), 0.25, 1.0), random.Random(5), base=-CORK)
    save("planbord_punaise", b.objs)
    b.objs = []
    n, r = 8, 0.06
    vs = [(mid[0] + x, mid[1] + r * math.cos(a * 2 * math.pi / n), r * math.sin(a * 2 * math.pi / n)) for x in (0.0, 1.0) for a in range(n)]
    b.mesh("Touw", vs, [(a, (a + 1) % n, (a + 1) % n + n, a + n) for a in range(n)], plain_mat("Planbord_spel_touw", (0.012, 0.05, 0.30), 0.95))
    save("planbord_touw", b.objs)
    for f in sorted(GAME.glob("spel_*.png")):
        b.objs = []
        b.sheet(f.stem, image_mat(f"Planbord_{f.stem}", f.name, 0.8), 4.0, 4.0, *mid, 0.0,
                lambda s, t: -CORK + 0.03 + 0.6 * max(0.0, 0.8 - t) ** 1.8, n=(12, 12))
        save(f"planbord_{f.stem}", b.objs)


if __name__ == "__main__" and "--export" in sys.argv:
    export()
