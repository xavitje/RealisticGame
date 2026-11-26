"""Niveau 3: scripted aging for any object (Blender/Cycles).

Import from a Blender script:  sys.path.insert(0, "tools/aging"); import age
  age.age_objects(objs, 0.5)                      # wrap every material of objs in the aging layer, set "gebruikt"
  age.rust_streaks(metal_objs, wood_objs, 0.5, rng, parent)   # iron stains running down from nails/screws/brackets
  age.label(targets, center, normal, up, (w, h), 0.5, parent) # paper sticker (fake brand) projected on a surface
  age.cracks(floor_objs, 1.0, rng, area)          # random crack decals on a floor (asphalt, concrete)
Age is one number: 0 = nieuw, 0.5 = gebruikt, 1 = oud; every effect amount is interpolated from AMOUNTS and can be
overridden per material with set_age(mat, age, moss=0, ...).

How it works (and why it stays generic):
  * Material layer: the inputs of each Principled BSDF (base colour, roughness, normal, metallic) are routed through one
    shared node group "AGE_Weathering". Its masks come from the geometry at render time, so they work on any mesh
    without UVs or bakes: cavities = Cycles AO node (3 cm, other objects included, so the gap between two boards
    counts), convex edges = Bevel-node normal vs. the real normal, gated by AO (concave corners are not edges),
    up/down/wall from the world normal, splash zone from the height above the ground.
    Knobs per material are Value nodes "age_<effect>" (the later Unreal material-instance parameters).
  * Decals: small meshes ray-cast onto the target surface (like a game's mesh decals), so they follow the real
    geometry and stop at board edges and gaps. Used for rust streaks, stickers and asphalt cracks.
  * Before niveau 4 (Unreal) the AO/Bevel masks have to be baked (Cycles bake to vertex colours or a texture):
    Unreal has no per-pixel AO/Bevel node.
"""
import math
import pathlib
import sys

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "materials"))
from matlib import G, sock  # noqa: E402  (same tiny node-graph builder as niveau 2)

ROOT = pathlib.Path(__file__).resolve().parents[2]
DECALS = ROOT / "assets" / "decals"

# effect: (nieuw, gebruikt, oud) amounts for age 0, 0.5, 1
AMOUNTS = {
    "dirt":   (0.00, 0.45, 0.85),   # grime in cavities, splash zone near the ground, dust on top faces
    "edge":   (0.00, 0.40, 0.80),   # convex edges worn: wood lighter (fresh fibres), paint/metal to bare
    "rain":   (0.00, 0.20, 0.70),   # vertical run-off streaks on walls
    "moss":   (0.00, 0.00, 0.70),   # algae film + moss cushions in damp, low, sheltered spots (not on metal)
    "rust":   (0.00, 0.30, 0.90),   # rust on metal (cavities first)
    "grey":   (0.00, 0.35, 1.00),   # wood greys in sun and rain (exposed faces first, crevices stay brown)
    "fresh":  (1.00, 0.30, 0.00),   # wood: freshly sawn pine colour (the scan itself is already weathered wood)
    "streak": (0.00, 0.45, 1.00),   # rust streak decals: share of nails that bleed, and their strength
    "paper":  (0.00, 0.30, 1.00),   # sticker: yellowing, faded ink, water stains, torn edges
    "crack":  (0.00, 0.35, 1.00),   # cracks on floors: number and width
}
HEAD_ABOVE = 0.008      # rust decals start this far above the nail, so the stain ring around the head fits
EFFECTS = ("dirt", "edge", "rain", "moss", "rust", "grey", "fresh")


def amount(effect, a):
    n, u, o = AMOUNTS[effect]
    return n + (u - n) * a / 0.5 if a <= 0.5 else u + (o - u) * (a - 0.5) / 0.5


# ---------------------------------------------------------------------------- material layer


