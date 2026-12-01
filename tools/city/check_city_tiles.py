"""Stad stap 3: build a few city tiles in Blender (saved .blend) and make control renders of each: a bird's-eye view
and two street views facing generated fronts. For looking at the generator, not for final images.

Run (PC):  python tools/city/check_city_tiles.py -7_0 -6_1 5_-1 5_7 8_-9 -9_-2
Writes renders/stad_proef/<tile>_<view>.jpg and a contact sheet renders/stad_proef/proef.jpg.
"""
import json
import math
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
OUT = ROOT / "renders" / "stad_proef"


def views(scene, tile):
    x0, y0, x1, y1 = tile["bounds"]
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    v = [f"lucht:{cx - 70:.1f},{cy - 70:.1f},55:{cx:.1f},{cy:.1f},0:24"]
    fronts = sorted((f for i in tile["buildings"] for f in scene["buildings"][i]["fronts"]), key=lambda f: -f["width"])
    for k, f in enumerate(fronts[:2]):
        (ax, ay), (bx, by) = f["a"], f["b"]
        L = math.hypot(bx - ax, by - ay)
        nx, ny = (by - ay) / L, -(bx - ax) / L               # outside is on the right of a -> b
        mx, my = (ax + bx) / 2, (ay + by) / 2
        px, py = mx + nx * 14 - (bx - ax) / L * 8, my + ny * 14 - (by - ay) / L * 8
        v.append(f"straat{k}:{px:.1f},{py:.1f},1.7:{mx:.1f},{my:.1f},7:18")
    return v


def main():
    keys = sys.argv[1:]
    scene = json.loads((ROOT / "assets" / "street" / "stad" / "scene.json").read_text(encoding="utf-8"))
    tiles = json.loads((ROOT / "assets" / "street" / "stad" / "tiles.json").read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    exp = ROOT / "unreal" / "export" / "stad"
    for k in keys:
        p = subprocess.run([BLENDER, "-b", "--factory-startup", "--python-exit-code", "1", "-P",
                            str(ROOT / "tools" / "district" / "build_tile.py"), "--", "--name", "stad", f"--tile={k}", "--save"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        print(next((ln for ln in p.stdout.splitlines() if ln.startswith("[tile]")), p.stdout[-800:] + p.stderr[-800:]), flush=True)
        if p.returncode:
            continue
        q = subprocess.run([BLENDER, "-b", str(exp / f"tile_{k}.blend"), "-P", str(ROOT / "tools" / "district" / "check_tile.py"),
                            "--", str(OUT / k)] + views(scene, tiles[k]), capture_output=True, text=True, encoding="utf-8",
                           errors="replace")
        print("\n".join(ln for ln in q.stdout.splitlines() if ln.startswith("[check]")) or q.stderr[-500:], flush=True)
    try:
        from PIL import Image
        ims = sorted(OUT.glob("*_*.jpg"))
        ims = [i for i in ims if i.name != "proef.jpg"]
        if ims:
            w, h = 640, 360
            sheet = Image.new("RGB", (w * 3, h * math.ceil(len(ims) / 3)))
            for n, f in enumerate(ims):
                sheet.paste(Image.open(f).resize((w, h)), ((n % 3) * w, (n // 3) * h))
            sheet.save(OUT / "proef.jpg", quality=88)
            print("[check] sheet", OUT / "proef.jpg")
    except ImportError:
        pass


if __name__ == "__main__":
    main()
