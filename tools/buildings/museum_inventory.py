"""Inventory of the museum props: for every .glb in assets/museum_props the top-level parts (name, size, faces) and
one preview picture per file with the parts laid out in a row and numbered, so museum.py can pick single parts out
of asset packs ("pack:part" names, see museum_props.load).

Run: blender -b --factory-startup -P tools/buildings/museum_inventory.py -- [names...]
-> assets/museum_props/inventory.json, renders/stad/museum_props/<name>.png
"""
import json
import math
import pathlib
import sys

import bpy
from mathutils import Matrix, Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
DIR = ROOT / "assets" / "museum_props"
OUT = ROOT / "renders" / "stad" / "museum_props"


def bbox(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs if o.type == "MESH" for c in o.bound_box]
    if not pts:
        return None, None
    return (Vector([min(p[i] for p in pts) for i in range(3)]), Vector([max(p[i] for p in pts) for i in range(3)]))


def tree(o):
    return [o] + [d for c in o.children for d in tree(c)]


def parts_of(objs):
    """The top-level parts: roots, but a single root (a wrapper like 'Sketchfab_model') is opened up to its
    children until there is more than one part."""
    level = [o for o in objs if o.parent is None]
    while len(level) == 1 and level[0].children:
        level = list(level[0].children)
    return level


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    files = [DIR / f"{n}.glb" for n in argv] if argv else sorted(DIR.glob("*.glb"))
    OUT.mkdir(parents=True, exist_ok=True)
    inv = json.loads((DIR / "inventory.json").read_text()) if (DIR / "inventory.json").exists() else {}
    for f in files:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=str(f))
        objs = list(bpy.data.objects)
        parts = []
        for i, p in enumerate(parts_of(objs)):
            lo, hi = bbox(tree(p))
            if lo is None:
                continue
            faces = sum(len(o.data.polygons) for o in tree(p) if o.type == "MESH")
            parts.append(dict(i=i, name=p.name, size=[round(v, 3) for v in hi - lo], faces=faces, obj=p))
        inv[f.stem] = [{k: v for k, v in d.items() if k != "obj"} for d in parts]
        print(f"[inv] {f.stem}: {len(parts)} parts", flush=True)
        # preview: parts side by side on the x axis, numbered, normalised so the tallest is 1
        sc = bpy.context.scene
        x = 0.0
        for d in parts:
            lo, hi = bbox(tree(d["obj"]))
            s = 1.0 / max(max(hi - lo), 1e-6)
            root = d["obj"]
            m = Matrix.Translation((x - lo.x * s, -(lo.y + hi.y) / 2 * s, -lo.z * s)) @ Matrix.Scale(s, 4)
            root.matrix_world = m @ root.matrix_world
            cu = bpy.data.curves.new(f"lbl{d['i']}", "FONT")
            cu.body, cu.size = str(d["i"]), 0.25
            t = bpy.data.objects.new(f"lbl{d['i']}", cu)
            t.location = (x + 0.3, -0.8, 0.0)
            sc.collection.objects.link(t)
            x += (hi.x - lo.x) * s + 0.4
        cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        sc.collection.objects.link(cam)
        sc.camera = cam
        w = max(x, 1.0)
        cam.data.type, cam.data.ortho_scale = "ORTHO", w + 0.6
        cam.location = (w / 2, -10.0, 4.0)
        cam.rotation_euler = (math.radians(68), 0.0, 0.0)
        sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
        sun.data.energy = 4.0
        sun.rotation_euler = (math.radians(50), 0.0, math.radians(30))
        sc.collection.objects.link(sun)
        world = bpy.data.worlds.new("w")
        world.color = (0.5, 0.5, 0.5)
        sc.world = world
        sc.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in [e.identifier for e in
                                                                           bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE"
        sc.render.resolution_x, sc.render.resolution_y = 1600, 500
        sc.render.filepath = str(OUT / f"{f.stem}.png")
        bpy.ops.render.render(write_still=True)
    (DIR / "inventory.json").write_text(json.dumps(inv, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
