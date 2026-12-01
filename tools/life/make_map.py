"""Rafi 1-12: a minimap (top left) and a full map (M). The map picture is drawn from the district's own vector data
(assets/street/<area>/scene.json: land, water, sidewalks, roads with names, buildings, trees), north up, so it matches
the game exactly and needs no capture of streamed-out tiles.

  python tools/life/make_map.py      -> assets/props/map/wijk_map.png + wijk_map.json (bounds in scene metres)
Then: python tools/unreal/run_ue.py map "Kaart" "importeren" --cmd tools/unreal/import_map.py
Scene metres: x east, y north; Unreal: X = x * 100, Y = -y * 100 (tools/unreal/build_level.py ue()).
"""
import json
import math
import pathlib

from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parents[2]
AREA = "grachtengordel_oost"
OUT = ROOT / "assets" / "props" / "map"
PX = 2048                     # square picture
SC = json.loads((ROOT / "assets" / "street" / AREA / "scene.json").read_text(encoding="utf-8"))

pts = [p for poly in SC["land"] for p in poly[0]] + [p for poly in SC["water"] for p in poly[0]]
x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
size = max(x1 - x0, y1 - y0)
cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
X0, Y1 = cx - size / 2, cy + size / 2           # top-left corner of the picture in scene metres
k = PX / size                                   # pixels per metre


def px(p):
    return ((p[0] - X0) * k, (Y1 - p[1]) * k)


def rings(poly):
    """A polygon is [outer, hole, ...] (as in scene.json) or a flat list of points."""
    return poly if poly and isinstance(poly[0][0], (list, tuple)) else [poly]


img = Image.new("RGB", (PX, PX), (36, 40, 44))
d = ImageDraw.Draw(img)
COL = dict(land=(196, 186, 162), water=(70, 112, 138), sidewalk=(214, 206, 186), road=(150, 146, 138),
           building=(122, 92, 80), tree=(96, 128, 78))
for poly in SC["land"]:
    r = rings(poly)
    d.polygon([px(p) for p in r[0]], fill=COL["land"])
    for hole in r[1:]:
        d.polygon([px(p) for p in hole], fill=COL["water"])
for poly in SC["water"]:
    r = rings(poly)
    d.polygon([px(p) for p in r[0]], fill=COL["water"])
for poly in SC["sidewalks"]:
    d.polygon([px(p) for p in rings(poly)[0]], fill=COL["sidewalk"])
for road in SC["roads"]:
    w = max(2, int(road.get("width", 5.0) * k))
    d.line([px(p) for p in road["line"]], fill=COL["road"], width=w, joint="curve")
for b in SC["buildings"]:
    for face in b.get("roof") or []:          # every roof face seen from above = the footprint
        if len(face) > 2:
            d.polygon([px(p[:2]) for p in face], fill=COL["building"])
for t in SC["trees"] + SC.get("added", {}).get("trees", []):
    x, y = px(t[:2])
    d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=COL["tree"])
# street names: once per name, at the middle of its longest piece, along the street when it is not too steep
try:
    font = ImageFont.truetype("arial.ttf", 22)
except OSError:
    font = ImageFont.load_default()
longest = {}
for road in SC["roads"]:
    n = road.get("name")
    if not n:
        continue
    L = sum(math.dist(a, b) for a, b in zip(road["line"], road["line"][1:]))
    if L > longest.get(n, (0, None))[0]:
        longest[n] = (L, road["line"])
for n, (L, line) in longest.items():
    if L < 60:
        continue
    half, run = L / 2, 0.0
    for a, b in zip(line, line[1:]):
        seg = math.dist(a, b)
        if run + seg >= half:
            t = (half - run) / seg
            mid, ang = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])), math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
            break
        run += seg
    ang = ((ang + 90) % 180) - 90               # never upside down
    tw = int(d.textlength(n, font=font)) + 8
    lab = Image.new("RGBA", (tw, 30), (0, 0, 0, 0))
    ImageDraw.Draw(lab).text((4, 2), n, font=font, fill=(30, 30, 30, 255), stroke_width=2, stroke_fill=(240, 236, 226, 255))
    lab = lab.rotate(ang, expand=True, resample=Image.BICUBIC)
    x, y = px(mid)
    img.paste(lab, (int(x - lab.width / 2), int(y - lab.height / 2)), lab)
OUT.mkdir(parents=True, exist_ok=True)
img.save(OUT / "wijk_map.png")
info = dict(area=AREA, px=PX, left_m=X0, top_m=Y1, size_m=size)
(OUT / "wijk_map.json").write_text(json.dumps(info, indent=1))
print("[map]", info, len(longest), "street names")
# Rafi 1-12 picked design B ("tactisch", tools/life/map_styles.py) out of four mockups: that replaces the picture above
import sys  # noqa: E402
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from map_styles import tactisch  # noqa: E402
tactisch().save(OUT / "wijk_map.png")
print("[map] style: tactisch")
