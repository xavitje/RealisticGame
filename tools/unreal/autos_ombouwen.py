"""29-12: Epic's City Sample vehicles -> our own brand-free Dutch cars, /Game/Life/CarsLean/<name>/SM_<name>_body, _glass, _wheel_l/_r, _rear_l/_r, _full.
Runs without a window in the loose project D:/RG_voertuigen (virtual textures ON, plugin GeometryScripting):
  UnrealEditor-Cmd.exe <project> -run=pythonscript -script=<repo>/tools/unreal/autos_ombouwen.py
    LAB_OPDRUK=<out folder of tools/life/autos_opdruk_nl.py>   LAB_AUTOS=sedan,taxi: only those   LAB_STAP=materiaal | mesh: only that half
Takes off: every emblem (assets/life/city_sample_materialen.json) and the American plates. Adds: Dutch plates with invented numbers (custom primitive data 8
chooses one of 28 yellow or 4 blue ones), the lamps that arrive broken, police stripes, simple collision. Epic's own meshes are not changed;
its print textures and two material graphs are. Colour of the paint: custom primitive data 0 (see "lak" in the json)."""
import json
import math
import os
import pathlib

import numpy as np
import unreal

REPO = pathlib.Path(__file__).resolve().parents[2]
FACTS = json.loads((REPO / "assets/life/city_sample_materialen.json").read_text(encoding="utf-8"))
SIZES = json.loads((REPO / "assets/life/city_sample_maten.json").read_text(encoding="utf-8"))
ROOT, OUT, MAT = "/Game/CitySampleVehicles", "/Game/Life/CarsLean", "/Game/Life/CarsLean/cs_materiaal"
CARS = dict(gezinsbus="vehicle01_Van", gezinsauto="vehicle02_Car", sedan_groot="vehicle03_Car", pickup="vehicle04_Truck", suv="vehicle05_Car", sportauto="vehicle06_Car",
            sedan="vehicle07_Car", politie="vehicle07_Car", trekker="vehicle08_Truck", oplegger="vehicle08_Trailer", bezorgbus="vehicle09_Van", stadsbus="vehicle10_Bus",
            vuilniswagen="vehicle11_Truck", taxi="vehicle12_Car")
ONLY = [x for x in os.environ.get("LAB_AUTOS", "").split(",") if x]
STEP = os.environ.get("LAB_STAP", "")
# as delivered 1.2 to 3 million triangles: how many the body keeps, and which part of each wheel
LIGHT = dict(vuilniswagen=(400_000, .35), stadsbus=(500_000, 1), trekker=(480_000, .4), bezorgbus=(480_000, 1))
V, R, T = unreal.Vector, unreal.Rotator, unreal.Transform
eal, mel, MP = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.MaterialProperty
tools = unreal.AssetToolsHelpers.get_asset_tools()
AU, DEC, ED, MM, SEL = (unreal.GeometryScript_AssetUtils, unreal.GeometryScript_MeshDecomposition, unreal.GeometryScript_MeshEdits, unreal.GeometryScript_Materials,
                        unreal.GeometryScript_MeshSelection)
TRI = unreal.GeometryScriptMeshSelectionType.TRIANGLES


def pick(v, kind):
    return next(x for x in (v if isinstance(v, tuple) else (v,)) if isinstance(x, kind))


# ---------------------------------------------------------------- materials
def textures():
    """The Dutch prints over Epic's (same asset, so every material that uses it follows), the plates and the police stripes as plain textures."""
    src = pathlib.Path(os.environ["LAB_OPDRUK"])
    where = {p.rsplit("/", 1)[1].split(".")[0]: p.split(".")[0] for p in eal.list_assets(ROOT, recursive=True) if "/Texture/" in p}
    for name in sorted({f.name.split(".")[0] for f in src.glob("T_veh*.png")}):
        old = unreal.load_asset(where[name])
        keep = {k: old.get_editor_property(k) for k in ("compression_settings", "srgb", "virtual_texture_streaming", "lod_group")}
        cols = 1 + max((int(f.stem.rsplit('.', 1)[1]) - 1001) % 10 for f in src.glob(name + ".1*.png"))      # the old asset still says 32 px while it loads
        t = bring(sorted(src.glob(name + ".1*.png"))[0], where[name].rsplit("/", 1)[0], name)
        for k, v in keep.items():
            t.set_editor_property(k, v)
        eal.save_loaded_asset(t)
        assert t.blueprint_get_size_x() in (cols * 2048, cols * 4096), f"{name}: {t.blueprint_get_size_x()} px wide for {cols} columns, the UDIM set was not found"
    for f in ("kentekens", "politie_r", "politie_l"):
        t = bring(src / f"{f}.png", MAT, f"T_{f}")
        t.set_editor_property("never_stream", True)      # placed without UVs: the streamer cannot know how large it is on screen
        eal.save_loaded_asset(t)