def weathering_group():
    if "AGE_Weathering" in bpy.data.node_groups:
        return bpy.data.node_groups["AGE_Weathering"]
    t = bpy.data.node_groups.new("AGE_Weathering", "ShaderNodeTree")
    ins = [("Color", "Color"), ("Rough", "Float"), ("Normal", "Vector"), ("Metallic", "Float"),
           *((e.capitalize(), "Float") for e in EFFECTS), ("IsWood", "Float"), ("IsMetal", "Float"), ("GroundZ", "Float")]
    for name, kind in ins:
        t.interface.new_socket(name, in_out="INPUT", socket_type=f"NodeSocket{kind}")
    for name, kind in [("Color", "Color"), ("Rough", "Float"), ("Normal", "Vector"), ("Metallic", "Float")]:
        t.interface.new_socket(name, in_out="OUTPUT", socket_type=f"NodeSocket{kind}")
    g = G(t)
    I = t.nodes.new("NodeGroupInput").outputs
    go = t.nodes.new("NodeGroupOutput")
    vmul = lambda v, k: g.n("VectorMath", {0: v, 1: k}, operation="MULTIPLY").outputs[0]  # noqa: E731

    def tint(col, rgb, fac=1.0):
        """col * rgb (multiply blend) with factor."""
        m = g.mix(fac, col, rgb).node
        m.blend_type = "MULTIPLY"
        return sock(m.outputs, "Result", "RGBA")

    def thresh(src, amt, soft=0.08):
        """Mask that grows from the highest src values as amt goes 0 -> 1 (src roughly 0..1); 0 when amt is 0."""
        m = g.ramp(g.math("ADD", src, g.math("SUBTRACT", amt, 1.0)), -soft, soft)
        return g.math("MULTIPLY", m, g.ramp(amt, 0.0, 0.05, smooth=False))

    geo = g.n("NewGeometry")
    pos, nrm = geo.outputs["Position"], geo.outputs["Normal"]
    up = g.n("SeparateXYZ", {0: nrm}).outputs[2]
    top, wall = g.ramp(up, 0.6, 0.9), g.ramp(g.math("ABSOLUTE", up), 0.5, 0.2)
    hz = g.math("SUBTRACT", g.n("SeparateXYZ", {0: pos}).outputs[2], I["GroundZ"])
    low = g.ramp(hz, 0.18, 0.0)                                        # splash zone: lowest 18 cm
    damp = g.ramp(hz, 0.10, 0.0)                                       # stays wet longest: lowest 10 cm
    ao = g.n("AmbientOcclusion", {"Distance": 0.03}, samples=16, only_local=False).outputs["AO"]
    cav = g.ramp(ao, 0.85, 0.35)                                       # 1 deep in corners and gaps
    bev = g.n("Bevel", {"Radius": 0.004}, samples=8).outputs[0]
    edge = g.ramp(g.n("VectorMath", {0: bev, 1: nrm}, operation="DOT_PRODUCT").outputs["Value"], 0.995, 0.95)
    convex = g.math("MULTIPLY", edge, g.ramp(ao, 0.8, 0.95))
    patch = g.ramp(g.noise(pos, 7.0, detail=4.0), 0.3, 0.7, smooth=False)  # normalised (lesson 10)
    fine = g.ramp(g.noise(pos, 70.0, detail=6.0, rough=0.6), 0.3, 0.7, smooth=False)
    wood, metal = I["IsWood"], I["IsMetal"]
    nonmetal = g.math("SUBTRACT", 1.0, metal)
    col, rough, metallic = I["Color"], I["Rough"], I["Metallic"]
    bw = g.n("RGBToBW", {0: col}).outputs[0]

    # 1. wood colour: freshly sawn pine (fresh) or silver-grey weathered (grey). Greying needs sun and rain: exposed
    #    faces and top faces first, crevices and the underside stay brown.
    #    Fresh pine is pale (~sRGB 198/173/136) with less contrast than weathered wood, and freshly sawn wood is smooth:
    #    weathering raises the grain and opens checks, so fresh flattens the normal by up to 60%.
    pine = vmul(g.math("ADD", 0.45, g.math("MULTIPLY", bw, 1.4)), (0.78, 0.58, 0.34))
    fresh = g.math("MULTIPLY", I["Fresh"], wood)
    col = g.mix(fresh, col, pine)
    exposure = g.math("MULTIPLY", g.ramp(ao, 0.5, 0.95), g.math("ADD", 0.65, g.math("MULTIPLY", top, 0.35)))
    # silver grey, lighter than the scan. N4 fix: real weathered wood is silver-beige with warm patches, not a cold
    # even grey (niveau 3 looked too cold and dark next to the reference)
    bwc = g.n("RGBToBW", {0: col}).outputs[0]
    warm = g.ramp(g.noise(pos, 3.0, detail=3.0), 0.35, 0.7)
    greyed = g.mix(warm, vmul(bwc, (1.40, 1.38, 1.36)), vmul(bwc, (1.55, 1.44, 1.27)))
    col = g.mix(g.math("MULTIPLY", g.math("MULTIPLY", I["Grey"], wood), exposure), col, greyed)

    # 2. edge wear: convex edges, ragged by fine noise. Wood: lighter fresh fibres; metal: bare bright steel.
    ewm = thresh(g.math("ADD", g.math("MULTIPLY", convex, 0.8), g.math("MULTIPLY", fine, 0.35)), I["Edge"], 0.1)
    worn = g.n("HueSaturation", {"Saturation": 0.85, "Value": 1.3, "Color": col}).outputs[0]
    worn = g.mix(metal, worn, (0.50, 0.50, 0.50))
    col = g.mix(ewm, col, worn)
    rough = g.mix(g.math("MULTIPLY", ewm, metal), rough, 0.35, "FLOAT")
    metallic = g.mix(g.math("MULTIPLY", ewm, metal), metallic, 1.0, "FLOAT")

    # 3. rust (metal only): starts in cavities and patches, orange to dark brown, not metallic, rough, a bit raised
    rsrc = g.math("ADD", g.math("MULTIPLY", g.ramp(g.noise(pos, 300.0, detail=5.0), 0.3, 0.7), 0.7),
                  g.math("MULTIPLY", cav, 0.4))
    rmask = g.math("MULTIPLY", thresh(rsrc, I["Rust"], 0.1), metal)
    rcol = g.mix(g.ramp(g.noise(pos, 900.0, detail=4.0), 0.35, 0.65), (0.30, 0.11, 0.035), (0.07, 0.035, 0.018))
    col = g.mix(rmask, col, rcol)
    rough = g.mix(rmask, rough, 0.85, "FLOAT")
    metallic = g.mix(rmask, metallic, 0.0, "FLOAT")

    # 4. dirt: cavities, splash zone at the ground, dust on top faces; a film, 30% of the surface shows through
    dsrc = g.math("ADD", g.math("ADD", g.math("MULTIPLY", cav, 0.75), g.math("MULTIPLY", low, 0.6)),
                  g.math("ADD", g.math("MULTIPLY", g.math("MULTIPLY", top, patch), 0.35), g.math("MULTIPLY", patch, 0.25)))
    dmask = thresh(dsrc, I["Dirt"], 0.2)
    col = g.mix(g.math("MULTIPLY", dmask, 0.7), col, (0.050, 0.042, 0.032))
    rough = g.mix(g.math("MULTIPLY", dmask, 0.7), rough, 0.92, "FLOAT")

    # 5. rain: dark run-off streaks on walls, long and thin (noise stretched 35x along the height)
    svec = vmul(pos, (45.0, 45.0, 1.3))
    smask = g.math("MULTIPLY", g.math("MULTIPLY", g.ramp(g.noise(svec, 1.0, detail=3.0), 0.48, 0.72), wall), I["Rain"])
    col = tint(col, (0.70, 0.70, 0.68), g.math("MULTIPLY", smask, nonmetal))

    # 6. moss: algae film where it stays damp (low, crevices, top faces where water sits), cushions where it is wettest
    # patchy: the patch noise multiplies (no uniform green band), so it grows in islands
    msrc = g.math("MULTIPLY", g.math("ADD", g.math("ADD", g.math("MULTIPLY", cav, 0.6), g.math("MULTIPLY", damp, 0.6)),
                                     g.math("MULTIPLY", top, 0.15)),
                  g.math("ADD", 0.05, g.math("MULTIPLY", g.ramp(patch, 0.35, 0.85), 1.25)))  # N4: islands, not a band
    film = g.math("MULTIPLY", thresh(msrc, I["Moss"], 0.15), nonmetal)
    col = g.mix(g.math("MULTIPLY", film, 0.6), col, (0.075, 0.11, 0.035))   # algae is a green coating, not a tint
    islands = g.ramp(g.noise(pos, 16.0, detail=3.0), 0.45, 0.7)   # cushions only in some places, not as a band
    cush = g.math("MULTIPLY", thresh(g.math("ADD", g.math("MULTIPLY", msrc, islands), g.math("MULTIPLY", fine, 0.2)),
                                     g.math("MULTIPLY", I["Moss"], 0.8), 0.05), nonmetal)
    mcol = g.mix(fine, (0.035, 0.058, 0.012), (0.075, 0.105, 0.022))
    col = g.mix(cush, col, mcol)
    rough = g.mix(g.math("MAXIMUM", cush, film), rough, 0.95, "FLOAT")

    # normal: moss cushions bumpy (2 mm), rust slightly raised and grainy (0.3 mm)
    mh = g.math("MULTIPLY", cush, g.noise(pos, 400.0, detail=3.0))
    flat = g.n("VectorMath", {0: g.mix(g.math("MULTIPLY", fresh, 0.6), I["Normal"], nrm, "VECTOR")},
               operation="NORMALIZE").outputs[0]
    nb = g.n("Bump", {"Height": mh, "Distance": 0.002, "Normal": flat}).outputs[0]
    rh = g.math("MULTIPLY", rmask, g.noise(pos, 1500.0, detail=3.0))
    nb = g.n("Bump", {"Height": rh, "Distance": 0.0003, "Normal": nb}).outputs[0]

    t.links.new(col, go.inputs["Color"])
    t.links.new(rough, go.inputs["Rough"])
    t.links.new(nb, go.inputs["Normal"])
    t.links.new(metallic, go.inputs["Metallic"])
    return t


