"""The museum's real paintings (stap 42): Rijksmuseum works, public domain / CC0 from Wikimedia Commons, at their real size in
a moulded frame. assets/museum_art/schilderijen.json: one per slot (the order in which museum.py calls painting()), with
title, maker, year, size in cm, licence and source page; hang=False: nothing on that slot (over a door, or a second one there);
table: lies on that table of the workshop, easel: stands on an easel there (no wall behind it).

hang() is used by tools/buildings/museum.py; origin = the middle of the canvas on the wall, front to -y.
  blender -b --factory-startup -P tools/props/schilderijen.py          every painting as glb in unreal/export/museum_art/props
"""
import json
import pathlib

import bpy

ROOT = pathlib.Path(__file__).resolve().parents[2]
ART = ROOT / "assets" / "museum_art"
PICKS = {o["slot"]: o for o in json.loads((ART / "schilderijen.json").read_text(encoding="utf-8"))}
EBONY = ("Schilderij_ebben", (0.012, 0.009, 0.007), 0.28, 0.0)
GILT = ("Schilderij_goud", (0.62, 0.40, 0.14), 0.36, 1.0)
OAK = ("Schilderij_eiken", (0.30, 0.19, 0.10), 0.5, 0.0)
# moulding from the canvas edge outwards: (out, off the wall) in m, scaled with the painting
WIDE = ((0.0, 0.026), (0.004, 0.034), (0.012, 0.034), (0.016, 0.028), (0.03, 0.032), (0.046, 0.044), (0.056, 0.058), (0.064, 0.062),
        (0.072, 0.058), (0.076, 0.048), (0.088, 0.044), (0.092, 0.036), (0.092, 0.0))
SLIM = ((0.0, 0.026), (0.003, 0.032), (0.018, 0.034), (0.022, 0.038), (0.034, 0.038), (0.037, 0.034), (0.037, 0.0))


def plain(name, rgb, rough, metal):
    mt = bpy.data.materials.get(name)
    if not mt:
        mt = bpy.data.materials.new(name)
        mt.use_nodes = True
        p = mt.node_tree.nodes["Principled BSDF"]
        p.inputs["Base Color"].default_value = (*rgb, 1.0)
        p.inputs["Roughness"].default_value, p.inputs["Metallic"].default_value = rough, metal
    return mt


def canvas(o):
    mt = bpy.data.materials.new(f"Schilderij_{o['q']}")
    mt.use_nodes = True
    nt = mt.node_tree
    p = nt.nodes["Principled BSDF"]
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(str(ART / f"{o['q']}.jpg"), check_existing=True)
    nt.links.new(t.outputs["Color"], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.65          # matte varnish (0.42 mirrored the gallery lamps at night)
    return mt


def hang(o):
    """The framed painting as one object (not linked): 3 cm deep stretcher, mitred frame, the picture with its own uv."""
    w, h = o["w"] / 200, o["h"] / 200                   # half size, m
    modern = o["room"] == "modern"
    style = OAK if modern else EBONY if (o["year"] or 1650) < 1690 else GILT
    k = 1.0 if modern else min(1.5, max(0.7, 0.45 + 0.35 * 2 * min(w, h)))
    prof = [(a * k, d * (1.0 if modern else k ** 0.5)) for a, d in (SLIM if modern else WIDE)]
    vs, fs, mi, uv = [(-w, -0.026, -h), (w, -0.026, -h), (w, -0.026, h), (-w, -0.026, h)], [(0, 1, 2, 3)], [0], [(0, 0), (1, 0), (1, 1), (0, 1)]
    n = len(prof)
    for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        vs += [(sx * (w + a - 0.004), -d, sz * (h + a - 0.004)) for a, d in prof]      # the rebate covers 4 mm of the canvas
    for c in range(4):
        for i in range(n - 1):
            a, b = 4 + c * n + i, 4 + (c + 1) % 4 * n + i
            fs.append((a, a + 1, b + 1, b))
            mi.append(1)
            uv += [(0, 0), (0, 1), (1, 1), (1, 0)]
    me = bpy.data.meshes.new(f"schilderij_{o['q']}")
    me.from_pydata(vs, [], fs)
    me.materials.append(canvas(o))
    me.materials.append(plain(*style))
    me.polygons.foreach_set("material_index", mi)
    layer = me.uv_layers.new(name="UVMap")
    for d, q in zip(layer.data, uv):
        d.uv = q
    me.update()
    assert me.polygons[0].normal.y < -0.9 and all(f.normal.y < 0.5 for f in me.polygons), "a face looks into the wall"
    return bpy.data.objects.new(me.name, me)


if __name__ == "__main__":
    out = ROOT / "unreal" / "export" / "museum_art" / "props"
    out.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    n = 0
    for o in PICKS.values():
        if o["hang"] or "table" in o:
            ob = hang(o)
            bpy.context.scene.collection.objects.link(ob)
            bpy.ops.object.select_all(action="DESELECT")
            ob.select_set(True)
            bpy.ops.export_scene.gltf(filepath=str(out / f"{ob.name}.glb"), export_format="GLB", use_selection=True)
            bpy.data.objects.remove(ob)
            n += 1
    print(f"[schilderijen] {n} glb", flush=True)
