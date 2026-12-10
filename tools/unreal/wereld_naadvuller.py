"""10-12: the Water plugin's ocean mesh shows thin cracks between its tiles (renders/zee/naden_probes*.jpg: no cvar or
hidden actor removes them), and through them the bright sky. A dark deep-water plane 1.5 m under sea level, over the
sea bed's footprint, fills them with water colour. No collision, no shadow (the swim fallback stays zee_water).
  python tools/unreal/run_ue.py wereld_naadvuller "Wereld naadvuller" "zee" --timeout 1800
      "--args=-EnablePlugins=Water,PCG,PCGGeometryScriptInterop -ExecutePythonScript=D:/RG_y/tools/unreal/wereld_naadvuller.py"
"""
import os
import pathlib
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = os.environ["LAB_WORLD_LIB"] = "1"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build_level as bl  # noqa: E402
import build_world_city as bwc  # noqa: E402

SEA, DEPTH = -101.0, 150.0      # cm
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
mel = unreal.MaterialEditingLibrary

m = bl.new_material("M_Zee_Naadvuller")
c = bl.expr(m, unreal.MaterialExpressionConstant3Vector, -300, -100, constant=unreal.LinearColor(0.012, 0.030, 0.032, 1))
r = bl.expr(m, unreal.MaterialExpressionConstant, -300, 40, r=0.9)
mel.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
mel.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
mel.recompile_material(m)
unreal.EditorAssetLibrary.save_loaded_asset(m)

assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
bwc.load_all()
for a in [a for a in eas.get_all_level_actors() if a.get_actor_label() == "zee_naadvuller"]:
    eas.destroy_actor(a)
if os.environ.get("LAB_NAAD_REMOVE"):   # 10-12: it did not change the seams (they are not see-through cracks)
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log_warning("[naad] zee_naadvuller removed; saved")
    unreal.SystemLibrary.quit_editor()
    raise SystemExit
box = None
for a in eas.get_all_level_actors():
    if a.get_actor_label().startswith("zee_oceaan_bed"):
        o, e = a.get_actor_bounds(False)
        b = (o.x - e.x, o.x + e.x, o.y - e.y, o.y + e.y)
        box = b if box is None else (min(box[0], b[0]), max(box[1], b[1]), min(box[2], b[2]), max(box[3], b[3]))
assert box, "no zee_oceaan_bed actors"
p = eas.spawn_actor_from_object(unreal.load_asset("/Engine/BasicShapes/Plane"),
                                unreal.Vector((box[0] + box[1]) / 2, (box[2] + box[3]) / 2, SEA - DEPTH), unreal.Rotator())
p.set_actor_label("zee_naadvuller")
p.set_actor_scale3d(unreal.Vector((box[1] - box[0]) / 100, (box[3] - box[2]) / 100, 1.0))
smc = p.static_mesh_component
smc.set_material(0, m)
smc.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
smc.set_editor_property("cast_shadow", False)
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
unreal.log_warning(f"[naad] zee_naadvuller {[round(v / 100) for v in box]} m at {SEA - DEPTH} cm; saved")
unreal.SystemLibrary.quit_editor()
