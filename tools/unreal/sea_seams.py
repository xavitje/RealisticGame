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
    return [("ref", []),
            ("planes107", [a for a in every if sm_z(a)[0] == "Plane" and -130 < sm_z(a)[1] < -80]),
            ("bed", [a for a in every if -4000 < sm_z(a)[1] < -200]),
            ("oceanmesh", list(unreal.GameplayStatics.get_all_actors_of_class(w, unreal.WaterBodyOcean)))]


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
        for a in S["hidden"]:
            a.set_actor_hidden_in_game(False)
        name, acts = G[k]
        for a in acts:
            a.set_actor_hidden_in_game(True)
        S["hidden"], S["k"], S["pending"] = acts, k, (t + 2.0, name)
        planes = [(round(sm_z(a)[1]), [round(v) for v in a.get_actor_scale3d().to_tuple()]) for a in acts[:6]]
        unreal.log_warning(f"[seams] probe {k} {name}: {len(acts)} actors hidden, first {planes}")
    if S["pending"] and t >= S["pending"][0]:
        unreal.SystemLibrary.execute_console_command(w, "HighResShot 1600x900")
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
