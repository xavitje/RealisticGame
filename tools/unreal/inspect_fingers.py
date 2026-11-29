"""M1: do the hold poses bend the fingers (rotation of index_02_r vs the reference pose)?"""
import unreal

al = unreal.AnimationLibrary
for p in ("/Game/Anim/Pieter/Hold/MF_Rifle_Idle_ADS_Pieter", "/Game/Characters/Mannequins/Anims/Rifle/MF_Rifle_Idle_ADS"):
    a = unreal.load_asset(p)
    out = []
    for b in ("index_02_r", "index_02_l", "hand_r"):
        try:
            t = al.get_bone_pose_for_time(a, b, 0.0, False)
            out.append(f"{b} {t.rotation.rotator()}")
        except Exception as e:
            out.append(f"{b}: {e}")
    unreal.log_warning(f"[fing] {p.rsplit('/',1)[1]}: {out}")
