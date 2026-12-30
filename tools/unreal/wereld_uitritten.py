"""The road connections of tools/city/uitritten.py (27-12) in /Game/Maps/Wereld: imports the nine meshes and places them at the
origin, tag lab_uitrit (placed again = replaced). No Nanite: these floors must be exactly what you see.

  LAB_UEPROJ=D:/RealisticGame/unreal/RealismLab python tools/unreal/run_ue.py uitritten "Uitritten" "wegen" --timeout 1800
      "--args=-ExecutePythonScript=<repo>/tools/unreal/wereld_uitritten.py"
Never run while another thread saves the Wereld.
"""
import json
import os
import pathlib
import sys

import unreal

for k in ("LAB_NO_AUTORUN", "LAB_WORLD_LIB", "LAB_CITY_LIB"):
    os.environ[k] = "1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import build_world_city as bwc  # noqa: E402

TAG, SRC, MI = "lab_uitrit", ROOT / "unreal" / "export" / "uitritten", "/Game/PolderTegels/Materials/Instances/MI_"
CITY = "/Game/Stad2Tegels/Materials/Instances/MI_"
KEYS = [k for k in os.environ.get("LAB_KEYS", "").split(",") if k]          # e.g. uitrit_snelweg; empty = all nine
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def main():
    assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
    bwc.load_all()
    meshes = []
    for g in json.loads((SRC / "uitritten.json").read_text(encoding="utf-8")):
        if KEYS and g not in KEYS:
            continue
        sm = bwc.bl.import_fbx(SRC / f"{g}.fbx", nanite=False)
        assert sm, g
        for i, s in enumerate(sm.static_materials):
            n = str(s.material_slot_name).split(".")[0]
            mi = unreal.load_asset((CITY + n.replace("SW_paal", "AK_verzinkt")) if n.startswith("SW_") else MI + n)
            assert mi, (g, s.material_slot_name)
            sm.set_material(i, mi)
        sm.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        unreal.EditorAssetLibrary.save_loaded_asset(sm, False)
        meshes.append(sm)
    if not KEYS or "uitrit_snelweg" in KEYS:          # all asphalt left in this mesh is motorway (30-12): the polder's, no colour seam
        sm = unreal.load_asset("/Game/Stad2Tegels/Meshes/SM_tile_8_-10")
        i = [str(m.material_slot_name) for m in sm.static_materials].index("Real_asphalt")
        sm.set_material(i, unreal.load_asset(MI + "P_asfalt"))
        unreal.EditorAssetLibrary.save_loaded_asset(sm, False)
    gone = [a for a in eas.get_all_level_actors() if a.actor_has_tag(TAG) and (not KEYS or a.get_actor_label() in KEYS)]
    pkgs = [a.get_package() for a in gone]
    for a in gone:
        eas.destroy_actor(a)
    for sm in meshes:
        a = bwc.mark(eas.spawn_actor_from_object(sm, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0)), sm.get_name()[3:])
        a.tags = list(a.tags) + [TAG]
        pkgs.append(a.get_package())
        o, e = a.get_actor_bounds(False)
        unreal.log_warning(f"[uitritten] {a.get_actor_label()} at {o.x / 100:.0f},{-o.y / 100:.0f} size {e.x / 50:.0f} x {e.y / 50:.0f} m, z to {(o.z + e.z) / 100:.2f}")
    unreal.EditorLoadingAndSavingUtils.save_packages(pkgs, False)
    content = pathlib.Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()))
    disk = sum((content / (p.get_name().replace("/Game/", "", 1) + ".uasset")).exists() for p in pkgs[len(gone):])
    assert disk == len(meshes), f"{disk} of {len(meshes)} on disk"
    unreal.log_warning(f"[uitritten] removed {len(gone)}, placed {len(meshes)}, on disk")


main()
unreal.SystemLibrary.quit_editor()
