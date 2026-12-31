"""31-12: the lime scan (linde_1, trunk 1.3 m thick at 1.3 m) with a street tree's trunk of about 50 cm.
Trunk and roots shrink round the trunk's own axis, branches move in with it and get thinner near the trunk, leaves follow; crown and height stay.
  blender -b --factory-startup -P tools/city/linde_dun.py -- <outdir> [samples] [klein]        klein: also the whole tree at 60 percent"""
import collections
import json
import math
import pathlib
import sys

import bmesh
import bpy
from mathutils import Vector

A = pathlib.Path("D:/RealisticGame/assets")
sys.path.insert(0, "D:/RealisticGame/tools/lookdev")
from cycles_gpu import use_gpu  # noqa: E402

ARG = sys.argv[sys.argv.index("--") + 1:]
ZET = ARG[0] == "zet"                                             # the mesh of the game itself: see tools/unreal/linde_dun_ue.py
OUT, SAMPLES = pathlib.Path(ARG[0]), int(ARG[1]) if len(ARG) > 1 and not ZET else 96
SINK = 1.2                                                        # polder2.SINK: so far the root plate goes into the ground
WANT = [(-1.5, .95), (0, .74), (.12, .66), (.3, .59), (.6, .54), (1.3, .50), (3, .46), (5, .42), (8, .35), (11, .26), (14, .14), (17, .06)]       # height above the pavement: trunk diameter (m)


def lerp(t, h):
    for (a, x), (b, y) in zip(t, t[1:]):
        if h <= b:
            return x + (y - x) * max(0, min(1, (h - a) / (b - a)))
    return t[-1][1]


def islands(o):
    w = [o.matrix_world @ v.co for v in o.data.vertices]
    key = {}
    idx = [key.setdefault(tuple(round(c, 4) for c in p), i) for i, p in enumerate(w)]
    near = collections.defaultdict(set)
    for e in o.data.edges:
        a, b = idx[e.vertices[0]], idx[e.vertices[1]]
        near[a].add(b)
        near[b].add(a)
    seen, out = set(), []
    for s in set(idx):
        if s in seen:
            continue
        todo, g = [s], []
        seen.add(s)
        while todo:
            q = todo.pop()
            g.append(q)
            for n in near[q] - seen:
                seen.add(n)
                todo.append(n)
        out.append(g)
    return w, idx, near, sorted(out, key=len, reverse=True)


def load():
    bpy.ops.import_scene.gltf(filepath=str(A / "models/sketchfab/linde_1/linde_1.glb"))
    ms = [o for o in bpy.context.selected_objects if o.type == "MESH"]
    bpy.context.view_layer.update()
    zs = [o.matrix_world @ Vector(c) for o in ms for c in o.bound_box]
    low = min(p.z for p in zs)
    for o in ms:                                                  # plain meshes, z 0 = the pavement
        m = o.matrix_world.copy()
        o.parent = None
        o.data = o.data.copy()
        o.data.transform(m)
        o.data.transform(__import__("mathutils").Matrix.Translation((0, 0, -low - SINK)))
        o.matrix_world.identity()
    bpy.context.view_layer.update()
    return next(o for o in ms if "Bark" in o.name), next(o for o in ms if "Branch" in o.name)


def section(w, edges, z):
    q = [w[a].lerp(w[b], (z - w[a].z) / (w[b].z - w[a].z)) for a, b in edges if (w[a].z <= z) != (w[b].z <= z)]
    return [(p.x, p.y) for p in q]


def wide(q):
    d = [[x * math.cos(math.pi * i / 16) + y * math.sin(math.pi * i / 16) for x, y in q] for i in range(16)]
    return sum(max(v) - min(v) for v in d) / 16


def no_stilts(bark):
    """The stilt roots go, as polder2.drop_roots does for the game's lime."""
    w, idx, _, isl = islands(bark)
    gone = {i for g in isl[1:] if min(w[i].z for i in g) < 0 for i in g}
    bm = bmesh.new()
    bm.from_mesh(bark.data)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.verts[i] for i in range(len(idx)) if idx[i] in gone], context="VERTS")
    bm.to_mesh(bark.data)
    bm.free()


