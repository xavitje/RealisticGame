"""Contact sheet + exposure probe for the lookdev renders. Plain Python + Pillow (not Blender's Python).

Usage: python tools/lookdev/postprocess.py <hdri_name> [render_dir]
Writes renders/lookdev/<hdri>_contact.png and <hdri>_measure.json, prints the measurements.
"""
import json
import math
import pathlib
import sys

from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "renders" / "lookdev"
CAMS = ["hero", "close", "wide", "top"]


def contact_sheet(hdri):
    tiles = [(c, Image.open(OUT / f"{hdri}_{c}.png").convert("RGB")) for c in CAMS
             if (OUT / f"{hdri}_{c}.png").exists()]
    w, h = 960, 540
    sheet = Image.new("RGB", (w * 2, (h + 24) * math.ceil(len(tiles) / 2)), (20, 20, 20))
    d = ImageDraw.Draw(sheet)
    for i, (name, im) in enumerate(tiles):
        x, y = (i % 2) * w, (i // 2) * (h + 24)
        sheet.paste(im.resize((w, h), Image.LANCZOS), (x, y + 24))
        d.text((x + 8, y + 6), f"{hdri} / {name}", fill=(230, 230, 230))
    sheet.save(OUT / f"{hdri}_contact.png")


def mean_rgb(im, cx, cy, half):
    box = im.crop((int(cx - half), int(cy - half), int(cx + half + 1), int(cy + half + 1)))
    px = list(box.getdata())
    return [round(sum(p[i] for p in px) / len(px), 1) for i in range(3)]


def measure(hdri):
    probes = json.loads((OUT / f"{hdri}_probes.json").read_text())
    im = Image.open(OUT / f"{hdri}_hero.png").convert("RGB")
    sx = im.width / probes["res"][0]  # probes are in render-resolution pixels
    (bx, by), r = [v * sx for v in probes["grey_ball_center"]], probes["grey_ball_radius_px"] * sx
    half = max(2, int(r * 0.12))
    samples = {"center": mean_rgb(im, bx, by, half)}
    for k in range(8):
        a = k * math.pi / 4
        samples[f"{int(math.degrees(a))}deg"] = mean_rgb(im, bx + 0.55 * r * math.cos(a), by - 0.55 * r * math.sin(a), half)
    lit_key = max(samples, key=lambda k: sum(samples[k]))
    px, py = [v * sx for v in probes["patch22_center"]]
    result = {
        "grey_ball_lit_side": {"where": lit_key, "srgb": samples[lit_key]},
        "grey_ball_center": samples["center"],
        "grey_ball_all_samples": samples,
        "patch22_neutral5": mean_rgb(im, px, py, 2),
        "reference": "patch 22 printed value sRGB 122; 18% linear grey = sRGB 118 (before view transform)",
    }
    (OUT / f"{hdri}_measure.json").write_text(json.dumps(result, indent=2))
    return result


def main():
    global OUT
    hdri = sys.argv[1]
    if len(sys.argv) > 2:
        OUT = pathlib.Path(sys.argv[2]).resolve()
    contact_sheet(hdri)
    m = measure(hdri)
    print(f"[{hdri}] grey ball lit side ({m['grey_ball_lit_side']['where']}): {m['grey_ball_lit_side']['srgb']}"
          f" | center: {m['grey_ball_center']} | patch 22: {m['patch22_neutral5']}")


if __name__ == "__main__":
    main()
