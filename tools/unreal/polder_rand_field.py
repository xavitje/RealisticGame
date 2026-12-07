"""The rand.py ring ground on M_Field (Rafi 05-12: "flat glossy lime" around the polder test tiles): the four Rand_gras
instances of /Game/Stad (import_basis.py, LAB_BUILDING=rand) re-parented to /Game/PolderTegels M_Field with the polder
grass layers. Run after build_district.py (LAB_TILES=polder, which makes M_Field) and again after any rand re-import:
  LAB_UEPROJ=... python tools/unreal/run_ue.py rand_field "Rand M_Field" "rand" --cmd tools/unreal/polder_rand_field.py
"""
import os
import pathlib
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = "1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import build_level as bl  # noqa: E402

bl.G = "/Game/PolderTegels"            # the scan textures are already there (build_district)
# rand material -> (scan A, scan B, share of B, Size m, Macro m, Tint), as build_district.FIELD
RAND = dict(Rand_gras=("Grass001", "Grass002", 0.4, 2.0, 28, (0.84, 0.95, 0.74)),
            Rand_gras_vet=("Grass002", "Grass001", 0.2, 2.0, 22, (0.8, 0.93, 0.72)),
            Rand_gras_maai=("Grass003", "Grass001", 0.6, 2.0, 30, (1.05, 1.05, 0.85)),
            Rand_gras_sloot=("Grass003", "withered_grass", -0.3, 2.0, 8, (0.85, 0.88, 0.8)))
RAND = {f"/Game/Stad/Materials/Instances/MI_Rand_{k}": v for k, v in RAND.items()}    # import_basis: MI_<Building>_<material>
# the city lawns (parks, courtyards, verges) as the approved pasture, not the Grass004 scan (Rafi 07-12: "nog geen mooi gras")
RAND.update({f"/Game/{d}/Materials/Instances/MI_Real_grass": RAND["/Game/Stad/Materials/Instances/MI_Rand_Rand_gras"]
             for d in ("StadTegels", "Stad2Tegels")})
field = unreal.load_asset("/Game/PolderTegels/Materials/M_Field")
assert field, "M_Field missing: run build_district.py with LAB_TILES=polder first"
done = []
for path, (a, b, w, size, macro, tint) in RAND.items():
    name = path.rsplit("/", 1)[-1]
    mi = unreal.load_asset(path)
    if mi is None:
        unreal.log_warning(f"[ue] {path} missing")
        continue
    ta, tb = bl.scan_textures(a), bl.scan_textures(b)
    bl.mel.set_material_instance_parent(mi, field)
    for k, v in dict(DiffA=ta["diff"], NormA=ta["nor"], RoughA=ta["rough"], DiffB=tb["diff"], NormB=tb["nor"],
                     RoughB=tb["rough"]).items():
        bl.mel.set_material_instance_texture_parameter_value(mi, k, v)
    for k, v in dict(Size=size, Macro=macro, BLo=0.5 - 0.25 * w, BHi=0.75 - 0.25 * w, Desat=0.35).items():
        bl.mel.set_material_instance_scalar_parameter_value(mi, k, float(v))
    bl.mel.set_material_instance_vector_parameter_value(mi, "Tint", unreal.LinearColor(*tint, 1.0))
    bl.eal.save_loaded_asset(mi)
    done.append(name)
unreal.log_warning(f"[ue] rand on M_Field: {done}")