def wrap_material(mat, wood=None, metal=None, ground_z=0.0):
    """Route the Principled BSDF inputs of mat through AGE_Weathering, add knobs age_<effect>. Idempotent."""
    nt = mat.node_tree
    if "AGE" in nt.nodes:
        return mat
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    if metal is None:
        metal = not bsdf.inputs["Metallic"].is_linked and bsdf.inputs["Metallic"].default_value >= 0.5
    if wood is None:
        wood = any(k in mat.name.lower() for k in ("wood", "hout"))
    grp = nt.nodes.new("ShaderNodeGroup")
    grp.node_tree, grp.name, grp.label = weathering_group(), "AGE", "AGE_Weathering"
    for name, gin in (("Base Color", "Color"), ("Roughness", "Rough"), ("Normal", "Normal"), ("Metallic", "Metallic")):
        s = bsdf.inputs[name]
        if s.is_linked:
            nt.links.new(s.links[0].from_socket, grp.inputs[gin])
        elif name == "Normal":
            nt.links.new(nt.nodes.new("ShaderNodeNewGeometry").outputs["Normal"], grp.inputs[gin])
        else:
            grp.inputs[gin].default_value = s.default_value
    for gout, name in (("Color", "Base Color"), ("Rough", "Roughness"), ("Normal", "Normal"), ("Metallic", "Metallic")):
        nt.links.new(grp.outputs[gout], bsdf.inputs[name])
    grp.inputs["IsWood"].default_value = float(wood)
    grp.inputs["IsMetal"].default_value = float(metal)
    grp.inputs["GroundZ"].default_value = ground_z
    for e in EFFECTS:
        k = nt.nodes.new("ShaderNodeValue")
        k.name = k.label = f"age_{e}"
        nt.links.new(k.outputs[0], grp.inputs[e.capitalize()])
    return mat


