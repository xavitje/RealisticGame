"""Game M0: the player's carried gear (rifle, pistol, flashlight) from Rafi's Fab downloads, as glb with PBR materials at
real size, longest axis along +X (barrel / beam forward), origin in the middle. Rafi 29-11: the placeholder blocks
"do not fit"; Unreal then hangs them on the body (ALabCharacter).

  blender -b --factory-startup -P tools/props/gear.py      -> assets/props/gear/<name>.glb
Then: python tools/unreal/run_ue.py gear "Gear" "importeren" --cmd tools/unreal/import_gear.py
"""
import pathlib

import bpy
from mathutils import Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
FAB = ROOT / "assets" / "fab"
OUT = ROOT / "assets" / "props" / "gear"
# name: (source, texture folder or None, real length in m along the longest axis)
GEAR = {
    "rifle": (FAB / "AR-15_style_rifle-9d67f325/fbx/source/ar style gun.fbx", FAB / "AR-15_style_rifle-9d67f325/fbx/textures", 0.84),
    # Rafi's "Custom Pistol 9mm" pack (Fab, 1-12; was the 9mm Pistol by TORI106): a parts showcase, see PICK
    "pistol": (FAB / "pistol-9mm-custom/source/CustomPistol9mmPack.fbx", FAB / "pistol-9mm-custom/textures", 0.185),
    "flashlight": (FAB / "FREE_Tactical_Flashlight_-_Game_Ready-2d213d3a/fbx/SM_Attach_Flashlight_01/Models/SM_Attach_Flashlight_01.fbx",
                   FAB / "FREE_Tactical_Flashlight_-_Game_Ready-2d213d3a/fbx/SM_Attach_Flashlight_01/Textures_2k", 0.14),
}
# texture file name part -> Principled BSDF input
SLOTS = [("base_color", "Base Color"), ("basecolor", "Base Color"), ("albedo", "Base Color"), ("roughness", "Roughness"),
         ("metallic", "Metallic"), ("normal_opengl", "Normal"), ("normal_ogl", "Normal"), ("_normal", "Normal")]
# material name -> texture prefix where the download names them differently ("optic.001" uses the acog_* set)
ALIAS = {"optic": "acog", "magazine9mm": "magazin_bullet_magazine"}
# packs that lay out several copies and loose parts: keep only these objects (name prefix, box the centre must be in, m)
PICK = {"pistol": (("CustomPistol9mm", "Magazine9mm"), ((-0.03, 0.03), (-0.28, -0.07), (0.0, 0.16)))}


