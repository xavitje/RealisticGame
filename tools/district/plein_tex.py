"""Herringbone (keperverband) paving texture for the Stadshart square (plein.py); normal python with PIL + numpy:
  python tools/district/plein_tex.py -> assets/decals/plein/keper_{diff,nor,rough}.png
Dutch fired clay pavers (waalformaat 200 x 100 mm) laid 90 degree herringbone with 4 mm sand joints, 2.0 m repeat
(2048 px). Each paver gets its own colour from a red-brown / aubergine / blue-black sintered palette, the surface grain
of a cut-out of the Poly Haven concrete_floor_02 scan, slightly worn rounded edges, and some sand and dirt in the joints.
"""
import pathlib
import random

import numpy as np
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "assets" / "decals" / "plein"
N = 2048
U = N / 20.0                      # px per 0.1 m unit (2.0 m = 20 units, a multiple of the 4-unit period)
JOINT = 0.004 / 0.1 * U           # 4 mm
PALETTE = [(0.20, 0.068, 0.042), (0.24, 0.085, 0.052), (0.17, 0.060, 0.045), (0.27, 0.105, 0.062),
           (0.14, 0.058, 0.050), (0.11, 0.055, 0.055), (0.19, 0.085, 0.070), (0.065, 0.050, 0.050)]  # linear; last: sintered
WEIGHTS = [5, 5, 4, 3, 3, 2, 2, 1]


def bricks():
    """Herringbone with 2 x 1 units: horizontal at (k + 2m, k - 2m), vertical at (k + 2m + 2, k - 2m - 1); period 4."""
    out = []
    for k in range(-30, 30):
        for m in range(-15, 15):
            out.append(("H", k + 2 * m, k - 2 * m))
            out.append(("V", k + 2 * m + 2, k - 2 * m - 1))
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rng = random.Random(7)
    grain_src = np.asarray(Image.open(next((ROOT / "assets" / "textures" / "concrete_floor_02").glob("*diff*")))
                           .convert("L").resize((1024, 1024)), dtype=np.float32) / 255.0
    col = np.zeros((N, N, 3), np.float32)
    height = np.zeros((N, N), np.float32)
    rough = np.full((N, N), 0.95, np.float32)
    cover = np.zeros((N, N), np.int16)
    yy, xx = np.mgrid[0:N, 0:N]
    for kind, bx, by in bricks():
        w, h = (2, 1) if kind == "H" else (1, 2)
        for ox in (-20, 0, 20):                     # wrap: a brick that crosses the tile edge
            for oy in (-20, 0, 20):
                x0, y0 = (bx + ox) * U, (by + oy) * U
                x1, y1 = x0 + w * U, y0 + h * U
                if x1 <= 0 or y1 <= 0 or x0 >= N or y0 >= N:
                    continue
                if not (0 <= bx < 20 and 0 <= by < 20):
                    continue
                X0, X1, Y0, Y1 = max(0, int(x0)), min(N, int(x1) + 1), max(0, int(y0)), min(N, int(y1) + 1)
                sx, sy = xx[Y0:Y1, X0:X1].astype(np.float32), yy[Y0:Y1, X0:X1].astype(np.float32)
                # distance to the brick edge (px), joint half width inside it
                d = np.minimum.reduce([sx - x0, x1 - sx, sy - y0, y1 - sy]) - JOINT / 2
                inside = d > 0
                c = np.array(rng.choices(PALETTE, WEIGHTS)[0], np.float32) * rng.uniform(0.85, 1.12)
                gx, gy = rng.randrange(0, 1024 - 260), rng.randrange(0, 1024 - 260)
                g = grain_src[gy:gy + (Y1 - Y0), gx:gx + (X1 - X0)]
                g = g / max(g.mean(), 1e-3)
                g = 1.0 + (np.clip(g, 0.4, 1.8) - 1.0) * 0.9
                edge = np.clip(d / (0.006 / 0.1 * U), 0, 1)            # 6 mm rounded, worn edge
                hgt = np.sqrt(edge) * (0.92 + 0.08 * g)
                sel = inside
                col[Y0:Y1, X0:X1][sel] = (c[None, :] * g[..., None] * (0.75 + 0.25 * edge[..., None]))[sel]
                height[Y0:Y1, X0:X1][sel] = hgt[sel]
                rough[Y0:Y1, X0:X1][sel] = (0.80 - 0.12 * (g - 1.0))[sel]
                cover[Y0:Y1, X0:X1][sel] += 1
    joint = cover == 0
    jr = np.random.default_rng(3)
    sand = np.array([0.22, 0.20, 0.16], np.float32) * (0.75 + 0.35 * jr.random((N, N, 1), dtype=np.float32))
    col[joint] = sand[joint] * 0.8
    print(f"[plein_tex] overlap px {int((cover > 1).sum())}, joint share {joint.mean():.3f}")
    # normal map from the height (OpenGL, +y up)
    hh = height * 0.004 / (0.1 / U)                                   # 4 mm relief in px units
    gy_, gx_ = np.gradient(hh)
    nrm = np.dstack([-gx_, gy_, np.ones_like(hh)])
    nrm /= np.linalg.norm(nrm, axis=2, keepdims=True)
    Image.fromarray((np.clip(col, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)).save(OUT / "keper_diff.png")
    Image.fromarray(((nrm * 0.5 + 0.5) * 255).astype(np.uint8)).save(OUT / "keper_nor.png")
    Image.fromarray((np.clip(rough, 0, 1) * 255).astype(np.uint8)).save(OUT / "keper_rough.png")


if __name__ == "__main__":
    main()
