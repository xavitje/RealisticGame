"""Kraak stap 25: the police car (VW Touran -> Dutch police striping, light bar) and the getaway car (Octavia Combi ->
dark grey). Brand badges off, Dutch plate, real length, nose on -Y, wheels on z = 0. Striping is one normal texture
(livery.png) on its own UV layer, projected per side, so it also works in Unreal.

  python tools/life/heist_cars.py                                     (paints livery.png)
  blender -b --factory-startup -P tools/life/heist_cars.py            (4 renders in renders/kraak/stap25_*.png)
  python tools/life/heist_cars.py --sheet                             (renders/kraak/stap25_autos.jpg)
  blender -b --factory-startup -P tools/life/heist_cars.py -- --export   (assets/life/cars/<car>/: body, wheel_l, wheel_r,
                                                                       car.json, nose on +X like prep_cars.py; then import_heist_cars.py)
"""
import json
import math
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
LIVE = pathlib.Path(r"D:\RealisticGame\assets")  # hdri, textures and plate are not in git
EXT = ROOT / "assets" / "props_ext"
LIVERY = EXT / "politie_touran" / "livery.png"
OUT = ROOT / "renders" / "kraak"
PLATES = {"politie_touran": "QX-317-P", "vlucht_octavia": "QV-604-T"}
BLUE, RED = (0, 68, 150), (255, 62, 28)
# model units of the Touran: y -2.55 (nose) .. 2.63, x +-1.09, z -0.55 .. 1.05
Y0, Y1, X1, Z0, Z1 = -2.7, 2.7, 1.1, -0.65, 1.15
# atlas rows (v from the bottom): left side, right side, hood, rear; every row is 1/4 high
ROWS = {"left": 0, "right": 1, "hood": 2, "rear": 3}


def paint():
    from PIL import Image, ImageDraw, ImageFont
    W, H = 4096, 1366                                       # one row; 5.4 x 1.8 units, so 758 px per unit both ways
    S = W / (Y1 - Y0)
    font = lambda px: ImageFont.truetype(r"C:\Windows\Fonts\GILB____.TTF", px)

    def text(d, xy, s, px, gap):
        f = font(px)
        w = sum(d.textlength(c, font=f) + gap for c in s) - gap
        x = xy[0] - w / 2
        for c in s:
            d.text((x, xy[1]), c, font=f, fill=BLUE, anchor="lm")
            x += d.textlength(c, font=f) + gap

    def side(front_left):
        im = Image.new("RGB", (W, H), (240, 241, 242))
        d = ImageDraw.Draw(im)
        px = lambda y, z: (((y - Y0) if front_left else (Y1 - y)) * S, (Z1 - z) * S)
        # s = y + 0.9 z is constant along a band (top leans to the nose); blue row above the red row
        for row, col, z0, z1, off in ((0, BLUE, 0.06, 0.60, 0.0), (1, RED, -0.50, 0.06, 0.21)):
            for i in range(-1, 6):
                s = -1.98 + off + i * 0.42
                d.polygon([px(s - 0.9 * z0, z0), px(s + 0.21 - 0.9 * z0, z0), px(s + 0.21 - 0.9 * z1, z1), px(s - 0.9 * z1, z1)], fill=col)
        x, y = px(0.90, 0.08)
        text(d, (x, y), "POLITIE", 128, 12)
        return im

    def across(kind):                                       # hood seen from the front, rear seen from behind; 2.2 wide
        im = Image.new("RGB", (W, H), (240, 241, 242))
        d = ImageDraw.Draw(im)
        sx = W / (2 * X1)
        if kind == "hood":                                  # v: y -2.6 (bottom) .. -1.2 (top)
            py = lambda y: H - (y + 2.6) / 1.4 * H
            for i in range(5):                              # bands fan out from the middle, blue and red in turn
                for sgn in (-1, 1):
                    a, b = 0.24 * i, 0.24 * i + 0.24
                    pts = [(X1 + sgn * a, -2.6), (X1 + sgn * b, -2.6), (X1 + sgn * (b + 0.34), -2.06), (X1 + sgn * (a + 0.34), -2.06)]
                    d.polygon([(p[0] * sx, py(p[1])) for p in pts], fill=(BLUE, RED, (240, 241, 242))[i % 3])
            t = Image.new("RGB", (int(1.2 * S), int(0.3 * S)), (240, 241, 242))
            text(ImageDraw.Draw(t), (t.width / 2, t.height / 2), "POLITIE", 150, 16)
            t = t.resize((int(1.0 * sx), int(0.2 / 1.4 * H)))
            im.paste(t, (int(W / 2 - t.width / 2), int(py(-1.72) - t.height / 2)))
        else:                                               # v: z -0.65 .. 1.15
            pz = lambda z: (Z1 - z) / (Z1 - Z0) * H
            for i in range(0, 6):
                for sgn in (-1, 1):
                    a = 0.2 * i
                    d.polygon([((X1 + sgn * q) * sx, pz(z)) for q, z in ((a, -0.16), (a + 0.2, -0.16), (a + 0.36, 0.10), (a + 0.16, 0.10))],
                              fill=RED if i % 2 else BLUE)
        return im

    A = Image.new("RGB", (W, H * 4))
    for name, im in (("left", side(True)), ("right", side(False)), ("hood", across("hood")), ("rear", across("rear"))):
        A.paste(im, (0, (3 - ROWS[name]) * H))
    A.resize((4096, 4096)).save(LIVERY)
    for car, nr in PLATES.items():                          # invented: Dutch plates never carry a Q
        im = Image.new("RGB", (520, 110), (247, 197, 0))    # same look as make_plate.py
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, 44, 110], fill=(0, 51, 153))
        d.text((70, 12), nr, fill=(10, 10, 10), font=ImageFont.truetype("arialbd.ttf", 78))
        d.rectangle([0, 0, 519, 109], outline=(10, 10, 10), width=4)
        im.save(EXT / car / "kenteken.png")
    print("livery", LIVERY)


