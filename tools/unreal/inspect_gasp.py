"""M1: does the Game Animation Sample character load in RealismLab (missing references, interfaces, components)?"""
import unreal

for p in ("/Game/Blueprints/SandboxCharacter_CMC", "/Game/Blueprints/SandboxCharacter_CMC_ABP", "/Game/Blueprints/PC_Sandbox",
          "/Game/Blueprints/GM_Sandbox", "/Game/Blueprints/RetargetedCharacters/BP_Manny"):
    a = unreal.load_asset(p)
    unreal.log_warning(f"[gasp] {p}: {a.get_class().get_name() if a else 'MISSING'}")
    if isinstance(a, unreal.Blueprint):
        gc = unreal.load_object(None, f"{p}.{p.split('/')[-1]}_C")
        cdo = unreal.get_default_object(gc) if gc else None
        if cdo:
            comps = [c.get_name() + ":" + c.get_class().get_name() for c in cdo.get_components_by_class(unreal.ActorComponent)] if isinstance(cdo, unreal.Actor) else []
            unreal.log_warning(f"[gasp]   parent {gc.get_super_class().get_name() if hasattr(gc,'get_super_class') else '?'} comps {comps[:20]}")
