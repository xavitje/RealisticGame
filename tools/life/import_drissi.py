"""Rafi's own Drissi Works cars (tools/drissi/naar_ue.py) as drivable parts: /Game/Life/CarsLean/dw_<car>/SM_dw_<car>_body (Nanite),
_glass (see-through, no Nanite), _wheel_l, _wheel_r, with their materials. Places nothing.

  python tools/unreal/run_ue.py drissi "Drissi Works" "import" --cmd tools/life/import_drissi.py      LAB_CARS=x1,rossa for some of them
      "--args=-EnablePlugins=GeometryScripting"      (the collision boxes need it)      LAB_STAP=botsing: only those boxes, on the meshes that are there
"""
import json
import os
import pathlib

import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
CARS = (os.environ.get("LAB_CARS") or "x1,x1r,ottocento,orizzonte,ala,anima,terra,ritmo,rossa").split(",")
MAT, TEX = "/Game/Life/Materials", "/Game/Life/CarsLean/dw_tex"
NORMAL_SCALE = 4.0      # SCALE of naar_ue.py
eal, mel, MP = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.MaterialProperty
tools = unreal.AssetToolsHelpers.get_asset_tools()
ses = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.EditorStaticMeshLibrary   # commandlet: no subsystem
FLOAT1, FLOAT3 = unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT3


