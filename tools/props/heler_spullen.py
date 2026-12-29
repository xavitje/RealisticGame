"""The gear the fence sells, made ready in Blender to judge before anything goes to Unreal (Rafi's OK first): the sports
bag in black and bigger than the loot bag, the ski mask in black without its brand tag and fitted to a MetaHuman head, the
lockpick case and the bolt cutters. Sources and makers: assets/props_ext/LICENTIES.md.

The mask is fitted per head: scaled and shifted to lie as close as it can, then every vertex that ends up closer than
GAP to the skin is pushed out, and that push is spread over its neighbours so the knit stays smooth.

Needs unreal/export/mensen (tools/people/export_people_blender.py).
Run: blender -b --factory-startup -P tools/props/heler_spullen.py -- <out dir> [shots,comma] [name] [samples]
     name: a guard (Bram) or a whole set (Pieter_Heist); shot "export": the models for tools/unreal/import_heler.py
"""
import json
import math
import pathlib
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "people"), str(ROOT / "tools" / "lookdev")]
import make_police_uniform as P  # noqa: E402
from cycles_gpu import use_gpu  # noqa: E402

EXT = ROOT / "assets" / "props_ext"
LOOT = pathlib.Path("D:/RealisticGame/assets/props/loot_bag.glb")
A = sys.argv[sys.argv.index("--") + 1:]
DIR = pathlib.Path(A[0])
SHOTS = A[1].split(",") if len(A) > 1 and A[1] else ["tassen", "rug", "muts", "lockpick", "schaar"]
NAME = A[2] if len(A) > 2 else "Bram"
SAMPLES = int(A[3]) if len(A) > 3 else 128
GAP = 0.0035                    # knit to skin
BAG = 1.0                       # 0.63 m long, as the loot bag (Rafi 20-12: 0.79 was too big for his back)


