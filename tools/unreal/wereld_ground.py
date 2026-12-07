"""Wereld ronde 2 stap 3: ground and roof materials of the city tiles, as material-instance edits only (no mesh rebuild).

  * MI_Real_grass (park lawns + housing-block courtyards; since 07-12 on M_Field, polder_rand_field.py: do not re-run this part): the Poly Haven leafy_grass scan is mostly dead leaves
    (mean sRGB 151,131,89), so from the street and the air every lawn read as a beige sand field -> Grass004
  * MI_Rand_gras (polder): its lime tint (0.6, 1.0, 0.55) -> a duller pasture green
  * MI_Roof_bitumen (every flat roof): a flat M_Simple colour without texture -> M_Scan with the asphalt_02 scan, dark
Same values as tools/materials/matlib.py ("gras", "weiland", "bitumen"), so a re-export gives the same result.

  python tools/unreal/run_ue.py wereld_ground "Wereld ground" "materials" --cmd tools/unreal/wereld_ground.py
"""
import unreal

eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
LAWN, PASTURE, BITUMEN = (0.85, 0.9, 0.72), (0.8, 0.9, 0.7), (0.38, 0.38, 0.40)


def find_texture(name):
    for root in ("/Game/StadTegels", "/Game/Stad", "/Game/Wijk", "/Game/Lab"):
        for a in eal.list_assets(root, recursive=True):
            if a.rsplit("/", 1)[-1].split(".")[0] == name:
                return unreal.load_asset(a)
    raise RuntimeError(f"texture {name} not imported")


def mi(path):
    m = unreal.load_asset(path)
    assert isinstance(m, unreal.MaterialInstanceConstant), path
    return m


def scan(m, tex, res, tint, scale):
    mel.set_material_instance_texture_parameter_value(m, "Diff", find_texture(f"T_{tex}_diff_{res}"))
    mel.set_material_instance_texture_parameter_value(m, "Normal", find_texture(f"T_{tex}_nor_gl_{res}"))
    mel.set_material_instance_texture_parameter_value(m, "Rough", find_texture(f"T_{tex}_rough_{res}"))
    mel.set_material_instance_vector_parameter_value(m, "Tint", unreal.LinearColor(*tint, 1.0))
    mel.set_material_instance_scalar_parameter_value(m, "ScaleU", scale)
    mel.set_material_instance_scalar_parameter_value(m, "ScaleV", scale)


grass = mi("/Game/StadTegels/Materials/Instances/MI_Real_grass")
scan(grass, "Grass004", "2k", LAWN, 2.0)
rand = mi("/Game/Stad/Materials/Instances/MI_Rand_Rand_gras")
mel.set_material_instance_vector_parameter_value(rand, "Tint", unreal.LinearColor(*PASTURE, 1.0))
roof = mi("/Game/StadTegels/Materials/Instances/MI_Roof_bitumen")
mel.set_material_instance_parent(roof, unreal.load_asset("/Game/StadTegels/Materials/M_Scan"))
scan(roof, "asphalt_02", "4k", BITUMEN, 3.0)
for m in (grass, rand, roof):
    mel.update_material_instance(m)
    eal.save_loaded_asset(m)
sm = unreal.load_asset("/Game/StadTegels/Meshes/SM_tile_8_2")      # undo the Nanite precision test of this step
ns = sm.get_editor_property("nanite_settings")
if ns.get_editor_property("position_precision") != -2147483648:
    ns.set_editor_property("position_precision", -2147483648)
    sm.set_editor_property("nanite_settings", ns)
    eal.save_loaded_asset(sm)
unreal.log_warning(f"[ue] wereld ground: {grass.get_name()} -> Grass004, {rand.get_path_name()} tint {PASTURE}, "
                   f"{roof.get_name()} -> M_Scan asphalt_02 {BITUMEN}; saved")
