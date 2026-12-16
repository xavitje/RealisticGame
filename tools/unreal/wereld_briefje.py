"""16-12: the note with the door code in four places (museum.py info["notes"], the game shows one of them) and matte varnish on
the paintings (roughness 0.65, schilderijen.py). Needs unreal/export/museum/museum.json with the four notes. Saves only the note
actors and the paintings' material instances.

  python tools/unreal/run_ue.py briefje "Briefje" "vier plekken" --timeout 1800 "--args=-ExecutePythonScript=<repo>/tools/unreal/wereld_briefje.py"
"""
import json
import os
import pathlib
import sys

import unreal

os.environ["LAB_SCHILDERIJ_LIB"] = "1"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import wereld_schilderijen as ws  # noqa: E402

mel = unreal.MaterialEditingLibrary
n = 0
for a in ws.ART:
    for p in ws.eal.list_assets(f"/Game/Stad/Props/schilderij_{a['q']}", recursive=True):
        m = unreal.load_asset(p)
        if not isinstance(m, unreal.MaterialInstanceConstant) or not any(
                (t := mel.get_material_instance_texture_parameter_value(m, k)) and "/schilderij_" in t.get_path_name()
                for k in mel.get_texture_parameter_names(m)):
            continue
        names = [k for k in mel.get_scalar_parameter_names(m) if str(k).lower().replace(" ", "") in ("roughness", "roughnessfactor")]
        assert names, f"{p}: {[str(k) for k in mel.get_scalar_parameter_names(m)]}"
        old = mel.get_material_instance_scalar_parameter_value(m, names[0])
        mel.set_material_instance_scalar_parameter_value(m, names[0], 0.65)
        assert abs(mel.get_material_instance_scalar_parameter_value(m, names[0]) - 0.65) < 0.01, p
        ws.eal.save_loaded_asset(m)
        n += 1
        if n == 1:
            unreal.log_warning(f"[ue] briefje: {p} {names[0]} {old} -> 0.65")
unreal.log_warning(f"[ue] briefje: {n} canvases matte")
assert n == len(ws.ART), n

notes = json.loads((pathlib.Path(__file__).resolve().parents[2] / "unreal/export/museum/museum.json").read_text(encoding="utf-8"))["notes"]
assert ws.bwc.les.load_level(ws.bwc.MAP), f"cannot load {ws.bwc.MAP}"
ws.bwc.load_all()
old = [a for a in ws.eas.get_all_level_actors() if a.actor_has_tag("lab_note")]
first = next(a for a in old if a.get_actor_label() == "Museum_briefje_0")
for a in old:
    if a != first:
        ws.eas.destroy_actor(a)
smc = first.static_mesh_component
packs = []
for k, c in enumerate(notes):
    at = unreal.Vector(c["pos"][0] * 100, -c["pos"][1] * 100, c["pos"][2] * 100 + 0.05)
    rot = unreal.Rotator(0, 0, -c["yaw"])
    if k == 0:
        a = first
        off = (a.get_actor_location() - at).length()
        assert off < 2.0, f"the note hangs {off:.1f} cm from its place in museum.json"
    else:
        a = ws.eas.spawn_actor_from_object(smc.static_mesh, at, rot)
        a.set_actor_scale3d(first.get_actor_scale3d())
        a.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
        a.static_mesh_component.set_material(0, smc.get_material(0))
        a.set_actor_label(f"Museum_briefje_{k}")
        a.set_folder_path(first.get_folder_path())
    a.tags = [unreal.Name("lab_note"), unreal.Name(f"lab_note_{k}")]
    a.set_editor_property("is_spatially_loaded", False)
    packs.append(a.get_package())
    unreal.log_warning(f"[ue] briefje {k}: {a.get_actor_location()} {a.get_package().get_name()}")
assert unreal.EditorLoadingAndSavingUtils.save_packages(packs, False)
unreal.log_warning(f"[ue] briefje: {len(packs)} places saved")
unreal.SystemLibrary.quit_editor()
