"""28-12: round the old town the new ground (Stad2_<k>_grond) lies at the same height as the old Wijk tile (Tile_<k>) and they flicker. The new one has the
kerbs and must win: its actor goes to z = 6 mm wherever a Tile_<k> lives. No mesh changes. Run it again after wereld_grond3.py (that places at z 0).
  LAB_KETEN=wereld_twee_lagen (wereld_keten.py, GeometryScripting)    LAB_STAP2=kijk: read only: the pairs, the faces of the old tiles 3 to 60 cm high
  (LAB_UIT=out.json, m, city frame) and everything on the line LAB_LIJN="x,y,x,y,half width"      LAB_STAP2=terug: the old heights back
The old heights are in assets/street/stad2/grond_hoogte.json."""
import json
import math
import os
import pathlib

import unreal

LIFT = 0.6          # cm
F = pathlib.Path(__file__).resolve().parents[2] / "assets" / "street" / "stad2" / "grond_hoogte.json"
STEP = os.environ.get("LAB_STAP2", "til")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
have = {a.get_actor_label(): a for a in eas.get_all_level_actors()}
pairs = {k: have[f"Stad2_{k}_grond"] for k in (n[5:] for n in have if n.startswith("Tile_")) if f"Stad2_{k}_grond" in have}
assert pairs, "no old tile under any new ground"


def pick(r, kind):
    return next(v for v in (r if isinstance(r, tuple) else (r,)) if isinstance(v, kind))


def low_faces(k):
    """Upward triangles of the old tile between 3 and 60 cm."""
    c = have[f"Tile_{k}"].static_mesh_component
    dm, L, Q = unreal.DynamicMesh(), unreal.GeometryScript_List, unreal.GeometryScript_MeshQueries
    unreal.GeometryScript_AssetUtils.copy_mesh_from_static_mesh_v2(c.static_mesh, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(),
                                                                   unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL), False)
    at = c.get_world_location()
    V = [(v.x + at.x, -v.y - at.y, v.z + at.z) for v in pick(L.convert_vector_list_to_array(pick(Q.get_all_vertex_positions(dm, False), unreal.GeometryScriptVectorList)), unreal.Array)]
    low = [3 <= v[2] <= 60 for v in V]
    out = []
    for t in pick(L.convert_triangle_list_to_array(pick(Q.get_all_triangle_indices(dm, False), unreal.GeometryScriptTriangleList)), unreal.Array):
        if t.x >= 0 and low[t.x] and low[t.y] and low[t.z]:
            a, b, c3 = V[t.x], V[t.y], V[t.z]
            u, w = [b[i] - a[i] for i in range(3)], [c3[i] - a[i] for i in range(3)]
            n = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0])
            if abs(n[2]) > 0.7 * math.sqrt(sum(q * q for q in n)) > 0:
                out.append([[round(q / 100, 3) for q in p] for p in (a, b, c3)])
    return out


if STEP == "kijk":
    faces = {}
    for k in sorted(pairs):
        faces[k] = low_faces(k)
        unreal.log_warning(f"[lagen] {k}: new ground z {pairs[k].get_actor_location().z:.2f} cm, old {have[f'Tile_{k}'].static_mesh_component.static_mesh.get_path_name()}, {len(faces[k])} low faces")
        unreal.SystemLibrary.collect_garbage()
    json.dump(faces, open(os.environ["LAB_UIT"], "w"))
    if os.environ.get("LAB_LIJN"):
        ax, ay, bx, by, half = map(float, os.environ["LAB_LIJN"].split(","))
        d = math.hypot(bx - ax, by - ay)
        ux, uy = (bx - ax) / d, (by - ay) / d
        for n, a in sorted(have.items()):
            o, e = a.get_actor_bounds(False)
            x, y, r = o.x / 100, -o.y / 100, max(e.x, e.y) / 100
            s, w = (x - ax) * ux + (y - ay) * uy, -(x - ax) * uy + (y - ay) * ux
            if r < 12 and -30 < s < d + 30 and abs(w) < 30 and (o.z + e.z) > 10:
                hit = -r < s < d + r and abs(w) < half + r
                unreal.log_warning(f"[lagen] {'ON THE LINE' if hit else 'near'} {n} along {s:.1f} aside {w:.1f} radius {r:.1f} top {(o.z + e.z) / 100:.1f} at ({x:.1f},{y:.1f}) yaw {a.get_actor_rotation().yaw:.0f}")
else:
    old = json.loads(F.read_text()) if F.exists() else {}
    pk = []
    for k, a in pairs.items():
        p = a.get_actor_location()
        old.setdefault(k, round(p.z, 4))
        z = old[k] if STEP == "terug" else LIFT
        if abs(p.z - z) > 1e-3:
            a.set_actor_location(unreal.Vector(p.x, p.y, z), False, True)
            assert abs(a.get_actor_location().z - z) < 1e-3, k
            pk.append(a.get_package())
    F.write_text(json.dumps(old, indent=1))
    if pk:
        assert unreal.EditorLoadingAndSavingUtils.save_packages(pk, False)
    unreal.log_warning(f"[lagen] {len(pk)} of {len(pairs)} new grounds set to {'the old height' if STEP == 'terug' else f'{LIFT} cm'}, saved")
