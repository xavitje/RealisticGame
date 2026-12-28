"""28-12: the city's 100 m water planes (build_grey_city.py) stop at y=-1000; tile 5_-11 now has the Amstel between the Ringweg bridge and the
polder. Copies the plane of 5_-10 (material, tags, collision) one tile south. Safe to run again.   LAB_KETEN=wereld_water_rand (wereld_keten.py)"""
import unreal

eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
planes = {}
for a in eas.get_all_level_actors():
    p = a.get_actor_location()
    if "lab_water" in [str(t) for t in a.tags] and abs(p.z + 107) < 3 and abs(a.get_actor_scale3d().x - 100) < 1:
        planes[round((p.x - 5000) / 10000), round((-p.y - 5000) / 10000)] = a
unreal.log_warning(f"[water] {len(planes)} planes, below y=-1000: {sorted(k for k in planes if k[1] < -10)}")
if (5, -11) not in planes:
    b = eas.duplicate_actor(planes[5, -10], None, unreal.Vector(0, 10000, 0))
    b.set_actor_label("Water_5_-11")
    p = b.get_actor_location()
    assert abs(p.y - 105000) < 1, p
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log_warning(f"[water] Water_5_-11 at {p.x / 100:.0f},{-p.y / 100:.0f},{p.z / 100:.2f}, tags {[str(t) for t in b.tags]}; saved")
