"""Round 3 (28-12): rain and wet streets.
  MPC_Weer (Nat = how wet, Regen = how hard it rains; LabHeist.cpp RainTick sets them) and M_Regen, the falling drops.
  Every M_Scan and M_ScanMoss gets a wet layer between its own nodes and its outputs (nothing else in it changes), off by
  default; the instances of streets and pavements get Nat = 1. Safe to run again.
  python tools/unreal/run_ue.py regen "Regen" "importeren" --cmd tools/unreal/import_regen.py --timeout 3600
  LAB_DROOG=1 only lists the materials and instances it would touch."""
import os
import re

import unreal

DST = "/Game/Lab/Sky"
DRY = os.environ.get("LAB_DROOG") == "1"
STREET = re.compile(r"klinker|asphalt|asfalt|tiles|tegel|stoep", re.I)
INDOORS = re.compile(r"/(museum|basis|interieur|winkel|supermarkt|garage)[^/]*/", re.I)
eal, mel, MP = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.MaterialProperty
at = unreal.AssetToolsHelpers.get_asset_tools()
F1, F3, F4 = (getattr(unreal.CustomMaterialOutputType, f"CMOT_FLOAT{n}") for n in (1, 3, 4))


def expr(m, cls, x, y, **props):
    e = mel.create_material_expression(m, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def custom(m, x, y, desc, out, code, links):
    e = expr(m, unreal.MaterialExpressionCustom, x, y, description=desc, output_type=out)
    ins = [unreal.CustomInput() for _ in links]
    for i, n in zip(ins, links):
        i.set_editor_property("input_name", n)
    e.set_editor_property("inputs", ins)
    e.set_editor_property("code", code)
    for n, (src, pin) in links.items():
        assert mel.connect_material_expressions(src, pin, e, n), n
    return e


def flat(m, cls, x, y):
    """World positions are double precision; a Custom node wants plain floats (the world is 5 km: 0.03 cm)."""
    t = expr(m, unreal.MaterialExpressionTruncateLWC, x + 200, y)
    assert mel.connect_material_expressions(expr(m, cls, x, y), "", t, "")
    return t, ""


def weather():
    path = f"{DST}/MPC_Weer"
    c = unreal.load_asset(path) if eal.does_asset_exist(path) else None
    if c is None:
        c = at.create_asset("MPC_Weer", DST, unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
        ps = []
        for n in ("Nat", "Regen"):
            p = unreal.CollectionScalarParameter()
            p.set_editor_property("parameter_name", n)
            p.set_editor_property("default_value", 0.0)
            ps.append(p)
        c.set_editor_property("scalar_parameters", ps)
        eal.save_loaded_asset(c)
    return c


def drops(mpc):
    path = f"{DST}/M_Regen"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    m = at.create_asset("M_Regen", DST, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    # lit by the haze's light volume, so drops light up under a street lamp
    m.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL)
    m.set_editor_property("two_sided", True)
    uv = expr(m, unreal.MaterialExpressionTextureCoordinate, -900, 0), ""
    links = {"UV": uv,
             "Id": (expr(m, unreal.MaterialExpressionPerInstanceCustomData, -900, 100, data_index=0), ""),
             "WP": flat(m, unreal.MaterialExpressionWorldPosition, -900, 200),
             "Cam": flat(m, unreal.MaterialExpressionCameraPositionWS, -900, 300),
             "T": (expr(m, unreal.MaterialExpressionTime, -900, 400), ""),
             "Hard": (expr(m, unreal.MaterialExpressionCollectionParameter, -900, 500, collection=mpc, parameter_name="Regen"), "")}
    wpo = custom(m, -400, 300, "regen", F3, """
float3 seed = frac(sin((Id + 1.0) * float3(12.9898, 78.233, 37.719)) * 43758.5453);
float3 box = float3(2400.0, 2400.0, 1600.0);
float3 vel = float3(110.0, 60.0, -850.0) * (0.9 + 0.2 * frac(seed.x * 17.0));      // cm/s: a real drop falls 7 to 9 m/s
float3 rel = (frac(seed + (vel * T - Cam) / box) - 0.5) * box;
float dist = length(rel);
float3 dir = normalize(vel);
float3 side = normalize(cross(dir, rel) + 0.0001);
float show = step(frac(seed.y * 29.0), Hard) * step(80.0, dist);
float wide = max(0.2, dist * 0.0012);                                                // about a pixel far away
return Cam + rel + show * (dir * (UV.y - 0.5) * 32.0 + side * (UV.x - 0.5) * wide) - WP;
""", links)
    white = expr(m, unreal.MaterialExpressionConstant3Vector, -400, -100, constant=unreal.LinearColor(0.8, 0.85, 0.9, 1))
    see = custom(m, -400, 100, "vorm", F1, "return 0.28 * sin(3.14159 * UV.y) * sin(3.14159 * UV.x);", {"UV": uv})
    assert mel.connect_material_property(white, "", MP.MP_BASE_COLOR)
    assert mel.connect_material_property(see, "", MP.MP_OPACITY)
    assert mel.connect_material_property(wpo, "", MP.MP_WORLD_POSITION_OFFSET)
    mel.set_material_usage(m, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)


MASK = """
struct FNat { float r(float2 p) { return frac(sin(dot(fmod(p, 512.0), float2(127.1, 311.7))) * 43758.5453); }
  float n(float2 p) { float2 i = floor(p), f = frac(p); f = f * f * (3.0 - 2.0 * f);
    return lerp(lerp(r(i), r(i + float2(1, 0)), f.x), lerp(r(i + float2(0, 1)), r(i + 1.0), f.x), f.y); } } H;
float wet = Wet * Street * smoothstep(0.85, 0.97, Up.z);
if (wet <= 0.001) return float4(0, 0, 0, 0);
// puddles where the street has sunk: patches of 2 to 4 m with ragged edges, more of them the wetter it is
float low = 0.65 * H.n(WP.xy / 260.0) + 0.25 * H.n(WP.xy / 85.0) + 0.10 * H.n(WP.xy / 22.0);
float edge = lerp(0.85, 0.58, wet);
float pool = smoothstep(edge, edge + 0.07, low);
float2 ring = 0;
if (Hard > 0.0 && pool > 0.0)
{
    for (int k = 0; k < 2; k++)                                  // rings of drops, one per 22 cm cell, twice
    {
        float2 q = WP.xy / 22.0 + k * float2(0.37, 0.71), c = floor(q);
        float s = H.r(c + k * 19.0), age = frac(T * 1.3 + s);
        float2 at = frac(q) - 0.5 - 0.35 * (float2(H.r(c + 3.0), H.r(c + 7.0)) - 0.5);
        float d = length(at), w = (d - age * 0.4) * 38.0;
        ring += normalize(at + 0.0001) * sin(w) * exp(-w * w * 0.12) * (1.0 - age) * step(H.r(c + 11.0), Hard);
    }
}
return float4(wet, pool, ring * 0.25);
"""


def wet(m, mpc):
    """True if the layer was added; a second run leaves a done material alone."""
    base, rough, nor = (mel.get_material_property_input_node(m, p) for p in (MP.MP_BASE_COLOR, MP.MP_ROUGHNESS, MP.MP_NORMAL))
    if isinstance(base, unreal.MaterialExpressionCustom) and base.get_editor_property("description") == "nat kleur":
        return False
    assert base and rough and nor, f"{m.get_path_name()}: an output has no node"
    assert m.get_editor_property("tangent_space_normal"), m.get_path_name()
    pins = [mel.get_material_property_input_node_output_name(m, p) for p in (MP.MP_BASE_COLOR, MP.MP_ROUGHNESS, MP.MP_NORMAL)]
    par = lambda n, y: (expr(m, unreal.MaterialExpressionCollectionParameter, 300, y, collection=mpc, parameter_name=n), "")
    mask = custom(m, 700, 900, "nat", F4, MASK, {
        "WP": flat(m, unreal.MaterialExpressionWorldPosition, 300, 700),
        "Up": (expr(m, unreal.MaterialExpressionVertexNormalWS, 300, 800), ""),
        "Wet": par("Nat", 900), "Hard": par("Regen", 1000),
        "T": (expr(m, unreal.MaterialExpressionTime, 300, 1100), ""),
        "Street": (expr(m, unreal.MaterialExpressionScalarParameter, 300, 1200, parameter_name="Nat", default_value=0.0), "")})
    k = (mask, "")
    # water in the stone darkens it and makes it shine; a puddle is a mirror with rings in it
    c = custom(m, 1000, 0, "nat kleur", F3, "return C * lerp(1.0, 0.55, M.x) * lerp(1.0, 0.7, M.x * M.y);", {"C": (base, pins[0]), "M": k})
    r = custom(m, 1000, 200, "nat glans", F1, "return lerp(lerp(R, 0.12 + 0.3 * R, M.x), 0.03, M.x * M.y);", {"R": (rough, pins[1]), "M": k})
    n = custom(m, 1000, 400, "nat vlak", F3, "return normalize(lerp(float3(N.xy * lerp(1.0, 0.7, M.x), N.z), float3(M.zw, 1.0), M.x * M.y));",
               {"N": (nor, pins[2]), "M": k})
    for e, p in ((c, MP.MP_BASE_COLOR), (r, MP.MP_ROUGHNESS), (n, MP.MP_NORMAL)):
        assert mel.connect_material_property(e, "", p), p
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    return True


reg = unreal.AssetRegistryHelpers.get_asset_registry()
reg.scan_paths_synchronous(["/Game"], True)
masters, streets = {}, []
for d in reg.get_assets_by_class(unreal.TopLevelAssetPath("/Script/Engine", "MaterialInstanceConstant"), True):
    path = str(d.package_name)
    if not path.startswith("/Game/") or not STREET.search(str(d.asset_name)) or INDOORS.search(path):
        continue
    mi = d.get_asset()
    root = mi.get_base_material() if mi else None
    if root and root.get_name() in ("M_Scan", "M_ScanMoss") and root.get_path_name().startswith("/Game/"):
        masters[root.get_path_name()] = root
        streets.append(mi)
for p in masters:
    unreal.log_warning(f"[regen] master {p}")
for mi in streets:
    unreal.log_warning(f"[regen] straat {mi.get_path_name()}")
if not DRY:
    weer = weather()
    drops(weer)
    for m in masters.values():
        unreal.log_warning(f"[regen] {m.get_path_name()}: {'nat gemaakt' if wet(m, weer) else 'was al nat'}")
    for mi in streets:
        mel.set_material_instance_scalar_parameter_value(mi, "Nat", 1.0)
        eal.save_loaded_asset(mi)
unreal.log_warning(f"[regen] done: {len(masters)} masters, {len(streets)} instances")
