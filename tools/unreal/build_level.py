"""Niveau 6: build the Reguliersgracht level in Unreal Engine 5.8 from the Blender export (no clicking: lab rule 1).

Run (headless):
  UnrealEditor-Cmd.exe unreal/RealismLab/RealismLab.uproject -run=pythonscript -script=tools/unreal/build_level.py -unattended
Reads unreal/export/reguliersgracht/ (tools/street/export_ue.py). Steps:
  1. import the CC0 scan textures used by the street (same files as Blender), normal maps as normal maps
  2. master materials made from expressions: M_Scan (PBR scan, UVs in meters / scan size, tint), M_Paint (painted wood:
     colour + the wood scan's normal), M_Glass, M_Leaf (masked, two-sided foliage), M_Water (panning ripples), M_Simple
  3. a material instance per Blender material, with the niveau 2 knob values as parameters
  4. FBX import with Nanite on (legacy FBX importer, so the options below are honoured)
  5. the level: meshes, tree/bike/lamp instances, sun + sky atmosphere + sky light + height fog (all physical, real time),
     a post-process volume with MANUAL exposure (EV100, as metered in Blender), cine cameras at the Blender camera spots
Blender (m, right-handed, Y north) -> UE (cm, left-handed): x*100, -y*100, z*100; yaw = -angle.
"""
import json
import math
import pathlib

import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
EXP = ROOT / "unreal" / "export" / "reguliersgracht"
TEX = ROOT / "assets" / "textures"
DEC = ROOT / "assets" / "decals"
G = "/Game/Lab"
at = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary
# a texture parameter without a default texture does not compile: the material falls back to the grey checker
DEFAULT_TEX = {"Diff": "/Engine/EngineResources/DefaultTexture", "Normal": "/Engine/EngineMaterials/DefaultNormal",
               "Rough": "/Engine/EngineResources/WhiteSquareTexture"}
eal = unreal.EditorAssetLibrary


def log(*a):
    unreal.log("[ue] " + " ".join(str(x) for x in a))


def ue(p):
    return unreal.Vector(p[0] * 100.0, -p[1] * 100.0, p[2] * 100.0)


# ---------------------------------------------------------------------------- import


def import_file(path, dest, options=None, name=None):
    t = unreal.AssetImportTask()
    t.filename = str(path)
    t.destination_path = dest
    t.destination_name = name or ""
    t.automated, t.replace_existing, t.save = True, True, True
    if options is not None:
        t.options = options
    at.import_asset_tasks([t])
    return [unreal.load_asset(p) for p in t.imported_object_paths]


def texture(path, normal=False, srgb=True):
    name = "T_" + path.stem.replace(".", "_")
    dest = f"{G}/Textures"
    full = f"{dest}/{name}"
    if not eal.does_asset_exist(full):
        import_file(path, dest, name=name)
    t = unreal.load_asset(full)
    if normal:
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        t.set_editor_property("srgb", False)
        t.set_editor_property("flip_green_channel", True)      # Poly Haven 'nor_gl' (OpenGL) -> UE (DirectX)
    elif not srgb:
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
        t.set_editor_property("srgb", False)
    eal.save_loaded_asset(t)
    return t


def scan_textures(tex_id):
    d = TEX / tex_id
    pick = lambda key: next(iter(sorted(d.glob(f"{tex_id}_{key}_*.*"))), None)  # noqa: E731
    return dict(diff=texture(pick("diff")), nor=texture(pick("nor_gl"), normal=True), rough=texture(pick("rough"), srgb=False))


# ---------------------------------------------------------------------------- master materials


def new_material(name):
    path = f"{G}/Materials/{name}"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    return at.create_asset(name, f"{G}/Materials", unreal.Material, unreal.MaterialFactoryNew())


