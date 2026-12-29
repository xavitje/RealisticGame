"""Floating check in the game itself (-game, not PIE), 90 s (09-12): the player is put on the quay by the Voorhaven test
boat (tag lab_zee_test, from wereld_boot_test.py) so World Partition streams it in, then the boats' height and tilt
(pitch/roll) are logged every second, a screenshot at 60 s, Saved/boot_float_game.json at 90 s, then quit.

  "C:/Program Files/Epic Games/UE_5.8/Engine/Binaries/Win64/UnrealEditor.exe" D:/RealisticGame/unreal/RealismLab/RealismLab.uproject
      /Game/Maps/Wereld -game -windowed -ResX=1600 -ResY=900 -EnablePlugins=Water,PCG,PCGGeometryScriptInterop
      "-ExecCmds=py D:/RG_x/tools/unreal/boot_float_game.py"   (-ExecutePythonScript is editor-only; from Git Bash with MSYS_NO_PATHCONV=1, else /Game/... becomes C:/Program Files/Git/Game/... and a dialog waits)
"""
import json
import pathlib
import unreal

OUT = pathlib.Path(unreal.Paths.project_saved_dir()) / "boot_float_game.json"
S = dict(rows=[], placed=False, shot=False, done=False, t0=None, probe=0)
# 09-12: the sea showed a grid of straight white seams (the water mesh tiles?): after the boat shot at 60 s, one
# shot per suspect from the same spot, each setting undone before the next ("" = nothing changed, the reference)
PROBES = [("ref", "", ""),
          ("tilebounds", "r.Water.WaterMesh.ShowTileBounds 1", "r.Water.WaterMesh.ShowTileBounds 0"),
          ("nomorph", "r.Water.WaterMesh.LODMorphEnabled 0", "r.Water.WaterMesh.LODMorphEnabled 1"),
          ("maxtiles", "r.Water.WaterMesh.MaxDimensionInTiles 4096", ""),
          ("gpuquad", "r.Water.WaterMesh.GPUQuadTree 1", "r.Water.WaterMesh.GPUQuadTree 0"),
          ("noaa", "r.AntiAliasingMethod 0", "r.AntiAliasingMethod 4"),
          ("nolumenrefl", "r.Lumen.Reflections.Allow 0", "r.Lumen.Reflections.Allow 1"),
          ("noSSR", "r.SSR.Quality 0", "r.SSR.Quality 3")]
HAVEN = unreal.Vector(-110.0 * 100, -1200.0 * 100, -101.0)      # plan (-110, 1200) m, sea level -1.01 m


def world():
    for p in unreal.ObjectIterator(unreal.PlayerController):
        w = p.get_world()
        if w and unreal.GameplayStatics.get_player_pawn(w, 0):
            return w, p
    return None, None


def tick(dt):
    if S["done"]:
        return
    w, pc = world()
    if not w:
        return
    t = unreal.GameplayStatics.get_time_seconds(w)
    if not S["placed"]:
        pawn = unreal.GameplayStatics.get_player_pawn(w, 0)
        cam = HAVEN + unreal.Vector(-1800.0, 900.0, 700.0)
        pawn.set_actor_location(cam, False, True)
        pawn.set_actor_enable_collision(False)
        pawn.set_actor_tick_enabled(False)          # hold it in the air by the boat, no falling
        pc.set_control_rotation(unreal.MathLibrary.find_look_at_rotation(cam, HAVEN))
        S["placed"], S["t0"] = True, t
        unreal.log_warning(f"[bootgame] player at {cam}, t {t:.1f}")
        return
    t -= S["t0"]
    S["frames"] = S.get("frames", 0) + 1      # 10-12: fps over the 90 s (the slate tick runs once per frame)
    if not S["rows"] or t - S["rows"][-1]["t"] >= 1.0:
        boats = [a for a in unreal.GameplayStatics.get_all_actors_with_tag(w, "lab_zee_test")]
        S["rows"].append(dict(t=round(t, 1), b={a.get_actor_label() if hasattr(a, "get_actor_label") else a.get_name():
                         [round(a.get_actor_location().z, 1), round(a.get_actor_rotation().pitch, 1), round(a.get_actor_rotation().roll, 1)]
                         for a in boats}))
    if t > 60 and not S["shot"]:
        unreal.SystemLibrary.execute_console_command(w, "HighResShot 1600x900")
        S["shot"] = True
    k = int((t - 62) // 3)          # probe k: set at 62+3k, shot 1.5 s later, undone at the next step
    if 0 <= k <= len(PROBES) and k >= S["probe"]:
        if S["probe"] > 0:
            name, on, off = PROBES[S["probe"] - 1]
            if off:
                unreal.SystemLibrary.execute_console_command(w, off)
        if k < len(PROBES):
            name, on, off = PROBES[k]
            if on:
                unreal.SystemLibrary.execute_console_command(w, on)
            S["pending"] = (t + 1.5, name)
        S["probe"] = k + 1
    if S.get("pending") and t >= S["pending"][0]:
        unreal.SystemLibrary.execute_console_command(w, "HighResShot 1600x900")
        unreal.log_warning(f"[bootgame] probe shot {S['pending'][1]}")
        S["pending"] = None
    if t > 90:
        S["done"] = True
        OUT.write_text(json.dumps(S["rows"]))
        unreal.log_warning(f"[bootgame] {len(S['rows'])} rows; last {S['rows'][-1]}; {S['frames'] / t:.1f} fps")
        unreal.SystemLibrary.execute_console_command(w, "quit")


def safe(dt):
    try:
        tick(dt)
    except Exception as e:      # log once and quit, not a traceback every frame
        S["done"] = True
        unreal.log_error(f"[bootgame] {e!r}")
        unreal.SystemLibrary.execute_console_command(None, "quit")


H = unreal.register_slate_post_tick_callback(safe)
