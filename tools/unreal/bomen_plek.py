"""31-12: where every tree of the Wereld really stands (they were moved off the roads in several rounds) -> LAB_BOMEN=<json> [[mesh, x, y, scale], ...] in city metres."""
import json
import os

import unreal

out = []
for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
    m = isinstance(a, unreal.StaticMeshActor) and a.static_mesh_component.static_mesh
    if m and "_boom" in a.get_actor_label():
        p = a.get_actor_location()
        out.append([m.get_name(), round(p.x / 100, 2), round(-p.y / 100, 2), round(a.get_actor_scale3d().x, 2)])
json.dump(out, open(os.environ["LAB_BOMEN"], "w"))
unreal.log_warning(f"[bomen] {len(out)} trees written")
