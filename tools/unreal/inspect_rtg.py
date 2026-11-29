"""M1: which chains does RTG_Manny_to_Pieter map (are the fingers in it)? And do the ADS anims move the fingers?"""
import unreal

rtg = unreal.load_asset("/Game/Anim/RTG_Manny_to_Pieter")
c = unreal.IKRetargeterController.get_controller(rtg)
tgt = c.get_ik_rig(unreal.RetargetSourceOrTarget.TARGET)
rc = unreal.IKRigController.get_controller(tgt)
chains = [str(ch.chain_name) for ch in rc.get_retarget_chains()]
unreal.log_warning(f"[rtg] target chains {chains}")
for ch in chains:
    try:
        src = c.get_source_chain(ch)
    except Exception as e:
        src = f"? {e}"
    unreal.log_warning(f"[rtg] {ch} <- {src}")
