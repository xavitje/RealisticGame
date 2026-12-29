"""Shop shelves, filled: one metre of one product as ONE mesh, assets/props_ext/vak_<name>/vak_<name>.glb, from the Poly
Haven models in assets/props_ext (LICENTIES.md). The shops (tools/buildings/supermarkt.py) repeat these, so a full shelf
is one instance in Unreal and not thirty bottles.

Run: blender -b --factory-startup -P tools/props/winkelvakken.py            (all; -- melk bonen: only these)

hue turns the colour of the packaging, so a brand has several kinds. Textures are scaled to 1K.
"""
import math
import pathlib
import random
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

EXT = pathlib.Path(__file__).resolve().parents[2] / "assets" / "props_ext"
L, C, W = "long_life_food", "russian_food_cans_01", "wine_bottles_01"
# name: (model, parts of it (None = whole), across, deep, high, scale, hue turn, lying loose in a heap)
VAK = {
    "melk": (L, ["milk"], 9, 3, 1, 1.0, 0.0, False), "melk_b": (L, ["milk"], 9, 3, 1, 1.0, 0.33, False),
    "melk_c": (L, ["milk"], 9, 3, 1, 1.0, 0.62, False),
    "bonen": (L, ["beans"], 10, 3, 2, 1.0, 0.0, False), "bonen_b": (L, ["beans"], 10, 3, 2, 1.0, 0.45, False),
    "tomaten": (L, ["tomatoes"], 8, 3, 2, 1.0, 0.0, False),
    "sardines": (L, ["sardines"], 7, 4, 7, 1.0, 0.0, False), "sardines_b": (L, ["sardines"], 7, 4, 7, 1.0, 0.55, False),
    "blik": (C, ["can_cond"], 10, 4, 3, 2.1, 0.0, False), "vis": (C, ["can_fish"], 9, 3, 5, 2.1, 0.3, False),
    "zout": (C, ["salt_box"], 12, 3, 1, 2.1, 0.0, False), "doos": (C, ["salt_box"], 9, 2, 1, 3.0, 0.4, False),
    "wijn_a": (W, ["bordeaux", "burgundy"], 9, 3, 1, 1.0, 0.0, False), "wijn_b": (W, ["alsace"], 10, 3, 1, 1.0, 0.0, False),
    "wijn_c": (W, ["champagne"], 9, 3, 1, 1.0, 0.0, False),
    "allesreiniger": ("all_purpose_cleaner", None, 6, 3, 1, 1.0, 0.0, False),
    "allesreiniger_b": ("all_purpose_cleaner", None, 6, 3, 1, 1.0, 0.4, False),
    "bleek": ("bleach_bottle", None, 10, 5, 1, 1.0, 0.0, False), "bleek_b": ("bleach_bottle", None, 10, 5, 1, 1.0, 0.5, False),
    "schoonmaak": ("multi_cleaner_bottle", None, 10, 4, 1, 1.0, 0.0, False),
    "broodjes": ("hamburger_buns", None, 8, 4, 2, 1.0, 0.0, False),
    "croissants": ("croissant", None, 4, 5, 2, 1.0, 0.0, True), "taart": ("carrot_cake", None, 3, 1, 1, 1.0, 0.0, False),
    "aardbeientaart": ("strawberry_chocolate_cake", None, 3, 1, 1, 1.0, 0.0, False),
    # loose fruit and vegetables: a crate of 60 x 40 cm
    **{n: (m, None, a, d, h, 1.0, 0.0, True) for n, m, a, d, h in (
        ("appels", "food_apple_01", 6, 4, 2), ("peren", "food_pears_asian_01", 7, 5, 2), ("limoenen", "food_lime_01", 9, 6, 2),
        ("citroenen", "lemon", 8, 5, 2), ("kiwis", "food_kiwi_01", 8, 5, 2), ("avocados", "food_avocado_01", 6, 4, 2),
        ("granaatappels", "food_pomegranate_01", 5, 3, 1), ("uien", "yellow_onion", 8, 5, 2), ("zoete_aardappels", "sweet_potato", 8, 6, 2))},
    "bananen": ("bananas", ["bunch"], 4, 2, 1, 1.0, 0.0, True),
}
CRATE = {"appels", "peren", "limoenen", "citroenen", "kiwis", "avocados", "granaatappels", "uien", "zoete_aardappels", "bananen"}


def size_of(objs):
    p = [o.matrix_world @ v.co for o in objs for v in o.data.vertices]
    return Vector([min(q[i] for q in p) for i in range(3)]), Vector([max(q[i] for q in p) for i in range(3)])