def bring(f, folder, name):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = str(f), folder, name
    t.automated, t.save, t.replace_existing = True, True, True
    tools.import_asset_tasks([t])
    a = unreal.load_asset(f"{folder}/{name}")
    assert a, f"import failed: {f}"
    return a


def lamps():
    """As delivered the output of M_Veh_Opaque skips print, lamps and dirt, and VehicleEmissive misses a function (autos_lak_licht.py found this). Saved here."""
    fn = unreal.load_asset(ROOT + "/Material/MaterialFunction/VehicleEmissive")
    c = unreal.find_object(None, fn.get_path_name() + ":MaterialExpressionMaterialFunctionCall_9")
    c.set_editor_property("material_function", unreal.load_asset(ROOT + "/Material/MF_UnpackTrafficVehicleInstanceCustomData"))
    mel.update_material_function(fn, None)
    m = unreal.load_asset(ROOT + "/Material/M_Veh_Opaque")
    end = unreal.find_object(None, m.get_path_name() + ":MaterialExpressionMaterialFunctionCall_5")
    assert mel.connect_material_property(end, "", MP.MP_MATERIAL_ATTRIBUTES), "lamps not connected"
    mel.recompile_material(m)
    eal.save_loaded_asset(fn)
    eal.save_loaded_asset(m)


class Graph:
    def __init__(self, name, **props):
        p = f"{MAT}/{name}"
        self.m = unreal.load_asset(p) if eal.does_asset_exist(p) else tools.create_asset(name, MAT, unreal.Material, unreal.MaterialFactoryNew())
        mel.delete_all_material_expressions(self.m)
        for k, v in dict(props, used_with_nanite=True).items():
            self.m.set_editor_property(k, v)

    def e(self, cls, **props):
        x = mel.create_material_expression(self.m, getattr(unreal, "MaterialExpression" + cls), -700, 0)
        for k, v in props.items():
            x.set_editor_property(k, v)
        return x

    def code(self, kind, code, **links):
        c = self.e("Custom", output_type=getattr(unreal.CustomMaterialOutputType, "CMOT_FLOAT" + str(kind)), code=code)
        ins = [unreal.CustomInput() for _ in links]
        for i, n in zip(ins, links):
            i.set_editor_property("input_name", n)
        c.set_editor_property("inputs", ins)
        for n, x in links.items():
            x, pin = x if isinstance(x, tuple) else (x, "")
            assert mel.connect_material_expressions(x, pin, c, n), n
        return c

    def tex(self, asset, uv):
        t = self.e("TextureSample", texture=unreal.load_asset(f"{MAT}/{asset}"))
        assert mel.connect_material_expressions(uv, "", t, "UVs")
        return t

    def out(self, x, pin, prop):
        assert mel.connect_material_property(x, pin, prop), prop

    def done(self):
        self.out(self.e("Constant", r=.35), "", MP.MP_ROUGHNESS)
        mel.recompile_material(self.m)
        eal.save_loaded_asset(self.m)


