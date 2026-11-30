"""Free Sketchfab props for the museum (assets/museum_props/*.glb, credits in CREDITS.md).

In Blender: load(name) imports a .glb once and returns its parts as one hidden template; place() copies it into the
scene for the renders. The building export does not take them along: museum.py writes their spots to museum.json
("props") and tools/unreal/build_grey_city.py places the .glb meshes imported in Unreal there.

Run alone to measure every prop (size, faces):  blender -b --factory-startup -P tools/buildings/museum_props.py
-> assets/museum_props/sizes.json
With -- --unreal: also one joined mesh per prop, bottom centre on the origin and 1 m tall, for Unreal
-> unreal/export/museum/props/<name>.glb (Unreal then scales each copy by its target height in metres).
"""
import json
import math
import pathlib

import bpy
from mathutils import Matrix, Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
DIR = ROOT / "assets" / "museum_props"
_cache = {}


def load(name):
    """Import <name>.glb into a hidden collection; returns (objects, bbox min, bbox max) in its own frame."""
    if name in _cache:
        return _cache[name]
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(DIR / f"{name}.glb"))
    objs = [o for o in bpy.data.objects if o not in before]
    coll = bpy.data.collections.new(f"Prop_{name}")
    for o in objs:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        coll.objects.link(o)
    meshes = [o for o in objs if o.type == "MESH"]
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    _cache[name] = (meshes, lo, hi)
    return _cache[name]


def place(scene_coll, name, x, y, z, yaw_deg=0.0, height=None, scale=None):
    """Copy the prop into scene_coll standing on (x, y, z), turned yaw, scaled to `height` (m) or by `scale`.
    Returns the scale used (the Unreal side uses the same)."""
    meshes, lo, hi = load(name)
    s = scale if scale is not None else (height / max(hi.z - lo.z, 1e-6) if height else 1.0)
    base = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))      # bottom centre of the prop
    m = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(yaw_deg), 4, "Z") @ Matrix.Scale(s, 4) \
        @ Matrix.Translation(-base)
    for o in meshes:
        c = o.copy()
        c.matrix_world = m @ o.matrix_world
        scene_coll.objects.link(c)
    return s, [base.x, base.y, base.z]


def for_unreal(name, out_dir):
    """One mesh, bottom centre at the origin, 1 m tall, textures embedded."""
    meshes, lo, hi = load(name)
    s = 1.0 / max(hi.z - lo.z, 1e-6)
    base = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    m = Matrix.Scale(s, 4) @ Matrix.Translation(-base)
    bpy.ops.object.select_all(action="DESELECT")
    parts = []
    for o in meshes:
        c = o.copy()
        c.data = o.data.copy()
        c.data.transform(m @ o.matrix_world)
        c.parent = None                  # first: unparenting after would put the parent's scale/turn back
        c.matrix_world = Matrix.Identity(4)
        bpy.context.scene.collection.objects.link(c)
        parts.append(c)
    for c in parts:
        c.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    if len(parts) > 1:
        bpy.ops.object.join()
    j = bpy.context.view_layer.objects.active
    j.name = j.data.name = f"SM_prop_{name}"
    bpy.ops.export_scene.gltf(filepath=str(out_dir / f"{name}.glb"), use_selection=True, export_format="GLB",
                              export_apply=True)
    bpy.data.objects.remove(j)


def main():
    import sys
    unreal_out = None
    if "--unreal" in sys.argv:
        unreal_out = ROOT / "unreal" / "export" / "museum" / "props"
        unreal_out.mkdir(parents=True, exist_ok=True)
    out = {}
    for f in sorted(DIR.glob("*.glb")):
        meshes, lo, hi = load(f.stem)
        out[f.stem] = dict(size=[round(v, 3) for v in hi - lo], lo=[round(v, 3) for v in lo],
                           faces=sum(len(o.data.polygons) for o in meshes), parts=len(meshes))
        print(f"[props] {f.stem}: {out[f.stem]}", flush=True)
        if unreal_out:
            for_unreal(f.stem, unreal_out)
    (DIR / "sizes.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