def shrink(img, hue):
    if img.size[0] > 1024:
        img.scale(1024, 1024)
    if hue and img.colorspace_settings.name != "Non-Color":
        a = np.empty(img.size[0] * img.size[1] * 4, np.float32)
        img.pixels.foreach_get(a)
        a = a.reshape(-1, 4)
        t = 2 * math.pi * hue                     # turn about the grey axis (YIQ), so white stays white
        y = a[:, :3] @ np.array([0.299, 0.587, 0.114])
        i, q = a[:, :3] @ np.array([0.596, -0.274, -0.322]), a[:, :3] @ np.array([0.211, -0.523, 0.312])
        i, q = i * math.cos(t) - q * math.sin(t), i * math.sin(t) + q * math.cos(t)
        a[:, 0], a[:, 1], a[:, 2] = y + 0.956 * i + 0.621 * q, y - 0.272 * i - 0.647 * q, y - 1.106 * i + 1.703 * q
        img.pixels.foreach_set(np.clip(a, 0, 1).ravel())
        img.update()
    img.pack()


def make(name):
    model, parts, nx, ny, nz, s, hue, loose = VAK[name]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(EXT / model / f"{model}.gltf"))
    bpy.context.view_layer.update()
    src = [o for o in bpy.data.objects if o.type == "MESH"]
    # each kind of item: its meshes (a bottle and its sticker belong together)
    if parts:
        kinds = [[o for o in src if o.name.endswith("_" + p)] for p in parts]
    elif model in ("hamburger_buns", "food_pears_asian_01"):
        kinds = [[o] for o in src]
    else:
        kinds = [src]
    assert all(kinds), f"{name}: part not found in {[o.name for o in src]}"
    for img in {n.image for o in sum(kinds, []) for m in o.data.materials for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image}:
        shrink(img, hue)
    rng = random.Random(name)
    w, d = (0.56, 0.36) if name in CRATE else (0.98, 0.40)
    out = []
    boxes = [size_of(k) for k in kinds]
    hz = max((hi.z - lo.z) for lo, hi in boxes) * s
    for iz in range(nz):
        for ix in range(nx):
            k = rng.randrange(len(kinds)) if loose or model != W else ix * len(kinds) // nx
            lo, hi = boxes[k]
            sx, sy = (hi.x - lo.x) * s, (hi.y - lo.y) * s
            dy = min(d / ny, sy * 1.04)            # pulled to the front of the shelf
            for iy in range(ny):
                if not loose and iz == nz - 1 and rng.random() < 0.06 and iy == 0:
                    continue                       # one has been bought
                x = -w / 2 + w * (ix + 0.5) / nx
                y = -d / 2 + sy / 2 + iy * dy if not loose else -d / 2 + d * (iy + 0.5) / ny
                z, turn = iz * hz, Matrix.Rotation(rng.gauss(0, 0.05), 4, "Z")
                if loose:
                    x, y = x + rng.uniform(-0.2, 0.2) * w / nx + (iz % 2) * 0.3 * w / nx * 0.5, y + rng.uniform(-0.2, 0.2) * d / ny
                    z = iz * hz * 0.72 + rng.uniform(0, 0.012)
                    tilt = 0.25 if name in ("croissants", "bananen") else 1.2
                    turn = Matrix.Rotation(rng.uniform(0, 6.28) if tilt > 1 else rng.gauss(0, 0.3), 4, "Z") @ Matrix.Rotation(rng.uniform(-tilt, tilt), 4, "X")
                mid = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, (lo.z + hi.z) / 2 if loose else lo.z))
                m = Matrix.Translation((x, y, z + (hz / 2 if loose else 0))) @ turn @ Matrix.Scale(s, 4) @ Matrix.Translation(-mid)
                for o in kinds[k]:
                    c = o.copy()
                    c.data = o.data.copy()
                    c.data.transform(m @ o.matrix_world)
                    c.parent, c.matrix_world = None, Matrix.Identity(4)
                    bpy.context.scene.collection.objects.link(c)
                    out.append(c)
    bpy.ops.object.select_all(action="DESELECT")
    for c in out:
        c.select_set(True)
    bpy.context.view_layer.objects.active = out[0]
    bpy.ops.object.join()
    j = bpy.context.view_layer.objects.active
    j.name = j.data.name = f"vak_{name}"
    lo, hi = size_of([j])
    j.data.transform(Matrix.Translation((0, 0, -lo.z)))
    dst = EXT / f"vak_{name}"
    dst.mkdir(exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(dst / f"vak_{name}.glb"), use_selection=True, export_format="GLB",
                              export_image_format="JPEG", export_animations=False)
    print(f"[vak] {name}: {[round(v, 3) for v in hi - lo]} {len(j.data.polygons)} faces "
          f"{(dst / f'vak_{name}.glb').stat().st_size / 1e6:.1f} MB", flush=True)


if __name__ == "__main__":
    want = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else list(VAK)
    for n in want:
        make(n)
