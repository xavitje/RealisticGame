"""Contact sheets of the museum's paintings per room, with title, maker, year and real size: renders/kraak/stap42_schilderijen_<zaal>.jpg."""
import json
import pathlib
import textwrap

from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parents[2]
ART = ROOT / "assets" / "museum_art"
ROOMS = dict(top="Het topstuk", meester="Meesterwerken", portret="Portretten", land="Landschappen", **{"1600": "Schilderijen 1600",
             "1700": "Schilderijen 1700", "1800": "Schilderijen 1800"}, modern="Modern", galerij="Galerij om de hal",
             wissel="Wisselexpositie: op zee", begane="Begane grond", kantoor="Kantoren")
W, H, TXT, N = 400, 330, 92, 6
font, bold, head = (ImageFont.truetype(f"C:/Windows/Fonts/{f}.ttf", s) for f, s in (("segoeui", 17), ("segoeuib", 17), ("segoeuib", 40)))
P = [o for o in json.loads((ART / "schilderijen.json").read_text(encoding="utf-8")) if o["hang"]]
assert {o["room"] for o in P} == set(ROOMS)
for room, name in ROOMS.items():
    sel = sorted((o for o in P if o["room"] == room), key=lambda o: -o["n"])
    cols = min(N, len(sel))
    im = Image.new("RGB", (cols * W, 80 + -(-len(sel) // cols) * (H + TXT)), (236, 232, 224))
    d = ImageDraw.Draw(im)
    d.text((20, 14), f"{name} ({len(sel)})", (30, 30, 30), head)
    for i, o in enumerate(sel):
        x, y = i % cols * W, 80 + i // cols * (H + TXT)
        pic = Image.open(ART / f"{o['q']}.jpg").convert("RGB")
        pic.thumbnail((W - 30, H - 20))
        im.paste(pic, (x + (W - pic.width) // 2, y + (H - pic.height)))
        lines = textwrap.wrap(o["title"], 44)
        lines = lines[:2] if len(lines) < 3 else [lines[0], lines[1][:41] + "..."]
        for k, l in enumerate(lines):
            d.text((x + 15, y + H + 6 + k * 21), l, (20, 20, 20), bold)
        d.text((x + 15, y + H + 6 + len(lines) * 21), f"{o['maker'][:26]}, {o['year'] or '?'}  {o['w']:.0f} x {o['h']:.0f} cm", (70, 70, 70), font)
    im.save(ROOT / "renders" / "kraak" / f"stap42_schilderijen_{room}.jpg", quality=88)
