"""28-12: 14 harbour tiles were nothing but a strip of grass lying in the water (wrong plan data, gone from tiles.json): takes their actors out of the
Wereld. The meshes stay in the project: to undo, place SM_tile_<k> at the origin as Stad2_<k>.   LAB_KETEN=wereld_havenstrook (wereld_keten.py)"""
import unreal

eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
NAMES = {f"Stad2_{x}_11" for x in (-8, -7, -6, -5, -4, -3, -2, 0, 1, 2, 3, 4, 5, 6)}
gone = []
for a in [a for a in eas.get_all_level_actors() if a.get_actor_label() in NAMES]:
    c = a.static_mesh_component
    assert [str(m.material_slot_name) for m in c.static_mesh.static_materials] == ["Rand_gras"], a.get_actor_label()
    gone.append((a.get_actor_label(), [str(t) for t in a.tags], a.get_package().get_name()))
    assert eas.destroy_actor(a)
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
unreal.log_warning(f"[strook] {len(gone)} of {len(NAMES)} taken out: {gone}")