def set_age(mat, a, **override):
    for e in EFFECTS:
        mat.node_tree.nodes[f"age_{e}"].outputs[0].default_value = override.get(e, amount(e, a))


def age_objects(objs, a, **override):
    """Wrap and set every material on objs. Returns the set of materials."""
    mats = {s.material for o in objs if o.type == "MESH" for s in o.material_slots if s.material}
    for m in mats:
        wrap_material(m)
        set_age(m, a, **override)
    return mats


# ---------------------------------------------------------------------------- decals


def bvh(objs):
    """One BVH over the evaluated meshes of objs, in world space."""
    dg = bpy.context.evaluated_depsgraph_get()
    verts, polys = [], []
    for o in objs:
        e = o.evaluated_get(dg)
        me = e.to_mesh()
        mw, off = e.matrix_world, len(verts)
        verts += [mw @ v.co for v in me.vertices]
        polys += [[off + i for i in p.vertices] for p in me.polygons]
        e.to_mesh_clear()
    return BVHTree.FromPolygons(verts, polys)


def project_decal(tree, name, top, normal, down, size, mat, res=(16, 48), offset=0.0002, tol=0.003):
    """Mesh decal: a res grid spanning size=(w, h) m, u across, v from `top` along `down`, ray-cast onto the surface
    along -normal. Grid points that miss, land on a face turned > 35 deg away, or jump > tol in depth (other board,
    gap) are dropped, so the decal stops at edges. UVs: 'UVMap' 0..1, 'Meters' (u -w/2..w/2, v 0..h)."""
    n = Vector(normal).normalized()
    v_ax = (Vector(down) - n * Vector(down).dot(n)).normalized()
    u_ax = n.cross(v_ax).normalized()   # seen from the front: u to the right, v down (text not mirrored)
    w, h = size
    hit0 = tree.ray_cast(Vector(top) + n * 0.02, -n, 0.05)
    if hit0[0] is None:
        return None
    pts, idx = [], {}
    for j in range(res[1] + 1):
        for i in range(res[0] + 1):
            u, v = i / res[0], j / res[1]
            p = Vector(top) + u_ax * (u - 0.5) * w + v_ax * v * h
            hit = tree.ray_cast(p + n * 0.02, -n, 0.05)
            if hit[0] is None or abs(hit[1].dot(n)) < math.cos(math.radians(35)) or abs(hit[3] - hit0[3]) > tol:
                continue
            idx[i, j] = len(pts)
            pts.append((hit[0] + hit[1] * offset, (u, 1 - v), ((u - 0.5) * w, v * h)))
    faces = [(idx[i, j], idx[i + 1, j], idx[i + 1, j + 1], idx[i, j + 1])
             for j in range(res[1]) for i in range(res[0])
             if all(k in idx for k in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)))]
    if not faces:
        return None
    me = bpy.data.meshes.new(name)
    me.from_pydata([p[0] for p in pts], [], faces)
    for layer, k in (("UVMap", 1), ("Meters", 2)):
        uv = me.uv_layers.new(name=layer)
        for loop in me.loops:
            uv.data[loop.index].uv = pts[loop.vertex_index][k]
    me.shade_smooth()
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    o.visible_shadow = False   # a 0.2 mm decal must not shade its own surface
    return o


