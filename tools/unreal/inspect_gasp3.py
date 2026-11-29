"""M1: variable names of the sample character (to switch it to strafe mode in first person)."""
import unreal
gc = unreal.load_asset("/Game/Blueprints/SandboxCharacter_CMC").generated_class()
cdo = unreal.get_default_object(gc)
names = []
for n in ("WantsToStrafe", "Wants To Strafe", "WantsToAim", "RotationMode", "WantsToSprint", "WantsToWalk", "Gait", "Stance"):
    try:
        v = cdo.get_editor_property(n)
        names.append(f"{n}={v}")
    except Exception as e:
        names.append(f"{n}: -")
unreal.log_warning(f"[g3] {names}")
