"""Museumkraak: the guard shirt's BaseColor: plain light-blue cotton with the uniform patches in the shirt's UV layout.

Run: python tools/people/make_guard_shirt.py   (then tools/people/dress_guard.py puts it on the shirt)
In:  assets/props/textures/uniform/<patch>_BaseColor.png + _Opacity.png (tools/props/make_uniform_patches.py, 20 px/mm)
Out: assets/people/guard/T_GuardShirt_BaseColor.png (4096^2)
UV layout read from renders of the shirt with assets/people/guard/uv_grid.png (16 x 16 cells, letter = u, number = v
from the top): front panels upright (wearer's right B-D, left L-M, pockets from row 9.5), wearer's left sleeve upright in
D-F from the shoulder seam at v = 0, wearer's right sleeve rotated 180 degrees in I-J with its seam at v = 7/16.
"""
import pathlib

import numpy as np
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[2]
PATCHES = ROOT / "assets" / "props" / "textures" / "uniform"
OUT = ROOT / "assets" / "people" / "guard" / "T_GuardShirt_BaseColor.png"
RES = 4096
CELL_MM = 75.0                       # one uv_grid cell (1/16) on the shirt, estimated from the renders
PX_PER_MM = RES / 16 / CELL_MM
SHIRT_SRGB = (168, 196, 226)         # light blue security shirt (#A8C4E2)
# patch, centre (u, v) in grid cells, rotation in degrees (counter-clockwise, as drawn in the texture)
PLACES = [
    ("shoulder_beveiliging", (4.5, 1.5), 0),     # wearer's left upper sleeve
    ("shoulder_beveiliging", (9.0, 5.5), 180),   # wearer's right upper sleeve (rotated island)
    ("chest_beveiliging", (11.7, 9.1), 0),       # wearer's left chest, above the pocket
    ("namebadge", (2.6, 9.15), 0),               # wearer's right chest, above the pocket
]

rng = np.random.default_rng(7)
noise = rng.normal(0, 1, (RES, RES)).astype(np.float32)
# faint cotton: fine grain plus a weave of 0.4 mm threads
y, x = np.mgrid[0:RES, 0:RES].astype(np.float32)
weave = np.sin(x * 2 * np.pi / (0.4 * PX_PER_MM)) * np.sin(y * 2 * np.pi / (0.4 * PX_PER_MM))
shade = 1 + 0.025 * noise + 0.02 * weave
img = np.clip(np.array(SHIRT_SRGB, np.float32)[None, None, :] * shade[..., None], 0, 255)
canvas = Image.fromarray(img.astype(np.uint8), "RGB")

for name, (cu, cv), rot in PLACES:
    col = Image.open(PATCHES / f"{name}_BaseColor.png").convert("RGB")
    alpha = Image.open(PATCHES / f"{name}_Opacity.png").convert("L")
    scale = PX_PER_MM / 20.0         # patches are drawn at 20 px/mm
    size = (max(1, round(col.width * scale)), max(1, round(col.height * scale)))
    col, alpha = col.resize(size, Image.LANCZOS), alpha.resize(size, Image.LANCZOS)
    if rot:
        col, alpha = col.rotate(rot, expand=True), alpha.rotate(rot, expand=True)
    cx, cy = cu / 16 * RES, cv / 16 * RES
    canvas.paste(col, (round(cx - col.width / 2), round(cy - col.height / 2)), alpha)
    print(f"[guard] {name} at {cu},{cv} rot {rot}: {size[0]}x{size[1]} px")

OUT.parent.mkdir(parents=True, exist_ok=True)
canvas.save(OUT)
assert Image.open(OUT).size == (RES, RES)
print(f"[guard] -> {OUT}")