def textures_for(mat_name, folder, single):
    """Texture files that belong to a material: its name as prefix, or every texture when the model has one material."""
    key = mat_name.lower().split(".")[0].replace(" ", "_")
    key = ALIAS.get(key, key)
    files = [p for p in folder.iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg")]
    mine = [p for p in files if p.stem.lower().startswith(key + "_")]
    return mine or (files if single else [])


def wire(mat, files):
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    for p in files:
        stem = p.stem.lower()
        inp = next((i for k, i in SLOTS if k in stem), None)
        if not inp or bsdf.inputs[inp].is_linked:
            continue
        img = nt.nodes.new("ShaderNodeTexImage")
        img.image = bpy.data.images.load(str(p))
        if inp == "Normal":
            img.image.colorspace_settings.name = "Non-Color"
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nt.links.new(img.outputs["Color"], nm.inputs["Color"])
            nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
        else:
            if inp != "Base Color":
                img.image.colorspace_settings.name = "Non-Color"
            nt.links.new(img.outputs["Color"], bsdf.inputs[inp])


def rewire_own(mat):
    """Models that bring their own image nodes (the pistol): connect ALBEDO/METAL/ROUGH/NORMAL straight to the BSDF.
    glTF only exports an image wired directly; the pistol's colour went through a Mix node and came out white."""
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    imgs = {n.image.name.upper(): n for n in nt.nodes if n.type == "TEX_IMAGE" and n.image}
    for key, inp in (("ALBEDO", "Base Color"), ("METAL", "Metallic"), ("ROUGH", "Roughness")):
        node = next((n for k, n in imgs.items() if key in k), None)
        if node:
            for link in list(bsdf.inputs[inp].links):
                nt.links.remove(link)
            nt.links.new(node.outputs["Color"], bsdf.inputs[inp])


def upright(ob):
    """A handgun lies flat in some downloads (its height along Y): stand it up, slide on top. The slide is the full
    length of the gun, the grip only part of it: the band of vertices that spans more of X is the top."""
    from mathutils import Matrix
    d = ob.dimensions
    if d.y > d.z:
        ob.data.transform(Matrix.Rotation(1.5708, 4, "X"))
    zs = [v.co.z for v in ob.data.vertices]
    lo, hi = min(zs), max(zs)
    band = (hi - lo) * 0.2
    span = lambda sel: max(sel) - min(sel) if sel else 0.0   # noqa: E731
    top = span([v.co.x for v in ob.data.vertices if v.co.z > hi - band])
    bottom = span([v.co.x for v in ob.data.vertices if v.co.z < lo + band])
    if top < bottom:
        ob.data.transform(Matrix.Rotation(3.14159, 4, "X"))
    # muzzle to +X: the grip hangs under the back half (Rafi 29-11: "het pistool is omgedraaid")
    zs = [v.co.z for v in ob.data.vertices]
    lo = min(zs)
    grip = [v.co.x for v in ob.data.vertices if v.co.z < lo + (max(zs) - lo) * 0.2]
    if grip and sum(grip) / len(grip) > 0:
        ob.data.transform(Matrix.Rotation(3.14159, 4, "Z"))
    ob.data.update()


HOLO = FAB / "holographicpacked.fbx"     # Rafi 30-11 (Fab): holographic sight instead of the rifle's ACOG scope
HOLO_ON_RIFLE = False                     # 30-11 evening: the rifle is bare, its sights are parts (tools/props/attachments.py)


def holo_sight():
    """Rafi 30-11: "lijkt te veel op sniper ... meer red dot": the rifle's ACOG goes, a holographic sight sits on the
    rail where it stood. In the rifle's own units (Y = barrel, muzzle +Y, Z up); the sight's window faces -X in its file,
    the battery cap +X, so +X turns to +Y (forward). Its red dot glows (emission); the window glass is a cut-out."""
    from mathutils import Matrix
    acog = bpy.data.objects.get("acog")
    assert acog, "rifle: no acog object to replace"
    rail_z = min((acog.matrix_world @ Vector(v)).z for v in acog.bound_box)
    ys = [(acog.matrix_world @ Vector(v)).y for v in acog.bound_box]
    xs = [(acog.matrix_world @ Vector(v)).x for v in acog.bound_box]
    bpy.data.objects.remove(acog)
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.fbx(filepath=str(HOLO))
    holo = [o for o in bpy.context.scene.objects if o not in before and o.type == "MESH"][0]
    for o in [o for o in bpy.context.scene.objects if o not in before and o.type != "MESH"]:
        bpy.data.objects.remove(o)
    unit = 0.84 / 6.786                       # metres per rifle unit (the rifle is 0.84 m long, 6.786 units)
    holo.data.transform(holo.matrix_world)
    holo.matrix_world = Matrix.Identity(4)
    lo_z = min(v.co.z for v in holo.data.vertices)
    holo.data.transform(Matrix.Translation((0.0, 0.0, -lo_z)))                     # base on z = 0
    holo.data.transform(Matrix.Rotation(1.5708, 4, "Z"))                           # window to the back (-Y)
    holo.data.transform(Matrix.Scale(1.0 / unit, 4))
    holo.data.transform(Matrix.Translation(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, rail_z)))
    for slot in holo.material_slots:
        m = slot.material
        b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        tex = [n for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image and "BaseColor" in n.image.name]
        for inp in ("Base Color", "Metallic", "Roughness", "Normal", "Alpha"):
            for link in list(b.inputs[inp].links):
                m.node_tree.links.remove(link)
        if tex:
            m.node_tree.links.new(tex[0].outputs["Color"], b.inputs["Base Color"])
            gt = m.node_tree.nodes.new("ShaderNodeMath")
            gt.operation = "GREATER_THAN"
            gt.inputs[1].default_value = 0.5
            m.node_tree.links.new(tex[0].outputs["Alpha"], gt.inputs[0])
            m.node_tree.links.new(gt.outputs["Value"], b.inputs["Alpha"])
        b.inputs["Metallic"].default_value = 0.5
        b.inputs["Roughness"].default_value = 0.45
        if m.name.startswith("Red Dot"):
            b.inputs["Emission Color"].default_value = (1.0, 0.05, 0.02, 1.0)
            b.inputs["Emission Strength"].default_value = 30.0
    return holo


