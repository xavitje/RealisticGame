"""Niveau 8 (leven): birds from Sketchfab (CC-BY, see ATTRIBUTION.md) to real size, one FBX each with skeleton + animation.

  blender -b --factory-startup -P tools/life/prep_birds.py
Writes assets/life/birds/<kind>.fbx and birds.json (real size, animation length, which way the head points).
"""
import json
import pathlib

import bpy
from mathutils import Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / "assets" / "birds_src"
OUT = ROOT / "assets" / "life" / "birds"
# kind: (file, real size in m, which measurement): feral pigeon 32 cm long, mallard 58 cm, coot 38 cm, herring gull
# wingspan 1.40 m (Vogelbescherming Nederland)
BIRDS = {
    "pigeon": (SRC / "pigeon" / "source" / "Pigeon.glb", 0.32, "length"),
    "mallard": (SRC / "mallard-duck-male" / "source" / "Male Mallard Animated.fbx", 0.58, "length"),
    "coot": (SRC / "animated-coot-for-game-enviornment-water-bird" / "source" / "Coot.fbx", 0.38, "length"),
    "gull": (SRC / "seagull" / "source" / "Sketchfab_2022_02_14_15_08_30.blend", 1.40, "span"),
}


def load(p):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if p.suffix == ".glb":
        bpy.ops.import_scene.gltf(filepath=str(p))
    elif p.suffix == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(p))
    else:
        with bpy.data.libraries.load(str(p)) as (s, d):
            d.objects = list(s.objects)
            d.actions = list(s.actions)
        for o in d.objects:
            if o is not None:
                bpy.context.scene.collection.objects.link(o)


def extents():
    """Bounding box of the posed (skinned) bird: some rigs scale their bones, so the rest mesh lies about the size."""
    ms = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for o in ms:
        e = o.evaluated_get(dg)
        m = e.to_mesh()
        pts += [e.matrix_world @ v.co for v in m.vertices]
        e.to_mesh_clear()
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    return lo, hi


info = {}
OUT.mkdir(parents=True, exist_ok=True)
for kind, (path, real, how) in BIRDS.items():
    load(path)
    for o in list(bpy.context.scene.objects):
        if o.type in ("LIGHT", "CAMERA"):
            bpy.data.objects.remove(o)
    # one armature, one mesh: Unreal makes a skeleton per armature and a mesh per object otherwise
    arms = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
    main = max(arms, key=lambda a: len(a.data.bones)) if arms else None
    for o in list(bpy.context.scene.objects):
        if o.type == "ARMATURE" and o is not main:
            bpy.data.objects.remove(o)
        elif o.type == "MESH" and main and not any(m.type == "ARMATURE" and m.object is main for m in o.modifiers):
            bpy.data.objects.remove(o)       # not skinned to the bird (ground discs, helper spheres)
    ms = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if len(ms) > 1:
        bpy.ops.object.select_all(action="DESELECT")
        for o in ms:
            o.select_set(True)
        bpy.context.view_layer.objects.active = ms[0]
        bpy.ops.object.join()
    acts = [a for a in bpy.data.actions if a.frame_range[1] - a.frame_range[0] > 1]
    arm = main
    if arm and acts:
        arm.animation_data_create()
        best = max(acts, key=lambda a: a.frame_range[1] - a.frame_range[0])
        arm.animation_data.action = best
        bpy.context.scene.frame_start, bpy.context.scene.frame_end = int(best.frame_range[0]), int(best.frame_range[1])
    bpy.context.scene.frame_set(bpy.context.scene.frame_start)   # measure the bird as it is animated
    lo, hi = extents()
    d = hi - lo
    horiz = sorted([d.x, d.y])
    size = horiz[1] if how in ("length", "span") else d.z
    s = real / size
    roots = [o for o in bpy.context.scene.objects if o.parent is None]
    # the scale goes on the actor in Unreal: scaling an animated rig here broke the baked bone animation (the
    # re-imported pigeon came back 0.87 m long), so the FBX keeps the original size
    lo, hi = extents()
    for o in roots:
        o.location -= Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    bpy.context.view_layer.update()
    bpy.ops.export_scene.fbx(filepath=str(OUT / f"{kind}.fbx"), use_selection=False, apply_unit_scale=True,
                             object_types={"ARMATURE", "MESH"}, add_leaf_bones=False, bake_anim=True,
                             bake_anim_use_all_actions=False, bake_anim_use_nla_strips=False, path_mode="COPY",
                             embed_textures=True, axis_forward="X", axis_up="Z")
    lo, hi = extents()
    heading = None   # which way the head points (deg, counter-clockwise from +X), from the head bone or the beak end
    if arm:
        hb = [b for b in arm.data.bones if "head" in b.name.lower()]
        if hb:
            import math
            p = arm.matrix_world @ hb[0].head_local
            heading = round(math.degrees(math.atan2(p.y, p.x)), 1)
    info[kind] = dict(heading=heading, bones=[b.name for b in arm.data.bones][:12] if arm else [],size=[round(v, 3) for v in (hi - lo)], ue_scale=round(s, 5), fps=bpy.context.scene.render.fps,
                      frames=[bpy.context.scene.frame_start, bpy.context.scene.frame_end],
                      action=arm.animation_data.action.name if arm and arm.animation_data and arm.animation_data.action else None)
    print(f"[birds] {kind}: {info[kind]}")
(OUT / "birds.json").write_text(json.dumps(info, indent=1))
