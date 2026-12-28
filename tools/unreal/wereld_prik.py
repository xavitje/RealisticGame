"""Read only: every surface under points of the Wereld, top down, plus the big actors (300 m and more) over them.  LAB_PUNT="x,y[;x,y...]" (m)
LAB_KETEN=wereld_prik (wereld_keten.py)"""
import os

import unreal

eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
actors = eas.get_all_level_actors()
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
PTS = [tuple(map(float, s.split(",")[:2])) for s in os.environ["LAB_PUNT"].split(";")]
for x, y in PTS:
    z, ign = 6000.0, []
    for _ in range(40):
        low = z - 4 if ign else -2000          # after a hit: other actors at the same height (two grounds in one plane flicker)
        hit = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(x * 100, -y * 100, z), unreal.Vector(x * 100, -y * 100, low), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                                     True, ign, unreal.DrawDebugTrace.NONE, True)
        if hit is None:
            if not ign:
                break
            z, ign = low, []
            continue
        h = hit.to_dict()
        m = h["hit_component"].get_material(0) if h["hit_component"] else None
        unreal.log_warning(f"[prik] {x:.0f},{y:.0f} z {h['impact_point'].z / 100:.3f} {h['hit_actor'].get_actor_label() if h['hit_actor'] else '?'} "
                           f"{h['phys_mat'].get_name() if h['phys_mat'] else ''} first material {m.get_name() if m else ''}{' SAME HEIGHT' if ign else ''}")
        if not ign:
            z = h["impact_point"].z + 2
        if not h["hit_actor"]:
            z, ign = z - 4, []
        else:
            ign = ign + [h["hit_actor"]]
# the faces themselves, without collision (28-12: the traces found only water, also on streets)
SP, IDX = unreal.GeometryScript_MeshSpatial, {}


def pick(r, kind):
    return next(v for v in (r if isinstance(r, tuple) else (r,)) if isinstance(v, kind))


def bvh(sm):
    if sm.get_path_name() not in IDX:
        dm = unreal.DynamicMesh()
        unreal.GeometryScript_AssetUtils.copy_mesh_from_static_mesh_v2(sm, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(),
                                                                       unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL), False)
        IDX[sm.get_path_name()] = dm, pick(SP.build_bvh_for_mesh(dm), unreal.GeometryScriptDynamicMeshBVH)
    return IDX[sm.get_path_name()]


faces = 0
for a in actors:
    for c in a.get_components_by_class(unreal.StaticMeshComponent):
        if not c.static_mesh or isinstance(c, unreal.InstancedStaticMeshComponent):
            continue
        t, b = c.get_world_transform(), c.static_mesh.get_bounding_box()
        for x, y in PTS:
            top, low = (t.inverse_transform_location(unreal.Vector(x * 100, -y * 100, z)) for z in (300, -300))
            if not (b.min.x <= top.x <= b.max.x and b.min.y <= top.y <= b.max.y and low.z <= b.max.z and top.z >= b.min.z):
                continue
            dm, tree = bvh(c.static_mesh)
            z = 300.0
            for _ in range(6):                       # every face between 3 m above and 3 m below the street
                q = t.inverse_transform_location(unreal.Vector(x * 100, -y * 100, z))
                h = pick(SP.find_nearest_ray_intersection_with_mesh(dm, tree, q, (low - top).normal(), unreal.GeometryScriptSpatialQueryOptions()), unreal.GeometryScriptRayHitResult)
                z = t.transform_location(h.hit_position).z if h.hit else -999
                if z < -300:
                    break
                faces += 1
                unreal.log_warning(f"[prik] face {x:.0f},{y:.0f} z {z / 100:.3f} {a.get_actor_label()} {c.static_mesh.get_name()} collision {c.get_collision_enabled()}")
                z -= 0.5
assert faces, "no face under any point: this script is blind"
for a in actors:
    o, e = a.get_actor_bounds(False)
    if max(e.x, e.y) < 30000 or max(e.x, e.y) > 1e7:
        continue
    on = [f"{x:.0f},{y:.0f}" for x, y in PTS if abs(o.x / 100 - x) < e.x / 100 and abs(-o.y / 100 - y) < e.y / 100]
    if on:
        c = a.get_component_by_class(unreal.StaticMeshComponent)
        mats = [m.get_name() for m in c.get_materials() if m][:6] if c else []
        unreal.log_warning(f"[prik] big {a.get_actor_label()} z {(o.z - e.z) / 100:.2f}..{(o.z + e.z) / 100:.2f} size {e.x / 50:.0f}x{e.y / 50:.0f} hidden {a.is_hidden_ed()} {a.get_editor_property('hidden')} over {on} {mats}")
