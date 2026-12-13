"""Embroidered "BEVEILIGING" uniform patches as PBR decal sets (BaseColor, Normal, Roughness, Opacity), real scale.

Run (plain Python with Pillow + numpy, not Blender):
  python tools/props/make_uniform_patches.py OUTDIR
  python tools/props/make_uniform_patches.py OUTDIR [--name "J. DE VRIES"]
Writes OUTDIR/<part>_{BaseColor,Normal,Roughness,Opacity}.png at PX_MM px per mm:
  shoulder_beveiliging: 100 x 70 mm arm patch, navy twill, white satin-stitch letters, merrowed light-grey border.
  chest_beveiliging:    120 x 28 mm chest strip, same style. Use as decals / mask-blended layers on the shirt in Unreal.
  epaulette_beveiliging: 110 x 50 mm slip-on epaulette face (length along X), same embroidery, two grey bars.
  namebadge:            70 x 20 mm engraved black plastic name badge, white letters cut in (the --name text).
Fictional and generic on purpose: no real security company names or logos.
"""
import sys
import pathlib

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

PX_MM = 20
NAVY = np.array([0.105, 0.135, 0.215])     # sRGB 0-1
THREAD = np.array([0.90, 0.90, 0.88])
BORDER = np.array([0.72, 0.73, 0.74])
FONTS = ["/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf", "C:/Windows/Fonts/arialbd.ttf"]
# shortcut: font is looked up from a fixed list (Inter ExtraBold, else Arial Bold); add the font file to the repo if
# patches must be rebuilt byte-identical on another machine.


def font(size):
    for f in FONTS:
        if pathlib.Path(f).exists():
            return ImageFont.truetype(f, size)
    raise SystemExit("no bold font found, edit FONTS")


def mask(w, h, draw_fn):
    im = Image.new("L", (w, h), 0)
    draw_fn(ImageDraw.Draw(im))
    return np.asarray(im, dtype=float) / 255


def stripes(w, h, period_px, angle_deg, rng):
    y, x = np.mgrid[0:h, 0:w].astype(float)
    t = np.radians(angle_deg)
    u = (x * np.cos(t) + y * np.sin(t)) / period_px
    jitter = rng.normal(0, 0.08, (h, w))
    return 0.5 + 0.5 * np.cos(2 * np.pi * (u + jitter))


def save(out, name, base, normal, rough, opacity):
    for kind, arr in [("BaseColor", base), ("Normal", normal), ("Roughness", (np.clip(rough, 0, 1) * 255).astype(np.uint8)),
                      ("Opacity", (opacity * 255).astype(np.uint8))]:
        Image.fromarray(arr).save(out / f"{name}_{kind}.png")


def to_normal(height, k):
    gy, gx = np.gradient(height * k)
    n = np.dstack([-gx, gy, np.ones_like(height)])  # OpenGL (+Y up); Unreal wants DirectX: flip green on import
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return ((n * 0.5 + 0.5) * 255).astype(np.uint8)


def centred_text(W, H, text, f, dx=0):
    def draw(d):
        bb = d.textbbox((0, 0), text, font=f)
        tw = bb[2] - bb[0]
        if tw > W * 0.9:
            raise SystemExit(f"text '{text}' too wide: {tw}px for {W}px")
        d.text(((W - tw) / 2 - bb[0] + dx, (H - (bb[3] - bb[1])) / 2 - bb[1]), text, font=f, fill=255)
    return draw