def glb(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    bpy.context.view_layer.update()
    new = [o for o in bpy.data.objects if o not in before]
    for o in [o for o in new if o.type == "MESH"]:
        w = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = w
    obs = [o for o in new if o.type == "MESH"]
    for o in new:
        if o.type != "MESH":
            bpy.data.objects.remove(o)
    return obs


def one(obs, name):
    """All parts as one mesh in world space."""
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    if len(obs) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.data.transform(o.matrix_world)
    o.matrix_world = Matrix()
    o.name = name
    return o


def recolour(o, fn, out, bump=0.0, scale=900, rough=None):
    """The base colour texture through fn (sRGB 0-1, per pixel), written next to the model and used."""
    nt = o.data.materials[0].node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    n = b.inputs["Base Color"].links[0].from_node
    while n.type != "TEX_IMAGE":
        n = next(i for i in n.inputs if i.is_linked).links[0].from_node
    im = n.image
    w, h = im.size
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    a = a.reshape(-1, 4)
    a[:, :3] = fn(a[:, :3].mean(1))[:, None]
    new = bpy.data.images.new(out.stem, w, h)
    new.pixels.foreach_set(a.ravel())
    new.filepath_raw, new.file_format = str(out), "PNG"
    new.save()
    n.image = new
    if rough is not None:
        for li in list(b.inputs["Roughness"].links):
            nt.links.remove(li)
        b.inputs["Roughness"].default_value = rough
    if bump:
        tc, no, bu = (nt.nodes.new(x) for x in ("ShaderNodeTexCoord", "ShaderNodeTexNoise", "ShaderNodeBump"))
        no.inputs["Scale"].default_value = scale
        bu.inputs["Strength"].default_value, bu.inputs["Distance"].default_value = bump, 0.0004
        nt.links.new(tc.outputs["Object"], no.inputs["Vector"])
        nt.links.new(no.outputs[0], bu.inputs["Height"])
        if b.inputs["Normal"].links:
            nt.links.new(b.inputs["Normal"].links[0].from_socket, bu.inputs["Normal"])
        nt.links.new(bu.outputs[0], b.inputs["Normal"])


def sports_bag():
    o = one(glb(EXT / "sporttas" / "sports_bag.glb"), "sporttas")
    # the white cloth to charcoal, the straps and piping to black: they stay apart
    recolour(o, lambda v: np.where(v > 0.5, 0.17 * v / 0.82, v * 0.42), EXT / "sporttas" / "sporttas_zwart_BC.png", bump=0.0 if "export" in SHOTS else 0.5, rough=0.82)
    o.data.transform(Matrix.Scale(BAG, 4))
    return o


def man(name):
    n = name if "_" in name else f"{name}_Bewaker"
    tx, ged = P.SRC / n / "textures", P.SRC / "gedeeld" / "textures"
    parts = {}
    for k in P.DATA["people"][n]:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=str(P.SRC / n / f"{k}.fbx"))
        o = next(x for x in bpy.data.objects if x not in before and x.type == "MESH")
        o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
        parts["shirt" if n.endswith("_Heist") and k.endswith("Outfits") else "boots" if k.endswith("Outfits") else "trousers" if k.endswith("_2") else "shirt" if k.endswith("_3") else "face" if "Face" in k else "body"] = o
    bpy.context.view_layer.update()
    face = parts["face"]
    for k, m in dict(shirt=P.material("c_shirt", (38, 40, 44), rough=0.8, bump=0.35),
                     trousers=P.material("c_trousers", (30, 31, 34), nrm=ged / "btm_cargopants_nrm_N.png", rough=0.8, bump=0.3),
                     boots=P.material("c_boots", (14, 14, 15), nrm=ged / "shs_boots_N.png", rough=0.42)).items():
        if k not in parts:
            continue                                            # a player's set is one mesh
        parts[k].data.materials.clear()
        parts[k].data.materials.append(m)
    skin = P.material("skin", tex=next(p for p in (tx / f"T_Head_LOD{k}_BC_VT.png" for k in (3, 1)) if p.exists()),
                      nrm=tx / "T_Head_LOD1_N_VT.png", rough=0.48, sss=0.12)
    parts["body"].data.materials[0] = P.material("hands", tex=tx / "T_Body_BC_VT.png", nrm=tx / "T_Body_N_VT.png", rough=0.5, sss=0.12)
    for lo in parts["body"].data.uv_layers[0].data:            # UDIM 1002
        lo.uv.x -= 1.0
    if n.endswith("_Heist"):                                    # the set has its own hands, as in the game: no second pair
        parts.pop("body").hide_render = True
    hide = bpy.data.materials.new("hide")
    hide.use_nodes = True
    t = hide.node_tree.nodes.new("ShaderNodeBsdfTransparent")
    hide.node_tree.links.new(t.outputs[0], hide.node_tree.nodes["Material Output"].inputs[0])
    for i, m in enumerate([skin, P.material("teeth", tex=tx / "T_Teeth_BC.png", rough=0.2), hide, P.eye(name, n, "L"), P.eye(name, n, "R"), hide, hide, hide, hide]):
        face.data.materials[i] = m
    P.hair(face, skin)
    collar = world(parts["shirt"])[:, 2].max()
    P.cut(face, lambda c: c.z < collar - 0.04 and c.y > -0.02)     # the bare neck pokes through the cloth at the back
    return parts


def world(o):
    v = np.empty(len(o.data.vertices) * 3, np.float32)
    o.data.vertices.foreach_get("co", v)
    m = np.array(o.matrix_world)
    return v.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]


def depth(bvh, V):
    """Signed distance to the skin (negative: inside) and the direction out of it."""
    d, n = np.empty(len(V)), np.empty((len(V), 3))
    for i, v in enumerate(V):
        at, nor, _, dist = bvh.find_nearest(Vector(v))
        to = Vector(v) - at
        s = 1 if to.dot(nor) >= 0 else -1
        d[i] = s * dist
        n[i] = nor if dist < 1e-4 else to * (s / dist)
    return d, n


