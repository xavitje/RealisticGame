"""Round 3 (28-12): rain and wet streets.
  MPC_Weer (Nat = how wet, Regen = how hard it rains, Dag = 1 by day, 0 at night; LabHeist.cpp RainTick sets them) and M_Regen, the falling drops.
  M_Scan is also on walls, roofs and floors indoors (4776 instances in Stad2Tegels alone), so it stays as it is: next to each
  M_Scan and M_ScanMoss comes a copy (M_ScanNat, M_ScanMossNat) with a wet layer between its nodes and its outputs, and only
  the instances of streets and pavements hang under it. LAB_TERUG=1 hangs them back. Run it again after build_district.py
  or wereld_grond3.py: those hang streets under M_Scan again.
  python tools/unreal/run_ue.py regen "Regen" "importeren" --cmd tools/unreal/import_regen.py --timeout 3600
  LAB_DROOG=1 only lists the materials and instances it would touch."""
import os
import re

import unreal

DST = "/Game/Lab/Sky"
DRY = os.environ.get("LAB_DROOG") == "1"
STREET = re.compile(r"klinker|asphalt|asfalt|tiles|tegel|stoep|fietsrood|trottoirband|inrit|bridge_deck|bridge_stone|brug_.*beton|_erf", re.I)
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
        for n in ("Nat", "Regen", "Dag"):
            p = unreal.CollectionScalarParameter()
            p.set_editor_property("parameter_name", n)
            p.set_editor_property("default_value", 1.0 if n == "Dag" else 0.0)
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
float wet = Wet * smoothstep(0.85, 0.97, Up.z);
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

# Rafi 28-12 (Mafia, GTA V next to ours): our streets lay pale and even as sand in the sun, theirs are dark and worn. By
# night they stay as light as they were: Rafi likes that warm look
WORN = """
struct FWorn { float r(float2 p) { return frac(sin(dot(fmod(p, 512.0), float2(127.1, 311.7))) * 43758.5453); }
  float n(float2 p) { float2 i = floor(p), f = frac(p); f = f * f * (3.0 - 2.0 * f);
    return lerp(lerp(r(i), r(i + float2(1, 0)), f.x), lerp(r(i + float2(0, 1)), r(i + 1.0), f.x), f.y); } } H;
float big = H.n(WP.xy / 1100.0), mid = H.n(WP.xy / 240.0 + 7.0), fine = H.n(WP.xy / 45.0 + 3.0);
float worn = lerp(0.74, 1.14, 0.5 * big + 0.35 * mid + 0.15 * fine);
worn *= 1.0 - 0.35 * smoothstep(0.72, 0.9, mid) * smoothstep(0.35, 0.7, fine);      // stains
C *= lerp(float3(1, 1, 1), worn * Tone, Day);
"""


def wet(m, mpc):
    base, rough, nor = (mel.get_material_property_input_node(m, p) for p in (MP.MP_BASE_COLOR, MP.MP_ROUGHNESS, MP.MP_NORMAL))
    assert base and rough and nor, f"{m.get_path_name()}: an output has no node"
    assert m.get_editor_property("tangent_space_normal"), m.get_path_name()
    pins = [mel.get_material_property_input_node_output_name(m, p) for p in (MP.MP_BASE_COLOR, MP.MP_ROUGHNESS, MP.MP_NORMAL)]
    par = lambda n, y: (expr(m, unreal.MaterialExpressionCollectionParameter, 300, y, collection=mpc, parameter_name=n), "")
    mask = custom(m, 700, 900, "nat", F4, MASK, {
        "WP": flat(m, unreal.MaterialExpressionWorldPosition, 300, 700),
        "Up": (expr(m, unreal.MaterialExpressionVertexNormalWS, 300, 800), ""),
        "Wet": par("Nat", 900), "Hard": par("Regen", 1000),
        "T": (expr(m, unreal.MaterialExpressionTime, 300, 1100), ""),
        })
    k = (mask, "")
    # water in the stone darkens it and makes it shine; a puddle is a mirror with rings in it
    c = custom(m, 1000, 0, "nat kleur", F3, WORN + "return C * lerp(1.0, 0.55, M.x) * lerp(1.0, 0.7, M.x * M.y);", {
        "C": (base, pins[0]), "M": k, "WP": flat(m, unreal.MaterialExpressionWorldPosition, 300, -300), "Day": par("Dag", -200),
        "Tone": (expr(m, unreal.MaterialExpressionVectorParameter, 300, -100, parameter_name="Dagkleur",
                      default_value=unreal.LinearColor(0.75, 0.75, 0.76, 1)), "")})
    r = custom(m, 1000, 200, "nat glans", F1, "return lerp(lerp(R, 0.12 + 0.3 * R, M.x), 0.03, M.x * M.y);", {"R": (rough, pins[1]), "M": k})
    n = custom(m, 1000, 400, "nat vlak", F3, "return normalize(lerp(float3(N.xy * lerp(1.0, 0.7, M.x), N.z), float3(M.zw, 1.0), M.x * M.y));",
               {"N": (nor, pins[2]), "M": k})
    for e, p in ((c, MP.MP_BASE_COLOR), (r, MP.MP_ROUGHNESS), (n, MP.MP_NORMAL)):
        assert mel.connect_material_property(e, "", p), p
    mel.recompile_material(m)
    eal.save_loaded_asset(m)


