"""The approved police uniform (Rafi 15-12: "Goed, zet het erin") for the four officers in RealismLab: imports what
make_police_uniform.py exported, makes the materials and BP_<name>_Politie (a copy of the guard's Blueprint: same body,
face, shirt, trousers and boots). ULabPlayerComponent::DressPolice puts the pieces and materials on.

  blender -b --factory-startup -P tools/people/make_police_uniform.py -- x.jpg Bram,Daan,Sem,Youssef front 8 export
  python tools/unreal/run_ue.py politie "Politie-uniform" "import" --cmd tools/people/import_police.py
"""
import json
import pathlib
import sys

import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC, DIR = ROOT / "unreal" / "export" / "mensen" / "politie", "/Game/Outfits/Politie"
NAMES = ("Bram", "Daan", "Sem", "Youssef")
eal, mel = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
P = unreal.MaterialProperty
unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(["/Game/Outfits", "/Game/MetaHumans"], True)


def grab(path, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.automated, t.save, t.replace_existing = str(path), DIR, True, True, True
    if options:
        t.options = options
    tools.import_asset_tasks([t])
    a = unreal.load_asset(f"{DIR}/{path.stem}")
    assert a, f"not imported: {path}"
    return a


def lin(rgb):
    return unreal.LinearColor(*[(c / 255 / 12.92) if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4 for c in rgb], 1)


def node(m, cls, x, y, **props):
    e = mel.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def master(name, build):
    path = f"{DIR}/{name}"
    m = unreal.load_asset(path) or tools.create_asset(name, DIR, unreal.Material, unreal.MaterialFactoryNew())
    mel.delete_all_material_expressions(m)
    build(m)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    return m


def instance(name, parent, **params):
    path = f"{DIR}/{name}"
    i = unreal.load_asset(path) or tools.create_asset(name, DIR, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(i, parent)
    for k, v in params.items():
        f = (mel.set_material_instance_texture_parameter_value if isinstance(v, unreal.Texture) else
             mel.set_material_instance_vector_parameter_value if isinstance(v, unreal.LinearColor) else mel.set_material_instance_scalar_parameter_value)
        f(i, k, v)
    eal.save_loaded_asset(i)
    return i


def plain(m):
    m.set_editor_property("used_with_skeletal_mesh", True)
    c = node(m, "VectorParameter", -400, 0, parameter_name="Kleur")
    r = node(m, "ScalarParameter", -400, 200, parameter_name="Ruw", default_value=0.6)
    mel.connect_material_property(c, "", P.MP_BASE_COLOR)
    mel.connect_material_property(r, "", P.MP_ROUGHNESS)


def cloth(m):
    m.set_editor_property("used_with_skeletal_mesh", True)
    white = unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture")
    c = node(m, "TextureSampleParameter2D", -400, 0, parameter_name="Stof", texture=white)
    n = node(m, "TextureSampleParameter2D", -400, 250, parameter_name="Plooien", texture=unreal.load_asset("/Engine/EngineMaterials/DefaultNormal"),
             sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    mel.connect_material_property(c, "RGB", P.MP_BASE_COLOR)
    mel.connect_material_property(n, "RGB", P.MP_NORMAL)
    mel.connect_material_property(node(m, "ScalarParameter", -400, 500, parameter_name="Ruw", default_value=0.8), "", P.MP_ROUGHNESS)


def custom_input(name):
    i = unreal.CustomInput()
    i.set_editor_property("input_name", name)
    return i


def shirt_cloth(m):
    """The guard's shirt, tucked in: nothing below the belt ("Onder", height in the reference pose), the hands side excepted."""
    cloth(m)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    code = node(m, "Custom", -900, 700, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT1, code="return (P.z > Onder || abs(P.x) > 25) ? 1 : 0;",
                inputs=[custom_input(n) for n in ("P", "Onder")])
    ps = node(m, "VertexInterpolator", -1100, 700)
    pre = node(m, "PreSkinnedPosition", -1300, 700)
    assert mel.connect_material_expressions(pre, "", ps, "")
    assert mel.connect_material_expressions(ps, "", code, "P")
    assert mel.connect_material_expressions(node(m, "ScalarParameter", -1100, 900, parameter_name="Onder", default_value=100.0), "", code, "Onder")
    assert mel.connect_material_property(code, "", P.MP_OPACITY_MASK)


def skinned(sm, shirt, name, belt=None):
    """A piece that bends with the shirt: the shirt's bones and weights, taken over from the nearest point."""
    G = unreal
    au, bones = G.GeometryScript_AssetUtils, G.GeometryScript_BoneWeights
    src, dst = G.DynamicMesh(), G.DynamicMesh()
    au.copy_mesh_from_skeletal_mesh(shirt, src, G.GeometryScriptCopyMeshFromAssetOptions(), G.GeometryScriptMeshReadLOD())
    # material ids by slot, not by section: the sections of Daan's belt are in another order than its slots
    au.copy_mesh_from_static_mesh_v2(sm, dst, G.GeometryScriptCopyMeshFromAssetOptions(), G.GeometryScriptMeshReadLOD(), use_section_materials=False)
    bones.copy_bones_from_mesh(src, dst)
    # flat at the belt's height while the weights are taken over: a holster moves with the belt above it, and stays straight
    flat, centre = 0.01, G.Vector(0, 0, belt or 0)
    if belt:
        G.GeometryScript_MeshTransforms.scale_mesh(dst, G.Vector(1, 1, flat), centre)
    bones.transfer_bone_weights_from_mesh(src, dst, G.GeometryScriptTransferBoneWeightsOptions())
    if belt:
        G.GeometryScript_MeshTransforms.scale_mesh(dst, G.Vector(1, 1, 1 / flat), centre)
    path = f"{DIR}/{name}"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    o = G.GeometryScriptCreateNewSkeletalMeshAssetOptions()
    o.set_editor_property("use_mesh_bone_proportions", True)          # each man his own height
    o.set_editor_property("materials", {str(s.material_slot_name): s.material_interface for s in sm.static_materials})
    G.GeometryScript_NewAssetUtils.create_new_skeletal_mesh_asset_from_mesh(dst, shirt.skeleton, path, o)
    a = unreal.load_asset(path)
    assert a, path
    b = a.get_bounds()
    unreal.log_warning(f"[politie] {name} driehoeken {dst.get_triangle_count()} midden {b.origin} half {b.box_extent} materialen {len(a.materials)}")
    eal.save_loaded_asset(a)


def word(m):
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    t = node(m, "TextureSampleParameter2D", -400, 0, parameter_name="Tekst", texture=unreal.load_asset(f"{DIR}/T_PoliceWord"))
    mel.connect_material_property(t, "RGB", P.MP_BASE_COLOR)
    mel.connect_material_property(t, "A", P.MP_OPACITY_MASK)
    mel.connect_material_property(node(m, "Constant", -400, 300, r=0.6), "", P.MP_ROUGHNESS)


def stubble(m):
    """Short hair: u = how dense; the edge dissolves in fine grains instead of a hard line."""
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    m.set_editor_property("two_sided", False)
    uv = node(m, "TextureCoordinate", -900, 0)
    u = node(m, "ComponentMask", -700, 0, r=True, g=False, b=False, a=False)
    mel.connect_material_expressions(uv, "", u, "")
    pos = node(m, "LocalPosition", -900, 200)
    noise = node(m, "Noise", -700, 200, scale=9.0, levels=2, output_min=0.0, output_max=1.0)
    mel.connect_material_expressions(pos, "", noise, "Position")
    add = node(m, "Subtract", -450, 100)
    mel.connect_material_expressions(u, "", add, "A")
    mel.connect_material_expressions(noise, "", add, "B")
    half = node(m, "Add", -250, 100, const_b=0.5)
    mel.connect_material_expressions(add, "", half, "A")
    mel.connect_material_property(half, "", P.MP_OPACITY_MASK)
    mel.connect_material_property(node(m, "Constant3Vector", -400, -150, constant=lin((30, 22, 18))), "", P.MP_BASE_COLOR)
    mel.connect_material_property(node(m, "Constant", -400, 350, r=0.7), "", P.MP_ROUGHNESS)


grab(SRC / "T_PoliceWord.png")
base, stof, txt, haar = master("M_Politie", plain), master("M_PolitieStof", cloth), master("M_PolitieTekst", word), master("M_PolitieHaar", stubble)
hemd = master("M_PolitieHemd", shirt_cloth)
onder = json.loads((SRC / "politie.json").read_text())
T = "/Game/Outfits/Shirt_04/Shirt_04/Textures/Main/T_Shirt_04_Normal"
mats = {k: instance(f"MI_Politie_{k}", base, Kleur=lin(c), Ruw=r) for k, c, r in (
    ("cloth", (13, 16, 28), 0.82), ("leather", (13, 13, 14), 0.36), ("nylon", (15, 15, 17), 0.75), ("plastic", (17, 17, 18), 0.45),
    ("screen", (60, 74, 66), 0.15), ("gold", (214, 170, 60), 0.5))}
mats.update(word=txt, haar=haar)
folds = unreal.load_asset("/Game/Outfits/Cargopants/Cargopants/Materials/Cargopants/btm_cargopants_nrm_N")
assert folds
o = unreal.FbxImportUI()
o.import_mesh, o.import_materials, o.import_textures, o.import_as_skeletal = True, False, False, False
o.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
o.static_mesh_import_data.combine_meshes = True
o.static_mesh_import_data.auto_generate_collision = False
for n in NAMES:
    shirt, pants = (grab(SRC / f"T_Police{k}_{n}_BaseColor.png") for k in ("Shirt", "Trousers"))
    pants.set_editor_property("max_texture_size", 2048)
    eal.save_loaded_asset(pants)
    instance(f"MI_Overhemd_{n}", hemd, Stof=shirt, Plooien=unreal.load_asset(T), Onder=onder[n])
    body = unreal.load_asset(f"/Game/MetaHumans/{n}_Bewaker/Clothing/{n}_Bewaker_Outfits_3")
    instance(f"MI_Broek_{n}", stof, Stof=pants, Plooien=folds)
    for k in ("Pet", "Haar", "Koppel", "Mic", "SchouderL", "SchouderR"):
        sm = grab(SRC / f"SM_{n}_{k}.fbx", o)
        for i, s in enumerate(sm.static_materials):
            sm.set_material(i, mats[str(s.material_slot_name).split(".")[0].split("_")[0]])
        eal.save_loaded_asset(sm)
        if k in ("Koppel", "Mic"):
            skinned(sm, body, f"SKM_{n}_{k}", onder[n] + 2 if k == "Koppel" else None)
        b = sm.get_bounding_box()
        unreal.log_warning(f"[politie] SM_{n}_{k} {[round(v, 1) for v in (b.min.x, b.min.y, b.min.z, b.max.x, b.max.y, b.max.z)]} {[str(s.material_slot_name) for s in sm.static_materials]}")
    bp = f"/Game/MetaHumans/{n}_Politie/BP_{n}_Politie"
    if not eal.does_asset_exist(bp):
        assert eal.duplicate_asset(f"/Game/MetaHumans/{n}_Bewaker/BP_{n}_Bewaker", bp), bp
    b = unreal.load_asset(bp)
    unreal.BlueprintEditorLibrary.compile_blueprint(b)
    eal.save_loaded_asset(b)
unreal.log_warning("[politie] klaar")
