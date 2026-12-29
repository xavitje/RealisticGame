"""Free Sketchfab props for the museum (assets/museum_props/*.glb, credits in CREDITS.md).

In Blender: load(name) imports a .glb once and returns its parts as one hidden template; place() copies it into the
scene for the renders. The building export does not take them along: museum.py writes their spots to museum.json
("props") and tools/unreal/build_grey_city.py places the .glb meshes imported in Unreal there.

Run alone to measure every prop (size, faces):  blender -b --factory-startup -P tools/buildings/museum_props.py
-> assets/museum_props/sizes.json
With -- --unreal: also one joined mesh per prop, bottom centre on the origin and 1 m tall, for Unreal
-> unreal/export/<museum|basis>/props/<name>.glb (Unreal then scales each copy by its target height in metres).
"""
import json
import math
import pathlib

import bpy
from mathutils import Matrix, Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
DIR = ROOT / "assets" / "museum_props"
EXT = ROOT / "assets" / "props_ext"      # the city props (tankstations, marina, scrapyard): EXT/<name>/<name>.glb|.gltf
_cache = {}
_packs = {}
_stripped = set()


# Unreal-only material fixes (Rafi 13-12: dark, faceted sinks; black dryer): Unreal reads a missing glTF metallicFactor
# as 1 (full metal), a 0.1 roughness ceramic mirrors the dark room, and the urinal's spec/gloss source exports IOR 1000.
UE_MAT = {"wc_wastafel": {"Roughness": 0.35}, "wc_handdroger": {"Metallic": 0.0, "Roughness": 0.45},
          "wc_urinoir": {"Roughness": 0.3, "IOR": 1.5, "Metallic": 0.0},
          "buit_masker": {"Roughness": 0.45}}      # a polished gold scan mirrored the red velvet: blood red (13-12)
# 13-12 game shots: the basin stayed dark and faceted at 9.7k fallback tris with metallic 0 / roughness 0.35, so its
# imported normals point into the bowl; for Unreal they are recomputed outwards and shaded smooth
UE_RENORMAL = {"wc_wastafel"}
KEEP_LOOSE = {"slagboom"}      # long thin parts that belong (the barrier arm: few vertices, 7 m from the cabinet)


def _strip_strays(meshes):
    """City props (downloads): delete loose parts that reach far outside the model in plan, such as a sailing yacht's
    rope line running hundreds of metres into the sky. Only x/y are tested, so a tall mast stays."""
    import bmesh
    import numpy as np
    pts = np.array([tuple(o.matrix_world @ v.co)[:2] for o in meshes for v in o.data.vertices])
    lo, hi = np.percentile(pts, 1, axis=0), np.percentile(pts, 99, axis=0)
    pad = (hi - lo) * 0.5 + 0.1
    lo, hi = lo - pad, hi + pad
    gone = 0
    for o in meshes:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        mw, seen, kill = o.matrix_world, set(), []
        for v in bm.verts:
            if v in seen:
                continue
            island, i = [v], 0
            seen.add(v)
            while i < len(island):
                for e in island[i].link_edges:
                    w = e.other_vert(island[i])
                    if w not in seen:
                        seen.add(w)
                        island.append(w)
                i += 1
            if any(not (lo[0] <= c.x <= hi[0] and lo[1] <= c.y <= hi[1]) for c in (mw @ u.co for u in island)):
                kill += island
        if kill:
            bmesh.ops.delete(bm, geom=kill, context="VERTS")
            bm.to_mesh(o.data)
            gone += len(kill)
        bm.free()
    if gone:
        print(f"[props] removed {gone} stray vertices (loose parts outside the model)", flush=True)


def safe(name):
    """File/asset name of a prop: "office:19" -> "office_19" (no ':' or ',' on Windows / in Unreal paths)."""
    return name.replace(":", "_").replace(",", "_")


def _tree(o):
    return [o] + [d for c in o.children for d in _tree(c)]


