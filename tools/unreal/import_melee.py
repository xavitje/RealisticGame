"""Heist (Rafi 13-12): the Mixamo melee / stealth clips (assets/anim_src/mixamo_melee/<name>.fbx, Mixamo licence: free
for games), imported and retargeted onto Pieter exactly like the swim clips (import_swim.py) ->
/Game/Anim/Melee/<name>_Anim_Pieter, played by ULabCombatComponent (LabMelee.cpp). Files that are missing are skipped.
  python tools/unreal/run_ue.py import_melee "Melee" "Mixamo" --cmd tools/unreal/import_melee.py --timeout 1800"""
import pathlib

import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / "assets" / "anim_src" / "mixamo_melee"
RAW, OUT = "/Game/Anim/Melee/Mixamo", "/Game/Anim/Melee"
CLIPS = [c for c in ["punch_l", "punch_r", "hit_face", "dodge", "takedown", "taken_down", "whistle", "carry", "drag"]
         if (SRC / f"{c}.fbx").exists()]
assert CLIPS, f"no clips in {SRC}"
eal = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
reg = unreal.AssetRegistryHelpers.get_asset_registry()


def imported(name):
    """The skeletal mesh and the anim sequence an import of <name>.fbx made (Interchange names them its own way)."""
    reg.scan_paths_synchronous([RAW], True)
    found = {str(a.asset_class_path.asset_name): a.get_asset() for a in reg.get_assets_by_path(f"{RAW}/{name}", recursive=True)}
    return found.get("SkeletalMesh"), found.get("AnimSequence")


mesh = None
anims = []
for clip in CLIPS:
    t = unreal.AssetImportTask()
    t.filename, t.destination_path = str(SRC / f"{clip}.fbx"), f"{RAW}/{clip}"
    t.automated, t.replace_existing, t.save = True, True, True
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_as_skeletal, o.import_animations = True, True, True
    o.mesh_type_to_import = unreal.FBXImportType.FBXIT_SKELETAL_MESH
    o.import_materials, o.import_textures = False, False
    t.options = o
    tools.import_asset_tasks([t])
    m, a = imported(clip)
    assert a, f"no animation from {clip}.fbx"
    mesh = mesh or m
    anims.append(a)
    unreal.log_warning(f"[melee] {clip}: mesh {m.get_path_name() if m else '-'}, anim {a.get_path_name()} {a.get_play_length():.2f} s")


def ik_rig(name, skm):
    path = f"/Game/Anim/{name}"
    if eal.does_asset_exist(path):
        return unreal.load_asset(path)
    rig = tools.create_asset(name, "/Game/Anim", unreal.IKRigDefinition, unreal.IKRigDefinitionFactory())
    c = unreal.IKRigController.get_controller(rig)
    c.set_skeletal_mesh(skm)
    c.apply_auto_generated_retarget_definition()
    c.apply_auto_fbik()
    eal.save_loaded_asset(rig)
    return rig


src_rig = ik_rig("IK_Mixamo", mesh)
pieter = unreal.load_asset("/Game/Anim/RTG_Manny_to_Pieter")
tgt_rig = unreal.IKRetargeterController.get_controller(pieter).get_ik_rig(unreal.RetargetSourceOrTarget.TARGET)
tgt_mesh = unreal.load_asset("/Game/MetaHumans/Pieter_Heist/Body/SKM_Pieter_Heist_BodyMesh")
assert tgt_rig and tgt_mesh
rtg_path = "/Game/Anim/RTG_Mixamo_to_Pieter"
rtg = unreal.load_asset(rtg_path) if eal.does_asset_exist(rtg_path) else None
if rtg is None:
    rtg = tools.create_asset("RTG_Mixamo_to_Pieter", "/Game/Anim", unreal.IKRetargeter, unreal.IKRetargetFactory())
    c = unreal.IKRetargeterController.get_controller(rtg)
    c.set_ik_rig(unreal.RetargetSourceOrTarget.SOURCE, src_rig)
    c.set_ik_rig(unreal.RetargetSourceOrTarget.TARGET, tgt_rig)
    c.add_default_ops()
    c.assign_ik_rig_to_all_ops(unreal.RetargetSourceOrTarget.SOURCE, src_rig)
    c.assign_ik_rig_to_all_ops(unreal.RetargetSourceOrTarget.TARGET, tgt_rig)
    c.auto_map_chains(unreal.AutoMapChainType.FUZZY, True)
    eal.save_loaded_asset(rtg)
for clip in CLIPS:
    p = f"{OUT}/{clip}_Anim_Pieter"
    if eal.does_asset_exist(p):
        eal.delete_asset(p)
datas = [reg.get_asset_by_object_path(a.get_path_name()) for a in anims]
unreal.IKRetargetBatchOperation.duplicate_and_retarget(datas, mesh, tgt_mesh, rtg, search="", replace="", prefix="",
                                                       suffix="_Pieter", target_path=OUT, include_referenced_assets=False)
eal.save_directory(OUT, only_if_is_dirty=False, recursive=False)
reg.scan_paths_synchronous([OUT], True)
for a in reg.get_assets_by_path(OUT, recursive=False):
    if str(a.asset_class_path.asset_name) == "AnimSequence":
        unreal.log_warning(f"[melee] retargeted {a.package_name}")
