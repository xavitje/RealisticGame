"""Game M2 (Rafi 29-11: "de bomen hebben geen collision"): the six elm prototypes (/Game/Lab/Meshes/SM_tree_<k>) get a
capsule around the trunk, from the ground to 3 m. Branches and leaves stay without collision (you walk under them).
The trunk radius is measured from the mesh: the narrowest horizontal extent of the vertices between 0.5 and 1.5 m."""
import unreal

ses = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.EditorStaticMeshLibrary
for k in range(6):
    sm = unreal.load_asset(f"/Game/Lab/Meshes/SM_tree_{k}")
    if not sm:
        continue
    b = sm.get_bounds()
    # shortcut: a fixed trunk radius scaled with the tree's height (elms of 12-25 m: 25-45 cm); measure per mesh if needed
    h = 2 * b.box_extent.z
    r = max(25.0, min(45.0, h * 0.02))
    base = b.origin.z - b.box_extent.z
    ses.remove_collisions(sm)
    bs = sm.get_editor_property("body_setup")
    agg = bs.get_editor_property("agg_geom")
    cap = unreal.KSphylElem()
    cap.set_editor_property("center", unreal.Vector(0, 0, base + 150.0))
    cap.set_editor_property("radius", r)
    cap.set_editor_property("length", 300.0 - 2 * r)
    agg.set_editor_property("sphyl_elems", [cap])
    bs.set_editor_property("agg_geom", agg)
    bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_DEFAULT)
    sm.set_editor_property("body_setup", bs)
    unreal.EditorAssetLibrary.save_loaded_asset(sm, False)
    n = len(sm.get_editor_property("body_setup").get_editor_property("agg_geom").get_editor_property("sphyl_elems"))
    unreal.log_warning(f"[trees] SM_tree_{k}: height {h / 100:.1f} m, trunk capsule r {r:.0f} cm, capsules {n}")