def over(bvh, V, ec):
    """How far each point must still move out, and which way, to lie over the OUTSIDE of the skin. Seen from the head's
    middle: the nearest skin alone is wrong at the mouth and behind the ears, where a point can sit in the hollow."""
    c = np.tile((0.0, ec[1] + 0.09, ec[2]), (len(V), 1))
    c[:, 2] = np.minimum(V[:, 2], ec[2])
    n = V - c
    rad = np.linalg.norm(n, axis=1)
    n /= rad[:, None]
    out = np.zeros(len(V))
    for i in np.flatnonzero(V[:, 2] > ec[2] - 0.13):              # lower down the neck and shoulders are in the way
        hit = bvh.ray_cast(Vector(c[i] + n[i] * 0.4), Vector(-n[i]), 0.4)
        if hit[0]:
            out[i] = max(0.0, 0.4 - hit[3] + GAP + 0.001 - rad[i])
    return out, n


def bare(o, H, polys, ec):
    """Skin the mask should cover but does not: nothing of the mask outside it, and not in the eye opening."""
    m = BVHTree.FromPolygons([Vector(v) for v in world(o)], [list(p.vertices) for p in o.data.polygons])
    c = np.array((0.0, ec[1] + 0.09, ec[2]))
    n = 0
    for i in sorted({v for f in polys for v in f}):
        v = H[i]
        if v[2] < ec[2] - 0.12 or (v[1] < ec[1] + 0.035 and abs(v[2] - ec[2]) < 0.035):
            continue
        d = Vector(v - (c[0], c[1], min(v[2], c[2]))).normalized()
        n += m.ray_cast(Vector(v), d, 0.1)[0] is None
    return n


def mask(face):
    obs = glb(EXT / "bivakmuts" / "knitted_ski_mask.glb")
    dummy = next(o for o in obs if o.name.startswith("Body"))
    o = one([x for x in obs if x is not dummy], "bivakmuts")
    bpy.data.objects.remove(dummy)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    uv = bm.loops.layers.uv[0]
    tag = [f for f in bm.faces if all(0.66 < lo[uv].uv.x < 0.83 and 0.345 < lo[uv].uv.y < 0.47 for lo in f.loops)]
    # whole islands only: the knit round it uses the neighbouring texture
    isl = set()
    for f in tag:
        if f in isl:
            continue
        todo, seen = [f], {f}
        while todo:
            for e in todo.pop().edges:
                for g in e.link_faces:
                    if g not in seen:
                        seen.add(g)
                        todo.append(g)
        if len(seen) < 3000:
            isl |= seen
    print("MUTS merkje", len(isl), "vlakken weg van", len(bm.faces))
    assert isl, "brand tag not found"
    bmesh.ops.delete(bm, geom=list(isl), context="FACES")
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.to_mesh(o.data)
    bm.free()
    recolour(o, lambda v: np.clip(v * 0.27, 0, 1), EXT / "bivakmuts" / "bivakmuts_zwart_BC.png", rough=0.95)

    H = world(face)
    polys = [list(p.vertices) for p in face.data.polygons if p.material_index == 0]
    bvh = BVHTree.FromPolygons([Vector(v) for v in H], polys)
    eyes = np.array([H[v] for p in face.data.polygons if p.material_index in (3, 4) for v in p.vertices])
    ec = eyes.mean(0)
    V = world(o)
    top = V[:, 2].max()
    some = np.random.default_rng(1).choice(len(V), 1500, replace=False)
    some = some[V[some, 2] > -0.07]
    EYE = 0.012                                     # middle of the opening in the model

    def put(s, y, z, X=V):
        return (X - (0, 0, EYE)) * s + (ec[0], y, ec[2] + z)

    best = None
    for s in np.arange(0.86, 1.13, 0.02):
        for y in np.arange(ec[1] + 0.05, ec[1] + 0.13, 0.005):
            for z in (-0.003, 0.0, 0.003):
                d, _ = depth(bvh, put(s, y, z, V[some]))
                c = np.where(d < GAP, 3 * (GAP - d), d - GAP)
                c = (c ** 2).mean()
                if best is None or c < best[0]:
                    best = (c, s, y, z)
    _, s, y, z = best
    W = put(s, y, z)
    E = np.array([e.vertices[:] for e in o.data.edges])
    deg = np.bincount(E.ravel(), minlength=len(W))[:, None]
    d0, _ = depth(bvh, W)
    for _ in range(10):
        d, n = depth(bvh, W)
        push = np.maximum(0, GAP - d)[:, None] * n
        far, way = over(bvh, W, ec)
        push = np.where((far > np.linalg.norm(push, axis=1))[:, None], far[:, None] * way, push)
        if np.abs(push).max() < 2e-4:
            break
        D = push.copy()
        for _ in range(25):
            avg = np.zeros_like(D)
            np.add.at(avg, E[:, 0], D[E[:, 1]])
            np.add.at(avg, E[:, 1], D[E[:, 0]])
            avg /= np.maximum(deg, 1)
            own = (push * push).sum(1) > (avg * avg).sum(1)
            D = np.where(own[:, None], push, avg)
        W += D
    d, _ = depth(bvh, W)
    print(f"MUTS {NAME} schaal {s:.2f} y {y - ec[1]:.3f} z {z:.3f}; in het hoofd voor {int((d0 < 0).sum())}, na {int((d < 0).sum())} van {len(W)}; kleinste afstand {d.min() * 1000:.1f} mm, mediaan {np.median(d) * 1000:.1f} mm")
    o.data.vertices.foreach_set("co", W.astype(np.float32).ravel())
    o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
    o.data.update()
    print("MUTS", NAME, "onbedekte huidpunten buiten de oogopening:", bare(o, H, polys, ec))
    return o