def _bbox(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs if o.type == "MESH" for c in o.bound_box]
    return (Vector([min(p[i] for p in pts) for i in range(3)]), Vector([max(p[i] for p in pts) for i in range(3)]))


def _pick(objs, pack, spec):
    """The parts "0,3-5" of a pack, numbered as in inventory.json (museum_inventory.py). Matched by size, not by name:
    Blender renames objects whose names are already taken (two packs with an "Object_2")."""
    level = [o for o in objs if o.parent is None]
    while len(level) == 1 and level[0].children:
        level = list(level[0].children)
    inv = json.loads((DIR / "inventory.json").read_text())[pack]
    want = []
    for r in spec.split(","):
        a, _, b = r.partition("-")
        want += range(int(a), int(b or a) + 1)
    free = [p for p in level if any(o.type == "MESH" for o in _tree(p))]
    out = []
    for i in want:
        size = Vector(inv[i]["size"])
        p = min(free, key=lambda q: (Vector(_bbox(_tree(q))[1] - _bbox(_tree(q))[0]) - size).length)
        free.remove(p)
        out += [o for o in _tree(p) if o.type == "MESH"]
    return out


# 29-12 ("de slagboom werkt niet"): the barrier in its cabinet, the arm up to the joint and the end past it, so the game can lift it
# (LabBarrier.cpp). Under a 2.7 m ceiling a 3.3 m arm cannot stand up: as on real car park barriers the end stays level.
ARM_AT, ARM_JOINT = Vector((-0.616, -0.098, 2.446)), 2.9      # the axle in the model's own frame; from there to the joint along -y


def _barrier(objs, part):
    """(meshes, lo, hi) of slagboom:kast, :arm or :knik; the box of the arms is one as high as the cabinet on their hinge, so they
    take the same height and turn round their origin."""
    import bmesh
    arm = [o for o in objs if o.type == "MESH" and o.name.startswith("pCube3")]
    box = [o for o in objs if o.type == "MESH" and o not in arm]
    lo, hi = _bbox(box)
    if part == "kast":
        return box, lo, hi
    hinge = ARM_AT - Vector((0, ARM_JOINT if part == "knik" else 0, 0))
    out = []
    for o in arm:
        c = o.copy()
        c.data = o.data.copy()
        c.data.transform(o.matrix_world)
        c.parent, c.matrix_world = None, Matrix.Identity(4)
        bm = bmesh.new()
        bm.from_mesh(c.data)
        r = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=ARM_AT - Vector((0, ARM_JOINT, 0)),
                                   plane_no=(0, -1, 0), clear_outer=part == "arm", clear_inner=part == "knik")
        if o.name == "pCube3_lambert2_0":                       # the beam; the others are flat stickers
            bmesh.ops.holes_fill(bm, edges=[e for e in r["geom_cut"] if isinstance(e, bmesh.types.BMEdge)], sides=0)
        bm.to_mesh(c.data)
        bm.free()
        if len(c.data.polygons):
            o.users_collection[0].objects.link(c)
            out.append(c)
    bpy.context.view_layer.update()
    return out, hinge, hinge + Vector((0, 0, hi.z - lo.z))


