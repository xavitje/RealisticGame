"""Wreck c (a scanned van) without its maker: pressed letters on the rear door and the grille plate smooth, number plates blank.

Run: python tools/life/wrak_merkloos.py <out folder>   -> wrak_c_kleur/ruw/normaal.png, ready for tools/unreal/wrak_import.py"""
import io, json, struct, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

SPOTS = dict(grille=[(1577, 1371), (1654, 1371), (1654, 1390), (1577, 1390)], letters=[(2918, 3186), (3108, 3186), (3108, 3306), (2918, 3306)],
             rear=[(2420, 2820), (2800, 2820), (2800, 2891), (2420, 2891)], front=[(666, 1838), (737, 1836), (735, 2210), (666, 2210)],
             side=[(38, 2355), (115, 2353), (124, 2735), (49, 2738)])


def smooth(a, poly, rng):
    """The spot filled from its own edge (membrane), with the grain of the paint around it."""
    x0, y0 = np.min(poly, 0) - 4
    x1, y1 = np.max(poly, 0) + 5
    m = Image.new("L", (int(x1 - x0), int(y1 - y0)))
    ImageDraw.Draw(m).polygon([(x - x0, y - y0) for x, y in poly], fill=255)
    m = np.array(m) > 0
    part = a[y0:y1, x0:x1].astype(np.float32)
    f = part.copy()
    f[m] = np.median(part[m], 0)
    for _ in range(4000):
        g = (np.roll(f, 1, 0) + np.roll(f, -1, 0) + np.roll(f, 1, 1) + np.roll(f, -1, 1)) / 4
        f[m] = g[m]
    f[m] += rng.normal(0, 2.0, (int(m.sum()), 1))
    a[y0:y1, x0:x1] = f.clip(0, 255).round().astype(np.uint8)


if __name__ == "__main__":
    b = (Path(__file__).resolve().parents[2] / "assets/props_ext/wrak_c/wrak_c.glb") if len(sys.argv) < 3 else Path(sys.argv[2])
    b, out = b.read_bytes(), Path(sys.argv[1])
    n = struct.unpack("<I", b[12:16])[0]
    j, d = json.loads(b[20:20 + n]), b[28 + n:]
    for image, name in ((0, "kleur"), (1, "ruw"), (3, "normaal")):
        v = j["bufferViews"][j["images"][image]["bufferView"]]
        o = v.get("byteOffset", 0)
        a = np.array(Image.open(io.BytesIO(d[o:o + v["byteLength"]])).convert("RGB"))
        old, rng = a.copy(), np.random.default_rng(1)
        for p in SPOTS.values():
            smooth(a, np.array(p), rng)
        share = (old != a).any(2).mean()
        assert a.shape == (4096, 4096, 3) and 0 < share < .01, share
        Image.fromarray(a).save(out / f"wrak_c_{name}.png")
        print(name, f"{share:.4%} changed")