reg = unreal.AssetRegistryHelpers.get_asset_registry()
reg.scan_paths_synchronous(["/Game"], True)
BACK = os.environ.get("LAB_TERUG") == "1"
DRIES = ("M_Scan", "M_ScanMoss")
streets = []                                        # (instance, the dry master it hangs or hung under)
for d in reg.get_assets_by_class(unreal.TopLevelAssetPath("/Script/Engine", "MaterialInstanceConstant"), True):
    path = str(d.package_name)
    if not path.startswith("/Game/") or not STREET.search(str(d.asset_name)) or INDOORS.search(path) or re.search("basis|museum|AB_tegel", str(d.asset_name), re.I):
        continue
    mi = d.get_asset()
    root = mi.get_editor_property("parent") if mi else None
    dry = root.get_path_name().split(".")[0] if root else ""
    dry = dry[:-3] if dry.endswith("Nat") else dry
    if dry.startswith("/Game/") and dry.rsplit("/", 1)[1] in DRIES:
        streets.append((mi, dry))
        unreal.log_warning(f"[regen] straat {mi.get_path_name()} ({root.get_name()})")
if not DRY and not BACK:
    weer = weather()
    drops(weer)
    for dry in {d for _, d in streets}:
        if not eal.does_asset_exist(dry + "Nat"):
            assert eal.duplicate_asset(dry, dry + "Nat"), dry
            wet(unreal.load_asset(dry + "Nat"), weer)
            unreal.log_warning(f"[regen] {dry}Nat gemaakt")
if not DRY:
    for mi, dry in streets:
        mel.set_material_instance_parent(mi, unreal.load_asset(dry if BACK else dry + "Nat"))
        if not BACK and re.search("klinker|Bridge_deck", mi.get_name(), re.I):      # baked clay: red-brown (0.13, 0.085, 0.065), not yellow sand
            t = mel.get_material_instance_vector_parameter_value(mi, "Tint")             # Tint times Dagkleur is the same on every floor_klinkers: the new streets have a bluer Tint and went purple
            tex = mel.get_material_instance_texture_parameter_value(mi, "Diff")
            c = [w / v for w, v in zip((0.374, 0.255, 0.363), (t.r, t.g, t.b))] if "floor_klinkers" in tex.get_name() else (0.60, 0.44, 0.36)      # brick_pavement_04 (NB_klinkers, KV_klinker): the same red-brown hue, it was purple with 0.52 0.44 0.66
            mel.set_material_instance_vector_parameter_value(mi, "Dagkleur", unreal.LinearColor(*c, 1))
            unreal.log_warning(f"[regen] klinker {mi.get_path_name()} tint {t.r:.2f} {t.g:.2f} {t.b:.2f} dagkleur {c[0]:.2f} {c[1]:.2f} {c[2]:.2f} {tex.get_name()}")
        mel.update_material_instance(mi)
        eal.save_loaded_asset(mi)
unreal.log_warning(f"[regen] done: {len(streets)} instances under {len({d for _, d in streets})} masters")