def _parent(o, parent):
    if parent is not None:
        mw = o.matrix_world.copy()
        o.parent = parent
        o.matrix_world = mw


def _uv(g, layer):
    return g.n("UVMap", uv_map=layer).outputs[0]


def rust_streak_material():
    """Iron stain soaked into wood: multiplies what is behind it (Transparent BSDF tinted), so the wood grain and its
    roughness stay. Object properties streak_len (m) and streak_k (0..1) vary per decal."""
    if "AGE_RustStreak" in bpy.data.materials:
        return bpy.data.materials["AGE_RustStreak"]
    m = bpy.data.materials.new("AGE_RustStreak")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    g = G(nt)
    uvm = g.n("SeparateXYZ", {0: _uv(g, "Meters")}).outputs
    u = uvm[0]
    v = g.math("SUBTRACT", uvm[1], HEAD_ABOVE)   # v = 0 at the nail, positive downwards
    rnd = g.n("ObjectInfo").outputs["Random"]
    length = g.n("Attribute", attribute_type="OBJECT", attribute_name="streak_len").outputs["Fac"]
    k = g.n("Attribute", attribute_type="OBJECT", attribute_name="streak_k").outputs["Fac"]
    # stain ring around the nail head (head radius 3.2 mm, stain to ~6 mm)
    r = g.n("VectorMath", {0: g.n("CombineXYZ", {0: u, 1: g.math("MULTIPLY", v, 1.4)})}, operation="LENGTH").outputs[1]
    halo = g.ramp(r, 0.0065, 0.0035)
    # streak: wanders sideways, narrows and fades along its length, fibrous breakup along the grain
    wob = g.math("MULTIPLY", g.math("SUBTRACT", g.noise(g.n("CombineXYZ", {0: g.math("MULTIPLY", v, 35.0),
                                                                         1: g.math("MULTIPLY", rnd, 50.0)}), 1.0,
                                                       detail=2.0), 0.5), 0.006)
    x = g.math("ABSOLUTE", g.math("SUBTRACT", u, wob))
    width = g.math("ADD", 0.0018, g.math("MULTIPLY", g.ramp(v, 0.0, length, 1.0, 0.25, smooth=False), 0.0022))
    streak = g.math("MULTIPLY", g.ramp(g.math("DIVIDE", x, width), 1.0, 0.3), g.ramp(v, length, 0.0, smooth=False))
    streak = g.math("MULTIPLY", streak, g.ramp(v, -0.001, 0.001))   # runs down only
    fib = g.ramp(g.noise(g.n("CombineXYZ", {0: g.math("MULTIPLY", u, 500.0), 1: g.math("MULTIPLY", v, 40.0)}), 1.0,
                         detail=3.0), 0.3, 0.7, 0.35, 1.0)
    mask = g.math("MULTIPLY", g.math("MAXIMUM", halo, g.math("MULTIPLY", streak, fib)), k)
    stain = g.mix(mask, (1.0, 1.0, 1.0), (0.42, 0.21, 0.09))
    tcol = g.n("Gamma", {"Color": stain, "Gamma": 0.5}).outputs[0]   # light passes the decal twice
    tr = g.n("BsdfTransparent", {"Color": tcol})
    out = g.n("OutputMaterial")
    nt.links.new(tr.outputs[0], out.inputs["Surface"])
    return m