def stage(at, size, dark=False):
    """Seamless backdrop and three soft lights, scaled to the subject."""
    sc = bpy.context.scene
    for o in [o for o in bpy.data.objects if o.name.startswith(("bg", "licht"))]:
        bpy.data.objects.remove(o)
    k, x, y, z = size, *at
    P.mesh("bg", [(x - 9 * k, y - 9 * k, z), (x + 9 * k, y - 9 * k, z), (x + 9 * k, y + 2 * k, z), (x - 9 * k, y + 2 * k, z), (x + 9 * k, y + 3 * k, z + k), (x - 9 * k, y + 3 * k, z + k),
                  (x + 9 * k, y + 3 * k, z + 9 * k), (x - 9 * k, y + 3 * k, z + 9 * k)], [(0, 1, 2, 3), (3, 2, 4, 5), (5, 4, 6, 7)], P.material("wall", (168, 170, 173), rough=0.9))
    for loc, e in (((-1.6, -2.0, 2.2), 110), ((1.9, -1.6, 1.4), 70), ((0.3, 1.4, 2.4), 90)):
        li = bpy.data.lights.new("licht", "AREA")
        li.size, li.energy = 1.3 * k, e * k * k
        o = bpy.data.objects.new("licht", li)
        o.location = Vector(at) + Vector(loc) * k
        o.rotation_euler = (Vector(at) + Vector((0, 0, 0.4 * k)) - o.location).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(o)