def patch(name, w_mm, h_mm, text, text_mm, out, seed, bars=False):
    rng = np.random.default_rng(seed)
    W, H = w_mm * PX_MM, h_mm * PX_MM
    r = int(6 * PX_MM)
    b = int(3 * PX_MM)  # merrowed border width
    outer = mask(W, H, lambda d: d.rounded_rectangle((0, 0, W - 1, H - 1), r, fill=255))
    inner = mask(W, H, lambda d: d.rounded_rectangle((b, b, W - 1 - b, H - 1 - b), r - b, fill=255))
    f = font(int(text_mm * PX_MM))
    letters = mask(W, H, centred_text(W, H, text, f))
    border = outer * (1 - inner)
    if bars:  # two embroidered bars across the epaulette, near the shoulder-seam end
        g = int(PX_MM * 3)
        border = np.maximum(border, mask(W, H, lambda d: [d.rectangle((W - b - g * (2 * i + 2), b, W - b - g * (2 * i + 1), H - b), fill=255) for i in range(2)]))

    # Height: twill base 0, letters and border raised, each with its own stitch direction.
    twill = stripes(W, H, 0.6 * PX_MM, 45, rng)
    satin = stripes(W, H, 0.35 * PX_MM, 75, rng)
    merrow = stripes(W, H, 0.5 * PX_MM, 0, rng)
    soft = lambda m, px: np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(px)), float) / 255
    let_s, bor_s = soft(letters, 0.25 * PX_MM), soft(border, 0.4 * PX_MM)
    height = 0.03 * twill + let_s * (1.0 + 0.25 * satin) + bor_s * (1.2 + 0.3 * merrow)

    normal = to_normal(height, 4.0)

    shade = lambda s, k: (1 - k) + k * s[..., None]
    col = NAVY * shade(twill, 0.18)
    col = col * (1 - letters[..., None]) + THREAD * shade(satin, 0.15) * letters[..., None]
    col = col * (1 - border[..., None]) + BORDER * shade(merrow, 0.2) * border[..., None]
    col = col * (1 + rng.normal(0, 0.02, (H, W, 1)))
    rough = 0.82 - 0.17 * np.maximum(letters, border)  # polyester thread is a bit shinier than the twill

    save(out, name, (np.clip(col, 0, 1) * 255).astype(np.uint8), normal, rough, outer)
    print(f"{name}: {W}x{H}px = {w_mm}x{h_mm} mm")


def badge(name, w_mm, h_mm, text, text_mm, out, seed):
    """Engraved two-layer plastic: glossy black top layer, letters cut through to white core, bevelled edge."""
    rng = np.random.default_rng(seed)
    W, H = w_mm * PX_MM, h_mm * PX_MM
    outer = mask(W, H, lambda d: d.rounded_rectangle((0, 0, W - 1, H - 1), int(2 * PX_MM), fill=255))
    letters = mask(W, H, centred_text(W, H, text, font(int(text_mm * PX_MM))))
    soft = lambda m, px: np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(px)), float) / 255
    edge = soft(outer, 0.6 * PX_MM)  # rounded edge
    height = edge - 0.35 * soft(letters, 0.08 * PX_MM)  # letters engraved ~0.3 mm
    normal = to_normal(height, 6.0)
    BLACK, WHITE = np.array([0.02, 0.02, 0.022]), np.array([0.85, 0.85, 0.84])
    col = BLACK * (1 - letters[..., None]) + WHITE * letters[..., None]
    col = col * (1 + rng.normal(0, 0.015, (H, W, 1)))
    scratches = (rng.random((H, W)) > 0.9995).astype(float)
    scratches = soft(scratches, 0.3 * PX_MM) * 2
    rough = 0.28 + 0.35 * letters + 0.15 * np.clip(scratches, 0, 1)  # glossy face, matte engraving, light scuffs
    save(out, name, (np.clip(col, 0, 1) * 255).astype(np.uint8), normal, rough, outer)
    print(f"{name}: {W}x{H}px = {w_mm}x{h_mm} mm, text '{text}'")


if __name__ == "__main__":
    out = pathlib.Path(sys.argv[1])
    who = sys.argv[sys.argv.index("--name") + 1] if "--name" in sys.argv else "J. DE VRIES"  # fictional default
    out.mkdir(parents=True, exist_ok=True)
    patch("shoulder_beveiliging", 100, 70, "BEVEILIGING", 13, out, 1)
    patch("chest_beveiliging", 120, 28, "BEVEILIGING", 14, out, 2)
    patch("epaulette_beveiliging", 110, 50, "BEVEILIGING", 9, out, 3, bars=True)
    badge("namebadge", 70, 20, who, 8, out, 4)
