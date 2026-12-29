"""Checks that every painting of the museum has solid wall behind it (no window, door or corner) and free air before it, and
moves it along the wall ("du", m, in schilderijen.json) when not; without a free spot it is not hung.

  blender -b --factory-startup -P tools/props/schilderijen_plek.py
"""
import json
import pathlib
import random
import sys

import bpy
from mathutils import Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "buildings"), str(ROOT / "tools" / "props")]
import museum  # noqa: E402
import schilderijen  # noqa: E402

bpy.ops.wm.read_factory_settings(use_empty=True)
for o in schilderijen.PICKS.values():
    o.pop("du", None)
museum.build(bpy.context.scene.collection, museum.gevel.materials(), random.Random(1890))
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
ray = bpy.context.scene.ray_cast
FR = 0.13                       # the widest frame
done, moved, gone = [], [], []


def free(o, p, yaw, du):
    """Solid, flat wall behind the whole frame and nothing within 40 cm before it."""
    n = Vector((museum.math.sin(yaw), -museum.math.cos(yaw), 0.0))
    u = Vector((-n.y, n.x, 0.0))
    w, h = o["w"] / 200 + FR, o["h"] / 200 + FR
    c = Vector(p) + u * du
    for i in range(7):
        for j in range(5):
            q = c + u * (w * (i / 3 - 1)) + Vector((0, 0, h * (j / 2 - 1)))
            hit, at, *_ = ray(dg, q + n * 0.4, -n, distance=0.5)
            if not hit or abs((at - q).dot(n)) > 0.05:
                return False
    for c2, n2, w2, h2 in done:
        d = c2 - c
        if n2.dot(n) > 0.9 and abs(d.dot(n)) < 0.5 and abs(d.dot(u)) < w + w2 and abs(d.z) < h + h2:
            return False
    done.append((c, n, w, h))
    return True


spots = [(o, p, yaw) for o, p, yaw in museum.ART if o and "easel" not in o]
assert len(spots) == sum(o["hang"] and "easel" not in o for o in schilderijen.PICKS.values())
left = [s for s in spots if not free(*s, 0.0)]             # the good ones stay; then the others look for room
for o, p, yaw in left:
    for k in range(1, 61):
        du = next((s * k * 0.05 for s in (1, -1) if free(o, p, yaw, s * k * 0.05)), None)
        if du is not None:
            o["du"] = round(du, 2)
            moved.append((o["title"][:34], o["room"], o["du"]))
            break
    else:
        o["hang"] = False
        gone.append((o["title"][:34], o["room"], [round(v, 1) for v in p], round(o["w"]), round(o["h"])))
(schilderijen.ART / "schilderijen.json").write_text(json.dumps(list(schilderijen.PICKS.values()), ensure_ascii=False, indent=1), encoding="utf-8")
print("[plek]", len(spots) - len(left), "good,", len(moved), "moved,", len(gone), "gone", flush=True)
for x in moved + gone:
    print("[plek]", x)