def load(name):
    """Import <name>.glb into a hidden collection; returns (objects, bbox min, bbox max) in its own frame.
    "pack:0,3-5" takes only those parts of the pack (numbers from inventory.json)."""
    if name in _cache:
        return _cache[name]
    pack, _, spec = name.partition(":")
    if pack not in _packs:
        before = set(bpy.data.objects)
        src = DIR / f"{pack}.glb"
        if not src.exists():
            src = next((EXT / pack).glob(f"{pack}.gl*"), None) or next((EXT / pack).glob("*.gl*"))
        bpy.ops.import_scene.gltf(filepath=str(src))
        objs = [o for o in bpy.data.objects if o not in before]
        coll = bpy.data.collections.new(f"Prop_{pack}")
        for o in objs:
            for c in list(o.users_collection):
                c.objects.unlink(o)
            coll.objects.link(o)
        _packs[pack] = objs
    objs = _packs[pack]
    if spec in ("kast", "arm", "knik"):
        _cache[name] = _barrier(objs, spec)
        return _cache[name]
    meshes = _pick(objs, pack, spec) if spec else [o for o in objs if o.type == "MESH"]
    if not spec and not (DIR / f"{pack}.glb").exists() and pack not in _stripped | KEEP_LOOSE:
        _strip_strays(meshes)
        _stripped.add(pack)
    lo, hi = _bbox(meshes)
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
        w = m @ o.matrix_world
        c.parent = None              # a copy kept the template's parent: its transform came on top (a 300 m forestay)
        c.matrix_world = w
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
        for mod in [md for md in c.modifiers if md.type == "ARMATURE"]:   # rigged models (modern_wooden_cabinet):
            c.modifiers.remove(mod)                                      # Unreal must get a static mesh
        c.matrix_world = Matrix.Identity(4)
        bpy.context.scene.collection.objects.link(c)
        parts.append(c)
    for c in parts:
        c.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    if len(parts) > 1:
        bpy.ops.object.join()
    j = bpy.context.view_layer.objects.active
    j.name = j.data.name = f"SM_prop_{safe(name)}"
    if name in UE_RENORMAL:
        import bmesh
        if j.data.has_custom_normals:
            bpy.ops.mesh.customdata_custom_splitnormals_clear()
        bm = bmesh.new()
        bm.from_mesh(j.data)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)     # the 65k-vertex split seams
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(j.data)
        bm.free()
        j.data.shade_smooth()
    for mat in {ms.material for ms in j.material_slots if ms.material and ms.material.use_nodes} if name in UE_MAT else ():
        for nd in [nd for nd in mat.node_tree.nodes if nd.type == "BSDF_PRINCIPLED"]:
            for k, v in UE_MAT[name].items():
                nd.inputs[k].default_value = v
    if j.data.shape_keys:
        j.shape_key_clear()          # a shape key (Poly Haven rims) makes Unreal's glTF import a skeletal mesh
    bpy.ops.export_scene.gltf(filepath=str(out_dir / f"{safe(name)}.glb"), use_selection=True, export_format="GLB",
                              export_apply=True, export_skins=False, export_animations=False)
    bpy.data.objects.remove(j)


def main():
    """Sizes of every prop; with --unreal also the Unreal meshes of what each building places (museum.json, basis.json
    "props") -> unreal/export/<building>/props/ (import_basis.py, LAB_BUILDING=<building>)."""
    import sys
    unreal = "--unreal" in sys.argv
    out = {}
    names = [f.stem for f in sorted(DIR.glob("*.glb"))]
    used = {}
    for bname in ("museum", "basis"):
        bj = ROOT / "unreal" / "export" / bname / f"{bname}.json"
        if bj.exists():
            j = json.loads(bj.read_text())
            used[bname] = {p["file"] for p in j.get("props", []) + j.get("loot", [])}     # loot: wereld_heist.py ALabLoot
    names += sorted({n for u in used.values() for n in u if ":" in n})   # the single parts of packs in use
    names += sorted({n for u in used.values() for n in u} - set(names))  # props_ext models a building uses (stap 21)
    for n in names:
        meshes, lo, hi = load(n)
        out[n] = dict(size=[round(v, 3) for v in hi - lo], lo=[round(v, 3) for v in lo],
                      faces=sum(len(o.data.polygons) for o in meshes), parts=len(meshes))
        print(f"[props] {n}: {out[n]}", flush=True)
        # Unreal gets only what a building places (a whole 141-part pack would break Nanite's 64-section limit)
        for bname, u in used.items() if unreal else ():
            if n in u:
                d = ROOT / "unreal" / "export" / bname / "props"
                d.mkdir(parents=True, exist_ok=True)
                for_unreal(n, d)
    (DIR / "sizes.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