def shot(name, at, direction, width, show, res=(1600, 900), lens=70, floor=0.0):
    sc = bpy.context.scene
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.hide_render = o not in show
    d = Vector(direction).normalized()
    yaw = math.atan2(d.x, -d.y)
    stage((0, 0, 0), 1)                             # rebuilt below, turned with the camera
    for o in [o for o in bpy.data.objects if o.name.startswith(("bg", "licht"))]:
        bpy.data.objects.remove(o)
    stage((0, 0, 0), width)
    turn = Matrix.Translation((at[0], at[1], floor)) @ Matrix.Rotation(yaw, 4, "Z")
    for o in [o for o in bpy.data.objects if o.name.startswith(("bg", "licht"))]:
        bpy.context.view_layer.update()
        o.matrix_world = turn @ o.matrix_world
    cam = bpy.data.objects.get("cam") or bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    if cam.name not in sc.collection.objects:
        sc.collection.objects.link(cam)
    sc.camera, cam.data.lens, cam.data.clip_start = cam, lens, 0.005
    cam.location = Vector(at) + d * (width * lens / 36)
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.image_settings.file_format, sc.render.image_settings.quality = "JPEG", 90
    sc.render.filepath = str(DIR / f"stap49_{name}.jpg")
    bpy.ops.render.render(write_still=True)
    print("SPULLEN", name)


def low(obs):
    return min(float(world(o)[:, 2].min()) for o in obs)


def save(inp, path):
    """The image behind a material input as PNG for Unreal; False when there is none."""
    n = inp
    while True:
        if not n.links:
            return False
        n = n.links[0].from_node
        if n.type == "TEX_IMAGE":
            break
        n = n.inputs["Color"] if "Color" in n.inputs else next(i for i in n.inputs if i.is_linked)
    src = n.image                                              # copy() loses the pixels of an image made here
    px = np.empty(len(src.pixels), np.float32)
    src.pixels.foreach_get(px)
    im = bpy.data.images.new(path.stem if hasattr(path, "stem") else "x", *src.size, is_data=src.colorspace_settings.name != "sRGB")
    im.pixels.foreach_set(px)
    im.filepath_raw, im.file_format = str(path), "PNG"
    if max(im.size) > 2048:
        im.scale(2048, 2048)
    im.save()
    return True


# the shoulder straps as worn, one side: cm from spine_03 in "stands upright, X ahead, Z up" axes, from the top of the bag over
# the shoulder, down the chest and under the arm back to the bag (set in the game on the jacket, 20-12)
STRAP = ((-16, 7.5, 24), (-14, 8, 31), (-11.5, 9.5, 39), (-3, 10.5, 43.5), (6, 11, 40.5), (12, 11, 30), (14, 12, 16), (13, 15, 2), (7, 19, -6),
         (-3, 19, -9), (-12, 14, -11), (-17, 11, -12))
PAD = 0.62                      # the padded part ends at this share of the length, then plain webbing


def straps(mat):
    """Both straps as one mesh: a closed band along a smooth line, flat against the body, padded over the shoulder."""
    P = np.array([STRAP[0], *STRAP, STRAP[-1]], float)
    line = []
    for a, b, c, d in zip(P, P[1:], P[2:], P[3:]):
        for t in np.arange(8) / 8:
            line.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    line = np.array(line + [P[-1]])
    far = np.concatenate([[0], np.linalg.norm(np.diff(line, axis=0), axis=1).cumsum()])
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    for side in (1, -1):
        rings = []
        for i, p in enumerate(line):
            t = line[min(i + 1, len(line) - 1)] - line[max(i - 1, 0)]
            t /= np.linalg.norm(t)
            n = p - (0, 9, 8)                                   # away from the body: the middle of his shoulder and flank
            n -= t * n.dot(t)
            n /= np.linalg.norm(n)
            x = float(np.clip((far[i] / far[-1] - PAD) / 0.04, 0, 1))
            w, h = np.cross(t, n) * (2.6 - 1.2 * x), n * (0.6 - 0.35 * x)
            ring = [p - w * 0.86 + h, p + w * 0.86 + h, p + w, p + w * 0.86 - h, p - w * 0.86 - h, p - w]
            rings.append([bm.verts.new(Vector(q * (1, side, 1)) / 100) for q in ring])
        for i, (a, b) in enumerate(zip(rings, rings[1:])):
            for k in range(6):
                q = (a[k], a[(k + 1) % 6], b[(k + 1) % 6], b[k])
                f = bm.faces.new(q if side > 0 else q[::-1])
                f.smooth = True
                for lo, (u, j) in zip(f.loops if side > 0 else reversed(f.loops), ((k, i), (k + 1, i), (k + 1, i + 1), (k, i + 1))):
                    v = far[j] / 40 % 2                          # there and back over the webbing in the bag's own texture
                    lo[uv].uv = (0.575 + 0.05 * abs(1 - u / 3), 0.03 + 0.32 * min(v, 2 - v))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("tasbanden")
    bm.to_mesh(me)
    me.materials.append(mat)
    o = bpy.data.objects.new("tasbanden", me)
    bpy.context.scene.collection.objects.link(o)
    return o