def masters():
    """Both find their place on the car from the position in the car (cm), not from UVs."""
    g = Graph("M_Kenteken")
    vec = {n: g.e("VectorParameter", parameter_name=n, default_value=unreal.LinearColor(50, 11, 0, 0)) for n in ("Voor", "Achter")}      # middle z, height in z
    nr = g.e("ScalarParameter", parameter_name="Nummer", default_value=0, use_custom_primitive_data=True, primitive_data_index=8)
    uv = g.code(2, """float2 a = P.x > 0 ? F.rg : B.rg; float u = 0.5 + (P.x > 0 ? -1.0 : 1.0) * P.y / 52.0;
float2 q = saturate(float2(u, 0.5 - (P.z - a.x) / a.y)); float n = floor(N + 0.5);
return (float2(fmod(n, 4.0), floor(n / 4.0)) + clamp(q, 0.004, 0.996)) / float2(4.0, 8.0);""", P=g.e("LocalPosition"), F=vec["Voor"], B=vec["Achter"], N=nr)
    t = g.tex("T_kentekens", uv)
    g.out(t, "RGB", MP.MP_BASE_COLOR)
    g.done()
    # seen from outside, right side of the car (+Y): the nose is on the right; left side: on the left
    g = Graph("M_Politiestrepen", blend_mode=unreal.BlendMode.BLEND_MASKED)
    box = g.e("VectorParameter", parameter_name="Vak", default_value=unreal.LinearColor(-205, 195, 48, 92))      # x from, x to, z from, z to
    uv = g.code(2, "float u = (P.x - B.r) / (B.g - B.r); return float2(P.y > 0 ? u : 1.0 - u, 1.0 - (P.z - B.b) / (A - B.b));", P=g.e("LocalPosition"), B=box, A=(box, "A"))
    r, l = g.tex("T_politie_r", uv), g.tex("T_politie_l", uv)
    p = g.e("LocalPosition")
    g.out(g.code(3, "return P.y > 0 ? A : B;", P=p, A=(r, "RGB"), B=(l, "RGB")), "", MP.MP_BASE_COLOR)
    g.out(g.code(1, "return all(U == saturate(U)) ? (P.y > 0 ? A : B) : 0;", P=p, A=(r, "A"), B=(l, "A"), U=uv), "", MP.MP_OPACITY_MASK)
    g.done()
    # the light bar: closed blue hoods left and right in turn, twice a second each like the lights on the road (LabCar Tick; under 3 flashes a second for photosensitive players). Epic's own has red baked in. Same parameter name as Epic's.
    g = Graph("M_Zwaailicht")
    amt, p = g.e("ScalarParameter", parameter_name="PoliceLight Amt", default_value=0), g.e("LocalPosition")
    rib = "float s = 0.55 + 0.45 * smoothstep(0.0, 0.25, abs(frac(P.y / 5.0) - 0.5)); "
    g.out(g.code(3, rib + "return float3(0.004, 0.05, 0.75) * s;", P=p), "", MP.MP_BASE_COLOR)
    g.out(g.code(3, rib + "return float3(0.01, 0.12, 1) * 60 * s * A * ((P.y > 0) == (frac(T * 2) >= 0.5));",
                 P=p, T=g.e("Time"), A=amt), "", MP.MP_EMISSIVE_COLOR)
    g.done()
    # red and white warning stripes, pointing down and outward on both sides of the tail
    g = Graph("M_Markering", blend_mode=unreal.BlendMode.BLEND_MASKED)
    p = g.e("LocalPosition")
    g.out(g.code(3, "return frac((P.z - abs(P.y)) / 28.0) < 0.5 ? float3(0.55, 0.01, 0.01) : float3(0.8, 0.8, 0.8);", P=p), "", MP.MP_BASE_COLOR)
    g.out(g.code(1, "return abs(P.y) > 82 && abs(P.y) < 103 && P.z > 165 && P.z < 440;", P=p), "", MP.MP_OPACITY_MASK)
    g.done()
    g = Graph("M_Zwart")
    g.out(g.e("Constant3Vector", constant=unreal.LinearColor(.012, .012, .013, 1)), "", MP.MP_BASE_COLOR)
    g.done()


def instance(name, parent, vectors, switches=(), off=()):
    p = f"{MAT}/{name}"
    m = unreal.load_asset(p) if eal.does_asset_exist(p) else tools.create_asset(name, MAT, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(m, unreal.load_asset(parent) if isinstance(parent, str) else parent)
    for k, v in vectors.items():
        mel.set_material_instance_vector_parameter_value(m, k, unreal.LinearColor(*v))
    for k in (*switches, *off):
        mel.set_material_instance_static_switch_parameter_value(m, k, k in switches)
    mel.update_material_instance(m)
    eal.save_loaded_asset(m)
    return m


# ---------------------------------------------------------------- meshes
def dyn():
    return unreal.DynamicMesh()


def box_of(d):
    b = unreal.GeometryScript_MeshQueries.get_mesh_bounding_box(d)
    return [b.min.x, b.min.y, b.min.z], [b.max.x, b.max.y, b.max.z]


def read(sm, lod=0):
    d = dyn()
    AU.copy_mesh_from_static_mesh_v2(sm, d, unreal.GeometryScriptCopyMeshFromAssetOptions(),
                                     unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL, lod_index=lod), False)
    return d