def expr(m, cls, x, y, **props):
    e = mel.create_material_expression(m, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def master_scan():
    """PBR scan: UV (meters) / (ScaleU, ScaleV) -> diffuse * Tint, normal, roughness."""
    m = new_material("M_Scan")
    uv = expr(m, unreal.MaterialExpressionTextureCoordinate, -900, 0)
    su = expr(m, unreal.MaterialExpressionScalarParameter, -900, 120, parameter_name="ScaleU", default_value=2.0)
    sv = expr(m, unreal.MaterialExpressionScalarParameter, -900, 220, parameter_name="ScaleV", default_value=2.0)
    app = expr(m, unreal.MaterialExpressionAppendVector, -700, 160)
    mel.connect_material_expressions(su, "", app, "A")
    mel.connect_material_expressions(sv, "", app, "B")
    div = expr(m, unreal.MaterialExpressionDivide, -500, 40)
    mel.connect_material_expressions(uv, "", div, "A")
    mel.connect_material_expressions(app, "", div, "B")
    out = {}
    for i, (pn, st) in enumerate((("Diff", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR),
                                  ("Normal", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL),
                                  ("Rough", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS))):
        s = expr(m, unreal.MaterialExpressionTextureSampleParameter2D, -300, i * 260, parameter_name=pn, sampler_type=st,
                 texture=unreal.load_asset(DEFAULT_TEX[pn]))
        mel.connect_material_expressions(div, "", s, "UVs")
        out[pn] = s
    tint = expr(m, unreal.MaterialExpressionVectorParameter, -300, -200, parameter_name="Tint",
                default_value=unreal.LinearColor(1, 1, 1, 1))
    mul = expr(m, unreal.MaterialExpressionMultiply, 0, -80)
    mel.connect_material_expressions(out["Diff"], "RGB", mul, "A")
    mel.connect_material_expressions(tint, "", mul, "B")
    mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(out["Normal"], "RGB", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(out["Rough"], "R", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)        # created assets are not on disk until saved (lesson: the first run had none)
    return m


def master_scan_moss():
    """M_Scan + moss and dirt in the joints of the 30 cm stoeptegels (Rafi 12-12 round 3, matlib knob_moss): the
    same mask as the Blender material, from the joint grid in UV metres (MossOffV: where the v joints sit after the
    FBX flips v), patches and ragged edges from world-space noise."""
    m = new_material("M_ScanMoss")
    uv = expr(m, unreal.MaterialExpressionTextureCoordinate, -1300, 0)
    su = expr(m, unreal.MaterialExpressionScalarParameter, -1300, 120, parameter_name="ScaleU", default_value=1.8)
    sv = expr(m, unreal.MaterialExpressionScalarParameter, -1300, 220, parameter_name="ScaleV", default_value=1.8)
    app = expr(m, unreal.MaterialExpressionAppendVector, -1100, 160)
    mel.connect_material_expressions(su, "", app, "A")
    mel.connect_material_expressions(sv, "", app, "B")
    div = expr(m, unreal.MaterialExpressionDivide, -900, 40)
    mel.connect_material_expressions(uv, "", div, "A")
    mel.connect_material_expressions(app, "", div, "B")
    out = {}
    for i, (pn, st) in enumerate((("Diff", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR),
                                  ("Normal", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL),
                                  ("Rough", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS))):
        smp = expr(m, unreal.MaterialExpressionTextureSampleParameter2D, -700, i * 260, parameter_name=pn, sampler_type=st,
                   texture=unreal.load_asset(DEFAULT_TEX[pn]))
        mel.connect_material_expressions(div, "", smp, "UVs")
        out[pn] = smp
    tint = expr(m, unreal.MaterialExpressionVectorParameter, -700, -200, parameter_name="Tint",
                default_value=unreal.LinearColor(1, 1, 1, 1))
    mul = expr(m, unreal.MaterialExpressionMultiply, -450, -80)
    mel.connect_material_expressions(out["Diff"], "RGB", mul, "A")
    mel.connect_material_expressions(tint, "", mul, "B")
    wp = expr(m, unreal.MaterialExpressionWorldPosition, -1300, 700)
    noise = {}
    for i, (k, sc) in enumerate((("Patch", 0.009), ("Fine", 0.36), ("Col", 0.04))):   # cm world units: ~1 m, 3 cm, 25 cm
        nz = expr(m, unreal.MaterialExpressionNoise, -1000, 700 + i * 200, scale=sc, levels=4 if k != "Fine" else 5,
                  output_min=0.0, output_max=1.0, turbulence=False)
        mel.connect_material_expressions(wp, "", nz, "Position")
        noise[k] = nz
    amt = expr(m, unreal.MaterialExpressionScalarParameter, -700, 900, parameter_name="Moss", default_value=0.0)
    off = expr(m, unreal.MaterialExpressionScalarParameter, -700, 1000, parameter_name="MossOffV", default_value=0.49)
    code = ("float du = abs(frac(UV.x / 0.3 + 0.5) - 0.5) * 0.3;\n"
            "float dv = abs(frac(UV.y / 0.3 + OffV) - 0.5) * 0.3;\n"
            "float d = min(du, dv);\n"
            "float amount = Amount * (0.25 + 0.75 * smoothstep(0.38, 0.62, Patch));\n"
            "float width = 0.0015 + amount * smoothstep(0.4, 0.62, Fine) * 0.011;\n"
            "float moss = saturate(saturate((1.0 - d / width) / 0.45) * saturate(amount * 2.0));\n"
            "float grime = saturate((1.0 - d / 0.006) / 0.7) * Amount * 0.7;\n"
            "float3 c = lerp(Base, float3(0.06, 0.055, 0.045), grime);\n"
            "float3 mc = lerp(float3(0.022, 0.04, 0.009), float3(0.05, 0.085, 0.017), smoothstep(0.4, 0.65, Col));\n"
            "c = lerp(c, mc, moss);\n"
            "float film = saturate((2.2 - d / width) / 1.2) * amount * 0.3 * (1.0 - moss);\n"
            "return lerp(c, float3(0.12, 0.13, 0.09), film);")
    c = custom(m, -250, 300, code, ["UV", "Base", "Amount", "OffV", "Patch", "Fine", "Col"])
    for a, b in ((uv, "UV"), (mul, "Base"), (amt, "Amount"), (off, "OffV"), (noise["Patch"], "Patch"),
                 (noise["Fine"], "Fine"), (noise["Col"], "Col")):
        mel.connect_material_expressions(a, "", c, b)
    mel.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(out["Normal"], "RGB", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(out["Rough"], "R", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    return m


def master_paint():
    """Painted wood: flat paint colour, semi-gloss, the wood scan's normal underneath (grain shows through)."""
    m = new_material("M_Paint")
    uv = expr(m, unreal.MaterialExpressionTextureCoordinate, -700, 200, u_tiling=0.5, v_tiling=0.5)
    n = expr(m, unreal.MaterialExpressionTextureSampleParameter2D, -400, 200, parameter_name="Normal",
             sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, texture=unreal.load_asset(DEFAULT_TEX["Normal"]))
    mel.connect_material_expressions(uv, "", n, "UVs")
    c = expr(m, unreal.MaterialExpressionVectorParameter, -400, -100, parameter_name="Tint",
             default_value=unreal.LinearColor(0.8, 0.8, 0.76, 1))
    r = expr(m, unreal.MaterialExpressionScalarParameter, -400, 60, parameter_name="Roughness", default_value=0.45)
    mel.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(n, "RGB", unreal.MaterialProperty.MP_NORMAL)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)        # created assets are not on disk until saved (lesson: the first run had none)
    return m


def custom(m, x, y, code, inputs, out=unreal.CustomMaterialOutputType.CMOT_FLOAT3):
    c = expr(m, unreal.MaterialExpressionCustom, x, y, code=code, output_type=out)
    ins = []
    for n in inputs:
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", n)
        ins.append(ci)
    c.set_editor_property("inputs", ins)
    return c


def master_paint_metal():
    """Painted sheet metal (Wereld ronde 3: the autosloop halls and containers, the tank canopy read as flat boxes):
    world-projected (no UVs needed), paint colour Tint with the grime of the metal_plate_02 scan in it, rust patches
    from the rust_coarse_01 scan where Wear lets it through, and corrugation as a cosine in the world-space normal
    (Pitch m, Depth 0 = flat; ribs vertical on walls, along x on roofs)."""
    m = new_material("M_PaintMetal")
    m.set_editor_property("tangent_space_normal", False)
    wp = expr(m, unreal.MaterialExpressionWorldPosition, -1400, 0)
    vn = expr(m, unreal.MaterialExpressionVertexNormalWS, -1400, 120)
    uv = custom(m, -1150, 0, "float3 n = normalize(VN); float3 w = WP / 100.0;\n"
                "return abs(n.z) > 0.7 ? w.xy : float2(w.x + w.y, w.z);", ["WP", "VN"],
                unreal.CustomMaterialOutputType.CMOT_FLOAT2)
    for a, b in ((wp, "WP"), (vn, "VN")):
        mel.connect_material_expressions(a, "", uv, b)
    smp = {}
    for i, (pn, tex, scale) in enumerate((("Plate", TEX / "metal_plate_02" / "metal_plate_02_diff_4k.jpg", 0.5),
                                         ("Rust", TEX / "rust_coarse_01" / "rust_coarse_01_diff_4k.jpg", 0.25))):
        mul = expr(m, unreal.MaterialExpressionMultiply, -900, i * 200, const_b=scale)
        mel.connect_material_expressions(uv, "", mul, "A")
        s = expr(m, unreal.MaterialExpressionTextureSampleParameter2D, -700, i * 200, parameter_name=pn,
                 texture=texture(tex))
        mel.connect_material_expressions(mul, "", s, "UVs")
        smp[pn] = s
    tint = expr(m, unreal.MaterialExpressionVectorParameter, -700, -250, parameter_name="Tint",
                default_value=unreal.LinearColor(0.55, 0.55, 0.52, 1))
    wear = expr(m, unreal.MaterialExpressionScalarParameter, -700, 420, parameter_name="Wear", default_value=0.4)
    mask = "float l = dot(Rust, float3(0.3, 0.6, 0.1)); float k = saturate((0.028 + 0.03 * Wear - l) * 80.0);\n"
    base = custom(m, -350, -100, mask + "float g = dot(Plate, float3(0.33, 0.33, 0.34)) / 0.063;\n"
                  "return lerp(Tint * pow(g, 1.6), Rust * 1.3, k);", ["Tint", "Plate", "Rust", "Wear"])
    rough = custom(m, -350, 100, mask + "return lerp(0.5, 0.9, k);", ["Rust", "Wear"],
                   unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    for c, ins in ((base, (("Tint", tint), ("Plate", smp["Plate"]), ("Rust", smp["Rust"]), ("Wear", wear))),
                   (rough, (("Rust", smp["Rust"]), ("Wear", wear)))):
        for nm, src in ins:
            mel.connect_material_expressions(src, "RGB" if nm in ("Plate", "Rust") else "", c, nm)
    pitch = expr(m, unreal.MaterialExpressionScalarParameter, -700, 560, parameter_name="Pitch", default_value=0.2)
    depth = expr(m, unreal.MaterialExpressionScalarParameter, -700, 660, parameter_name="Depth", default_value=0.0)
    nrm = custom(m, -350, 400, "float3 n = normalize(VN); bool roof = abs(n.z) > 0.7;\n"
                 "float3 t = roof ? float3(1, 0, 0) : normalize(cross(float3(0, 0, 1), n));\n"
                 "float u = (roof ? WP.x : WP.x + WP.y) / 100.0;\n"
                 "return normalize(n + Depth * cos(6.2831853 * u / max(Pitch, 0.01)) * t);",
                 ["WP", "VN", "Pitch", "Depth"])
    for nm, src in (("WP", wp), ("VN", vn), ("Pitch", pitch), ("Depth", depth)):
        mel.connect_material_expressions(src, "", nrm, nm)
    mel.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(nrm, "", unreal.MaterialProperty.MP_NORMAL)
    m.set_editor_property("used_with_nanite", True)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    return m


def master_bag_wall():
    """The blind 3DBAG walls (Bag_wall, Wereld ronde 4): brick with a grid of windows, as background_wall() in Blender
    (build_real_street.py: there a node trick on the UV map that the export loses). World-aligned (u along the wall,
    v = world height), so the mesh UVs do not matter: a bay of Bay m with a 1.2 m window, a floor of Floor m from 0.6 m,
    windows from 1.2 m up; white frame with a mullion, a stone sill, per window a hash for glass darkness, curtains
    (about 1 in 4), a warm lit room (1 in 16) and now and then a dark green frame."""
    m = new_material("M_BagWall")
    wp = expr(m, unreal.MaterialExpressionWorldPosition, -1500, 0)
    vn = expr(m, unreal.MaterialExpressionVertexNormalWS, -1500, 120)
    uvw = custom(m, -1250, 0, "float3 n = normalize(VN); float2 t = normalize(float2(-n.y, n.x) + 1e-5);\n"
                 "return float2(dot(WP.xy, t), WP.z) / 100.0;", ["WP", "VN"], unreal.CustomMaterialOutputType.CMOT_FLOAT2)
    mel.connect_material_expressions(wp, "", uvw, "WP")
    mel.connect_material_expressions(vn, "", uvw, "VN")
    su = expr(m, unreal.MaterialExpressionScalarParameter, -1250, 160, parameter_name="ScaleU", default_value=2.0)
    sv = expr(m, unreal.MaterialExpressionScalarParameter, -1250, 260, parameter_name="ScaleV", default_value=2.0)
    app = expr(m, unreal.MaterialExpressionAppendVector, -1050, 200)
    mel.connect_material_expressions(su, "", app, "A")
    mel.connect_material_expressions(sv, "", app, "B")
    div = expr(m, unreal.MaterialExpressionDivide, -900, 100)
    mel.connect_material_expressions(uvw, "", div, "A")
    mel.connect_material_expressions(app, "", div, "B")
    smp = {}
    for i, (pn, st) in enumerate((("Diff", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR),
                                  ("Normal", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL),
                                  ("Rough", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS))):
        smp[pn] = expr(m, unreal.MaterialExpressionTextureSampleParameter2D, -700, i * 260, parameter_name=pn,
                       sampler_type=st, texture=unreal.load_asset(DEFAULT_TEX[pn]))
        mel.connect_material_expressions(div, "", smp[pn], "UVs")
    tint = expr(m, unreal.MaterialExpressionVectorParameter, -700, -250, parameter_name="Tint",
                default_value=unreal.LinearColor(0.55, 0.40, 0.35, 1))
    bay = expr(m, unreal.MaterialExpressionScalarParameter, -700, 800, parameter_name="Bay", default_value=2.7)
    flo = expr(m, unreal.MaterialExpressionScalarParameter, -700, 900, parameter_name="Floor", default_value=3.1)
    WIN = """\nfloat2 cell = floor(float2(P.x / Bay, (P.y - 0.6) / Floor));\nfloat fu = frac(P.x / Bay), fv = frac((P.y - 0.6) / Floor);\nfloat h = frac(sin(dot(cell, float2(12.9898, 78.233))) * 43758.5453);\nfloat h2 = frac(h * 91.17 + 0.31);\nfloat hw = 0.6 / Bay, fw = 0.07 / Bay, up = step(1.2, P.y);\nfloat frame = step(0.5 - hw, fu) * step(fu, 0.5 + hw) * step(0.30, fv) * step(fv, 0.86) * up;\nfloat glass = step(0.5 - hw + fw, fu) * step(fu, 0.5 + hw - fw) * step(0.34, fv) * step(fv, 0.82) * frame;\nglass *= 1.0 - step(abs(fu - 0.5), 0.025 / Bay) * step(fv, 0.82);\nfloat sill = step(0.5 - hw - 0.05 / Bay, fu) * step(fu, 0.5 + hw + 0.05 / Bay) * step(0.265, fv) * step(fv, 0.30) * up;\n"""
    col = custom(m, -350, -100, WIN + "float3 gl = lerp(0.012, 0.045, h2).xxx * float3(0.9, 1.0, 1.1);\n"
                 "if (h > 0.74 && abs(fu - 0.5) > hw * 0.45) gl = float3(0.42, 0.37, 0.30);\n"
                 "if (h < 0.06) gl = float3(0.60, 0.42, 0.20);\n"
                 "float3 fr = (h > 0.44 && h < 0.52) ? float3(0.03, 0.09, 0.05) : float3(0.75, 0.74, 0.70);\n"
                 "float3 c = lerp(Brick * Tint, fr, frame);\n c = lerp(c, gl, glass);\n"
                 "return lerp(c, float3(0.50, 0.48, 0.45), sill);",
                 ["P", "Brick", "Tint", "Bay", "Floor"])
    rough = custom(m, -350, 150, WIN + "float r = lerp(R, 0.45, max(frame, sill));\n return lerp(r, 0.06, glass);",
                   ["P", "R", "Bay", "Floor"], unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    flat = custom(m, -350, 400, WIN + "return lerp(N, float3(0, 0, 1), max(frame, sill));", ["P", "N", "Bay", "Floor"])
    for c, ins in ((col, (("P", uvw, ""), ("Brick", smp["Diff"], "RGB"), ("Tint", tint, ""), ("Bay", bay, ""),
                          ("Floor", flo, ""))),
                   (rough, (("P", uvw, ""), ("R", smp["Rough"], "R"), ("Bay", bay, ""), ("Floor", flo, ""))),
                   (flat, (("P", uvw, ""), ("N", smp["Normal"], "RGB"), ("Bay", bay, ""), ("Floor", flo, "")))):
        for nm, src, pin in ins:
            mel.connect_material_expressions(src, pin, c, nm)
    mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(flat, "", unreal.MaterialProperty.MP_NORMAL)
    m.set_editor_property("used_with_nanite", True)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    return m


def master_simple(name="M_Simple", plant=False):
    """plant: two-sided foliage shading for thin plant geometry (reeds), lit from behind like leaves."""
    m = new_material(name)
    if plant:
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
        m.set_editor_property("two_sided", True)
    c = expr(m, unreal.MaterialExpressionVectorParameter, -400, -100, parameter_name="Color",
             default_value=unreal.LinearColor(0.4, 0.4, 0.4, 1))
    r = expr(m, unreal.MaterialExpressionScalarParameter, -400, 60, parameter_name="Roughness", default_value=0.7)
    mt = expr(m, unreal.MaterialExpressionScalarParameter, -400, 160, parameter_name="Metallic", default_value=0.0)
    mel.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(mt, "", unreal.MaterialProperty.MP_METALLIC)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)        # created assets are not on disk until saved (lesson: the first run had none)
    return m


GLASS_RGB, GLASS_ROUGH = (0.035, 0.038, 0.042), 0.12


def master_glass():
    """Window glass seen from the street: a dark, smooth mirror (opaque: the room behind is dark anyway, and Lumen
    reflections on opaque surfaces are much cheaper than translucency)."""
    m = new_material("M_Glass")
    # 10-12: 0.012 / 0.04 was a black mirror in shaded streets (it only showed the dark front opposite): a dim room
    # tone and a little roughness, so the sky's light reads in it. Real fake interiors come later.
    c = expr(m, unreal.MaterialExpressionConstant3Vector, -300, -100, constant=unreal.LinearColor(*GLASS_RGB, 1))
    r = expr(m, unreal.MaterialExpressionConstant, -300, 40, r=GLASS_ROUGH)
    mel.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)        # created assets are not on disk until saved (lesson: the first run had none)
    return m


def master_glass_clear():
    """See-through glass for buildings you walk into (the museum's glass roof, windows, cases): translucent, thin,
    lit per surface; its mesh casts no shadow (build_grey_city.py), so daylight falls through."""
    m = new_material("M_GlassClear")
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    m.set_editor_property("two_sided", True)
    c = expr(m, unreal.MaterialExpressionConstant3Vector, -300, -100, constant=unreal.LinearColor(0.85, 0.9, 0.9, 1))
    r = expr(m, unreal.MaterialExpressionConstant, -300, 40, r=0.03)
    o = expr(m, unreal.MaterialExpressionConstant, -300, 140, r=0.12)
    mel.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(o, "", unreal.MaterialProperty.MP_OPACITY)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    return m


def master_leaf(name="M_Leaf", foliage=True):
    """Leaf cards: masked two-sided foliage. Tint, Rough, Spec and Trans are parameters (defaults = the old constants).
    foliage=False (M_LeafBark): the same image as opaque default-lit bark - scan trunks under the foliage model
    transmitted the sun and came out white from a distance (polder 05-12)."""
    m = new_material(name)
    if foliage:
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
        m.set_editor_property("two_sided", True)
    t = expr(m, unreal.MaterialExpressionTextureSampleParameter2D, -400, 0, parameter_name="Diff",
             texture=unreal.load_asset(DEFAULT_TEX["Diff"]))
    tint = expr(m, unreal.MaterialExpressionVectorParameter, -400, -200, parameter_name="Tint",
                default_value=unreal.LinearColor(1, 1, 1, 1))
    col = expr(m, unreal.MaterialExpressionMultiply, -150, -100)
    mel.connect_material_expressions(t, "RGB", col, "A")
    mel.connect_material_expressions(tint, "", col, "B")
    mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    if foliage:
        mel.connect_material_property(t, "A", unreal.MaterialProperty.MP_OPACITY_MASK)
        sub = expr(m, unreal.MaterialExpressionMultiply, -100, 200)
        k = expr(m, unreal.MaterialExpressionScalarParameter, -300, 260, parameter_name="Trans", default_value=0.6)
        mel.connect_material_expressions(col, "", sub, "A")
        mel.connect_material_expressions(k, "", sub, "B")
        mel.connect_material_property(sub, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    r = expr(m, unreal.MaterialExpressionScalarParameter, -300, 120, parameter_name="Rough",
             default_value=0.55 if foliage else 0.85)
    mel.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    s = expr(m, unreal.MaterialExpressionScalarParameter, -300, 360, parameter_name="Spec", default_value=0.5)
    mel.connect_material_property(s, "", unreal.MaterialProperty.MP_SPECULAR)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)        # created assets are not on disk until saved (lesson: the first run had none)
    return m


def master_field():
    """Polder ground (Rafi 05-12: "flat glossy lime"), as polder2.field_mat: two scans projected from above in world
    space (Size m a tile; the tile meshes have no usable UVs), blended by world noise of Macro m (BLo..BHi = share of
    B), a slower value drift, Tint; roughness RoughMin..1 and low Spec: grass and soil never shine. World-space normal
    (the scan normal of a horizontal ground taken as is: no tangents needed)."""
    m = new_material("M_Field")
    m.set_editor_property("tangent_space_normal", False)
    S, V, C = unreal.MaterialExpressionScalarParameter, unreal.MaterialExpressionVectorParameter, unreal.MaterialExpressionConstant

    def op(cls, a, b, x, y, ia="A", ib="B"):
        e = expr(m, cls, x, y)
        mel.connect_material_expressions(a, "", e, ia)
        mel.connect_material_expressions(b, "", e, ib)
        return e

    wp = expr(m, unreal.MaterialExpressionWorldPosition, -1600, 0)
    xy = expr(m, unreal.MaterialExpressionComponentMask, -1400, 0, r=True, g=True, b=False, a=False)
    mel.connect_material_expressions(wp, "", xy, "")
    size = expr(m, S, -1600, 200, parameter_name="Size", default_value=2.0)
    uva = op(unreal.MaterialExpressionDivide, xy, op(unreal.MaterialExpressionMultiply, size,
                                                     expr(m, C, -1600, 300, r=100.0), -1400, 200), -1200, 100)
    uvb = op(unreal.MaterialExpressionAdd, op(unreal.MaterialExpressionMultiply, uva, expr(m, C, -1200, 300, r=0.73),
                                              -1000, 250),
             expr(m, unreal.MaterialExpressionConstant2Vector, -1000, 400, r=0.37, g=0.11), -850, 250)
    smp = {}
    for j, (lay, uv) in enumerate((("A", uva), ("B", uvb))):
        for i, (pn, st) in enumerate((("Diff", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR),
                                      ("Norm", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL),
                                      ("Rough", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS))):
            s = expr(m, unreal.MaterialExpressionTextureSampleParameter2D, -650, (j * 3 + i) * 220,
                     parameter_name=pn + lay, sampler_type=st,
                     texture=unreal.load_asset(DEFAULT_TEX["Normal" if pn == "Norm" else pn]))
            mel.connect_material_expressions(uv, "", s, "UVs")
            smp[pn + lay] = s
    macro = op(unreal.MaterialExpressionMultiply, expr(m, S, -1600, 700, parameter_name="Macro", default_value=30.0),
               expr(m, C, -1600, 800, r=100.0), -1400, 700)
    nf = getattr(unreal.NoiseFunction, "NOISEFUNCTION_GRADIENT_ALU", None)
    noises = []
    for i, (k, lo, hi) in enumerate(((1.0, 0.0, 1.0), (1.0 / 1.7, 0.88, 1.06))):
        pos = op(unreal.MaterialExpressionDivide, wp, op(unreal.MaterialExpressionDivide, macro,
                                                         expr(m, C, -1400, 900 + i * 200, r=k), -1200, 900 + i * 200),
                 -1000, 700 + i * 200)
        nz = expr(m, unreal.MaterialExpressionNoise, -800, 700 + i * 200, scale=1.0, levels=5, output_min=lo,
                  output_max=hi, turbulence=False)
        if nf is not None:
            nz.set_editor_property("noise_function", nf)
        mel.connect_material_expressions(pos, "", nz, "Position")
        noises.append(nz)
    blo = expr(m, S, -800, 1100, parameter_name="BLo", default_value=0.5)
    bhi = expr(m, S, -800, 1200, parameter_name="BHi", default_value=0.75)
    f = expr(m, unreal.MaterialExpressionSaturate, -400, 900)
    mel.connect_material_expressions(op(unreal.MaterialExpressionDivide,
                                        op(unreal.MaterialExpressionSubtract, noises[0], blo, -600, 800),
                                        op(unreal.MaterialExpressionSubtract, bhi, blo, -600, 1000), -500, 900), "", f, "")

    def lerp(a, b, x, y, pin="RGB"):
        e = expr(m, unreal.MaterialExpressionLinearInterpolate, x, y)
        mel.connect_material_expressions(a, pin, e, "A")
        mel.connect_material_expressions(b, pin, e, "B")
        mel.connect_material_expressions(f, "", e, "Alpha")
        return e

    col = expr(m, unreal.MaterialExpressionDesaturation, -200, 0)     # the grass scans are greener than a Dutch meadow
    mel.connect_material_expressions(lerp(smp["DiffA"], smp["DiffB"], -300, 0), "", col, "")
    mel.connect_material_expressions(expr(m, S, -300, 150, parameter_name="Desat", default_value=0.0), "", col, "Fraction")
    tint = expr(m, V, -300, -200, parameter_name="Tint", default_value=unreal.LinearColor(1, 1, 1, 1))
    base = op(unreal.MaterialExpressionMultiply, op(unreal.MaterialExpressionMultiply, col, tint, -150, -100),
              noises[1], 0, -50)
    mel.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rmin = expr(m, S, -300, 500, parameter_name="RoughMin", default_value=0.82)
    rl = lerp(smp["RoughA"], smp["RoughB"], -300, 400, pin="R")
    rough = op(unreal.MaterialExpressionAdd, rmin, op(unreal.MaterialExpressionMultiply, rl,
                                                      op(unreal.MaterialExpressionSubtract, expr(m, C, -300, 650, r=1.0),
                                                         rmin, -150, 600), -50, 450), 100, 450)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(lerp(smp["NormA"], smp["NormB"], -300, 250), "", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(expr(m, S, 0, 700, parameter_name="Spec", default_value=0.2), "",
                                  unreal.MaterialProperty.MP_SPECULAR)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    return m


def master_bark():
    """Niveau 7 (Rafi: "the bark is stretched and you see a line where the texture starts and ends"): curve-made
    branches have UVs running 0..1 along each whole branch. Project the bark scan in world space instead (the engine's
    WorldAlignedTexture / WorldAlignedNormal, 2.15 m per tile, as the box projection in Blender): no stretching, no
    seam, the same scale on trunk and twig."""
    m = new_material("M_Bark")
    m.set_editor_property("tangent_space_normal", False)       # WorldAlignedNormal gives a world-space normal
    tx = scan_textures("bark_willow_02")
    size = expr(m, unreal.MaterialExpressionConstant3Vector, -900, 0, constant=unreal.LinearColor(215, 215, 215, 0))
    lib = "/Engine/Functions/Engine_MaterialFunctions01/Texturing/"
    outs = {}
    for i, (key, fn) in enumerate((("diff", "WorldAlignedTexture"), ("nor", "WorldAlignedNormal"),
                                   ("rough", "WorldAlignedTexture"))):
        to = expr(m, unreal.MaterialExpressionTextureObject, -700, i * 260, texture=tx[key])
        fc = expr(m, unreal.MaterialExpressionMaterialFunctionCall, -400, i * 260)
        fc.set_material_function(unreal.load_asset(lib + fn))
        ok = mel.connect_material_expressions(to, "", fc, "TextureObject") and             mel.connect_material_expressions(size, "", fc, "TextureSize")
        log("M_Bark", fn, "connected" if ok else "NOT CONNECTED")
        outs[key] = fc
    tint = expr(m, unreal.MaterialExpressionConstant3Vector, -400, -200, constant=unreal.LinearColor(0.55, 0.52, 0.48, 1))   # 05-12: 0.8 read white in the sun
    mul = expr(m, unreal.MaterialExpressionMultiply, -100, -100)
    mel.connect_material_expressions(outs["diff"], "XYZ Texture", mul, "A")
    mel.connect_material_expressions(tint, "", mul, "B")
    ok = [mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_BASE_COLOR),
          mel.connect_material_property(outs["nor"], "XYZ Texture", unreal.MaterialProperty.MP_NORMAL)]
    mask = expr(m, unreal.MaterialExpressionComponentMask, -100, 400, r=True, g=False, b=False, a=False)
    mel.connect_material_expressions(outs["rough"], "XYZ Texture", mask, "")
    ok.append(mel.connect_material_property(mask, "", unreal.MaterialProperty.MP_ROUGHNESS))
    log("M_Bark outputs", ok)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    return m


def master_water(normal_tex):
    """Canal water: very dark, smooth, two panning layers of a tiling ripple normal (wind ripples of 10-30 cm)."""
    m = new_material("M_Water")
    c = expr(m, unreal.MaterialExpressionConstant3Vector, -300, -200, constant=unreal.LinearColor(0.010, 0.013, 0.008, 1))
    r = expr(m, unreal.MaterialExpressionConstant, -300, -60, r=0.03)
    mel.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    wp = expr(m, unreal.MaterialExpressionWorldPosition, -1100, 200)
    mask = expr(m, unreal.MaterialExpressionComponentMask, -900, 200, r=True, g=True, b=False, a=False)
    mel.connect_material_expressions(wp, "", mask, "")
    adds = []
    for i, (scale, sx, sy) in enumerate(((1 / 250.0, 0.02, 0.01), (1 / 90.0, -0.015, 0.025))):
        mul = expr(m, unreal.MaterialExpressionMultiply, -700, 120 + i * 220)
        k = expr(m, unreal.MaterialExpressionConstant, -900, 320 + i * 220, r=scale)
        mel.connect_material_expressions(mask, "", mul, "A")
        mel.connect_material_expressions(k, "", mul, "B")
        pan = expr(m, unreal.MaterialExpressionPanner, -500, 120 + i * 220, speed_x=sx, speed_y=sy)
        mel.connect_material_expressions(mul, "", pan, "Coordinate")
        s = expr(m, unreal.MaterialExpressionTextureSample, -300, 120 + i * 220, texture=normal_tex,
                 sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        mel.connect_material_expressions(pan, "", s, "UVs")
        adds.append(s)
    blend = expr(m, unreal.MaterialExpressionAdd, -100, 200)
    mel.connect_material_expressions(adds[0], "RGB", blend, "A")
    mel.connect_material_expressions(adds[1], "RGB", blend, "B")
    flat = expr(m, unreal.MaterialExpressionMultiply, 50, 200)
    k = expr(m, unreal.MaterialExpressionConstant3Vector, -100, 360, constant=unreal.LinearColor(0.35, 0.35, 1.0, 1))
    mel.connect_material_expressions(blend, "", flat, "A")
    mel.connect_material_expressions(k, "", flat, "B")
    nrm = expr(m, unreal.MaterialExpressionNormalize, 200, 200)
    mel.connect_material_expressions(flat, "", nrm, "")
    mel.connect_material_property(nrm, "", unreal.MaterialProperty.MP_NORMAL)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)        # created assets are not on disk until saved (lesson: the first run had none)
    return m


def instance(name, parent, params):
    path = f"{G}/Materials/Instances/MI_{name}"
    if eal.does_asset_exist(path):
        mi = unreal.load_asset(path)
    else:
        mi = at.create_asset(f"MI_{name}", f"{G}/Materials/Instances", unreal.MaterialInstanceConstant,
                             unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, parent)
    for k, v in params.items():
        if isinstance(v, unreal.Texture):
            mel.set_material_instance_texture_parameter_value(mi, k, v)
        elif isinstance(v, (tuple, list)):
            mel.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(v[0], v[1], v[2], 1.0))
        else:
            mel.set_material_instance_scalar_parameter_value(mi, k, float(v))
    eal.save_loaded_asset(mi)
    return mi


def ripple_texture():
    """A tiling ripple normal map made here with plain maths (no external image): sum of a few sine waves in random
    directions -> height -> normal. 512 px, imported as a normal map."""
    out = EXP / "T_WaterRipple.tga"
    if not out.exists():
        import random
        import struct
        rng = random.Random(3)
        waves = [(rng.uniform(0, 2 * math.pi), rng.randint(2, 9), rng.uniform(0, 2 * math.pi), rng.uniform(0.4, 1.0))
                 for _ in range(14)]
        N = 512
        h = [[sum(a * math.sin(2 * math.pi * k * (x * math.cos(t) + y * math.sin(t)) / N + p) for t, k, p, a in waves)
              for x in range(N)] for y in range(N)]
        px = bytearray()
        for y in range(N - 1, -1, -1):
            for x in range(N):
                dx = (h[y][(x + 1) % N] - h[y][x - 1]) * 0.5
                dy = (h[(y + 1) % N][x] - h[y - 1][x]) * 0.5
                nx, ny, nz = -dx * 0.15, -dy * 0.15, 1.0
                ln = math.sqrt(nx * nx + ny * ny + nz * nz)
                px += bytes((int((nz / ln * 0.5 + 0.5) * 255), int((ny / ln * 0.5 + 0.5) * 255),
                             int((nx / ln * 0.5 + 0.5) * 255)))
        hdr = struct.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, N, N, 24, 0)
        out.write_bytes(hdr + bytes(px))
    return texture(out, normal=True)


# ---------------------------------------------------------------------------- meshes and level


def import_fbx(path, nanite=True):
    """nanite=False: import without building Nanite; the caller sets materials/collision and then calls
    enable_nanite(sm) once (every nanite_settings or static_materials change rebuilds the whole Nanite mesh)."""
    opts = unreal.FbxImportUI()
    opts.set_editor_property("import_mesh", True)
    opts.set_editor_property("import_materials", False)
    opts.set_editor_property("import_textures", False)
    opts.set_editor_property("import_as_skeletal", False)
    sd = opts.static_mesh_import_data
    sd.set_editor_property("combine_meshes", True)
    sd.set_editor_property("build_nanite", nanite)
    sd.set_editor_property("generate_lightmap_u_vs", False)
    sd.set_editor_property("auto_generate_collision", False)
    sd.set_editor_property("import_uniform_scale", 1.0)
    res = import_file(path, f"{G}/Meshes", opts, name="SM_" + path.stem)
    sm = next((r for r in res if isinstance(r, unreal.StaticMesh)), None)
    if sm and nanite:
        fallback(sm)
    return sm


def enable_nanite(sm):
    """Nanite on with the fine fallback in ONE settings change: one Nanite build."""
    ns = sm.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", True)
    ns.set_editor_property("fallback_target", unreal.NaniteFallbackTarget.RELATIVE_ERROR)
    ns.set_editor_property("fallback_relative_error", FALLBACK_ERROR)
    sm.set_editor_property("nanite_settings", ns)


FALLBACK_ERROR = 0.1   # Rafi 29-11: the default (1.0) left holes in the fronts; the coarse version must be the same house


def fallback(sm):
    """The non-Nanite stand-in of a mesh (used where Nanite cannot draw): reduce only to a small error, so a 100 m tile
    keeps its windows, doors and roof edges instead of the default's holes."""
    ns = sm.get_editor_property("nanite_settings")
    if ns.get_editor_property("fallback_target") == unreal.NaniteFallbackTarget.RELATIVE_ERROR and             abs(ns.get_editor_property("fallback_relative_error") - FALLBACK_ERROR) < 1e-6:
        return False
    ns.set_editor_property("fallback_target", unreal.NaniteFallbackTarget.RELATIVE_ERROR)
    ns.set_editor_property("fallback_relative_error", FALLBACK_ERROR)
    sm.set_editor_property("nanite_settings", ns)
    unreal.EditorAssetLibrary.save_loaded_asset(sm)
    return True


def main_assets():
    """Stage 1 (headless commandlet): textures, materials, meshes. Spawning actors needs an editor world: stage 2."""
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX false")
    mats = json.loads((EXP / "materials.json").read_text(encoding="utf-8"))
    place = json.loads((EXP / "placements.json").read_text(encoding="utf-8"))
    masters = dict(M_Scan=master_scan(), M_Paint=master_paint(), M_Simple=master_simple(), M_Glass=master_glass(),
                   M_Leaf=master_leaf(), M_Water=master_water(ripple_texture()))
    wood = scan_textures("weathered_planks")
    mi = {}
    for bname, info in mats.items():
        p = info.get("params", {})
        master = info["master"]
        safe = "".join(ch if ch.isalnum() else "_" for ch in bname)
        if master == "M_Scan":
            tx = scan_textures(p["tex"])
            mi[bname] = instance(safe, masters[master], dict(Diff=tx["diff"], Normal=tx["nor"], Rough=tx["rough"],
                                                              Tint=p.get("tint", (1, 1, 1)), ScaleU=p["size_u"],
                                                              ScaleV=p["size_v"]))
        elif master == "M_Paint":
            mi[bname] = instance(safe, masters[master], dict(Tint=p.get("tint", (0.8, 0.8, 0.76)), Normal=wood["nor"]))
        elif master == "M_Leaf":
            img = (p.get("image") or "leaves_elm.png")
            mi[bname] = instance(safe, masters[master], dict(Diff=texture(DEC / img)))
        elif master == "M_Simple":
            mi[bname] = instance(safe, masters[master], dict(Color=p["color"], Roughness=p["roughness"],
                                                              Metallic=p["metallic"]))
        else:
            mi[bname] = masters[master]
    log(f"{len(mi)} material instances")

    meshes = {}
    for f in sorted(EXP.glob("*.fbx")):
        if eal.does_asset_exist(f"{G}/Meshes/SM_{f.stem}"):
            meshes[f.stem] = unreal.load_asset(f"{G}/Meshes/SM_{f.stem}")
            continue
        sm = import_fbx(f)
        if sm is None:
            log("import failed", f.name)
            continue
        meshes[f.stem] = sm
    safe = {"".join(ch if ch.isalnum() else "_" for ch in k): k for k in mi}
    for stem, sm in meshes.items():         # (re)assign every slot: also meshes imported in an earlier run
        for i, smat in enumerate(sm.get_editor_property("static_materials")):
            nm = str(smat.material_slot_name)
            base = nm[:-4] if nm[-4:-3] == "_" and nm[-3:].isdigit() else nm      # Blender copies: Prop_bark.001
            key = safe.get(nm) or safe.get(base)
            if key:
                sm.set_material(i, mi[key])
            else:
                unreal.log_warning(f"[ue] no material for slot {nm} in {stem}")
        eal.save_loaded_asset(sm)
    log(f"{len(meshes)} meshes imported (Nanite)")


def setup_light(eas, el, az):
    """Physical sun + sky atmosphere + sky light + fog, manual camera exposure (shared by niveau 6 and 7)."""
    # light: physical sun + atmosphere + sky light + fog; exposure manual (EV100 for a sunny afternoon street)
    sun = eas.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 1000))
    # Blender: sun at azimuth az (deg from +x, ccw); UE light points FROM the sun: pitch = -el, yaw = 180 + (-az)
    sun.set_actor_rotation(unreal.Rotator(0.0, -el, 180.0 - az), False)
    lc = sun.light_component
    lc.set_editor_property("intensity", 75000.0)          # lux, like the measured Blender sky sun at ~38 deg
    lc.set_editor_property("atmosphere_sun_light", True)
    eas.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0))
    sky = eas.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 500))
    sky.light_component.set_editor_property("real_time_capture", True)
    eas.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0, 0, 0))
    ppv = eas.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 0))
    ppv.set_editor_property("unbound", True)
    s = ppv.settings
    s.set_editor_property("override_auto_exposure_method", True)
    s.set_editor_property("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL)
    # manual exposure like a real camera: f/8, 1/160 s, ISO 100 = EV100 13.3 (a sunny street with tree shade)
    s.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    s.set_editor_property("auto_exposure_apply_physical_camera_exposure", True)
    s.set_editor_property("override_auto_exposure_bias", True)
    s.set_editor_property("auto_exposure_bias", 0.0)
    s.set_editor_property("override_camera_shutter_speed", True)
    s.set_editor_property("camera_shutter_speed", 160.0)
    s.set_editor_property("override_camera_iso", True)
    s.set_editor_property("camera_iso", 100.0)
    s.set_editor_property("override_depth_of_field_fstop", True)
    s.set_editor_property("depth_of_field_fstop", 8.0)
    ppv.set_editor_property("settings", s)


def main_level():
    """Stage 2 (editor with a world, -ExecutePythonScript): the level, then the screenshots/fps (shoot.py)."""
    place = json.loads((EXP / "placements.json").read_text(encoding="utf-8"))
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    # the map is the editor's startup map, so it cannot be deleted while open: load it and empty it instead
    if eal.does_asset_exist("/Game/Maps/Reguliersgracht"):
        les.load_level("/Game/Maps/Reguliersgracht")
    else:
        les.new_level("/Game/Maps/Reguliersgracht")
    for actor in eas.get_all_level_actors():
        eas.destroy_actor(actor)
    meshes = {f.stem: unreal.load_asset(f"{G}/Meshes/SM_{f.stem}") for f in sorted(EXP.glob("*.fbx"))}
    for stem, sm in meshes.items():
        if sm and not stem.startswith("tree_"):
            eas.spawn_actor_from_object(sm, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
    masters = {n: unreal.load_asset(f"{G}/Materials/{n}") for n in ("M_Water",)}

    for t in place["trees"]:
        sm = meshes.get(f"tree_{t['proto']}")
        if sm:
            eas.spawn_actor_from_object(sm, ue(t["pos"]), unreal.Rotator(0, 0, t["yaw"]))
    # water: a plane at the canal level with the ripple material
    plane = unreal.load_asset("/Engine/BasicShapes/Plane")
    wz = place["water_z"]
    w = eas.spawn_actor_from_object(plane, unreal.Vector(0, 0, wz * 100.0), unreal.Rotator(0, 0, 0))
    w.set_actor_scale3d(unreal.Vector(1200, 1200, 1))
    w.static_mesh_component.set_material(0, masters["M_Water"])

    setup_light(eas, place["sun"]["elevation"], place["sun"]["azimuth"])
    for name, c in place["cams"].items():
        cam = eas.spawn_actor_from_class(unreal.CineCameraActor, ue(c["loc"]))
        d = unreal.Vector(c["target"][0] - c["loc"][0], -(c["target"][1] - c["loc"][1]), c["target"][2] - c["loc"][2])
        cam.set_actor_rotation(d.rotator(), False)
        cam.set_actor_label(f"Cam_{name}")
        cc = cam.get_cine_camera_component()
        cc.set_editor_property("current_focal_length", c["focal"])
        fb = cc.filmback
        fb.sensor_width, fb.sensor_height = 36.0, 20.25
        cc.set_editor_property("filmback", fb)
    les.save_current_level()
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    log("level saved: /Game/Maps/Reguliersgracht")


import os  # noqa: E402
import sys  # noqa: E402

if os.environ.get("LAB_NO_AUTORUN"):     # imported as a library (niveau 7: build_district.py)
    pass
elif "level" in sys.argv:
    main_level()
    sys.path.insert(0, str(ROOT / "tools" / "unreal"))
    log("starting shoot.py")
    import shoot  # noqa: E402,F401  (registers its tick callback: screenshots, fps, quit)
    log(f"shoot registered, {len(shoot.cams)} cameras")
else:
    main_assets()