def export(o, name):
    out = ROOT / "unreal" / "export" / "heler"
    out.mkdir(parents=True, exist_ok=True)
    rep = []
    for i, m in enumerate(o.data.materials):
        b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        s = out / f"T_{name}_{i}"
        has = bool(b.inputs["Roughness"].links)
        rep.append(dict(tex={k: f"{s.name}_{k}.png" for k, q in (("BC", "Base Color"), ("N", "Normal"), ("ORM", "Roughness"))
                             if save(b.inputs[q], f"{s}_{k}.png")},
                        rough=1.0 if has else b.inputs["Roughness"].default_value, metal=1.0 if has else 0.0))
        if not has:                                             # white: the material multiplies it with the numbers above
            im = bpy.data.images.new("wit", 8, 8, is_data=True)
            im.pixels.foreach_set(np.ones(256, np.float32))
            im.filepath_raw, im.file_format = f"{s}_ORM.png", "PNG"
            im.save()
            rep[-1]["tex"]["ORM"] = f"{s.name}_ORM.png"
    bpy.ops.object.select_all(action="DESELECT")
    o.hide_render = False
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.export_scene.fbx(filepath=str(out / f"SM_{name}.fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", mesh_smooth_type="FACE")
    (out / f"{name}.json").write_text(json.dumps(rep, indent=1))
    print("EXPORT", name, len(o.data.polygons), rep)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    use_gpu(sc, "spullen")
    sc.render.engine = "CYCLES"
    sc.cycles.samples, sc.cycles.use_denoising = SAMPLES, True
    sc.view_settings.view_transform = "Khronos PBR Neutral"
    sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0.5, 0.52, 0.55, 1)
    sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.4
    if {"tassen", "rug"} & set(SHOTS):
        bag = sports_bag()
        old = one(glb(LOOT), "loot_bag")
        for o in (bag, old):
            v = world(o)
            print("TAS", o.name, [round(float(x), 3) for x in v.max(0) - v.min(0)])
            o.data.transform(Matrix.Translation((-(v[:, 0].max() + v[:, 0].min()) / 2, -(v[:, 1].max() + v[:, 1].min()) / 2, -v[:, 2].min())))
    if "tassen" in SHOTS:
        if "export" in SHOTS:
            export(bag, "sporttas")
            export(straps(bag.data.materials[0]), "tasbanden")
        bag.location, old.location = (0.42, 0, 0), (-0.40, 0, 0)
        bpy.context.view_layer.update()
        shot("tassen_naast_elkaar", (0.03, 0, 0.17), (-0.15, -1, 0.35), 1.85, [bag, old])
        shot("tas_schuin", (0.42, 0, 0.20), (-0.6, -0.8, 0.6), 1.15, [bag])
    body = man(NAME) if {"rug", "muts", "schaar"} & set(SHOTS) and SHOTS != ["export", "schaar"] else {}
    people = list(body.values())
    if "rug" in SHOTS:
        S = np.vstack([world(body["shirt"])])
        sho = S[:, 2].max()
        back = S[(abs(S[:, 0]) < 0.14) & (S[:, 2] > sho - 0.55) & (S[:, 2] < sho - 0.12)][:, 1].max()
        # bottom against the back, long side up, handles outward
        bag.matrix_world = Matrix.Translation((0, back - 0.005, sho - 0.47)) @ Matrix(((0, -1, 0, 0), (0, 0, 1, 0), (-1, 0, 0, 0), (0, 0, 0, 1)))
        bpy.context.view_layer.update()
        f = low(people)
        for n, d in (("achter", (0.25, 1, 0.1)), ("opzij", (1, 0.12, 0.08)), ("schuin", (-0.75, 0.75, 0.15))):
            shot(f"tas_op_rug_{n}", (0, 0.1, 0.95), d, 3.5, people + [bag], floor=f)
    if "muts" in SHOTS:
        m = mask(body["face"])
        # tucked into this man's collar; which part goes under the player's own clothes is for the import
        S = world(body["shirt"])
        S = S[(S[:, 2] > S[:, 2].max() - 0.12) & (np.hypot(S[:, 0], S[:, 1] - S[S[:, 2].argmax(), 1]) < 0.16)]
        mid = np.array([0.0, world(m)[:, 1].mean()])
        ring = np.full(36, -1.0)
        k = ((np.degrees(np.arctan2(S[:, 1] - mid[1], S[:, 0])) % 360) // 10).astype(int)
        np.maximum.at(ring, k, S[:, 2])
        ring = np.mean([np.roll(ring, j) for j in (-2, -1, 0, 1, 2)], axis=0)
        ang = np.arange(36) * 10 + 5
        # under the collar the knit goes inside the cloth: from the neck's axis outwards, stop 4 mm before the first cloth
        sh = body["shirt"]
        cloth = BVHTree.FromPolygons([Vector(v) for v in world(sh)], [list(p.vertices) for p in sh.data.polygons])
        for v in m.data.vertices:
            d = Vector((v.co.x, v.co.y - mid[1], 0))
            if v.co.z < np.interp(math.degrees(math.atan2(d.y, d.x)) % 360, ang, ring, period=360) + 0.004:
                hit = cloth.ray_cast(Vector((0, mid[1], v.co.z)), d.normalized(), 0.2)
                if hit[0] and hit[3] - 0.004 < d.length:
                    v.co.x, v.co.y = d.normalized().x * (hit[3] - 0.004), mid[1] + d.normalized().y * (hit[3] - 0.004)
        P.cut(m, lambda c: c.z < np.interp(math.degrees(math.atan2(c.y - mid[1], c.x)) % 360, ang, ring, period=360) - 0.025)
        c = world(m)
        at = tuple((c.max(0) + c.min(0)) / 2)
        if "export" in SHOTS:
            export(m, f"Bivakmuts_{NAME}")
            if NAME == "Pieter_Heist":                          # the one on the table: empty, lying on its back
                flat = bpy.data.objects.new("plat", m.data.copy())
                sc.collection.objects.link(flat)
                q = (world(m).max(0) + world(m).min(0)) / 2
                flat.data.transform(Matrix.Scale(0.2, 4, (0, 0, 1)) @ Matrix.Rotation(-math.pi / 2, 4, "X") @ Matrix.Translation(-Vector(q)))
                flat.data.transform(Matrix.Translation((0, 0, -world(flat)[:, 2].min())))
                export(flat, "bivakmuts_tafel")
                flat.hide_render = True
        for n, d in (("voor", (0, -1, 0.02)), ("opzij", (1, -0.05, 0.02)), ("schuin", (-0.6, -0.8, 0.1)), ("achter", (0.3, 1, 0.1))):
            shot(f"bivakmuts_{n}", at, d, 0.75, people + [m], floor=low(people))
    if "lockpick" in SHOTS:
        o = one(glb(EXT / "lockpickset" / "lockpick_set.glb"), "lockpickset")
        o.data.transform(Matrix.Scale(0.075, 4))                     # 2 units -> 15 cm, a pocket case
        o.data.transform(Matrix.Translation((0, 0, -world(o)[:, 2].min())))
        if "export" in SHOTS:
            export(o, "lockpickset")
        shot("lockpicketui", (0, 0, 0.02), (-0.45, -0.75, 0.75), 0.26, [o])
        o.hide_render = True
    if "schaar" in SHOTS:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=str(EXT / "betonschaar" / "bolt_cutters_01.fbx"))
        o = next(x for x in bpy.data.objects if x not in before and x.type == "MESH")
        bpy.context.view_layer.update()
        me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        me.transform(o.matrix_world)
        t = EXT / "betonschaar" / "textures"
        mat = P.material("schaar", tex=t / "bolt_cutters_01_diff_2k.jpg")
        nt, b = mat.node_tree, mat.node_tree.nodes["Principled BSDF"]
        for k, f in (("Roughness", "rough"), ("Metallic", "metal"), ("Normal", "nor_gl")):
            i = nt.nodes.new("ShaderNodeTexImage")
            i.image = P.image(t / f"bolt_cutters_01_{f}_2k.exr", True)
            s = i.outputs[0]
            if k == "Normal":
                nm = nt.nodes.new("ShaderNodeNormalMap")
                nt.links.new(s, nm.inputs["Color"])
                s = nm.outputs[0]
            nt.links.new(s, b.inputs[k])
        me.materials.clear()
        me.materials.append(mat)
        for x in [x for x in bpy.data.objects if x not in before]:
            bpy.data.objects.remove(x)
        o = bpy.data.objects.new("betonschaar", me)
        sc.collection.objects.link(o)
        v = world(o)
        print("SCHAAR", v.min(0), v.max(0))
        if "export" in SHOTS:                   # roughness and metal in one texture, as glTF does it: R free, G rough, B metal
            px = []
            for f in ("rough", "metal"):
                im = P.image(t / f"bolt_cutters_01_{f}_2k.exr", True)
                a = np.empty(len(im.pixels), np.float32)
                im.pixels.foreach_get(a)
                px.append(a.reshape(-1, 4)[:, 0])
            orm = bpy.data.images.new("schaar_ORM", *im.size, is_data=True)
            orm.pixels.foreach_set(np.stack([np.ones_like(px[0]), px[0], px[1], np.ones_like(px[0])], 1).ravel())
            i = nt.nodes.new("ShaderNodeTexImage")
            i.image = orm
            nt.links.new(i.outputs[0], b.inputs["Roughness"])
            flat = bpy.data.objects.new("schaar_plat", me.copy())       # lying on its side on the table, middle at the origin
            sc.collection.objects.link(flat)
            flat.data.transform(Matrix.Rotation(math.pi / 2, 4, "X"))
            q = world(flat)
            flat.data.transform(Matrix.Translation((0, -(q[:, 1].max() + q[:, 1].min()) / 2, -q[:, 2].min())))
            export(flat, "betonschaar")
            return
        h = world(body["body"])
        h = h[h[:, 0] < -0.3]
        h = h[h[:, 2] < h[:, 2].min() + 0.17]
        g = h.mean(0)
        print("HAND", g, h.min(0), h.max(0))
        o.matrix_world = Matrix.Translation((g[0] - 0.055, g[1] - 0.01, g[2] - 0.36)) @ Matrix.Rotation(math.pi, 4, "X")
        bpy.context.view_layer.update()
        shot("betonschaar_hand", (g[0] + 0.15, g[1], g[2] - 0.2), (-0.5, -1, 0.1), 1.9, people + [o], floor=low(people))
        shot("betonschaar_heel_lichaam", (0, 0, 0.93), (-0.3, -1, 0.05), 3.5, people + [o], floor=low(people))


main()