def thin(bark, leaf):
    w, idx, near, isl = islands(bark)
    foot = stem = set(isl[0])
    es = [(a, b) for a in stem for b in near[a] if a < b]
    ef = [(a, b) for a in foot for b in near[a] if a < b]
    axis, size, zs = [], [], [z * .25 - 1.0 for z in range(0, 70)]
    for z in zs:
        q = section(w, es, z)
        if len(q) < 3:
            axis.append(axis[-1] if axis else (0, 0))
            size.append(size[-1] if size else 1)
            continue
        c = (sum(p[0] for p in q) / len(q), sum(p[1] for p in q) / len(q))
        axis.append(c)
        size.append(wide(section(w, ef, z)))
    soft = lambda v: [sum(v[max(0, i - 2):i + 3]) / len(v[max(0, i - 2):i + 3]) for i in range(len(v))]
    ax, ay, size = soft([a[0] for a in axis]), soft([a[1] for a in axis]), soft(size)
    T = [list(zip(zs, v)) for v in (ax, ay, size)]
    print("[linde] trunk before:", [(h, round(lerp(T[2], h), 2)) for h in (0, .3, 1.3, 3, 5, 8, 11, 14)])
    k = lambda z: min(1, lerp(WANT, z) / max(.02, lerp(T[2], z)))

    def pull(p):
        """Where a point of a branch or leaf goes: with the bark of the trunk inwards, less and less further out."""
        cx, cy, r0 = lerp(T[0], p.z), lerp(T[1], p.z), lerp(T[2], p.z) / 2
        dx, dy = p.x - cx, p.y - cy
        r = math.hypot(dx, dy)
        if r < 1e-5:
            return p.copy()
        f = max(0, min(1, (r - r0) / 2.2))
        d = (1 - k(p.z)) * min(r, r0) * (1 - f * f * (3 - 2 * f))
        return Vector((p.x - dx / r * d, p.y - dy / r * d, p.z))

    new = {}
    for i in foot:
        p, s = w[i], k(w[i].z)
        cx, cy = lerp(T[0], p.z), lerp(T[1], p.z)
        x, y = (p.x - cx) * s, (p.y - cy) * s
        th, flare = math.atan2(y, x), max(0, min(1, 1 - p.z / .7)) ** 2
        lobe = .5 * math.cos(5 * th + .7) + .3 * math.cos(3 * th - 1.1) + .2 * math.cos(8 * th + 2)
        far, even = math.hypot(x, y), lerp(WANT, p.z) / 2 * (1.02 + (.05 + .22 * flare) * lobe)
        near_foot = max(0, min(1, (3.4 - p.z) / .8))                           # the folds where the stilts sat go: a round trunk with low root ribs
        s = (far + (even - far) * near_foot) / max(far, 1e-4)
        new[i] = Vector((cx + x * s, cy + y * s, p.z))
    for g in isl:
        if g[0] in new:
            continue
        if min(w[i].z for i in g) < 2.6 and max(w[i].z for i in g) < 4.5:      # rests of the stilts: out of sight inside the trunk
            print("[linde] rest", len(g), [round(f(w[i].z for i in g), 2) for f in (min, max)])
            for i in g:
                cx, cy = lerp(T[0], w[i].z), lerp(T[1], w[i].z)
                d = math.hypot(w[i].x - cx, w[i].y - cy)
                s = min(1, .35 * lerp(WANT, w[i].z) / max(d, 1e-4))
                new[i] = Vector((cx + (w[i].x - cx) * s, cy + (w[i].y - cy) * s, w[i].z))
            continue
        gs = set(g)
        off = lambda i: math.hypot(w[i].x - lerp(T[0], w[i].z), w[i].y - lerp(T[1], w[i].z))
        first = min(g, key=off)
        base = {i for i in g if (w[i] - w[first]).length < .5}
        ring = {first} | {i for i in near[first] & base}
        done, along, last = set(), 0.0, None
        while ring:                                               # ring after ring from the trunk outwards: scale each round its own middle
            m = sum((w[i] for i in ring), Vector()) / len(ring)
            along += (m - last).length if last else 0
            last = m
            to = pull(m)
            s = max(.45, k(w[first].z)) if off(first) < 1 else .8
            s += (1 - s) * min(1, along / 4)
            for i in ring:
                new[i] = to + (w[i] - m) * s
            done |= ring
            ring = {n for i in ring for n in near[i] & gs} - done
    for v in bark.data.vertices:
        v.co = new[idx[v.index]]
    for v in leaf.data.vertices:
        v.co = pull(v.co)
    nw = [new.get(i, p) for i, p in enumerate(w)]
    print("[linde] trunk after:", [(h, round(wide(section(nw, ef, h)), 2)) for h in (0, .3, 1.3, 3, 5, 8, 11)])