def build(name, src, tex, length):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if src.suffix == ".blend":
        with bpy.data.libraries.load(str(src)) as (data_from, data_to):
            data_to.objects = data_from.objects
        for o in data_to.objects:
            if o and o.type == "MESH":
                bpy.context.scene.collection.objects.link(o)
    elif src.suffix == ".glb":
        bpy.ops.import_scene.gltf(filepath=str(src))
    else:
        bpy.ops.import_scene.fbx(filepath=str(src))
    if name in PICK:
        names, box = PICK[name]
        for o in [o for o in bpy.context.scene.objects if o.type == "MESH"]:
            c = sum((o.matrix_world @ Vector(v) for v in o.bound_box), Vector()) / 8
            keep = o.name.split(".")[0] in names and all(lo <= c[i] <= hi for i, (lo, hi) in enumerate(box))
            if not keep:
                bpy.data.objects.remove(o)
    if name == "rifle" and HOLO_ON_RIFLE:
        holo_sight()
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    assert meshes, f"{name}: no meshes in {src.name}"
    for o in list(bpy.context.scene.objects):
        if o.type != "MESH":
            bpy.data.objects.remove(o)
    mats = {m for o in meshes for m in o.data.materials if m}
    gone = lambda i: not i.packed_file and not pathlib.Path(bpy.path.abspath(i.filepath)).exists()   # noqa: E731
    if tex:   # the fbx names files that are not in the download ("gps diffuze.png"): drop them, wire() uses ours
        for m in mats:
            for n in [n for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image and gone(n.image)]:
                m.node_tree.nodes.remove(n)
    else:
        for m in mats:
            rewire_own(m)
            # the pistol download is only a .blend whose textures were never packed: make it plain black polymer and
            # dark steel instead of white (shortcut: no texture detail; replace when a textured pistol is downloaded)
            if any(gone(n.image) for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image):
                for n in [n for n in m.node_tree.nodes if n.type == "TEX_IMAGE"]:
                    m.node_tree.nodes.remove(n)
                b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
                for inp in ("Base Color", "Metallic", "Roughness", "Normal"):
                    for link in list(b.inputs[inp].links):
                        m.node_tree.links.remove(link)
                b.inputs["Base Color"].default_value = (0.025, 0.025, 0.027, 1.0)
                b.inputs["Metallic"].default_value = 0.35
                b.inputs["Roughness"].default_value = 0.45
    if tex:
        for m in mats:
            wire(m, textures_for(m.name, tex, len(mats) == 1))
    bsdf_of = lambda m: next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")   # noqa: E731
    bare = [m.name for m in mats if not bsdf_of(m).inputs["Base Color"].is_linked
            and tuple(bsdf_of(m).inputs["Base Color"].default_value)[:3] == (0.8, 0.8, 0.8)]
    assert not bare, f"{name}: no colour texture for {bare}"   # white gear in Unreal (29-11)
    bpy.ops.object.select_all(action="SELECT")
    bpy.context.view_layer.objects.active = meshes[0]
    for o in meshes:
        o.data = o.data.copy()          # linked library data cannot be changed
    bpy.ops.object.make_single_user(object=True, obdata=True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if len(meshes) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    lo = Vector([min(v.co[i] for v in ob.data.vertices) for i in range(3)])
    hi = Vector([max(v.co[i] for v in ob.data.vertices) for i in range(3)])
    size = hi - lo
    axis = max(range(3), key=lambda i: size[i])
    # longest axis -> +X; the barrel direction (sign) is checked by eye in Unreal and fixed there per item
    rot = {0: (0, 0, 0), 1: (0, 0, -1.5708), 2: (0, 1.5708, 0)}[axis]
    ob.data.transform(__import__("mathutils").Matrix.Translation(-(lo + hi) / 2))
    ob.rotation_euler = rot
    s = length / size[axis]
    ob.scale = (s, s, s)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    dims = ob.dimensions
    assert abs(dims.x - length) < 0.01, f"{name}: length {dims.x:.3f} m, expected {length}"
    if name == "pistol":
        upright(ob)
        dims = ob.dimensions
    OUT.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT / f"{name}.glb"), export_format="GLB", use_selection=False)
    print(f"[gear] {name}: {len(ob.data.polygons)} faces, {dims.x:.2f} x {dims.y:.2f} x {dims.z:.2f} m, "
          f"{len(ob.data.materials)} materials")


import sys
ONLY = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else list(GEAR)      # "-- rifle"; "--" alone: nothing
if __name__ == "__main__":
    for n, (src, tex, length) in GEAR.items():
        if n in ONLY:
            build(n, src, tex, length)
