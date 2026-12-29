"""What stands within 12 m of the candidate places of the Drissi cars (Saved/drissi_kandidaten.json): Saved/drissi_ruimte.json = [mesh, x, y, z, half size x, y, height, yaw].

  python tools/unreal/run_ue.py drissi_ruimte "Drissi Works" "ruimte" --cmd tools/unreal/drissi_ruimte.py"""
import json
import math
import pathlib

import unreal

SAVED = pathlib.Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()))
C = [v[:2] for v in json.loads((SAVED / "drissi_kandidaten.json").read_text()).values()]
assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/Wereld")
wpl = unreal.WorldPartitionBlueprintLibrary
wpl.load_actors([d.guid for d in wpl.get_actor_descs()])
out, size = [], {}
for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
    if "drissi" in [str(t) for t in a.tags]:
        continue
    for c in a.get_components_by_class(unreal.StaticMeshComponent):
        sm = c.static_mesh
        if not sm:
            continue
        n = sm.get_name()
        if n not in size:
            b = sm.get_bounds()
            size[n] = (b.box_extent.x, b.box_extent.y, b.box_extent.z, b.origin.x, b.origin.y, b.origin.z)
        e = size[n]
        T = [c.get_instance_transform(i, True) for i in range(c.get_instance_count())] if isinstance(c, unreal.InstancedStaticMeshComponent) else [c.get_world_transform()]
        for t in T:
            t = t[1] if isinstance(t, tuple) else t
            p, s = t.translation, t.scale3d
            if e[0] * s.x < 1200 and e[1] * s.y < 1200 and any(math.hypot(p.x - q[0], p.y - q[1]) < 1200 for q in C):
                m = t.transform_location(unreal.Vector(e[3], e[4], e[5]))
                out.append([n, *(round(v) for v in (p.x, p.y, m.z - e[2] * s.z, e[0] * s.x, e[1] * s.y, 2 * e[2] * s.z, t.rotation.rotator().yaw, m.x, m.y))])
(SAVED / "drissi_ruimte.json").write_text(json.dumps(out))
unreal.log_warning(f"[drissi] {len(out)} things near {len(C)} places")
