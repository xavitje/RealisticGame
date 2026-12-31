"""What costs the frames in a shop: stand still at one spot, take one thing away at a time and measure 5 s each.

In a running game (-game, window in front, r.VSync 0, t.MaxFPS 0): py D:/RealisticGame/tools/unreal/fps_winkel.py
Wait until the shop is loaded (a minute on the same spot) first; do not move while it runs (about 45 s).
Prints "[fps] <what is off>: <fps> (<ms>, worst <ms>)"; everything is put back after each step.
Known (30-12): the cashiers are bald after a run until you leave the shop and come back; cause not found, only seen after this script.
"""
import unreal

WAIT, MEASURE, NEAR = 2.0, 5.0, 4000.0      # s to settle, s to measure, cm around the player


def comps(cls):
    """The visible ones of the running game near the player (the editor's own objects have no owner here)."""
    out = []
    for c in unreal.ObjectIterator(cls):
        o = c.get_owner()
        if o and not o.get_name().startswith("Default") and c.is_visible() \
                and o.get_world() == W and c.get_world_location().distance(AT) < NEAR:
            out.append(c)
    return out


def translucent(c):
    ms = [m for m in c.get_materials() if m]
    base = [m.get_base_material() for m in ms]
    return bool(base) and all(b and b.get_editor_property("blend_mode") == unreal.BlendMode.BLEND_TRANSLUCENT for b in base)


def hide(cs):
    for c in cs:
        c.set_visibility(False)
    return lambda: [c.set_visibility(True) for c in cs]


def cvar(name, off):
    old = unreal.SystemLibrary.get_console_variable_string_value(name)
    unreal.SystemLibrary.execute_console_command(ME, f"{name} {off}")
    return lambda: unreal.SystemLibrary.execute_console_command(ME, f"{name} {old}")


def clerks_off():
    at = [p.get_actor_location() for p in PAWNS if p.actor_has_tag("lab_clerk")]
    cs = [c for c in comps(unreal.MeshComponent) if min((c.get_owner().get_actor_location().distance(a) for a in at), default=1e9) < 120
          and isinstance(c, (unreal.SkeletalMeshComponent, unreal.GroomComponent))]
    unreal.log_warning(f"[fps] {len(at)} cashiers, {len(cs)} parts")
    return hide(cs)


PAWNS = [p for p in unreal.ObjectIterator(unreal.Pawn)
         if not p.get_name().startswith("Default") and p.get_component_by_class(unreal.LabPlayerComponent)]
ME = [p for p in PAWNS if p.is_player_controlled()][0]
W, AT = ME.get_world(), ME.get_actor_location()
STEPS = [("nothing", lambda: lambda: None),
         ("cashiers", clerks_off),
         ("hair", lambda: cvar("r.HairStrands.Enable", 0)),
         ("glass", lambda: hide([c for c in comps(unreal.StaticMeshComponent) if translucent(c)])),
         ("lamps", lambda: hide(comps(unreal.LocalLightComponent))),
         ("nothing (check)", lambda: lambda: None)]
S = {"i": -1, "t": 0.0, "ms": [], "back": lambda: None}


def finish():
    S["back"]()
    S["back"] = lambda: None
    unreal.unregister_slate_post_tick_callback(S["h"])


def tick(dt):
    try:
        S["t"] += dt
        if S["i"] >= 0 and WAIT < S["t"] <= WAIT + MEASURE:
            S["ms"].append(dt * 1000)
        if S["i"] >= 0 and S["t"] <= WAIT + MEASURE:
            return
        if S["ms"]:
            ms = sorted(S["ms"])
            avg = sum(ms) / len(ms)
            unreal.log_warning(f"[fps] {STEPS[S['i']][0]}: {1000 / avg:.1f} ({avg:.1f} ms, worst {ms[-1]:.1f} ms)")
        S["back"]()
        S["back"] = lambda: None
        S["i"] += 1
        if S["i"] == len(STEPS):
            unreal.log_warning("[fps] done")
            finish()
            return
        S["back"] = STEPS[S["i"]][1]()
        S["t"], S["ms"] = 0.0, []
    except Exception as e:      # never leave the shop half hidden
        unreal.log_warning(f"[fps] stopped: {e!r}")
        finish()


S["h"] = unreal.register_slate_post_tick_callback(tick)
