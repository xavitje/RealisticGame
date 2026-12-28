"""Read only: every surface under points of the Wereld, top down, plus the big actors (300 m and more) over them.  LAB_PUNT="x,y[;x,y...]" (m)
LAB_KETEN=wereld_prik (wereld_keten.py)"""
import os

import unreal

eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
actors = eas.get_all_level_actors()
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
PTS = [tuple(map(float, s.split(",")[:2])) for s in os.environ["LAB_PUNT"].split(";")]
for x, y in PTS:
    z = 6000.0
    for _ in range(12):
        hit = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(x * 100, -y * 100, z), unreal.Vector(x * 100, -y * 100, -2000), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                                     True, [], unreal.DrawDebugTrace.NONE, True)
        if hit is None:
            break
        h = hit.to_dict()
        m = h["hit_component"].get_material(0) if h["hit_component"] else None
        unreal.log_warning(f"[prik] {x:.0f},{y:.0f} z {h['impact_point'].z / 100:.2f} {h['hit_actor'].get_actor_label() if h['hit_actor'] else '?'} "
                           f"{h['phys_mat'].get_name() if h['phys_mat'] else ''} first material {m.get_name() if m else ''}")
        z = h["impact_point"].z - 1
for a in actors:
    o, e = a.get_actor_bounds(False)
    if max(e.x, e.y) < 30000 or max(e.x, e.y) > 1e7:
        continue
    on = [f"{x:.0f},{y:.0f}" for x, y in PTS if abs(o.x / 100 - x) < e.x / 100 and abs(-o.y / 100 - y) < e.y / 100]
    if on:
        c = a.get_component_by_class(unreal.StaticMeshComponent)
        mats = [m.get_name() for m in c.get_materials() if m][:6] if c else []
        unreal.log_warning(f"[prik] big {a.get_actor_label()} z {(o.z - e.z) / 100:.2f}..{(o.z + e.z) / 100:.2f} size {e.x / 50:.0f}x{e.y / 50:.0f} hidden {a.is_hidden_ed()} {a.get_editor_property('hidden')} over {on} {mats}")
