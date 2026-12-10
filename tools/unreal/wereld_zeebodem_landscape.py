"""10-12: an invisible sea-floor Landscape under the ocean (Rafi's choice: "Onzichtbare zeebodem (C++)"). The Water
plugin's CPU queries (boat buoyancy, LabSwimComponent) read the water depth ONLY from an ALandscape under the ocean, else
r.Water.OceanFallbackDepth: without one, the ocean's target_wave_mask_depth (30 m) left the waves at 20 % everywhere.
Same profile as the zee_oceaan_bed planes (ocean_test.py): 6 m deep (z -6 m) up to plan y 1000 (harbour, basins), then
25 m deeper per km, flat at z -37 m from y 2240 out (36 m of water: full waves). 50 m quads, 8 x 2 components of 63
quads: plan x -12600..12600, plan y 600..6900. Material M_Lab_Onzichtbaar (fully masked): no look, only height and
collision. Needs ULabWorldTools::CreateLandscapeFromHeights (RealismLab C++, 10-12).
  python tools/unreal/run_ue.py wereld_zeebodem_ls "Wereld zeebodem landscape" "zee" --timeout 2400
      "--args=-EnablePlugins=Water,PCG,PCGGeometryScriptInterop -ExecutePythonScript=D:/RG_y/tools/unreal/wereld_zeebodem_landscape.py"
"""
import os
import pathlib
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = os.environ["LAB_WORLD_LIB"] = "1"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build_world_city as bwc  # noqa: E402

LABEL = "zee_bodem_landscape"
Q, CX, CY = 50.0, 8, 2                      # m per quad, components (63 quads each)
X0, Y_FAR = -12600.0, 6900.0                # plan m: vertex (0, 0) is the far west-seaward corner
NX, NY = CX * 63 + 1, CY * 63 + 1


def floor_z(plan_y):
    """m, world z of the sea floor at plan y (the zee_oceaan_bed profile, capped at 36 m of water)."""
    return max(-37.0, -6.0 - 0.025 * max(0.0, plan_y - 1000.0))


assert floor_z(900) == -6.0 and floor_z(1400) == -16.0 and floor_z(5000) == -37.0
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
bwc.load_all()
for a in eas.get_all_level_actors():
    if a.get_actor_label().startswith(LABEL) or (isinstance(a, unreal.LandscapeProxy) and LABEL in a.get_actor_label()):
        eas.destroy_actor(a)
heights = []
for j in range(NY):                         # UE y = -plan y: row j runs from plan Y_FAR towards the coast
    plan_y = Y_FAR - j * Q
    heights += [floor_z(plan_y) * 100.0] * NX
world = unreal.EditorLevelLibrary.get_editor_world()
ls = unreal.LabWorldTools.create_landscape_from_heights(
    world, unreal.Vector(X0 * 100.0, -Y_FAR * 100.0, 0.0), Q * 100.0, CX, CY, heights,
    unreal.load_asset("/Game/Stad/Materials/M_Lab_Onzichtbaar"), 2)
assert ls, "CreateLandscapeFromHeights failed (log)"
ls.set_actor_label(LABEL)
n = 0
for a in eas.get_all_level_actors():
    if isinstance(a, unreal.LandscapeProxy) and a is not ls:
        a.set_actor_label(f"{LABEL}_{n}")
        n += 1
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
p = unreal.Vector(-110.0 * 100, -1200.0 * 100, 0.0)            # the harbour boat spot
unreal.log_warning(f"[zeebodem_ls] {NX}x{NY} verts, {n} streaming proxies; height at haven "
                   f"{ls.get_height_at_location(p) if hasattr(ls, 'get_height_at_location') else '?'}; saved")
unreal.SystemLibrary.quit_editor()
