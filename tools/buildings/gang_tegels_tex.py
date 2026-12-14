"""Texture set assets/textures/gang_tegels: the basis gang's black and white marble tiles (0.30 m, set at 45 degrees,
the procedural checker of basis.py) as images, so Unreal (M_Scan, UV in metres) shows them too; stap 21 found the floor
white in-game. Tileable over 2 x 0.30 * sqrt(2) m. Run with the system Python (numpy + PIL)."""
import json
import pathlib
import numpy as np
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "assets" / "textures" / "gang_tegels"
S, N = 0.30, 2048
L = 2 * S * 2 ** 0.5                                   # one tileable period in metres


def smooth_noise(rng, cells):
    g = rng.random((cells, cells))
    img = Image.fromarray((g * 255).astype(np.uint8)).resize((N, N), Image.BICUBIC)
    return np.asarray(img, np.float32) / 255.0


def main():
    rng = np.random.default_rng(21)
    u, v = np.meshgrid((np.arange(N) + 0.5) / N * L, (np.arange(N) + 0.5) / N * L)
    a, b = (u + v) / 2 ** 0.5, (v - u) / 2 ** 0.5
    black = ((np.floor(a / S) + np.floor(b / S)) % 2).astype(bool)
    fa, fb = (a / S) % 1.0, (b / S) % 1.0
    joint = np.minimum(np.minimum(fa, 1 - fa), np.minimum(fb, 1 - fb)) * S < 0.0015   # 3 mm grout
    veins = np.abs(np.sin((u * 7 + smooth_noise(rng, 8) * 6) * 3)) ** 40          # faint marble veins
    cloud = smooth_noise(rng, 24) * 0.08
    white = np.stack([0.80, 0.79, 0.75])[None, None] * (1 - cloud[..., None] - 0.12 * veins[..., None])
    dark = np.stack([0.035, 0.035, 0.035])[None, None] * (1 + 2 * cloud[..., None] + 1.5 * veins[..., None])
    col = np.where(black[..., None], dark, white)
    col = np.where(joint[..., None], 0.35, col)
    srgb = np.clip(col, 0, 1) ** (1 / 2.2)
    OUT.mkdir(parents=True, exist_ok=True)
    Image.fromarray((srgb * 255).astype(np.uint8)).save(OUT / "gang_tegels_diff_2k.jpg", quality=92)
    rough = np.where(joint, 0.8, 0.22 + cloud * 0.6)
    Image.fromarray((rough * 255).astype(np.uint8)).save(OUT / "gang_tegels_rough_2k.jpg", quality=92)
    nor = np.zeros((N, N, 3), np.uint8)
    nor[..., :2], nor[..., 2] = 128, 255
    nor[joint] = (128, 128, 230)
    Image.fromarray(nor).save(OUT / "gang_tegels_nor_gl_2k.jpg", quality=92)
    (OUT / "gang_tegels.json").write_text(json.dumps(dict(id="gang_tegels", name="gang_tegels", authors=["eigen (gang_tegels_tex.py)"],
                                                         real_size_cm=[L * 1000], license="eigen"), indent=2), encoding="utf-8")  # real_size_cm holds mm (Poly Haven convention, matlib.py)
    assert black.mean() > 0.45 and black.mean() < 0.55, black.mean()
    print("[gang_tegels] period", round(L, 4), "m, black share", round(float(black.mean()), 3))


main()