def mat(name, uv):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt, d = m.node_tree, A / "textures" / name
    bsdf = nt.nodes["Principled BSDF"]
    co, mp = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (uv,) * 3
    nt.links.new(co.outputs["Object"], mp.inputs[0])
    for kind, sock in (("diff", "Base Color"), ("rough", "Roughness")):
        f = next((q for q in sorted(d.rglob("*")) if kind in q.name.lower() and q.suffix in (".jpg", ".png")), None)
        if f:
            t = nt.nodes.new("ShaderNodeTexImage")
            t.image = bpy.data.images.load(str(f))
            t.projection, t.projection_blend = "BOX", .1
            if sock == "Roughness":
                t.image.colorspace_settings.name = "Non-Color"
            nt.links.new(mp.outputs[0], t.inputs[0])
            nt.links.new(t.outputs[0], bsdf.inputs[sock])
    return m


def flat(name, rgb, rough=.8):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (*rgb, 1), rough
    return m


def box(x0, y0, z0, x1, y1, z1, m):
    bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    o = bpy.context.object
    o.scale = (x1 - x0, y1 - y0, z1 - z0)
    bpy.ops.object.transform_apply(location=True, scale=True)
    o.data.materials.append(m)


def person(x, y):
    """A plain dummy of 1.80 m, for the size only."""
    skin, coat, jeans = flat("huid", (.5, .33, .25)), flat("jas", (.05, .09, .16)), flat("broek", (.03, .035, .05))
    parts = [((0, 0, .82), (0, 0, 1.45), .17, coat), ((0, 0, 1.42), (0, 0, 1.56), .06, skin), ((0, 0, 1.68), (0, 0, 1.69), .11, skin)]
    for s in (-1, 1):
        parts += [((s * .1, 0, .88), (s * .11, 0, .08), .08, jeans), ((s * .11, -.02, .05), (s * .11, -.17, .04), .05, jeans),
                  ((s * .22, 0, 1.42), (s * .27, 0, 1.12), .055, coat), ((s * .27, 0, 1.12), (s * .26, -.05, .82), .045, coat)]
    for a, b, r, m in parts:
        a, b = Vector(a), Vector(b)
        for i in range(7):
            bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=a.lerp(b, i / 6) + Vector((x, y, 0)), segments=20, ring_count=12)
            bpy.context.object.data.materials.append(m)
            bpy.ops.object.shade_smooth()