def rust_streaks(metal_objs, targets, a, rng, parent=None, max_len=0.07):
    """A stain + downward streak below each metal part, on the surface behind it. Share and strength grow with age."""
    s = amount("streak", a)
    if s <= 0:
        return []
    tree, mat, out = bvh(targets), rust_streak_material(), []
    for o in metal_objs:
        if rng.random() > s:
            continue
        n = (o.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized()   # nails: local Z sticks out of the board
        down = Vector((0, 0, -1))
        if abs(n.z) > 0.7:          # on a top/bottom face there is no "down" along the surface
            continue
        length = min(max_len, max_len * rng.uniform(0.35, 1.0) * (0.5 + 0.5 * s))
        d = project_decal(tree, f"Rust_{o.name}", o.matrix_world.translation + Vector((0, 0, HEAD_ABOVE)), n, down,
                          (0.022, max_len + HEAD_ABOVE), mat)
        if d:
            d["streak_len"], d["streak_k"] = length, s * rng.uniform(0.55, 1.0)
            _parent(d, parent)
            out.append(d)
    return out


def label_material(image_path):
    """Paper sticker. Object property 'paper' (0..1): yellowing, faded ink, water stains, dirt, torn/eroded edges."""
    name = "AGE_Label_" + pathlib.Path(image_path).stem
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    g = G(nt)
    uv = _uv(g, "UVMap")
    img = g.n("TexImage", {"Vector": uv}, image=bpy.data.images.load(str(image_path)), interpolation="Cubic")
    age_k = g.n("Attribute", attribute_type="OBJECT", attribute_name="paper").outputs["Fac"]
    uvs = g.n("SeparateXYZ", {0: uv}).outputs
    big = g.ramp(g.noise(g.n("VectorMath", {0: uv, 1: (1.5, 1.0, 0.0)}, operation="MULTIPLY").outputs[0], 3.0,
                         detail=4.0), 0.3, 0.7, smooth=False)
    fine = g.ramp(g.noise(uv, 40.0, detail=5.0), 0.3, 0.7, smooth=False)
    col = img.outputs["Color"]
    # faded ink: everything drifts towards the paper colour in patches (sun), then yellowing of the whole sticker
    col = g.mix(g.math("MULTIPLY", age_k, g.math("ADD", 0.12, g.math("MULTIPLY", big, 0.35))), col, (0.80, 0.76, 0.66))
    m2 = g.mix(g.math("MULTIPLY", age_k, 0.8), col, (1.0, 0.86, 0.60)).node
    m2.blend_type = "MULTIPLY"
    col = sock(m2.outputs, "Result", "RGBA")
    # paper outside goes grey with grime overall (an old sticker should not stay whiter than the wood around it)
    col = g.mix(g.math("MULTIPLY", age_k, 0.4), col, (0.40, 0.38, 0.32))
    # water stains (tide lines) and dirt from below
    tide = g.math("MULTIPLY", g.ramp(g.math("ABSOLUTE", g.math("SUBTRACT", big, 0.55)), 0.05, 0.0), age_k)
    dirt = g.math("MULTIPLY", g.math("MULTIPLY", g.ramp(uvs[1], 0.45, 0.0), age_k), g.math("ADD", 0.4, fine))
    col = g.mix(g.math("MAXIMUM", g.math("MULTIPLY", tide, 0.6), g.math("MULTIPLY", dirt, 0.6)), col, (0.28, 0.22, 0.15))
    # torn edges: noise eats in from the border, and with age a corner tears off
    edge = g.math("MINIMUM", g.math("MINIMUM", uvs[0], g.math("SUBTRACT", 1.0, uvs[0])),
                  g.math("MINIMUM", uvs[1], g.math("SUBTRACT", 1.0, uvs[1])))
    erode = g.math("MULTIPLY", age_k, g.math("ADD", 0.01, g.math("MULTIPLY", fine, 0.05)))
    keep = g.ramp(g.math("SUBTRACT", edge, erode), 0.0, 0.004)
    cdist = g.n("VectorMath", {0: uv, 1: (1.0, 0.0, 0.0)}, operation="DISTANCE").outputs[1]
    corner = g.ramp(g.math("SUBTRACT", cdist, g.math("MULTIPLY", g.ramp(age_k, 0.6, 1.0),
                                                     g.math("ADD", 0.32, g.math("MULTIPLY", fine, 0.05)))), 0.0, 0.01)
    alpha = g.math("MULTIPLY", g.math("MULTIPLY", img.outputs["Alpha"], keep), corner)
    bsdf = g.n("BsdfPrincipled", {"Base Color": col, "Roughness": g.math("ADD", 0.55, g.math("MULTIPLY", age_k, 0.3))})
    bump = g.n("Bump", {"Height": g.math("MULTIPLY", big, age_k), "Distance": 0.0006})
    nt.links.new(bump.outputs[0], bsdf.inputs["Normal"])
    mix = g.n("MixShader", {0: alpha})
    nt.links.new(g.n("BsdfTransparent").outputs[0], mix.inputs[1])
    nt.links.new(bsdf.outputs[0], mix.inputs[2])
    out = g.n("OutputMaterial")
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return m


def label(targets, center, normal, up, size, a, parent=None, image="label_lowland.png"):
    """Sticker of size=(w, h) m centred on `center`, text upright along `up`."""
    n = Vector(normal).normalized()
    top = Vector(center) + (Vector(up) - n * Vector(up).dot(n)).normalized() * size[1] / 2
    d = project_decal(bvh(targets), "Label", top, n, -Vector(up), size, label_material(DECALS / image),
                      res=(24, 16), offset=0.0003)
    d["paper"] = amount("paper", a)
    _parent(d, parent)
    return d


def crack_material(i):
    """Open crack (R channel): dark, rough, sunk (bump); soft halo (G) darkens what is behind it (multiply);
    object property 'moss' greens the crack with age (weeds and moss grow in cracks first)."""
    name = f"AGE_Crack_{i}"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    g = G(nt)
    uv = _uv(g, "UVMap")
    img = g.n("TexImage", {"Vector": uv}, image=bpy.data.images.load(str(DECALS / f"crack_{i}.png")),
              interpolation="Cubic")
    img.image.colorspace_settings.name = "Non-Color"
    ch = g.n("SeparateColor", {0: img.outputs["Color"]}).outputs
    core, halo = g.ramp(ch[0], 0.2, 0.7), ch[1]
    moss = g.n("Attribute", attribute_type="OBJECT", attribute_name="moss").outputs["Fac"]
    mpat = g.math("MULTIPLY", moss, g.ramp(g.noise(uv, 25.0, detail=4.0), 0.4, 0.65))
    ccol = g.mix(mpat, (0.010, 0.009, 0.008), (0.05, 0.08, 0.015))
    bsdf = g.n("BsdfPrincipled", {"Base Color": ccol, "Roughness": 0.95})
    bump = g.n("Bump", {"Height": g.math("SUBTRACT", 1.0, ch[1]), "Distance": 0.004})
    nt.links.new(bump.outputs[0], bsdf.inputs["Normal"])
    hcol = g.mix(g.math("MULTIPLY", halo, 0.5), (1.0, 1.0, 1.0), g.mix(mpat, (0.55, 0.52, 0.48), (0.45, 0.55, 0.30)))
    tr = g.n("BsdfTransparent", {"Color": g.n("Gamma", {"Color": hcol, "Gamma": 0.5}).outputs[0]})
    mix = g.n("MixShader", {0: core})
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(bsdf.outputs[0], mix.inputs[2])
    out = g.n("OutputMaterial")
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return m


def cracks(targets, a, rng, area, count_old=14, keep_clear=None):
    """Random crack decals on an up-facing surface inside area=((x0, x1), (y0, y1)): random variant, size (0.8-2.4 m,
    bigger = wider crack), position and rotation, so no two look alike and they run in every direction.
    keep_clear=(x, y, r): no cracks centred within r of that point (e.g. under a prop)."""
    k = amount("crack", a)
    n_cracks = round(count_old * k)
    if not n_cracks:
        return []
    tree, out = bvh(targets), []
    variants = sorted(DECALS.glob("crack_*.png"))
    for c in range(n_cracks):
        for _ in range(20):
            x, y = rng.uniform(*area[0]), rng.uniform(*area[1])
            if not keep_clear or math.dist((x, y), keep_clear[:2]) > keep_clear[2]:
                break
        s = rng.uniform(0.8, 1.6) * (0.75 + 0.5 * k)
        ang = rng.uniform(0, 2 * math.pi)
        down = Vector((math.cos(ang), math.sin(ang), 0))
        top = Vector((x, y, 0.5)) - down * s / 2
        hit = tree.ray_cast(Vector((top.x, top.y, 1.0)), Vector((0, 0, -1)), 5.0)
        if hit[0] is None:
            continue
        top.z = hit[0].z
        i = int(variants[rng.randrange(len(variants))].stem.split("_")[1])
        d = project_decal(tree, f"Crack_{c}", top, (0, 0, 1), down, (s, s), crack_material(i), res=(8, 8),
                          offset=0.002, tol=0.02)   # 2 mm: the asphalt has +-1.5 mm true displacement
        if d:
            d["moss"] = max(0.0, k - 0.5) * 2
            out.append(d)
    return out
