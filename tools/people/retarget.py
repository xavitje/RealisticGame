"""Niveau 8 (mensen): put mannequin animations (UE5 template walk/jog, GASP mocap walks) on the MetaHumans with IK Retargeting, all by script.

Run (commandlet is fine): UnrealEditor-Cmd.exe unreal/MensenLab/MensenLab.uproject -run=pythonscript
    -script=tools/people/retarget.py -unattended
Makes /Game/Anim/IK_<source>, IK_<naam>Body (auto-generated retarget chains), RTG_<source>_to_<naam> (default ops, chains
auto-mapped) and retargeted copies of ANIMS in /Game/Anim/<naam>/. The idle comes from the MetaHuman mocap idle
(already on the MetaHuman skeleton), so it needs no retargeting.
"""
import unreal

# (source name, source mesh, animations). Round 1: the UE5 template mannequin's walk (brisk, 2.54 m/s, stiff).
# Round 2: real mocap from Epic's Game Animation Sample (tools/people/install_gasp.py), relaxed walk loop.
SOURCES = [
    ("Manny", "/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple",
     ["/Game/Characters/Mannequins/Anims/Unarmed/Walk/MF_Unarmed_Walk_Fwd",
      "/Game/Characters/Mannequins/Anims/Unarmed/Jog/MF_Unarmed_Jog_Fwd"]),
    ("UEFN", "/Game/Characters/UEFN_Mannequin/Meshes/SKM_UEFN_Mannequin",
     ["/Game/Characters/UEFN_Mannequin/Animations/Walk/M_Relaxed_Walk_Loop_F",
      "/Game/Characters/UEFN_Mannequin/Animations/Walk/M_Neutral_Walk_Loop_F"]),
    # round 3: Fab mocap on the UE5 mannequin skeleton (import_anims.py); a path ending in "/" = every anim in that folder
    ("Manny", "/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple", ["/Game/Anim/Fab/Dance/"]),
    # MoCap Central's MC Sample pack (install_gasp.py): wave, dances, emotes on its own mannequin skeleton
    ("MC", "/Game/MC_Sample/Demo/Characters/MCUE5v2/Meshes/SKM_MCUE5v2",
     ["/Game/MC_Sample/Animations/Idle/", "/Game/MC_Sample/Animations/Dance/", "/Game/MC_Sample/Animations/Emotions/"]),
]
PEOPLE = ["Pieter", "Anne"]
# niveau 8 "leven": the passers-by only need walking and standing about (env LAB_PEOPLE=Daan,Bram,..; LAB_ANIMS=regex)
import os, re  # noqa: E401,E402
if os.environ.get("LAB_PEOPLE"):
    PEOPLE = os.environ["LAB_PEOPLE"].split(",")
ANIM_FILTER = re.compile(os.environ.get("LAB_ANIMS", "."))
eal = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
reg = unreal.AssetRegistryHelpers.get_asset_registry()
reg.scan_paths_synchronous(["/Game"], True)  # files copied in by install_gasp.py are not known yet otherwise


def ik_rig(name, mesh):
    path = f"/Game/Anim/{name}"
    if eal.does_asset_exist(path):
        return unreal.load_asset(path)
    rig = tools.create_asset(name, "/Game/Anim", unreal.IKRigDefinition, unreal.IKRigDefinitionFactory())
    c = unreal.IKRigController.get_controller(rig)
    c.set_skeletal_mesh(mesh)
    c.apply_auto_generated_retarget_definition()
    c.apply_auto_fbik()
    eal.save_loaded_asset(rig)
    return rig


def body_mesh(naam):
    meshes = [a for a in reg.get_assets_by_path(f"/Game/MetaHumans/{naam}", recursive=True)
              if str(a.asset_class_path.asset_name) == "SkeletalMesh"]
    body = [a for a in meshes if "body" in str(a.asset_name).lower()]
    assert body, f"no body mesh for {naam}: {[str(a.asset_name) for a in meshes]}"
    return body[0].get_asset()


for src_name, src_path, anim_paths in SOURCES:
    if not eal.does_asset_exist(src_path):
        unreal.log_warning(f"[mensen] {src_path} missing, skipped")
        continue
    src_mesh = unreal.load_asset(src_path)
    src_rig = ik_rig(f"IK_{src_name}", src_mesh)
    anim_paths = [str(a.package_name) for p in anim_paths if p.endswith("/")
                  for a in reg.get_assets_by_path(p.rstrip("/"), recursive=True)
                  if str(a.asset_class_path.asset_name) == "AnimSequence"] + [p for p in anim_paths if not p.endswith("/")]
    anim_paths = [p for p in anim_paths if ANIM_FILTER.search(p.rsplit("/", 1)[1])]
    for naam in PEOPLE:
        todo = [p for p in anim_paths if not eal.does_asset_exist(f"/Game/Anim/{naam}/{p.rsplit('/', 1)[1]}_{naam}")]
        if not todo:
            continue  # already retargeted (a second batch would add numbered copies)
        anims = [reg.get_asset_by_object_path(p + "." + p.rsplit("/", 1)[1]) for p in todo]
        tgt_mesh = body_mesh(naam)
        tgt_rig = ik_rig(f"IK_{naam}Body", tgt_mesh)
        rtg_path = f"/Game/Anim/RTG_{src_name}_to_{naam}"
        if eal.does_asset_exist(rtg_path):
            rtg = unreal.load_asset(rtg_path)
        else:
            rtg = tools.create_asset(f"RTG_{src_name}_to_{naam}", "/Game/Anim", unreal.IKRetargeter, unreal.IKRetargetFactory())
            c = unreal.IKRetargeterController.get_controller(rtg)
            c.set_ik_rig(unreal.RetargetSourceOrTarget.SOURCE, src_rig)
            c.set_ik_rig(unreal.RetargetSourceOrTarget.TARGET, tgt_rig)
            c.add_default_ops()
            c.assign_ik_rig_to_all_ops(unreal.RetargetSourceOrTarget.SOURCE, src_rig)
            c.assign_ik_rig_to_all_ops(unreal.RetargetSourceOrTarget.TARGET, tgt_rig)
            c.auto_map_chains(unreal.AutoMapChainType.FUZZY, True)
            eal.save_loaded_asset(rtg)
        out = unreal.IKRetargetBatchOperation.duplicate_and_retarget(
            anims, src_mesh, tgt_mesh, rtg, search="", replace="", prefix="", suffix=f"_{naam}",
            target_path=f"/Game/Anim/{naam}", include_referenced_assets=False)
        for a in out:
            unreal.log(f"[mensen] retargeted -> {a.package_name}")
unreal.EditorAssetLibrary.save_directory("/Game/Anim", only_if_is_dirty=True, recursive=True)
