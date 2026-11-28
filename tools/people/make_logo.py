"""Niveau 8 (mensen): the chest logo of the undercover cleaner shirt, a made-up company (never a real brand).

Usage: python tools/people/make_logo.py  ->  assets/people/logo_schoonmaak.png (1024 x 1024, white on transparent)
"""
import pathlib

from PIL import Image, ImageDraw, ImageFont

OUT = pathlib.Path(__file__).resolve().parents[2] / "assets" / "people" / "logo_schoonmaak.png"
OUT.parent.mkdir(parents=True, exist_ok=True)
img = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
big = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 170)
small = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 92)
d.ellipse((362, 140, 662, 440), outline="white", width=26)       # a drop in a ring: "clean"
d.polygon([(512, 190), (600, 330), (424, 330)], fill="white")
d.ellipse((424, 260, 600, 400), fill="white")
d.text((512, 600), "GRACHT", font=big, fill="white", anchor="mm")
d.text((512, 760), "SCHOONMAAK", font=small, fill="white", anchor="mm")
img.save(OUT)
assert Image.open(OUT).getbbox(), "empty logo"
print("[mensen] logo ->", OUT)
