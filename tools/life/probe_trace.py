"""Niveau 8 diagnosis (GUI task life_probe): cars and people ended up in the ground. For some life actors: their z,
what a trace from above hits there now (with every actor loaded), and the actor that was hit."""
import unreal

eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
wpl = unreal.WorldPartitionBlueprintLibrary
descs = wpl.get_actor_descs()
wpl.load_actors([d.guid for d in descs])
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
life = [a for a in eas.get_all_level_actors() if "leven" in [str(t) for t in a.tags]]
unreal.log(f"[probe] {len(life)} life actors loaded of {len(descs)} descs")
sample = [a for a in life if "Auto_geparkeerd" in str(a.get_folder_path())][:5] + \
         [a for a in life if "Lopers" in str(a.get_folder_path())][:5]
for a in sample:
    p = a.get_actor_location()
    hits = unreal.SystemLibrary.line_trace_multi(world, unreal.Vector(p.x, p.y, p.z + 3000), unreal.Vector(p.x, p.y, p.z - 600),
                                                 unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [a], unreal.DrawDebugTrace.NONE, True)
    out = []
    for h in hits or []:
        t = h.to_tuple()
        act = [v for v in t if isinstance(v, unreal.Actor)]
        comp = [v for v in t if isinstance(v, unreal.PrimitiveComponent)]
        out.append((round(t[4].z / 100, 2), act[0].get_actor_label() if act else "?", comp[0].get_name() if comp else "?"))
    o, e = a.get_actor_bounds(False)
    unreal.log(f"[probe] {a.get_actor_label()} z={p.z / 100:.2f} bounds z {(o.z - e.z) / 100:.2f}..{(o.z + e.z) / 100:.2f} hits {out}")
tiles = [a for a in eas.get_all_level_actors() if isinstance(a, unreal.StaticMeshActor) and "leven" not in [str(x) for x in a.tags]
         and a.get_actor_label().startswith("Tile")][:4]
for a in tiles:
    c = a.static_mesh_component
    sm = c.static_mesh
    bs = sm.get_editor_property("body_setup") if sm else None
    unreal.log(f"[probe] tile {a.get_actor_label()} mesh {sm.get_name() if sm else None} enabled {c.get_collision_enabled()} "
               f"profile {c.get_collision_profile_name()} bodysetup {bs is not None} "
               f"flag {bs.get_editor_property('collision_trace_flag') if bs else None}")
unreal.SystemLibrary.quit_editor()
