"""Downloaded city props (assets/props_ext/<name>/, credits in assets/props_ext/LICENTIES.md) in a building script.

Props(coll).put(name, x, y, z, yaw, height) shows the model in the Blender render and remembers the spot; the building
export does not take the mesh along: to_json(to_city, theta) gives the "props" list for <building>.json (city frame),
and for_unreal(out) writes each used model once (1 m tall, bottom centre on the origin) to unreal/export/<b>/props/,
which import_basis.py brings in and build_world_city.py places (museum_extras, the same as the museum props).
"""
import math
import pathlib

from mathutils import Vector

import museum_props as mp

EXT = pathlib.Path(__file__).resolve().parents[2] / "assets" / "props_ext"


def have(name):
    return (EXT / name).is_dir() and any((EXT / name).glob("*.gl*"))


class Props:
    def __init__(self, coll):
        self.coll, self.spots = coll, []

    def put(self, name, x, y, z, yaw, height=None, length=None):
        """height None: the model's own size (the Poly Haven scans are true to scale). length: scale the model to that
        length instead and turn it so its long side lies along local y at yaw 0 (cars, boats: models differ)."""
        _, lo, hi = mp.load(name)
        if length is not None:
            dx, dy = hi.x - lo.x, hi.y - lo.y
            height = length * (hi.z - lo.z) / max(dx, dy)
            yaw += 90.0 if dx > dy else 0.0
        elif height is None:
            height = hi.z - lo.z
        mp.place(self.coll, name, x, y, z, yaw, height)
        self.spots.append((name, x, y, z, yaw, height))

    def to_json(self, to_city, theta):
        return [dict(name=mp.safe(n), pos=list((to_city @ Vector((x, y, z)))[:3]), yaw=yaw + math.degrees(theta), height=h)
                for n, x, y, z, yaw, h in self.spots]

    def for_unreal(self, out):
        d = pathlib.Path(out) / "props"
        d.mkdir(parents=True, exist_ok=True)
        for n in sorted({s[0] for s in self.spots}):
            mp.for_unreal(n, d)
