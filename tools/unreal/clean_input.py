"""Game M1: remove the Game Animation Sample's debug keys from its input context (IMC_Sandbox): N next pawn,
M next visual (would swap Pieter for a sample mannequin), J teleport, R ragdoll, left mouse takedown (shooting, M2)."""
import unreal

imc = unreal.load_asset("/Game/Input/IMC_Sandbox")
DEBUG = {"IA_NextPawn", "IA_NextVisualOverride", "IA_TeleportToTarget", "IA_TriggerRagdoll", "IA_Takedown"}
maps = lambda: list(imc.get_editor_property("default_key_mappings").get_editor_property("mappings"))   # noqa: E731  (5.8)
assert maps(), "no key mappings found"
gone = []
for m in maps():
    if m.action and m.action.get_name() in DEBUG:
        imc.unmap_key(m.action, m.key)
        gone.append(f"{m.action.get_name()}:{m.key.export_text()}")
unreal.EditorAssetLibrary.save_loaded_asset(imc)
left = {m.action.get_name() for m in maps() if m.action}
assert not (left & DEBUG), f"still mapped: {left & DEBUG}"
unreal.log_warning(f"[input] removed {gone}")