def sheet():
    from PIL import Image
    S = Image.new("RGB", (2560, 1440))
    for k, n in enumerate(("politie_voor", "politie_achter", "vlucht_voor", "vlucht_achter")):
        S.paste(Image.open(OUT / f"stap25_{n}.png").convert("RGB").resize((1280, 720)), (k % 2 * 1280, k // 2 * 720))
    S.save(OUT / "stap25_autos.jpg", quality=90)


try:
    import bpy
except ImportError:
    sheet() if "--sheet" in sys.argv else paint()
    sys.exit()

from mathutils import Matrix, Vector  # noqa: E402

sys.path.insert(0, str(ROOT / "tools" / "lookdev"))
from cycles_gpu import use_gpu  # noqa: E402


def mat(name, color, rough=0.4, metal=0.0, coat=0.0, emit=0.0, alpha=1.0, trans=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = 0.04
    b.inputs["Emission Color"].default_value = (*color, 1)
    b.inputs["Emission Strength"].default_value = emit
    b.inputs["Transmission Weight"].default_value = trans
    return m


def image(m, path, uv=None):
    nt = m.node_tree
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(str(path))
    if uv:
        u = nt.nodes.new("ShaderNodeUVMap")
        u.uv_map = uv
        nt.links.new(u.outputs[0], t.inputs[0])
    nt.links.new(t.outputs[0], nt.nodes["Principled BSDF"].inputs["Base Color"])
    return m


def world(o):
    return [o.matrix_world @ v.co for v in o.data.vertices]


def load(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    ms = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    for o in ms:                                            # own mesh, world space, no parents: all code below is in car units
        o.data = o.data.copy()
        w = o.matrix_world.copy()
        o.parent = None
        o.data.transform(w)
        o.matrix_world = Matrix()
    return ms


def drop_islands(o, test):
    """Delete loose parts whose bounding box passes test(lo, hi): badges sit loose on their panel."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(o.data)
    seen, kill = set(), []
    for v in bm.verts:
        if v in seen:
            continue
        part, todo = [], [v]
        seen.add(v)
        while todo:
            a = todo.pop()
            part.append(a)
            for e in a.link_edges:
                b = e.other_vert(a)
                if b not in seen:
                    seen.add(b)
                    todo.append(b)
        lo = Vector([min(p.co[i] for p in part) for i in range(3)])
        hi = Vector([max(p.co[i] for p in part) for i in range(3)])
        if test(lo, hi):
            kill += part
    bmesh.ops.delete(bm, geom=kill, context="VERTS")
    bm.to_mesh(o.data)
    bm.free()
    return len(kill)


def plate(car, y, z, sgn, width):
    """Dutch plate 520 x 110 mm on the nose (sgn -1) or tail (+1)."""
    h = width * 110 / 520
    me = bpy.data.meshes.new("kenteken")
    a, b = (-width / 2, width / 2) if sgn < 0 else (width / 2, -width / 2)
    me.from_pydata([(a, y, z - h / 2), (b, y, z - h / 2), (b, y, z + h / 2), (a, y, z + h / 2)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new()
    for i, c in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[i].uv = c
    o = bpy.data.objects.new("kenteken", me)
    bpy.context.scene.collection.objects.link(o)
    me.materials.append(image(mat("Kenteken", (1, 1, 1), 0.35), EXT / car / "kenteken.png"))
    return o


def box(name, lo, hi, m, bevel):
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.object
    o.name = name
    o.scale = [hi[i] - lo[i] for i in range(3)]
    o.location = [(hi[i] + lo[i]) / 2 for i in range(3)]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    b = o.modifiers.new("b", "BEVEL")
    b.width, b.segments = bevel, 4
    bpy.ops.object.modifier_apply(modifier="b")
    o.data.materials.append(m)
    bpy.ops.object.shade_smooth()
    return o


def livery_uv(o):
    me = o.data
    uv = me.uv_layers.new(name="livery")
    n_in = 0
    for p in me.polygons:
        n, c = p.normal, p.center
        side = abs(n.x) > 0.25 and abs(n.x) >= abs(n.y) and not o.name.startswith(("Hood", "Trunk", "Mirror")) and c.z < 0.46
        for li in p.loop_indices:
            x, y, z = me.vertices[me.loops[li].vertex_index].co
            if side:
                row = "left" if c.x > 0 else "right"
                u, v = ((y - Y0) if c.x > 0 else (Y1 - y)) / (Y1 - Y0), (z - Z0) / (Z1 - Z0)
            elif o.name.startswith("HoodMesh"):
                row, u, v = "hood", (x + X1) / (2 * X1), (y + 2.6) / 1.4
            elif n.y > 0.35 and o.name.startswith("TrunkMesh"):
                row, u, v = "rear", (X1 - x) / (2 * X1), (z - Z0) / (Z1 - Z0)
            else:
                row, u, v = "left", 0.97, 0.97              # plain white corner
            n_in += row != "left" or u != 0.97
            uv.data[li].uv = (min(max(u, 0.002), 0.998), (ROWS[row] + min(max(v, 0.003), 0.997)) / 4)
    return n_in


def touran():
    ms = load(EXT / "politie_touran" / "politie_touran.glb")
    for o in [o for o in ms if o.name.startswith("COLIDER")]:
        ms.remove(o)
        bpy.data.objects.remove(o)
    badge = lambda lo, hi: hi.x - lo.x < 0.7 and abs(lo.x) < 0.6 and abs(hi.x) < 0.6 and (hi.y < -2.3 or lo.y > 2.38)
    for o in ms:
        if re.search(r"boot_ok\.1_|chrome_0", o.name):
            print("badge verts off", o.name, drop_islands(o, badge))
    paint_m = image(mat("Politie_lak", (1, 1, 1), 0.28, coat=1.0), LIVERY, "livery")
    for o in ms:
        for i, m in enumerate(o.data.materials):
            if m and m.name.startswith("primary"):
                o.data.materials[i] = paint_m
                livery_uv(o)
            elif m and m.name.startswith("window"):
                o.data.materials[i] = GLASS if "--export" not in sys.argv else LENS if "Fara" in o.name else LENS_RED if "Marker" in o.name else GLASS
    zt = 1.09
    dark, blue = mat("Balk", (0.02, 0.02, 0.022), 0.35), mat("Balk_blauw", (0.005, 0.06, 0.9), 0.08, coat=1.0, emit=0.6)
    white = mat("Balk_wit", (0.75, 0.76, 0.78), 0.15, coat=1.0)
    y0, y1 = -0.42, -0.10
    ms += [box("balk_voet", (-0.70, y0 + 0.03, zt - 0.03), (0.70, y1 - 0.03, zt + 0.05), dark, 0.015),
           box("balk_links", (0.22, y0, zt + 0.04), (0.74, y1, zt + 0.17), blue, 0.04),
           box("balk_rechts", (-0.74, y0, zt + 0.04), (-0.22, y1, zt + 0.17), blue, 0.04),
           box("balk_midden", (-0.215, y0 + 0.01, zt + 0.04), (0.215, y1 - 0.01, zt + 0.165), white, 0.03)]
    ms += [plate("politie_touran", -2.585, -0.245, -1, 0.61), plate("politie_touran", 2.535, 0.01, 1, 0.61)]
    return ms, 4.407


def octavia():
    ms = load(EXT / "vlucht_octavia" / "vlucht_octavia.glb")
    for o in [o for o in ms if re.match(r"logo|octavia|chrome02_|chrome3_|chrome4_|gum06_", o.name)]:   # badge rings, "Octavia", fender badges
        ms.remove(o)
        bpy.data.objects.remove(o)
    paint_m = mat("Lak_donkergrijs", (0.035, 0.038, 0.042), 0.32, metal=0.55, coat=1.0)
    for o in ms:
        for i, m in enumerate(o.data.materials):
            n = m.name if m else ""
            if n.startswith("body"):
                o.data.materials[i] = paint_m
            elif n.startswith("d_glass"):
                o.data.materials[i] = GLASS
            elif re.match(r"glass|lamp_glass", n):
                o.data.materials[i] = LENS if "--export" in sys.argv else GLASS
    ms += [plate("vlucht_octavia", -58.0, -5.6, -1, 13.2), plate("vlucht_octavia", 57.5, -1.5, 1, 13.2)]
    return ms, 4.572


def seat(ms, length):
    """Real length, centred, wheels on z = 0."""
    P = [p for o in ms for p in world(o)]
    lo, hi = [Vector([f(p[i] for p in P) for i in range(3)]) for f in (min, max)]
    s = length / (hi.y - lo.y)
    T = Matrix.Scale(s, 4) @ Matrix.Translation((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z))
    for o in ms:
        o.data.transform(T)
    print("size m", [round(v * s, 2) for v in hi - lo])


def shoot(name):
    sc = bpy.context.scene
    for view, pos in (("voor", (3.9, -5.0, 1.65)), ("achter", (-3.9, 5.0, 1.75))):
        cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        sc.collection.objects.link(cam)
        cam.data.lens = 42
        cam.location = pos
        cam.rotation_euler = (Vector((0, 0, 0.72)) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sc.camera = cam
        sc.render.filepath = str(OUT / f"stap25_{name}_{view}.png")
        bpy.ops.render.render(write_still=True)


# corner -> (object test, hub is the middle of the bounding box)
def wheels(car, ms):
    """{corner: objects that turn with the wheel}; calipers and brake pads stay on the body. Nose is on -Y, left is +X."""
    if car == "politie_touran":
        return {c: [o for o in ms if o.name.startswith(c + "_")] for c in ("FL", "FR", "RL", "RR")}
    out = {}
    for o in ms:
        P = world(o)
        lo, hi = [Vector([f(p[i] for p in P) for i in range(3)]) for f in (min, max)]
        c = (lo + hi) / 2
        if not re.match(r"gum|silver", o.name) or hi.y - lo.y > 0.72 or abs(c.x) < 0.5 or hi.z > 0.72:
            continue
        hub = -1.36 if c.y < 0 else 1.23
        if abs(c.y - hub) < 0.06:
            out.setdefault(("F" if c.y < 0 else "R") + ("L" if c.x > 0 else "R"), []).append(o)
    return out


def flat_materials(ms):
    """Few, plain slots: same colour/metal/roughness (rounded) = one slot. Returns {slot: values} for the importer."""
    table, seen = {}, {}
    for o in ms:
        for i, m in enumerate(o.data.materials):
            if m is None:
                continue
            base = m.name.split(".")[0]
            if base in ("Politie_lak", "Lak_donkergrijs", "Kenteken", "Ruit"):
                key = name = base
                val = {}
            else:
                b = m.node_tree.nodes.get("Principled BSDF") if m.use_nodes else None
                b = b or next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
                col = [0.12] * 3 if b is None or b.inputs["Base Color"].links else list(b.inputs["Base Color"].default_value)[:3]
                val = dict(color=[round(c, 1 if max(col) > 0.1 else 2) for c in col], metal=round(b.inputs["Metallic"].default_value) if b else 0,
                           rough=round(max(b.inputs["Roughness"].default_value, 0.1) * 4) / 4 or 0.1 if b else 0.5,
                           emit=b.inputs["Emission Strength"].default_value if base == "Balk_blauw" else 0)
                key = json.dumps(val)
                name = seen.setdefault(key, f"Vlak_{len(seen)}")
            if name not in bpy.data.materials or bpy.data.materials[name] is not m:
                o.data.materials[i] = bpy.data.materials.get(name) or bpy.data.materials.new(name)
            table[name] = val
    return table


def export(car, ms):
    out = ROOT / "assets" / "life" / "cars" / car
    out.mkdir(parents=True, exist_ok=True)
    for o in ms:                                            # one UV layer: the striping on the paint, else the model's own
        ul = o.data.uv_layers
        keep = ul.get("livery") or (ul[0] if ul else ul.new())
        for n in [u.name for u in ul if u.name != keep.name]:
            ul.remove(ul[n])
        ul[0].name = "UVMap"
    table = flat_materials(ms)
    W = wheels(car, ms)
    assert sorted(W) == ["FL", "FR", "RL", "RR"] and all(W.values()), {k: len(v) for k, v in W.items()}
    turn = Matrix.Rotation(math.radians(90), 4, "Z")        # nose -Y -> +X
    hubs = {}
    for o in ms:
        o.data.transform(turn)
    for c, objs in W.items():
        P = [p for o in objs for p in world(o)]
        lo, hi = [Vector([f(p[i] for p in P) for i in range(3)]) for f in (min, max)]
        hubs[c] = [round(v, 4) for v in (lo + hi) / 2]
        radius = round((hi.z - lo.z) / 2, 4)

    def join(objs, name, shift=(0, 0, 0)):
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        if len(objs) > 1:
            bpy.ops.object.join()
        j = bpy.context.view_layer.objects.active
        j.name = name
        j.data.transform(Matrix.Translation(-Vector(shift)))
        bpy.ops.export_scene.fbx(filepath=str(out / f"{name}.fbx"), use_selection=True, apply_unit_scale=True, bake_space_transform=False,
                                 object_types={"MESH"}, mesh_smooth_type="FACE", path_mode="COPY", embed_textures=False,
                                 axis_forward="X", axis_up="Z")
        j.data.calc_loop_triangles()
        return len(j.data.loop_triangles)

    turning = {o for v in W.values() for o in v}
    rest = [o for o in ms if o not in turning]              # before join() removes objects
    tris = {"wheel_l": join(W["FL"], "wheel_l", hubs["FL"]), "wheel_r": join(W["FR"], "wheel_r", hubs["FR"]),
            "body": join(rest, "body")}
    info = dict(car=car, hubs=hubs, wheel_radius=radius, tris=tris, materials=table)
    (out / "car.json").write_text(json.dumps(info, indent=1))
    print("[export]", car, "radius", radius, "hubs", hubs, "tris", tris, "slots", len(table))


for car, fn in (("politie", touran), ("vlucht", octavia)):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    use_gpu(sc, "stap25")
    sc.cycles.samples, sc.cycles.use_denoising = 160, True
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    sc.view_settings.view_transform = "AgX"
    w = sc.world = bpy.data.worlds.new("w")
    w.use_nodes = True
    e = w.node_tree.nodes.new("ShaderNodeTexEnvironment")
    e.image = bpy.data.images.load(str(LIVE / "hdri" / "kloofendal_48d_partly_cloudy_puresky_2k.exr"))
    w.node_tree.links.new(e.outputs[0], w.node_tree.nodes["Background"].inputs[0])
    bpy.ops.mesh.primitive_plane_add(size=60)
    g = bpy.context.object
    for d in g.data.uv_layers.active.data:
        d.uv = d.uv * 20
    g.data.materials.append(image(mat("straat", (1, 1, 1), 0.85), LIVE / "textures" / "floor_klinkers_01" / "floor_klinkers_01_diff_4k.jpg"))
    GLASS = mat("Ruit", (0.02, 0.025, 0.025), 0.02)
    nt = GLASS.node_tree                                    # tinted, see-through without refraction (thin sheets)
    mix, tr = nt.nodes.new("ShaderNodeMixShader"), nt.nodes.new("ShaderNodeBsdfTransparent")
    mix.inputs[0].default_value = 0.35
    tr.inputs[0].default_value = (0.75, 0.8, 0.78, 1)
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(nt.nodes["Principled BSDF"].outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], nt.nodes["Material Output"].inputs[0])
    LENS, LENS_RED = mat("Lens", (0.6, 0.62, 0.65), 0.1, coat=1.0), mat("Lens_rood", (0.3, 0.01, 0.01), 0.1, coat=1.0)
    ms, length = fn()
    seat(ms, length)
    if "--export" in sys.argv:
        export({"politie": "politie_touran", "vlucht": "vlucht_octavia"}[car], ms)
    else:
        shoot(car)
