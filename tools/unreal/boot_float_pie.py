"""Floating check in play (09-12): Simulate in the Wereld with the test boats of wereld_boot_test.py (tag lab_zee_test),
logs every boat's height once a second for 32 s and takes a screenshot of the Voorhaven boat at 20 s.
Writes Saved/boot_float.json (rows: t, z per boat in cm) and Screenshots/.../boot_pie.png.

  python tools/unreal/run_ue.py boot_pie "Boot drijven" "zee" --front --timeout 1500
      --task script:D:/RG_x/tools/unreal/boot_float_pie.py "--args=-EnablePlugins=Water,PCG,PCGGeometryScriptInterop"
(-ExecutePythonScript and the script: task both quit when the script returns: the first quit is skipped, as shoot_polder.py)
"""
import json
import os
import pathlib
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = "1"
os.environ["LAB_WORLD_LIB"] = "1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import build_world_city as bwc  # noqa: E402

eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
assert bwc.les.load_level(bwc.MAP)
boats = [a for a in eas.get_all_level_actors() if "lab_zee_test" in [str(t) for t in a.tags]]
assert boats, "no test boats: run wereld_boot_test.py first"
b = next((a for a in boats if "haven" in a.get_actor_label()), boats[0])
p = b.get_actor_location()
cam = unreal.Vector(p.x - 900, p.y - 900, p.z + 350)
ues.set_level_viewport_camera_info(cam, unreal.MathLibrary.find_look_at_rotation(cam, p))
unreal.log_warning(f"[boot] {len(boats)} boats, camera on {b.get_actor_label()}; simulate")
for a in boats:      # diagnosis: what the buoyancy has to work with
    bc = a.get_component_by_class(unreal.BuoyancyComponent)
    d = bc.get_editor_property("buoyancy_data") if bc else None
    smc = a.static_mesh_component
    unreal.log_warning(f"[boot] {a.get_actor_label()}: buoyancy {bool(bc)}, pontoons {len(d.get_editor_property('pontoons')) if d else '-'}, "
                       f"coef {d.get_editor_property('buoyancy_coefficient') if d else '-'}, collision {smc.get_collision_enabled()}, "
                       f"overlap events {smc.get_editor_property('generate_overlap_events')}, profile {smc.get_collision_profile_name()}")
les.editor_play_simulate()
S = dict(t0=None, rows=[], shot=False, done=False)


def tick(dt):
    if S["done"]:
        return
    w = ues.get_game_world()
    if not w:
        return
    t = unreal.GameplayStatics.get_time_seconds(w)    # world time: the ~90 s PIE load does not count
    if not S["rows"] or t - S["rows"][-1]["t"] >= 1.0:
        acts = unreal.GameplayStatics.get_all_actors_with_tag(w, "lab_zee_test")
        S["rows"].append(dict(t=round(t, 1), z={a.get_actor_label(): round(a.get_actor_location().z, 1) for a in acts}))
        if len(S["rows"]) in (5, 15, 25):      # the boats stream in late (World Partition): not at the first rows
            for a in acts:
                bc = a.get_component_by_class(unreal.BuoyancyComponent)
                inw = [f"{n}={getattr(bc, n)()}" for n in ("is_in_water_body", "is_overlapping_water_body") if bc and hasattr(bc, n)]
                unreal.log_warning(f"[boot] t {t:.0f}: {a.get_actor_label()} z {a.get_actor_location().z:.0f}, {inw}, "
                                   f"overlaps {[o.get_name() for o in a.get_overlapping_actors()]}")
    if t > 20 and not S["shot"]:
        unreal.AutomationLibrary.take_high_res_screenshot(1600, 900, "boot_pie.png")
        S["shot"] = True
    if t > 32:
        S["done"] = True
        (pathlib.Path(unreal.Paths.project_saved_dir()) / "boot_float.json").write_text(json.dumps(S["rows"]), encoding="utf-8")
        unreal.log_warning(f"[boot] {len(S['rows'])} rows written; last {S['rows'][-1]}")
        les.editor_request_end_play()
        _real.quit_editor()


H = unreal.register_slate_post_tick_callback(tick)
_real = unreal.SystemLibrary


class _Once:
    """unreal.SystemLibrary with the first quit_editor() (init_unreal's, after this script) ignored."""
    def __getattr__(self, k):
        if k == "quit_editor":
            def skip():
                unreal.SystemLibrary = _real
            return skip
        return getattr(_real, k)


unreal.SystemLibrary = _Once()
