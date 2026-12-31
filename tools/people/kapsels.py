"""The barber's haircuts (Rafi 31-12): bind the grooms the crowd already wears to the players' own heads.

Run: python tools/unreal/run_ue.py kapsels "kapsels" "grooms op de hoofden van de spelers" --cmd tools/people/kapsels.py
Makes /Game/MetaHumans/Kapsels/<key>_<man> (GroomBindingAsset); keys as in LabShop.cpp CutList. Nothing existing is changed,
so undoing it is deleting that folder. The game sets groom + binding on the Hair component (ULabPlayerComponent::ShowHair).
"""
import pathlib
import re

import unreal

OUT = "/Game/MetaHumans/Kapsels"
CUTS = dict(buzzcut=("Ineke", "Hair_S_BuzzCut"), krullen_fade=("Sem", "Hair_S_CurlyFade"), lok=("Bram", "Hair_M_SideSweptFringe"),
            laagjes=("Daan", "Hair_M_Layered"), bob=("Henk", "Hair_S_BobLayered"), kroes=("Lotte", "Hair_S_Coil"),
            staart=("Fatima", "Hair_S_LowPonytail"), vlechten=("Mila", "Hair_S_UpdoBraids"))
# everybody you can play as (31-12); their outfits share one head
MEN = re.findall(r'\{TEXT\("(\w+)"\), TEXT\("\w+"\)\}', (pathlib.Path(__file__).resolve().parents[2] /
                 "unreal/RealismLab/Source/RealismLab/LabSave.cpp").read_text(encoding="utf-8").split("LabCast[]")[1].split("};")[0])
assert len(MEN) == 14, MEN

unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(["/Game/MetaHumans"], True)
eal = unreal.EditorAssetLibrary


def load(path):
    a = unreal.load_asset(path)
    assert a, f"missing {path}"
    return a


for man in MEN:
    face = load(f"/Game/MetaHumans/{man}_Heist/Face/SKM_{man}_Heist_FaceMesh")
    for key, (donor, name) in CUTS.items():
        d = f"/Game/MetaHumans/{donor}/Grooms/{name}"
        groom, ref = load(d), load(d + "_Binding")
        path = f"{OUT}/{key}_{man}"
        # to make one again: close Unreal and delete its file (deleting it here leaves the file, and Unreal saves <path>1, 31-12)
        if eal.does_asset_exist(path):
            continue
        # the groom sits on the donor's head: without that head as source it stays at the donor's height (a bob in the neck, 31-12)
        src, num = load(f"/Game/MetaHumans/{donor}/Face/SKM_{donor}_FaceMesh"), ref.get_editor_property("num_interpolation_points")
        b = unreal.GroomLibrary.create_new_groom_binding_asset_with_path(path, groom, face, num, src, ref.get_editor_property("matching_section"))
        assert b and b.get_path_name().split(".")[0] == path, f"no binding {path}: {b}"
        eal.save_loaded_asset(b)
        unreal.log(f"[ue] kapsel {path}: source {src.get_name()}, {num} points")

# the colour parameters ShowHair sets must exist in the hair material
mi = load("/Game/MetaHumans/Pieter_Heist/Grooms/MI_WI_Hair_S_PulledBack_Hair")
names = [str(n) for n in unreal.MaterialEditingLibrary.get_scalar_parameter_names(mi)]
unreal.log(f"[ue] hair parameters: {names}")
missing = {"hairmelanin", "hairredness", "whiteamount"} - {n.lower() for n in names}      # Unreal names ignore case
if missing:
    unreal.log_warning(f"[ue] not in the hair material: {missing}")
