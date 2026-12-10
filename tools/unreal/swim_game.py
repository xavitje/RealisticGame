"""Swimming check in -game (10-12, sea-floor Landscape): the player is dropped into the sea in the Voorhaven and then
far outside the piers; every 0.5 s its z and movement mode are logged, a shot at the end of each stay, then quit.
Swimming works when the mode turns to swimming/custom and z follows the (wavy) surface instead of sinking or falling.
  UnrealEditor.exe <uproject> /Game/Maps/Wereld -game -windowed -ResX=1600 -ResY=900
      -EnablePlugins=Water,PCG,PCGGeometryScriptInterop "-ExecCmds=py D:/RG_y/tools/unreal/swim_game.py"
"""
import unreal

SPOTS = [("haven", unreal.Vector(-110.0 * 100, -1150.0 * 100, -60.0)),
         ("buiten", unreal.Vector(-110.0 * 100, -2600.0 * 100, -60.0))]
STAY = 20.0
S = dict(k=-1, t0=None, rows=[], shot=False, done=False)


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
    if S["t0"] is None:
        S["t0"] = t + 15.0          # let streaming settle first
    t -= S["t0"]
    if t < 0:
        return
    pawn = unreal.GameplayStatics.get_player_pawn(w, 0)
    k = int(t // STAY)
    if k >= len(SPOTS):
        S["done"] = True
        for name in ("haven", "buiten"):
            zs = [r[2] for r in S["rows"] if r[0] == name and r[1] > 5]
            modes = sorted({r[3] for r in S["rows"] if r[0] == name and r[1] > 5})
            unreal.log_warning(f"[swim] {name}: z {min(zs):.0f}..{max(zs):.0f} cm after 5 s, modes {modes}")
        unreal.SystemLibrary.execute_console_command(w, "quit")
        return
    name, at = SPOTS[k]
    if k != S["k"]:
        S["k"], S["shot"] = k, False
        pawn.set_actor_location(at, False, True)
        pc.set_control_rotation(unreal.Rotator(-10.0, 90.0, 0.0))
        unreal.log_warning(f"[swim] {name} at {at}")
    tl = t - k * STAY
    if not S["rows"] or tl - S["rows"][-1][1] >= 0.5 or S["rows"][-1][0] != name:
        cm = pawn.get_component_by_class(unreal.CharacterMovementComponent)
        mode = str(cm.movement_mode).split(".")[-1] if cm else "?"
        S["rows"].append((name, round(tl, 1), round(pawn.get_actor_location().z, 1), mode))
    if tl > STAY - 3 and not S["shot"]:
        unreal.SystemLibrary.execute_console_command(w, "HighResShot 1600x900")
        S["shot"] = True


def safe(dt):
    try:
        tick(dt)
    except Exception as e:
        S["done"] = True
        unreal.log_error(f"[swim] {e!r}")
        unreal.SystemLibrary.execute_console_command(None, "quit")


H = unreal.register_slate_post_tick_callback(safe)
