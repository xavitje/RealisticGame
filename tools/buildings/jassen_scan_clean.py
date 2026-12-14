"""Stap 21: the coat scan for the base's hallway ("jackets 8k" by Kv3D, Sketchfab, CC-BY) without its scanned wall.
The wall is the light cream surface round the coats: faces of that colour (sampled from the texture at their UV
centre) reached from the scan's outer edge are deleted, then stray islands. -> assets/props_ext/jassen/jassen.glb

Run: blender -b --factory-startup -P tools/buildings/jassen_scan_clean.py
"""
import math
import pathlib
import bmesh
import bpy
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / "assets" / "props_ext" / "jassen_scan" / "jassen_scan.glb"
OUT = ROOT / "assets" / "props_ext" / "jassen" / "jassen.glb"


def wall_colour(c):
    """The cream wall: light, warm, little saturation (the beige puffer jacket is darker and greyer)."""
    r, g, b = c
    mx, mn = max(c), min(c)
    return mx > 0.62 and r >= g >= b - 0.02 and (mx - mn) < 0.28 and r - b > 0.05


def main():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    bpy.ops.import_scene.gltf(filepath=str(SRC))
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    gone = kept = 0
    wall_pts = []
    for o in meshes:
        img = next(n.image for m in o.data.materials for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image)
        w, h = img.size
        px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, img.channels)[..., :3]
        bm = bmesh.new()
        bm.from_mesh(o.data)
        uvl = bm.loops.layers.uv.active
        bm.faces.ensure_lookup_table()
        wall = set()
        for f in bm.faces:
            u = sum(l[uvl].uv.x for l in f.loops) / len(f.loops) % 1.0
            v = sum(l[uvl].uv.y for l in f.loops) / len(f.loops) % 1.0
            c = px[min(int(v * h), h - 1), min(int(u * w), w - 1)]
            if wall_colour(tuple(float(x) for x in c)):
                wall.add(f.index)
        # flood from the outer edge through wall-coloured faces only
        seen = {f.index for f in bm.faces if f.index in wall and any(e.is_boundary for e in f.edges)}
        todo = list(seen)
        while todo:
            f = bm.faces[todo.pop()]
            for e in f.edges:
                for g in e.link_faces:
                    if g.index in wall and g.index not in seen:
                        seen.add(g.index)
                        todo.append(g.index)
        wall_pts += [tuple(o.matrix_world @ bm.faces[i].calc_center_median()) for i in seen]
        bmesh.ops.delete(bm, geom=[bm.faces[i] for i in seen], context="FACES")
        # stray islands under 300 faces (wall crumbs)
        bm.faces.ensure_lookup_table()
        left, isl = set(range(len(bm.faces))), []
        while left:
            s = left.pop()
            comp, todo = {s}, [s]
            while todo:
                f = bm.faces[todo.pop()]
                for e in f.edges:
                    for g in e.link_faces:
                        if g.index in left:
                            left.discard(g.index)
                            comp.add(g.index)
                            todo.append(g.index)
            isl.append(comp)
        small = [bm.faces[i] for c in isl if len(c) < 300 for i in c]
        bmesh.ops.delete(bm, geom=small, context="FACES")
        gone += len(seen) + len(small)
        kept += len(bm.faces)
        bm.to_mesh(o.data)
        bm.free()
    # the scanned wall leant: turn the coats so its plane (PCA of the deleted faces) is upright, facing -y
    from mathutils import Matrix, Vector
    P = np.array(wall_pts)
    c = P.mean(0)
    d = P - c
    cov = d.T @ d / len(d)                            # 3x3: smallest eigenvector = the wall normal
    w_, v_ = np.linalg.eigh(cov.astype(np.float64))
    n = Vector(v_[:, 0])
    if n.y > 0:
        n = -n
    q = n.rotation_difference(Vector((0, -1, 0)))
    up = q @ Vector((0, 0, 1))
    roll = math.atan2(up.x, up.z)                      # keep the coats hanging straight down after the turn
    R = Matrix.Rotation(-roll, 4, Vector((0, -1, 0))) @ q.to_matrix().to_4x4()
    for o in meshes:
        o.data.transform(R @ o.matrix_world)
        o.parent = None
        o.matrix_world = Matrix.Identity(4)
    wall_y = max((R @ Vector(p_)).y for p_ in P[:: max(1, len(P) // 2000)])
    ys = sorted(v.co.y for o in meshes for v in o.data.vertices)
    back = ys[int(len(ys) * 0.98)]                     # the coats' back, ignoring wall crumbs
    print(f"[jassen] wall normal {tuple(round(v, 3) for v in n)}, back of the coats y {back:.3f} (wall at {wall_y:.3f})", flush=True)
    for o in meshes:                                   # crumbs behind the coats' back go
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().y > back + 0.02], context="FACES")
        bm.to_mesh(o.data)
        bm.free()
    # the scan comes unlit (KHR_materials_unlit): in Unreal that drew the coats as black silhouettes (stap 21). Rebuild
    # each material as a plain rough Principled BSDF on the same image
    for mat in {s.material for o in meshes for s in o.material_slots if s.material}:
        img = next(n.image for n in mat.node_tree.nodes if n.type == "TEX_IMAGE")
        nt = mat.node_tree
        nt.nodes.clear()
        tex, bsdf, out = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeBsdfPrincipled"), nt.nodes.new("ShaderNodeOutputMaterial")
        tex.image = img
        bsdf.inputs["Roughness"].default_value = 0.85
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(OUT), use_selection=True, export_format="GLB", export_apply=True)
    print(f"[jassen] deleted {gone} wall faces, kept {kept}", flush=True)


main()
