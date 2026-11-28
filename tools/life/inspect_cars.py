"""Niveau 8 (leven): list what is inside each downloaded car model (size, parts, materials, logo/plate/wheel candidates).

  blender -b --factory-startup -P tools/life/inspect_cars.py -- <out.json>
"""
import json
import pathlib
import re
import sys

import bpy
from mathutils import Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
FAB, SRC = ROOT / "assets" / "fab" / "CARS", ROOT / "assets" / "cars_src"
# cars you see parked on an Amsterdam canal; supercars (Bugatti, Corvette, GT-R, R8, Bentley) are left out on purpose
CARS = {
    "kever": FAB / "Beetle1.fbx",
    "vwbus": FAB / "kombifbx.fbx",
    "ioniq": FAB / "Hyundai+Ioniq+5+2022.fbx",
    "volvo_s60": FAB / "s60.blend",
    "volvo_s90": SRC / "volvo_s90" / "Volvo S90" / "Volvo S90.fbx",
    "busje": SRC / "Van_Car_1" / "Van_Car_1" / "Van Car 1" / "Van Car 1.FBX",
    "audi_q8": FAB / "Audi+RS+Q8+2019.fbx",
    "rangerover": FAB / "Range+Rover+Sport+mod+car+only.obj",
    "mercedes_s": FAB / "Mercedes-Benz+S-Class+W223+Brabus.blend",
}
FLAG = re.compile(r"logo|badge|emblem|plate|licen|kenteken|nummer|number|brand|audi|volvo|hyundai|vw|volkswagen|mercedes|benz|"
                  r"brabus|range|rover|land|text|letter|wheel|tire|tyre|rim|wiel", re.I)


def load(p):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = p.suffix.lower()
    if s == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(p))
    elif s == ".obj":
        bpy.ops.wm.obj_import(filepath=str(p))
    elif s == ".blend":
        with bpy.data.libraries.load(str(p)) as (src, dst):
            dst.objects = list(src.objects)
        for o in dst.objects:
            if o is not None:
                bpy.context.scene.collection.objects.link(o)


def info(p):
    load(p)
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    lo = [min(v[i] for v in pts) for i in range(3)]
    hi = [max(v[i] for v in pts) for i in range(3)]
    mats = sorted({s.material.name for o in meshes for s in o.material_slots if s.material})
    return dict(file=str(p.relative_to(ROOT)), size=[round(h - l, 3) for l, h in zip(lo, hi)],
                objects=len(meshes), tris=sum(sum(len(f.vertices) - 2 for f in o.data.polygons) for o in meshes),
                materials=mats[:60], flagged_objects=[o.name for o in meshes if FLAG.search(o.name)][:60],
                flagged_materials=[m for m in mats if FLAG.search(m)])


if __name__ == "__main__":
    out = {}
    for k, p in CARS.items():
        try:
            out[k] = info(p)
        except Exception as e:
            out[k] = dict(error=str(e))
        print(k, out[k].get("size"), out[k].get("tris"), out[k].get("error", ""))
    pathlib.Path(sys.argv[sys.argv.index("--") + 1]).write_text(json.dumps(out, indent=1))
