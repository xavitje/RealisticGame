"""Read only: every lamp light and every actor with a lamp post within LAB_STRAAL m (default 75) of LAB_PLEIN (default the Museumplein), to find posts
without a light.  LAB_KETEN=wereld_pleinlampen (wereld_keten.py, GeometryScripting)
A post = faces of a pole material over 2.5 m high; it is dark when no light hangs within 1.5 m."""
import math
import os

import unreal

A, Q, SEL, TRI = unreal.GeometryScript_AssetUtils, unreal.GeometryScript_MeshQueries, unreal.GeometryScript_MeshSelection, unreal.GeometryScriptMeshSelectionType.TRIANGLES
PX, PY = map(float, os.environ.get("LAB_PLEIN", "-745,92").split(","))
R = float(os.environ.get("LAB_STRAAL", "75"))


def pick(r, kind):
    return next(v for v in (r if isinstance(r, tuple) else (r,)) if isinstance(v, kind))


lights, posts, seen = [], [], 0
for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
    for c in a.get_components_by_class(unreal.PointLightComponent):
        p = c.get_world_location() / 100
        if math.hypot(p.x - PX, -p.y - PY) < R and p.z > 2.5:
            lights.append((round(p.x, 1), round(-p.y, 1), a.get_actor_label()))
    o, e = a.get_actor_bounds(False)
    if abs(o.x / 100 - PX) > e.x / 100 + R or abs(-o.y / 100 - PY) > e.y / 100 + R:
        continue
    for c in a.get_components_by_class(unreal.StaticMeshComponent):
        sm = c.static_mesh
        idx = [i for i, m in enumerate(sm.static_materials) if any(w in str(m.material_slot_name).lower() for w in ("pole", "lamp", "lantaarn"))] if sm else []
        if not idx:
            continue
        seen += 1
        n = c.get_instance_count() if isinstance(c, unreal.InstancedStaticMeshComponent) else 0
        frames = [c.get_instance_transform(i, True) for i in range(n)] if n else [c.get_world_transform()]
        dm = unreal.DynamicMesh()
        A.copy_mesh_from_static_mesh_v2(sm, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(),
                                        unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL), False)
        pts = []
        for i in idx:
            ids = pick(SEL.convert_mesh_selection_to_index_array(dm, pick(SEL.select_mesh_elements_by_material_id(dm, i, TRI), unreal.GeometryScriptMeshSelection)), unreal.Array)
            pts += [next(v for v in Q.get_triangle_positions(dm, t) if isinstance(v, unreal.Vector)) for t in ids]
        for f in frames:
            groups = []
            for q in pts:
                w = f.transform_location(q) / 100
                if math.hypot(w.x - PX, -w.y - PY) > R:
                    continue
                g = next((g for g in groups if math.hypot(w.x - g[0], -w.y - g[1]) < 1.2), None)
                if g:
                    g[2] = max(g[2], w.z)
                else:
                    groups.append([w.x, -w.y, w.z])
            posts += [(round(x, 1), round(y, 1), round(z, 1), a.get_actor_label(), sm.get_name()) for x, y, z in groups if z > 2.5]
dark = [p for p in posts if min((math.dist(p[:2], q[:2]) for q in lights), default=99) > 1.5]
unreal.log_warning(f"[plein] {len(lights)} lights, {len(posts)} posts in {seen} meshes, {len(dark)} posts without a light, "
                   f"{sum(min((math.dist(p[:2], q[:2]) for p in posts), default=99) > 1.5 for q in lights)} lights without a post")
for p in dark:
    unreal.log_warning(f"[plein] dark {p}")