def pieces(sm, fallback=()):
    """[slot, material, mesh] of a static mesh; a missing material comes from the same slot of the fallback pieces, else its underside."""
    slots = sm.get_editor_property("static_materials")
    out = []
    _, subs, ids = DEC.split_mesh_by_material_i_ds(read(sm), None)
    for sub, i in zip(subs, ids):
        name, m = str(slots[i].material_slot_name), slots[i].material_interface
        if not m or m.get_name() == "WorldGridMaterial":
            m = next((x[1] for want in (name, "veh_undercar") for x in fallback if x[0] == want), None)
            unreal.log_warning(f"[ombouw] {sm.get_name()}: slot {name} had no material -> {m and m.get_name()}")
        out.append([name, m, sub])
    return out


def verts(d):
    Q, L = unreal.GeometryScript_MeshQueries, unreal.GeometryScript_List
    return np.array([(v.x, v.y, v.z) for v in pick(L.convert_vector_list_to_array(pick(Q.get_all_vertex_positions(d, False), unreal.GeometryScriptVectorList)), unreal.Array)])


def smooth(v, a, b):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def sport(p):
    """The sports car looked too much like one real model: a longer nose, slim lamps, a flatter roofline and an upswept tail."""
    x, y, z = p.T
    q = p.copy()
    lamp = np.exp(-((np.abs(y) - 66) / 20) ** 2) * smooth(x, 120, 160) * np.exp(-((z - 66) / 16) ** 2)
    q[:, 2] -= .45 * (z - 66) * lamp
    q[:, 0] += 15 * smooth(x, 158, 221)
    q[:, 2] += (8 * np.exp(-((x + 118) / 42) ** 2) * smooth(z, 82, 112) + 10 * np.exp(-((x + 192) / 24) ** 2) * smooth(z, 66, 88))
    return q


def warp(d, f):
    L = unreal.GeometryScript_List
    q = f(verts(d))
    arr = pick(L.convert_array_to_vector_list([V(*map(float, r)) for r in q]), unreal.GeometryScriptVectorList)
    ED.set_all_mesh_vertex_positions(d, arr)
    unreal.GeometryScript_Normals.recompute_normals(d, unreal.GeometryScriptCalculateNormalsOptions())      # keeps the hard edges


def move(d, by):
    unreal.GeometryScript_MeshTransforms.translate_mesh(d, V(*by))


def write(parts, path, like, nanite=True):
    """All parts as one mesh with a slot per (name, material). `like` is copied for its Nanite and other settings."""
    dst, mats = dyn(), []
    for name, m, sub in parts:
        if (name, m) not in mats:
            mats.append((name, m))
        d = dyn()
        ED.append_mesh(d, sub, T())
        MM.enable_material_i_ds(d)
        MM.clear_material_i_ds(d, mats.index((name, m)))
        ED.append_mesh(dst, d, T())
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    sm = eal.duplicate_asset(like.get_path_name().split(".")[0], path)
    names, seen = [], {}
    for n, _ in mats:
        seen[n] = seen.get(n, 0) + 1
        names.append(n if seen[n] == 1 else f"{n}_{seen[n]}")
    o = unreal.GeometryScriptCopyMeshToAssetOptions()
    for k, v in dict(enable_recompute_normals=False, enable_recompute_tangents=True, replace_materials=True, new_materials=[m for _, m in mats], new_material_slot_names=names).items():
        o.set_editor_property(k, v)
    AU.copy_mesh_to_static_mesh(dst, sm, o, unreal.GeometryScriptMeshWriteLOD(), False)
    s = sm.get_editor_property("nanite_settings")
    if s.enabled != nanite:
        s.enabled = nanite
        sm.set_editor_property("nanite_settings", s)
    unreal.log(f"[ombouw] {path.rsplit('/', 1)[1]}: {dst.get_triangle_count()} triangles, {len(mats)} slots")
    return sm