def run(src, dest, name, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = str(src), dest, name
    t.automated, t.save, t.replace_existing = True, True, True
    if options:
        t.options = options
    tools.import_asset_tasks([t])
    a = unreal.load_asset(f"{dest}/{name}")
    assert a, f"import failed: {src}"
    return a


def texture(src, dest, name, kind):
    t = run(src, dest, name)
    t.set_editor_property("srgb", kind == "beeld")
    t.set_editor_property("virtual_texture_streaming", False)      # the samplers of the masters are plain ones
    t.set_editor_property("compression_settings", {"beeld": unreal.TextureCompressionSettings.TC_DEFAULT, "masker": unreal.TextureCompressionSettings.TC_MASKS,
                                                   "normaal": unreal.TextureCompressionSettings.TC_NORMALMAP}[kind])
    eal.save_loaded_asset(t)
    return t


def mesh(src, dest, name, nanite):
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_materials, o.import_textures = True, False, False
    o.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
    o.static_mesh_import_data.combine_meshes = True
    o.static_mesh_import_data.build_nanite = nanite
    o.static_mesh_import_data.generate_lightmap_u_vs = False
    o.static_mesh_import_data.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    return run(src, dest, name, o)


def boxes(sm, info):
    """Physics (ALabCar) needs a simple hull that stays clear of kerbs; the wheels are raycasts."""
    d, opt = unreal.DynamicMesh(), unreal.GeometryScriptPrimitiveOptions()
    for x0, x1, y0, y1, z0, z1 in ([100 * v for v in b] for b in info["botsing"]):
        unreal.GeometryScript_Primitives.append_box(d, opt, unreal.Transform(unreal.Vector((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)), x1 - x0, y1 - y0, z1 - z0, 0, 0, 0,
                                                    unreal.GeometryScriptPrimitiveOriginMode.CENTER)
    o = unreal.GeometryScriptCollisionFromMeshOptions()
    o.set_editor_property("method", unreal.GeometryScriptCollisionGenerationMethod.ALIGNED_BOXES)
    unreal.GeometryScript_Collision.set_static_mesh_collision_from_mesh(d, sm, o)
    n = len(sm.get_editor_property("body_setup").get_editor_property("agg_geom").get_editor_property("box_elems"))      # the count of the library is always -1 in a commandlet
    assert n == 2, f"{sm.get_name()}: {n} collision boxes"


class Graph:
    """A master material made anew, so a changed script is a changed material (its instances stay)."""

    def __init__(self, name, **props):
        path = f"{MAT}/{name}"
        self.m = unreal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset(name, MAT, unreal.Material, unreal.MaterialFactoryNew())
        mel.delete_all_material_expressions(self.m)
        for k, v in props.items():
            self.m.set_editor_property(k, v)
        self.y = 0

    def e(self, cls, **props):
        self.y += 120
        x = mel.create_material_expression(self.m, getattr(unreal, "MaterialExpression" + cls), -900, self.y)
        for k, v in props.items():
            x.set_editor_property(k, v)
        return x

    def scalar(self, name, v):
        return self.e("ScalarParameter", parameter_name=name, default_value=v), ""

    def tex(self, name, default, sampler, uv):
        t = self.e("TextureSampleParameter2D", parameter_name=name, texture=default, sampler_type=sampler)
        if uv:
            assert mel.connect_material_expressions(uv[0], uv[1], t, "UVs"), name
        return t

    def code(self, out, code, **links):
        c = self.e("Custom", output_type=out, code=code)
        ins = [unreal.CustomInput() for _ in links]
        for i, n in zip(ins, links):
            i.set_editor_property("input_name", n)
        c.set_editor_property("inputs", ins)
        for n, (src, pin) in links.items():
            assert mel.connect_material_expressions(src, pin, c, n), n
        return c, ""

    def out(self, src, prop):
        assert mel.connect_material_property(src[0], src[1], prop), prop

    def done(self):
        mel.recompile_material(self.m)
        eal.save_loaded_asset(self.m)
        return self.m


def glow(g, colour):
    """A screen stays as bright in the picture by day as at night (the game's exposure is set by hand per time of day)."""
    inv = g.e("EyeAdaptationInverse")
    assert mel.connect_material_expressions(colour[0], colour[1], inv, "LightValue") or mel.connect_material_expressions(colour[0], colour[1], inv, ""), "EyeAdaptationInverse"
    return inv, ""


def surface(name, lak):
    """Every plain slot: colour, metal, roughness and a scan (R colour, G roughness, normal map) on UVs in metres. lak = with a clear coat, and dust near the road."""
    g = Graph(name, used_with_nanite=True, shading_model=unreal.MaterialShadingModel.MSM_CLEAR_COAT if lak else unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    col = g.e("VectorParameter", parameter_name="Kleur", default_value=unreal.LinearColor(.02, .02, .02, 1)), ""
    uv = g.code(unreal.CustomMaterialOutputType.CMOT_FLOAT2, "return UV / max(T, 0.001);", UV=(g.e("TextureCoordinate"), ""), T=g.scalar("Tegel", 1.))
    m = g.tex("Map", T["plastic"], unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, uv)
    n = g.tex("Normaal", T["plastic_n"], unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv)
    base = g.code(FLOAT3, "return C.rgb * max(0.0, 1.0 + (R - 0.5) * 2.0 * K);", C=col, R=(m, "R"), K=g.scalar("Kleurdetail", 0.))
    rough = g.code(FLOAT1, "return clamp(B + (G - 0.5) * K, 0.06, 0.98);", G=(m, "G"), B=g.scalar("Ruw", .5), K=g.scalar("Ruwdetail", 0.))
    if lak:
        d = g.code(FLOAT1, "float low = 1.0 - saturate(P.z / 75.0); return saturate((low * low * 0.55 + 0.05) * (0.5 + G) * 0.75 * S);",
                   P=(g.e("LocalPosition"), ""), G=(m, "G"), S=g.scalar("Stof", 0.))
        base = g.code(FLOAT3, "return lerp(C, float3(0.17, 0.145, 0.115), D);", C=base, D=d)
        rough = g.code(FLOAT1, "return saturate(R + 0.8 * D);", R=rough, D=d)
    g.out(base, MP.MP_BASE_COLOR)
    g.out(rough, MP.MP_ROUGHNESS)
    g.out(g.scalar("Metaal", 0.), MP.MP_METALLIC)
    g.out(g.code(FLOAT3, "return normalize(float3(N.xy * K, max(N.z, 0.001)));", N=(n, "RGB"), K=g.scalar("Relief", 0.)), MP.MP_NORMAL)
    if not lak:
        g.out(glow(g, g.code(FLOAT3, "return C.rgb * K;", C=(g.e("VectorParameter", parameter_name="Licht", default_value=unreal.LinearColor(0, 0, 0, 1)), ""), K=g.scalar("Gloed", 0.))), MP.MP_EMISSIVE_COLOR)
    return g.done()


def picture(name):
    g = Graph(name, used_with_nanite=True, blend_mode=unreal.BlendMode.BLEND_MASKED)
    t = g.tex("Beeld", unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture"), unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, None)
    g.out((t, "RGB"), MP.MP_BASE_COLOR)
    g.out((t, "A"), MP.MP_OPACITY_MASK)
    g.out(g.scalar("Ruw", .45), MP.MP_ROUGHNESS)
    g.out(glow(g, g.code(FLOAT3, "return C.rgb * K;", C=(t, "RGB"), K=g.scalar("Gloed", 0.))), MP.MP_EMISSIVE_COLOR)
    return g.done()


def glass(name):
    g = Graph(name, blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, translucency_lighting_mode=unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    c = g.e("Constant3Vector", constant=unreal.LinearColor(.004, .005, .005, 1)), ""
    g.out(c, MP.MP_BASE_COLOR)
    g.out((g.e("Constant", r=.05), ""), MP.MP_ROUGHNESS)
    f = g.e("Fresnel", exponent=4.0, base_reflect_fraction=0.0), ""
    g.out(g.code(FLOAT1, "return lerp(1.0 - T, 1.0, F * 0.7);", T=g.scalar("Doorlaat", .8), F=f), MP.MP_OPACITY)
    return g.done()


def instance(dest, name, parent, tex=None, vec=None, **scalars):
    path = f"{dest}/{name}"
    mi = unreal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset(name, dest, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, parent)
    for k, v in (vec or {}).items():
        mel.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*v, 1))
    for k, v in (tex or {}).items():
        mel.set_material_instance_texture_parameter_value(mi, k, v)
    for k, v in scalars.items():
        mel.set_material_instance_scalar_parameter_value(mi, k, float(v))
    mel.update_material_instance(mi)
    eal.save_loaded_asset(mi)
    return mi


def only_boxes():
    for c in CARS:
        sm = unreal.load_asset(f"/Game/Life/CarsLean/dw_{c}/SM_dw_{c}_body")
        ses.remove_collisions(sm)
        boxes(sm, json.loads((ROOT / "assets/life/cars" / f"dw_{c}" / "car.json").read_text()))
        eal.save_loaded_asset(sm)
        unreal.log_warning(f"[drissi] {c}: collision boxes, nanite {sm.get_editor_property('nanite_settings').enabled}")


BOXES = os.environ.get("LAB_STAP") == "botsing"
T = {}
for f in [] if BOXES else sorted((ROOT / "tools" / "drissi" / "tex").glob("*.png")):
    T[f.stem] = texture(f, TEX, f"T_dw_{f.stem}", "normaal" if f.stem.endswith("_n") else "masker")
PLAIN, LAK, BEELD, GLAS = [None] * 4 if BOXES else (surface("M_DrissiVlak", False), surface("M_DrissiLak", True), picture("M_DrissiBeeld"), glass("M_DrissiGlas"))
FLAT = unreal.load_asset(f"{MAT}/M_CarFlat")      # ALabCar switches the lamps of this material on
assert FLAT, "M_CarFlat missing (import_heist_cars.py makes it)"


def make(car, dest, src, slot, v):
    name = f"MI_{car}_{slot}"
    if "doorlaat" in v:
        return instance(dest, name, GLAS, Doorlaat=v["doorlaat"])
    if slot.startswith("ui_"):
        return instance(dest, name, BEELD, tex=dict(Beeld=texture(src / f"{slot}.png", dest, f"T_{car}_{slot}", "beeld")), Ruw=v["rough"], Gloed=.5 * v["gloed"])
    if slot == "lamp_voor":      # pale and polished = a headlight, clear red = a tail lamp (ALabCar::Build)
        return instance(dest, name, FLAT, vec=dict(Color=(.9, .9, .9)), Metal=0, Rough=.1, Emit=0)
    if slot == "lamp_achter":
        return instance(dest, name, FLAT, vec=dict(Color=(.5, .01, .01)), Metal=0, Rough=.2, Emit=0)
    paint = slot in ("paint", "lak_cabine")
    if paint:
        v = dict(v, map="plastic", tegel=.03, kleurdetail=.35, ruwdetail=0, hoogte_mm=0)      # the metal flakes
    k = dict(Metaal=v["metal"], Ruw=v["rough"], Tegel=v.get("tegel", 1), Kleurdetail=v.get("kleurdetail", 0), Ruwdetail=v.get("ruwdetail", 0),
             Relief=v.get("hoogte_mm", 0) / v.get("tegel", 1) / NORMAL_SCALE)
    tex = {"Map": T[v["map"]], "Normaal": T[v["map"] + "_n"]} if "map" in v else None
    if v["coat"] >= .6 and not v["gloed"]:
        return instance(dest, name, LAK, tex=tex, vec=dict(Kleur=v["kleur"]), Stof=1. if paint else 0., **k)
    return instance(dest, name, PLAIN, tex=tex, vec=dict(Kleur=v["kleur"], Licht=v.get("licht", (0, 0, 0))), Gloed=.5 * v["gloed"], **k)


if BOXES:
    only_boxes()
for c in [] if BOXES else CARS:
    car, dest = f"dw_{c}", f"/Game/Life/CarsLean/dw_{c}"
    src = ROOT / "assets" / "life" / "cars" / car
    info = json.loads((src / "car.json").read_text())
    mats = {s: make(car, dest, src, s, v) for s, v in info["materials"].items()}
    for part in ("body", "glass", "wheel_l", "wheel_r"):
        sm = mesh(src / f"{part}.fbx", dest, f"SM_{car}_{part}", part != "glass")
        names = [str(s.material_slot_name) for s in sm.static_materials]
        for i, n in enumerate(names):
            assert n in mats, f"{car} {part}: unknown slot {n}"
            sm.set_material(i, mats[n])
        bs = ses.get_lod_build_settings(sm, 0)
        bs.set_editor_property("distance_field_resolution_scale", 0.0)      # as build_life.lean()
        ses.set_lod_build_settings(sm, 0, bs)
        ses.remove_collisions(sm)
        if part == "body":
            boxes(sm, info)
        eal.save_loaded_asset(sm)
        b = sm.get_bounding_box()
        size = [round(getattr(b.max, a) - getattr(b.min, a)) for a in "xyz"]
        assert part != "body" or abs(size[0] - 100 * info["size"][0]) < 3, f"{car}: length {size} cm, car.json {info['size']} m"
        unreal.log_warning(f"[drissi] {car} {part}: {len(names)} slots, size cm {size}, min z {b.min.z:.1f}, nanite {sm.get_editor_property('nanite_settings').enabled}")
unreal.log_warning("[drissi] done")
