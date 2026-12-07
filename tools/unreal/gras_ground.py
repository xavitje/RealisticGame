"""Grass v2 (07-12): the ground under and beyond the 3D blades (M_Field instances of the lawns and the pasture/verge
slots) darkened to the blades' colour, so past the blade fade (~30 m) there is no lighter band. Idempotent: the tint is
set from the recipe tables (build_district.FIELD, polder_rand_field Rand_gras) times DIM, not from the current value.
  LAB_UEPROJ=... python tools/unreal/run_ue.py gras_ground "Gras grond" "x" --cmd tools/unreal/gras_ground.py
Re-run after build_district.py (polder) or polder_rand_field.py, which set the undimmed tint again.
"""
import unreal

# measured 07-12 in the binnenstad game shot: blades at 20 m sRGB (0.47, 0.51, 0.34), bare M_Field lawn beyond (0.68, 0.69, 0.59)
DIM = (0.55, 0.6, 0.45)
LAWN = (0.84, 0.95, 0.74)                      # polder_rand_field: MI_Real_grass = Rand_gras recipe
FIELD = dict(P_wei=(0.84, 0.95, 0.74), P_wei2=(0.8, 0.93, 0.72), P_maai=(1.05, 1.05, 0.85), P_ver=(1, 1, 1),
             P_berm=(0.66, 0.76, 0.52), PF_maistop=(1, 1, 1))     # build_district.FIELD tints of the zode slots
TARGETS = {f"/Game/{d}/Materials/Instances/MI_Real_grass": LAWN for d in ("StadTegels", "Stad2Tegels")}
TARGETS.update({f"/Game/PolderTegels/Materials/Instances/MI_{k}": v for k, v in FIELD.items()})
mel = unreal.MaterialEditingLibrary
for path, tint in TARGETS.items():
    mi = unreal.load_asset(path)
    if mi is None:
        unreal.log_warning(f"[ue] {path} missing")
        continue
    t = [a * b for a, b in zip(tint, DIM)]
    mel.set_material_instance_vector_parameter_value(mi, "Tint", unreal.LinearColor(*t, 1.0))
    unreal.EditorAssetLibrary.save_loaded_asset(mi)
    unreal.log_warning(f"[ue] gras ground {path.rsplit('/', 1)[-1]}: tint {[round(x, 3) for x in t]}")
