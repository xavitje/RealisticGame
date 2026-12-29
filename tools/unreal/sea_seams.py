"""The white seam grid on the sea in -game (10-12): the 8 render probes of boot_float_game.py (tile bounds, LOD morph,
tile cap, GPU quadtree, TSR, Lumen reflections, SSR) left it. This probes the GEOMETRY under the clear water instead:
from the boat spot, a shot as it is, then with each suspect group hidden in turn (and shown again):
  planes107  the 100 m static water planes at -1.07 m (v1 city, swim fallback), 6 cm under the sea surface
  bed        every static mesh between -2 and -40 m (the ocean_test bed planes, the mud floor)
  oceanmesh  the ocean actor itself hidden (what remains white is not the water mesh)
Each probe: hide at 40+6k s, HighResShot 2 s later; quits after the last. Logs every Plane-mesh actor's z and size.
  UnrealEditor.exe <uproject> /Game/Maps/Wereld -game -windowed -ResX=1600 -ResY=900
      -EnablePlugins=Water,PCG,PCGGeometryScriptInterop "-ExecCmds=py D:/RG_y/tools/unreal/sea_seams.py"
"""
import unreal

HAVEN = unreal.Vector(-110.0 * 100, -1200.0 * 100, -101.0)      # plan (-110, 1200) m, the boat spot of boot_float_game
S = dict(placed=False, t0=None, k=-1, pending=None, done=False, hidden=[])


def sm_z(a):
    c = a.get_component_by_class(unreal.StaticMeshComponent)
    return (c.static_mesh.get_name() if c and c.static_mesh else None), a.get_actor_location().z


def groups(w):
    every = unreal.GameplayStatics.get_all_actors_of_class(w, unreal.StaticMeshActor)
    if ROUND == "5":     # round 5: every static mesh near sea level (not only "Plane"), e.g. a zee_water that still shows
        near = [a for a in every if -130 < sm_z(a)[1] < -60]
        if not S.get("logged"):
            S["logged"] = True
            unreal.log_warning(f"[seams] near sea level: {sorted({(sm_z(a)[0], a.get_name()[:40], a.is_hidden_ed() if hasattr(a, 'is_hidden_ed') else '', a.hidden if hasattr(a, 'hidden') else '') for a in near})[:30]}")
        return [("ref", []), ("near", near)]
    if ROUND == "2":     # round 2: the water mesh's own render switches (cvar on, shot, cvar off)
        return [(on, (on, off)) for on, off in CVARS]
    return [("ref", []),
            ("planes107", [a for a in every if sm_z(a)[0] == "Plane" and -130 < sm_z(a)[1] < -80]),
            ("bed", [a for a in every if -4000 < sm_z(a)[1] < -200]),
            ("oceanmesh", list(unreal.GameplayStatics.get_all_actors_of_class(w, unreal.WaterBodyOcean)))]


# LAB_SHOTCMD: e.g. "shot" (the plain viewport grab) instead of HighResShot, to tell a capture artefact from the game
SHOT = __import__("os").environ.get("LAB_SHOTCMD", "HighResShot 1600x900")
# round 1 (10-12): hiding the -1.07 planes, the bed or the ocean actor left the seams as they were
ROUND = __import__("os").environ.get("LAB_SEAMS", "2")   # "2" = the cvar rounds
# round 2: wireframe/LOD levels/TessFactorBias 2/LODScaleBias 2/no occlusion culling/rebuild per frame: no change.
# round 3: the shading side (shadow pages, single-layer-water passes, Lumen), each (on, off)
# round 3: shadow pages, SLW tiled composite/refraction/reflection, Lumen GI, fog: no change. A dark plane 1.5 m under
# the sea (wereld_naadvuller.py) did not change them either: not see-through cracks. Round 4: what draws them at all
CVARS = [("", ""), ("r.Water.WaterMesh.EnableRendering 0", "r.Water.WaterMesh.EnableRendering 1"),
         ("r.Water.FreezeWaves 1", "r.Water.FreezeWaves 0"),
         ("r.Water.WaterInfo.RenderMethod 1", "r.Water.WaterInfo.RenderMethod 2"),
         ("r.Water.WaterInfo.ForceUpdateWaterInfoNextFrames 10", ""),
         ("ShowFlag.Translucency 0", "ShowFlag.Translucency 1")]


def tick(dt):
    if S["done"]:
        return
    w = pc = None
    for p in unreal.ObjectIterator(unreal.PlayerController):
        if p.get_world() and unreal.GameplayStatics.get_player_pawn(p.get_world(), 0):
            w, pc = p.get_world(), p
    if not w:
        return
    t = unreal.GameplayStatics.get_time_seconds(w)
    if not S["placed"]:
        pawn = unreal.GameplayStatics.get_player_pawn(w, 0)
        cam = HAVEN + unreal.Vector(-1800.0, 900.0, 700.0)
        pawn.set_actor_location(cam, False, True)
        pawn.set_actor_enable_collision(False)
        pawn.set_actor_tick_enabled(False)
        pc.set_control_rotation(unreal.MathLibrary.find_look_at_rotation(cam, HAVEN))
        S["placed"], S["t0"] = True, t
        return
    t -= S["t0"]
    G = groups(w)
    k = int((t - 40) // 6)
    if 0 <= k < len(G) and k > S["k"]:
        name, acts = G[k]
        if ROUND == "2":
            if S["hidden"] and S["hidden"][1]:      # undo the previous probe
                unreal.SystemLibrary.execute_console_command(w, S["hidden"][1])
            if acts[0]:
                unreal.SystemLibrary.execute_console_command(w, acts[0])
        else:
            for a in S["hidden"]:
                a.set_actor_hidden_in_game(False)
            for a in acts:
                a.set_actor_hidden_in_game(True)
        S["hidden"], S["k"], S["pending"] = acts, k, (t + 2.0, name)
        unreal.log_warning(f"[seams] probe {k} {name!r}")
    if S["pending"] and t >= S["pending"][0]:
        unreal.SystemLibrary.execute_console_command(w, SHOT)
        unreal.log_warning(f"[seams] shot {S['pending'][1]}")
        S["pending"] = None
    if t > 40 + 6 * len(G) + 1:
        S["done"] = True
        unreal.SystemLibrary.execute_console_command(w, "quit")


def safe(dt):
    try:
        tick(dt)
    except Exception as e:
        S["done"] = True
        unreal.log_error(f"[seams] {e!r}")
        unreal.SystemLibrary.execute_console_command(None, "quit")


H = unreal.register_slate_post_tick_callback(safe)
