"""Save the Water-plugin ocean (ocean_test.py: zone, ocean with waves and tide, sea bed) in /Game/Maps/Wereld for real,
labelled zee_oceaan*, and hide the static sea (zee_water) in game and editor. zee_water keeps its lab_water tag and
collision: the swim fallback until LabSwimComponent reads the ocean's own height. Replaces an earlier copy.
The Water plugin is on in Rafi's editor (a dependency of another enabled plugin), so the actors load without
-EnablePlugins; it is passed anyway for the command-line editor.

  python tools/unreal/run_ue.py wereld_oceaan "Wereld oceaan" "zee" --timeout 2400
      "--args=-EnablePlugins=Water,PCG,PCGGeometryScriptInterop -ExecutePythonScript=D:/RG_x/tools/unreal/wereld_oceaan.py"
"""
import os
import pathlib
import runpy
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = "1"
os.environ["LAB_WORLD_LIB"] = "1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import build_world_city as bwc  # noqa: E402  (LAB_WORLD_LIB: importing does not run it)

eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
bwc.load_all()
for a in [a for a in eas.get_all_level_actors() if a.get_actor_label().startswith(("zee_oceaan", "ocean_test"))]:
    eas.destroy_actor(a)
os.environ.pop("LAB_TIDE", None)              # saved at mean sea level; the tide moves it in game
os.environ.setdefault("LAB_OCEAN_X", "12000")  # the whole coast, as far as zee_water reaches
g = runpy.run_path(str(ROOT / "tools" / "unreal" / "ocean_test.py"), run_name="lab_setup")
# the colour lives on a transient MID in the test: an instance asset of the ocean's material, so it is saved
comp = g["comp"]
MI = "/Game/Stad/Materials/Instances/MI_Zee_Oceaan"
mi = unreal.load_asset(MI) if unreal.EditorAssetLibrary.does_asset_exist(MI) else     unreal.AssetToolsHelpers.get_asset_tools().create_asset("MI_Zee_Oceaan", MI.rsplit("/", 1)[0],
                                                             unreal.MaterialInstanceConstant,
                                                             unreal.MaterialInstanceConstantFactoryNew())
mel = unreal.MaterialEditingLibrary
mel.set_material_instance_parent(mi, comp.get_water_material())
for n, v in g["COLOUR"]:
    old = mi.get_vector_parameter_value(n)
    mel.set_material_instance_vector_parameter_value(mi, n, unreal.LinearColor(*v, old.a))
# no foam: with ~6 m water-info texels over 24 km the shore foam came out as white blocks (08-12)
mel.set_material_instance_scalar_parameter_value(mi, "Foam Opacity", 0.0)
mel.update_material_instance(mi)
unreal.EditorAssetLibrary.save_loaded_asset(mi)
comp.set_water_material(mi)
for a in eas.get_all_level_actors():
    lb = a.get_actor_label()
    if lb.startswith("ocean_test"):
        a.set_actor_label(lb.replace("ocean_test", "zee_oceaan"))
        a.tags = list(a.tags) + ["lab_zee_oceaan"]
    elif lb == "zee_water":
        a.set_actor_hidden_in_game(True)
        a.set_is_temporarily_hidden_in_editor(True)
        a.static_mesh_component.set_visibility(False)     # saved hidden; collision (the swim contract) stays


def inside(poly, x, y):
    """Point in polygon (plan m): inside the ocean's loop is land."""
    hit = False
    for (x1, y1), (x2, y2) in zip(poly, poly[-1:] + poly[:-1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            hit = not hit
    return hit


assert inside([(0, 0), (1, 0), (1, 1), (0, 1)], 0.5, 0.5) and not inside([(0, 0), (1, 0), (1, 1), (0, 1)], 2, 0.5)
# the city tiles' water planes (lab_water, -1.07 m: plain 100 m squares, one per cell) lie 6 cm under the ocean: in
# the wave troughs their edges showed through as light lines. A 15x15 trace grid says how much of each lies in the sea.
# Hidden: planes mostly in the sea, and all in the harbour rows (cell centre y >= 850: no canal there, the canals stay
# south of y 770). Kept: the canal planes, the swim code's fallback water line.
hid, kept = 0, []
for a in eas.get_all_level_actors():
    if "lab_water" not in [str(t) for t in a.tags] or a.get_actor_label() == "zee_water":
        continue
    o, e = a.get_actor_bounds(False)
    land = sea = 0
    for i in range(15):
        for j in range(15):
            x, y = o.x - e.x + 2 * e.x * (i + .5) / 15, o.y - e.y + 2 * e.y * (j + .5) / 15
            r = a.static_mesh_component.line_trace_component(unreal.Vector(x, y, 500), unreal.Vector(x, y, -500), True, False, False)
            if r and r[0]:
                if inside(g["pts"], x / 100, -y / 100):
                    land += 1
                else:
                    sea += 1
    if sea and (sea >= land or -o.y / 100 >= 850):
        a.modify()
        a.set_actor_hidden_in_game(True)
        a.static_mesh_component.set_visibility(False)
        hid += 1
    elif sea:
        kept.append(f"{a.get_actor_label()} ({sea} sea, {land} land)")
unreal.log_warning(f"[ue] water planes in the sea hidden: {hid}; partly sea, kept: {kept}")

# the beach's surf strips (zee_export foam(): material Z_schuim, 14 cm over the old static sea) floated on the ocean as
# white blobs; the ocean's own waves replace them: the slot gets a fully masked material
INV = "/Game/Stad/Materials/M_Lab_Onzichtbaar"
if not unreal.EditorAssetLibrary.does_asset_exist(INV):
    inv = unreal.AssetToolsHelpers.get_asset_tools().create_asset(INV.rsplit("/", 1)[1], INV.rsplit("/", 1)[0],
                                                                  unreal.Material, unreal.MaterialFactoryNew())
    inv.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    k = unreal.MaterialEditingLibrary.create_material_expression(inv, unreal.MaterialExpressionConstant, -300, 0)
    k.set_editor_property("r", 0.0)
    unreal.MaterialEditingLibrary.connect_material_property(k, "", unreal.MaterialProperty.MP_OPACITY_MASK)
    unreal.MaterialEditingLibrary.recompile_material(inv)
    unreal.EditorAssetLibrary.save_loaded_asset(inv)
inv = unreal.load_asset(INV)
n_foam = 0
for a in eas.get_all_level_actors():
    for c in a.get_components_by_class(unreal.StaticMeshComponent):
        for s_i in range(c.get_num_materials()):
            m = c.get_material(s_i)
            if m and "schuim" in m.get_name().lower():
                a.modify()
                c.set_material(s_i, inv)
                n_foam += 1
unreal.log_warning(f"[ue] surf strips hidden: {n_foam} slots")
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
unreal.log_warning("[ue] Wereld oceaan: zee_oceaan zone, ocean and bed saved, zee_water hidden")
unreal.SystemLibrary.quit_editor()
