"""29-12: the classic lanterns of the museum (prop straatlantaarn, museum.py) were no lamp posts for wereld_straatlicht.py and stayed dark at night: the same light,
and the glowing glass where the mesh has a glass slot.  Run again: removes its own actors first.   LAB_KETEN=wereld_museumlicht (wereld_keten.py, map open)
  LAB_STAP5=kijk: only report"""
import math
import os

import unreal

os.environ["LAB_NO_AUTORUN"] = os.environ["LAB_LIGHT_LIB"] = "1"
import wereld_straatlicht as ws  # noqa: E402

TAG = "lab_museumlicht"
LOOK = os.environ.get("LAB_STAP5") == "kijk"
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
acts = eas.get_all_level_actors()
if not LOOK:
    for a in [a for a in acts if TAG in [str(t) for t in a.tags]]:
        eas.destroy_actor(a)
acts = [a for a in eas.get_all_level_actors()]
lights = [c.get_world_location() / 100 for a in acts for c in a.get_components_by_class(unreal.PointLightComponent)]
for a in acts:
    for c in a.get_components_by_class(unreal.StaticMeshComponent):
        if not c.static_mesh or "straatlantaarn" not in c.static_mesh.get_name().lower():
            continue
        slots = [str(n) for n in c.get_material_slot_names()]
        top = c.static_mesh.get_bounding_box().max.z
        n = c.get_instance_count() if isinstance(c, unreal.InstancedStaticMeshComponent) else 0
        for t in [c.get_instance_transform(i, True) for i in range(n)] if n else [c.get_world_transform()]:
            p = t.transform_location(unreal.Vector(0, 0, top * 0.87)) / 100          # the middle of the lantern
            d = min((math.dist((p.x, p.y), (q.x, q.y)) for q in lights), default=99)
            unreal.log_warning(f"[museumlicht] {a.get_actor_label()} {c.static_mesh.get_name()} {a.get_name()}.{c.get_name()} ({p.x:.1f},{-p.y:.1f},{p.z:.1f}) nearest light {d:.1f} m, slots {slots}, "
                               f"{[m.get_name() if m else None for m in c.get_materials()]}")
            if not LOOK and d > 2:
                b = eas.spawn_actor_from_class(unreal.StaticMeshActor, p * 100)
                b.set_actor_label(f"Museumlicht_{p.x:.0f}_{-p.y:.0f}")
                b.tags = [TAG, ws.NIGHT]
                ws.point(b, (p.x, -p.y, p.z), ws.LAMP)
                lights.append(p)                 # the prop is there twice at the same spot: one light
        if not LOOK:
            for i, s in enumerate(slots):
                if "glas" in s.lower() or "glass" in s.lower():
                    a.modify()
                    c.set_material(i, ws.glow_material())
if not LOOK:
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)       # removed actors too
mine = [a for a in eas.get_all_level_actors() if TAG in [str(t) for t in a.tags]]
unreal.log_warning(f"[museumlicht] {len(mine)} lights: {[a.get_actor_label() for a in mine]}")