def main():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    sc = bpy.context.scene
    sets = {}
    for kind in ["voor", "na"] + (["klein"] if "klein" in ARG else []):
        bpy.ops.object.select_all(action="DESELECT")
        bark, leaf = load()
        no_stilts(bark)
        if kind == "na":
            thin(bark, leaf)
        sets[kind] = []
        for n, y in enumerate((0, 9, 18, 27)):
            for o in (bark, leaf):
                c = o.copy()
                sc.collection.objects.link(c)
                c.location, c.rotation_euler.z = (0, y, 0), n * 1.9
                if kind == "klein":
                    c.scale = (.6,) * 3
                sets[kind].append(c)
        for o in (bark, leaf):
            bpy.data.objects.remove(o)
    brick, asph, pave = mat("brick_wall_10", .5), mat("asphalt_02", .4), mat("concrete_pavement", .5)
    white, glass = flat("wit", (.8, .8, .77), .5), flat("glas", (.02, .025, .03), .05)
    box(-40, -30, -.3, 40, 80, -.12, asph)
    box(-3.4, -30, -.2, 1.0, 80, 0, pave)
    box(1.0, -30, -.2, 1.15, 80, .005, flat("band", (.35, .34, .32)))
    box(-12, -8, 0, -3.4, 60, 9.5, brick)
    for y in range(-6, 58, 3):
        for z in (.9, 4, 7):
            box(-3.45, y, z, -3.36, y + 1.3, z + 1.9, white)
            box(-3.47, y + .08, z + .08, -3.34, y + 1.22, z + 1.82, glass)
    person(-1.0, -1.2)
    w = sc.world or bpy.data.worlds.new("w")
    sc.world, w.use_nodes = w, True
    env = w.node_tree.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(str(A / "hdri/kloofendal_overcast_puresky_2k.exr"))
    w.node_tree.links.new(env.outputs[0], w.node_tree.nodes["Background"].inputs[0])
    bpy.ops.object.light_add(type="SUN", rotation=(.8, .25, .6))
    bpy.context.object.data.energy, bpy.context.object.data.angle = 2.5, .02
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.engine = "CYCLES"
    use_gpu(sc, "linde")
    sc.cycles.samples, sc.cycles.use_denoising = SAMPLES, True
    sc.view_settings.view_transform = "AgX"
    sc.render.resolution_x, sc.render.resolution_y = 900, 1000
    OUT.mkdir(parents=True, exist_ok=True)
    for shot, eye, to, lens in (("straat", (4.2, -9.5, 1.65), (-.6, 3, 4.6), 24), ("stam", (1.9, -3.1, 1.5), (-.25, 0, 1.25), 30)):
        cam.location = eye
        cam.rotation_euler = (Vector(to) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        for kind, objs in sets.items():
            for k2, os_ in sets.items():
                for o in os_:
                    o.hide_render = k2 != kind
            sc.render.filepath = str(OUT / f"linde_{shot}_{kind}.png")
            bpy.ops.render.render(write_still=True)
            print("[linde] done", shot, kind, flush=True)


def game_mesh(src, dst):
    d = json.loads(pathlib.Path(src).read_text())
    leafy = {i for i, (slot, mi) in enumerate(d["slots"]) if "bark" not in slot.lower()}
    assert len(leafy) == 1 and len(d["slots"]) == 2, d["slots"]
    parts = []
    for want in (False, True):
        tris = [t for t, m in zip(d["tri"], d["mat"]) if (m in leafy) == want]
        ids = sorted({i for t in tris for i in t})
        at = {i: n for n, i in enumerate(ids)}
        me = bpy.data.meshes.new("leaf" if want else "bark")
        me.from_pydata([(d["pos"][i][0] / 100, -d["pos"][i][1] / 100, d["pos"][i][2] / 100 - SINK) for i in ids], [], [[at[i] for i in t] for t in tris])
        o = bpy.data.objects.new(me.name, me)
        bpy.context.scene.collection.objects.link(o)
        parts.append((o, ids))
    bpy.context.view_layer.update()
    thin(parts[0][0], parts[1][0])
    pos = [list(p) for p in d["pos"]]
    for o, ids in parts:
        for v, i in zip(o.data.vertices, ids):
            pos[i] = [v.co.x * 100, -v.co.y * 100, (v.co.z + SINK) * 100]
    ring = [p for p, i in ((v.co, i) for v, i in zip(parts[0][0].data.vertices, parts[0][1])) if .8 < p.z < 1.8 and math.hypot(p.x, p.y) < .8]
    axis = [sum(p.x for p in ring) / len(ring) * 100, -sum(p.y for p in ring) / len(ring) * 100]
    pathlib.Path(dst).write_text(json.dumps(dict(old=d["pos"], pos=pos, axis=axis)))
    print("[linde] axis (cm)", [round(v) for v in axis], "largest move (cm)", round(max(math.dist(a, b) for a, b in zip(d["pos"], pos))), "height change", max(abs(a[2] - b[2]) for a, b in zip(d["pos"], pos)))


game_mesh(*ARG[1:3]) if ZET else main()
