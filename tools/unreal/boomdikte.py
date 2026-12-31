"""31-12: how thick are the street trees of the Wereld at 1.3 m? Per tree mesh and scale, read only.
  LAB_KETEN=boomdikte LAB_UIT=out.json (GeometryScripting); json: rows of mesh, scale, trunk diameter in cm (mean, widest), height in m, count, example spot (m, city)."""
import json
import math
import os
import pathlib
import re

import unreal

GS_A, GS_Q = unreal.GeometryScript_AssetUtils, unreal.GeometryScript_MeshQueries


DATA = {}


def geometry(sm):
    """(points, triangles) of the source mesh, once per mesh."""
    if sm.get_name() not in DATA:
        dm = unreal.DynamicMesh()
        GS_A.copy_mesh_from_static_mesh_v2(sm, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(),
                                           unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL), False)
        pick = lambda r, kind: next(v for v in (r if isinstance(r, tuple) else (r,)) if isinstance(v, kind))
        v = unreal.GeometryScript_List.convert_vector_list_to_array(pick(GS_Q.get_all_vertex_positions(dm, False), unreal.GeometryScriptVectorList))
        t = unreal.GeometryScript_List.convert_triangle_list_to_array(pick(GS_Q.get_all_triangle_indices(dm, False), unreal.GeometryScriptTriangleList))
        DATA[sm.get_name()] = ([p.to_tuple() for p in v], [q.to_tuple() for q in t])
    return DATA[sm.get_name()]


def cut(sm, z):
    """Diameter of the trunk at height z (cm, mesh space): (mean over 16 directions, widest). The section grows from the points nearest the root."""
    v, tris = geometry(sm)
    pts = []
    for t in tris:
        q = [v[int(i)] for i in t]
        if min(p[2] for p in q) <= z < max(p[2] for p in q):
            for a, b in ((q[0], q[1]), (q[1], q[2]), (q[2], q[0])):
                if (a[2] <= z) != (b[2] <= z):
                    k = (z - a[2]) / (b[2] - a[2])
                    pts.append((a[0] + k * (b[0] - a[0]), a[1] + k * (b[1] - a[1])))
    pts = [p for p in pts if math.hypot(*p) < 250]
    if len(pts) < 6:
        return None
    near = min(pts, key=lambda p: math.hypot(*p))          # only the ring round the root: pieces within 25 cm of each other
    ring, rest, todo = [near], set(pts) - {near}, [near]
    while todo:
        x, y = todo.pop()
        more = [p for p in rest if math.hypot(p[0] - x, p[1] - y) < 25]
        rest.difference_update(more)
        ring += more
        todo += more
    w = []
    for i in range(16):
        c, s = math.cos(math.pi * i / 16), math.sin(math.pi * i / 16)
        q = [x * c + y * s for x, y in ring]
        w.append(max(q) - min(q))
    return sum(w) / 16, max(w)


if os.environ.get("LAB_RIJEN"):          # the rows of an earlier run: no map needed
    out = json.loads(pathlib.Path(os.environ["LAB_RIJEN"]).read_text())
    for r in out:
        sm = unreal.load_asset("/Game/PolderTegels/Meshes/" + r["mesh"]) or unreal.load_asset("/Game/Lab/Meshes/" + r["mesh"])
        d = cut(sm, (130 - r.get("sink", 0)) / r["scale"])
        r["cm"] = d and [round(q * r["scale"]) for q in d]
        unreal.log_warning(f"[kijk] {r['mesh']} x{r['scale']}: {r['n']} trees, trunk {r['cm']} cm, {r['m']} m high")
    pathlib.Path(os.environ["LAB_UIT"]).write_text(json.dumps(out))
else:
    rows = {}
    for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
        g = re.match(r"^Stad2?_(-?\d+_-?\d+)_boom\d+$", a.get_actor_label())
        c = g and a.get_component_by_class(unreal.StaticMeshComponent)
        if c and c.static_mesh:
            s, p = round(a.get_actor_scale3d().z, 1), a.get_actor_location()
            r = rows.setdefault((c.static_mesh.get_name(), s), dict(n=0, spot=[round(p.x / 100, 1), round(-p.y / 100, 1)], tiles=[], sm=c.static_mesh, sink=0))
            r["n"] += 1
            r["sink"] += p.z
            r["tiles"].append(g.group(1))
    out = []
    for (m, s), r in sorted(rows.items(), key=lambda q: -q[1]["n"]):
        d = cut(r["sm"], (130 - r["sink"] / r["n"]) / s)
        b = r["sm"].get_bounding_box()
        out.append(dict(mesh=m, scale=s, n=r["n"], sink=r["sink"] / r["n"], cm=d and [round(q * s) for q in d], m=round((b.max.z * s + r["sink"] / r["n"]) / 100, 1), spot=r["spot"], tiles=sorted(set(r["tiles"]))))
        unreal.log_warning(f"[kijk] {m} x{s}: {r['n']} trees, trunk {out[-1]['cm']} cm, {out[-1]['m']} m high, e.g. {r['spot']}")
    pathlib.Path(os.environ["LAB_UIT"]).write_text(json.dumps(out))
