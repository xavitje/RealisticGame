"""Game M2: fire kick, reload and hit reactions (UE5 mannequin) retargeted to Pieter's body, for ULabBodyAnimInstance's
action layer. Based on retarget_hold.py (Game M1: the UE5 mannequin's rifle/pistol aim poses retargeted to Pieter's body (RTG_Manny_to_Pieter, made by
tools/people/retarget.py), for ULabBodyAnimInstance. Rafi 29-11: with the raw mannequin pose ("compatible skeleton") the
fingers stayed open and the torso collapsed after lowering the weapon.
  python tools/unreal/run_ue.py retarget_actions "Acties" "retarget" --cmd tools/unreal/retarget_actions.py"""
import unreal

eal = unreal.EditorAssetLibrary
reg = unreal.AssetRegistryHelpers.get_asset_registry()
# aim (right mouse) and low ready (weapon held forward at the hip while walking about)
A = "/Game/Characters/Mannequins/Anims/"
SRC = [A + "Rifle/MM_Rifle_Fire", A + "Pistol/MM_Pistol_Fire", A + "Rifle/MM_Rifle_Reload", A + "Pistol/MM_Pistol_Reload",
       A + "Rifle/HitReact/MM_HitReact_Front_Lgt_01", A + "Rifle/HitReact/MM_HitReact_Front_Lgt_02",
       A + "Rifle/HitReact/MM_HitReact_Back_Med_01", A + "Rifle/HitReact/MM_HitReact_Front_Med_01"]
OUT = "/Game/Anim/Pieter/Action"
for p in SRC:
    out = f"{OUT}/{p.rsplit('/', 1)[1]}_Pieter"
    if eal.does_asset_exist(out):
        eal.delete_asset(out)
anims = [reg.get_asset_by_object_path(p + "." + p.rsplit("/", 1)[1]) for p in SRC]
src = unreal.load_asset("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple")
tgt = unreal.load_asset("/Game/MetaHumans/Pieter_Heist/Body/SKM_Pieter_Heist_BodyMesh")
rtg = unreal.load_asset("/Game/Anim/RTG_Manny_to_Pieter")
assert src and tgt and rtg
res = unreal.IKRetargetBatchOperation.duplicate_and_retarget(anims, src, tgt, rtg, search="", replace="", prefix="",
                                                             suffix="_Pieter", target_path=OUT, include_referenced_assets=False)
eal.save_directory(OUT, only_if_is_dirty=False, recursive=True)
for p in SRC:
    out = f"{OUT}/{p.rsplit('/', 1)[1]}_Pieter"
    assert eal.does_asset_exist(out), f"missing {out}"
    unreal.log_warning(f"[action] {out}")