def collision(sm, points, hubs, top):
    """Two boxes: the lower body (clear of kerbs) and the cabin or cargo box above it."""
    lo, hi = points.min(0), points.max(0)
    split = lo[2] + (top - lo[2]) * (.6 if top < 230 else .35)
    up = points[points[:, 2] > split + 8]
    a, b = np.percentile(up, 3, axis=0), np.percentile(up, 97, axis=0)
    half = max(abs(h[1]) for h in hubs) + 13
    d = dyn()
    opt = unreal.GeometryScriptPrimitiveOptions()
    for x0, x1, y0, y1, z0, z1 in ((lo[0], hi[0], -half, half, max(lo[2], 28), split), (a[0], b[0], max(a[1], -half), min(b[1], half), split + .5, top)):
        unreal.GeometryScript_Primitives.append_box(d, opt, T(V((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)), x1 - x0, y1 - y0, z1 - z0, 0, 0, 0, unreal.GeometryScriptPrimitiveOriginMode.CENTER)
    o = unreal.GeometryScriptCollisionFromMeshOptions()
    o.set_editor_property("method", unreal.GeometryScriptCollisionGenerationMethod.ALIGNED_BOXES)
    unreal.GeometryScript_Collision.set_static_mesh_collision_from_mesh(d, sm, o)


def plates(name, body, warped):
    """Takes the American plates with their bolts out of the pieces and gives one 52 x 11 cm plate in front and at the back, at the same place and slope."""
    # found by size: the slot also holds other things on the bus
    k = next(b for b in FACTS["bodies"] if CARS[name].split("_")[0] in b and b.endswith("No_Wheel")) if name != "oplegger" else "SM_vehTruck_trailer01_No_Wheel"
    rows = FACTS["bodies"][k]["stukken"]["veh_licensePlate"]
    big = [r for r in rows if 24 < r["size"][1] < 40 and 10 < r["size"][2] < 18]
    param, boxes = {}, dyn()
    skin = np.concatenate([verts(s) for slot, _, s in body if slot != "veh_licensePlate"])
    skin = warped(skin) if warped else skin
    for front in (True, False):
        mine = [r for r in big if (r["mid"][0] > 0) == front] if name != "oplegger" else [] if front else big
        if not mine:
            continue
        r = max(mine, key=lambda r: abs(r["mid"][0]))
        x, y, z = r["mid"]
        bolt = [b for b in rows if b["size"][1] < 3 and abs(b["mid"][0] - x) < 12]
        lean = 0.0
        if r["size"][0] > 1.2 and bolt:
            lean = math.copysign(math.atan((r["size"][0] - .5) / r["size"][2]), bolt[0]["mid"][0] - (.3 if front else -.3) - x)
        if warped:
            x, y, z = warped(np.array([[x, y, z]]))[0]
        side = 1 if front else -1
        out = abs(r["size"][0]) * .15 + .6
        near = skin[(np.abs(skin[:, 1]) < 26) & (np.abs(skin[:, 2] - z) < 5.5) & (skin[:, 0] * side > 0)]
        deep = float((side * (near[:, 0] - x - math.tan(lean) * (near[:, 2] - z))).max()) if len(near) else 0      # a Dutch plate is wider than the American recess
        if deep + .6 > out:
            unreal.log(f"[ombouw] {name}: plate {'front' if front else 'back'} {min(deep + .6, 10) - out:.1f} cm out ({deep:.1f} cm of bumper in front of it)")
            out = min(deep + .6, 10)
        out *= side
        unreal.GeometryScript_Primitives.append_box(boxes, unreal.GeometryScriptPrimitiveOptions(), T(V(float(x) + out, 0, float(z)), R(roll=0, pitch=-math.degrees(lean), yaw=0)),
                                                    1.0, 52, 11, 0, 0, 0, unreal.GeometryScriptPrimitiveOriginMode.CENTER)
        param["Voor" if front else "Achter"] = (float(z), 11 * math.cos(lean), 0, 0)
    out, off = [], 0
    for slot, m, sub in body:
        if m and "licenseplate" in m.get_editor_property("parent").get_name().lower():
            keep = dyn()
            for c in DEC.split_mesh_by_components(sub, None)[1]:
                a, b = box_of(c)
                size, mid = [q - p for p, q in zip(a, b)], [(p + q) / 2 for p, q in zip(a, b)]
                if any(all(abs(u - w) < .3 for u, w in zip(mid, r["mid"])) and abs(size[1] - r["size"][1]) < .5 for r in rows if r in big or r["size"][1] < 3):
                    off += 1
                else:
                    ED.append_mesh(keep, c, T())
            if keep.get_triangle_count() == 0:
                continue
            sub = keep
        out.append([slot, m, sub])
    unreal.log(f"[ombouw] {name}: {off} plate pieces off, new plates {param}")
    assert off and param, f"{name}: no plates found"
    out.append(["kenteken", instance(f"MI_kenteken_{name}", f"{MAT}/M_Kenteken", param), boxes])
    return out


def no_emblems(name, body):
    rows = list(FACTS["emblemen"].get(CARS[name], []))
    want, off, out = len(rows), 0, []
    for slot, m, sub in body:
        mine = [r for r in rows if r["slot"] == slot]
        if mine:
            keep = dyn()
            for c in DEC.split_mesh_by_components(sub, None)[1]:
                a, b = box_of(c)
                hit = next((r for r in mine if all(abs((p + q) / 2 - w) < .3 and abs(q - p - s) < .4 for p, q, w, s in zip(a, b, r["middelpunt"], r["afmeting"]))), None)
                if hit:
                    off += 1
                else:
                    ED.append_mesh(keep, c, T())
            sub = keep
        if sub.get_triangle_count():
            out.append([slot, m, sub])
    (unreal.log if off >= want else unreal.log_warning)(f"[ombouw] {name}: {off} of {want} emblem pieces off")
    return out


def police(body):
    """Stripes just off the paint of both flanks, and on the roof a low bar with the hoods of the one of vehicle13, all blue, without its American chrome middle."""
    paint = next(s for s in body if "paint" in s[0].lower())[2]
    side = dyn()
    band = unreal.Box(V(-206, -120, 47), V(196, 120, 93))
    for y in (-1, 1):
        s = pick(SEL.select_mesh_elements_by_normal_angle(paint, V(0, y, 0), 50, TRI), unreal.GeometryScriptMeshSelection)
        b = pick(SEL.select_mesh_elements_in_box(paint, band, TRI, False, 1), unreal.GeometryScriptMeshSelection)
        s = pick(SEL.combine_mesh_selections(s, b, unreal.GeometryScriptCombineSelectionMode.INTERSECTION), unreal.GeometryScriptMeshSelection)
        half = dyn()
        DEC.copy_mesh_selection_to_mesh(paint, half, s)
        assert half.get_triangle_count(), "no flank for the police stripes"
        move(half, (0, .25 * y, 0))
        ED.append_mesh(side, half, T())
    body.append(["politie", unreal.load_asset(f"{MAT}/M_Politiestrepen"), side])
    p = verts(paint)
    roof = float(p[(np.abs(p[:, 0] + 43) < 15) & (np.abs(p[:, 1]) < 15)].max(0)[2])
    hoods = dyn()
    trans = next(p for p in eal.list_assets(f"{ROOT}/vehicle13_Car/Mesh", recursive=True) if "SM_All_Trans" in p and "LOD" not in p)
    for slot, _, sub in pieces(unreal.load_asset(trans)):
        for c in DEC.split_mesh_by_components(sub, None)[1] if "lightbar" in slot else ():
            a, b = box_of(c)
            move(c, (0, -13.3 if a[1] + b[1] > 0 else 13.3, 0))      # close the gap of the middle
            ED.append_mesh(hoods, c, T())
    assert hoods.get_triangle_count(), "no hoods found for the light bar"
    a, b = box_of(hoods)
    move(hoods, (0, 0, roof + 1 - a[2]))
    foot = dyn()      # fills the air between the straight bar and the round roof
    unreal.GeometryScript_Primitives.append_box(foot, unreal.GeometryScriptPrimitiveOptions(), T(V((a[0] + b[0]) / 2, 0, roof - 3)), 15, b[1] - a[1] - 6, 9, 0, 0, 0,
                                                unreal.GeometryScriptPrimitiveOriginMode.CENTER)
    body += [["politie_light", instance("MI_politie_light", f"{MAT}/M_Zwaailicht", {}), hoods], ["politie_voet", unreal.load_asset(f"{MAT}/M_Zwart"), foot]]
    unreal.log(f"[ombouw] police: {side.get_triangle_count()} stripe triangles, light bar {b[1] - a[1]:.0f} cm wide, {b[2] - a[2]:.1f} cm high on the roof at {roof:.1f}")


def eyelids(body, glass):
    """The round lamps gave the sports car away: the upper part of each lamp cover becomes bodywork, a slit stays open (measured on vehicle06: cover z 60-81, |y| 36-70)."""
    slot, lak, paint = next(b for b in body if "paint" in b[0].lower())
    near = dyn()
    DEC.copy_mesh_selection_to_mesh(paint, near, pick(SEL.select_mesh_elements_in_box(paint, unreal.Box(V(120, -50, 60), V(150, 50, 95)), TRI, False, 3), unreal.GeometryScriptMeshSelection))
    uv = pick(unreal.GeometryScript_MeshQueries.get_triangle_u_vs(near, 0, 0), unreal.Vector2D)      # one clean spot of the paint, the glass has its own layout
    clear = {k: next(g[1] for g in glass if g[0] == k) for k in ("veh_glass", "veh_glass_inner")}
    every, lids = unreal.GeometryScriptMeshSelection(), 0
    for g in glass:
        if "amber" in g[0]:
            g[1] = clear["veh_glass_inner" if "inner" in g[0] else "veh_glass"]
        if g[0] != "veh_glass":
            continue
        keep = dyn()
        for c in DEC.split_mesh_by_components(g[2], None)[1]:
            a, b = box_of(c)
            if a[0] > 150 and b[2] - a[2] > 18 and b[0] - a[0] > 40:
                s = 1 if a[1] > 0 else -1
                cut = T(V(0, 40 * s, 64.5), unreal.MathLibrary.make_rot_from_z(V(0, -.217 * s, 1)))      # inside lower than outside
                half = []
                for flip in (False, True):
                    d = dyn()
                    ED.append_mesh(d, c, T())
                    unreal.GeometryScript_MeshBooleans.apply_mesh_plane_cut(d, cut, unreal.GeometryScriptMeshPlaneCutOptions(fill_holes=False, fill_spans=False, flip_cut_side=flip))
                    half.append(d)
                low, lid = sorted(half, key=lambda d: box_of(d)[1][2])
                unreal.GeometryScript_UVs.scale_mesh_u_vs(lid, 0, unreal.Vector2D(.001, .001), unreal.Vector2D(0, 0), every)
                unreal.GeometryScript_UVs.translate_mesh_u_vs(lid, 0, uv, every)
                body.append([slot, lak, lid])
                lids += 1
                c = low
            ED.append_mesh(keep, c, T())
        g[2] = keep
    assert lids == 2, f"{lids} lamp covers found"


def taxi(body):
    """No yellow, no advertising box: a plain car (paint by custom primitive data, like the others) with a small TAXI light on the middle of the roof."""
    out = []
    for slot, m, sub in body:
        if "paint" in slot.lower():
            m = instance("MI_taxi_lak", m, {}, ["Paint Variation"])
        elif slot in ("veh_plastic_gloss", "veh_metal_steel"):
            keep = dyn()
            for c in DEC.split_mesh_by_components(sub, None)[1]:
                a, b = box_of(c)
                if a[2] > 150 and slot == "veh_plastic_gloss" and a[0] < -6.8:
                    continue
                if a[2] > 153:
                    move(c, (-35, 0, -2.6))
                ED.append_mesh(keep, c, T())
            sub = keep
        out.append([slot, m, sub])
    return out


def dustcart(body):
    """All white was bare: an orange load box behind a white cab, warning stripes along both edges of the tail."""
    out = []
    for slot, m, sub in body:
        if slot != "veh_carPaint":
            out.append([slot, m, sub])
            continue
        cab, box = dyn(), dyn()
        for c in DEC.split_mesh_by_components(sub, None)[1]:
            a, b = box_of(c)
            ED.append_mesh(box if a[0] < 320 or b[2] > 340 else cab, c, T())      # the roof over the cab belongs to the box
        orange = instance("MI_vuilniswagen_bak", m, dict(BaseColor=(.62, .13, .008, 1)), off=["Paint Variation"])      # off: no colour strip, its own colour
        s = pick(SEL.select_mesh_elements_by_normal_angle(box, V(-1, 0, 0), 60, TRI), unreal.GeometryScriptMeshSelection)
        k = pick(SEL.select_mesh_elements_in_box(box, unreal.Box(V(-540, -120, 150), V(-360, 120, 450)), TRI, False, 1), unreal.GeometryScriptMeshSelection)
        s = pick(SEL.combine_mesh_selections(s, k, unreal.GeometryScriptCombineSelectionMode.INTERSECTION), unreal.GeometryScriptMeshSelection)
        tail = dyn()
        DEC.copy_mesh_selection_to_mesh(box, tail, s)
        assert tail.get_triangle_count() and cab.get_triangle_count(), "no tail or no cab found"
        move(tail, (-.4, 0, .1))
        out += [[slot, m, cab], ["laadbak", orange, box], ["markering", unreal.load_asset(f"{MAT}/M_Markering"), tail]]
    return out


def no_rack(body):
    """The bicycle rack on the nose of the bus is American: the steel tubes before the front, under the wipers."""
    off, out = 0, []
    for slot, m, sub in body:
        if "metal_steel" in slot:
            keep = dyn()
            for c in DEC.split_mesh_by_components(sub, None)[1]:
                a, b = box_of(c)
                if a[0] > 548 and b[2] < 99:
                    off += 1
                else:
                    ED.append_mesh(keep, c, T())
            sub = keep
        if sub.get_triangle_count():
            out.append([slot, m, sub])
    assert 50 < off < 110, f"{off} tubes of the rack"
    return out


def lighter(parts, share):
    """Fewer triangles; what is hidden (engine, underside, seats) gives up most. Slots under 3000 triangles stay as they are."""
    o = unreal.GeometryScriptSimplifyMeshOptions()
    for p in parts:
        n = p[2].get_triangle_count()
        want = int(n * share * (.4 if any(k in p[0] for k in ("engine", "undercar", "interior")) else 1))
        if n > 3000 and want < n:
            unreal.GeometryScript_MeshSimplification.apply_simplify_to_triangle_count(p[2], max(want, 1500), o)


def convert(name):
    veh, folder = CARS[name], f"{ROOT}/{CARS[name]}/Mesh"
    M = {p.rsplit("/", 1)[1].split(".")[0]: unreal.load_asset(p) for p in eal.list_assets(folder, recursive=True)}
    M = {k: m for k, m in M.items() if isinstance(m, unreal.StaticMesh) and not k.endswith("_LOD")}
    main = next(m for k, m in M.items() if k.endswith("_No_Wheel"))
    panes = next(m for k, m in M.items() if "Trans" in k)      # not lightBar_01_trans
    f = sport if name == "sportauto" else None
    body = no_emblems(name, pieces(main))
    base = list(body)      # materials for wheels that miss one
    if name == "taxi":
        body = taxi(body)
    glass = pieces(panes, base) if f else None
    if f:
        eyelids(body, glass)
    body = plates(name, body, f)
    for k, m in M.items():
        if "Brake_Pad" in k:
            body += pieces(m, base)
    for slot, _, sub in body:
        if f and slot != "kenteken":
            warp(sub, f)
    if name == "vuilniswagen":
        body = dustcart(body)
    if name == "stadsbus":
        body = no_rack(body)
    if name in LIGHT:
        lighter(body, LIGHT[name][0] / sum(p[2].get_triangle_count() for p in body) * 1.15)
    path = f"{OUT}/{name}/SM_{name}"
    if name == "politie":
        police(body)
    if eal.does_asset_exist(path + "_glass"):
        eal.delete_asset(path + "_glass")
    if f:
        for g in glass:
            warp(g[2], f)
        sm = write(glass, path + "_glass", panes, nanite=False)
        for i in range(1, sm.get_num_lods()):      # they still have the old shape
            AU.copy_mesh_to_static_mesh(read(sm), sm, unreal.GeometryScriptCopyMeshToAssetOptions(), unreal.GeometryScriptMeshWriteLOD(lod_index=i), False)
        eal.save_loaded_asset(sm)
    else:
        eal.save_loaded_asset(eal.duplicate_asset(panes.get_path_name().split(".")[0], path + "_glass"))
    hubs, wheels = [], []
    for k, facts in SIZES[veh]["parts"].items():
        if not facts.get("hub"):
            continue
        hubs.append(facts["hub"])
        mine = pieces(M[k], base)
        if name in LIGHT:
            lighter(mine, LIGHT[name][1])
        wheels += mine
        part = {"Front_L": "wheel_l", "Front_R": "wheel_r", "Rear_L": "rear_l", "Rear_R": "rear_r"}.get("_".join(k.split("_")[2:4]))
        if part and name != "oplegger":
            own = []
            for slot, m, sub in mine:
                d = dyn()
                ED.append_mesh(d, sub, T())
                move(d, [-x for x in facts["hub"]])
                own.append([slot, m, d])
            eal.save_loaded_asset(write(own, f"{path}_{part}", M[k]))
    assert len(hubs) >= 4, f"{name}: {len(hubs)} wheels"
    pts = np.concatenate([verts(s) for _, _, s in body])
    top = float(np.percentile(pts[:, 2], 99.9))
    for part, what in (("body", body), ("full", body + wheels)):
        if part == "body" and name == "oplegger":
            continue
        sm = write(what, f"{path}_{part}", main)
        collision(sm, pts, hubs, top)
        eal.save_loaded_asset(sm)
    unreal.log(f"[ombouw] {name} ready ({veh})")


if STEP != "mesh":
    lamps()
    textures()
    masters()
if STEP != "materiaal":
    bad = []
    for car in CARS:
        if ONLY and car not in ONLY:
            continue
        try:
            convert(car)
        except Exception as e:      # one broken car must not cost the others their twenty minutes
            bad.append(car)
            unreal.log_error(f"[ombouw] {car}: {e!r}")
        unreal.SystemLibrary.collect_garbage()
    unreal.log(f"[ombouw] done, failed: {bad}")
