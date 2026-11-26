"""Niveau 2 comparison sheets (plain Python + Pillow).

Usage: python tools/materials/compare.py [--fetch]
--fetch only downloads what niveau 2 needs (textures from matlib.MATERIALS at 4k, reference photos in REFS), CC0 only.
Reads renders/niveau2/<hdri>/ and refs/, writes to media/niveau2/:
  <preset>.png            reference photo (CC0) | close-up sun | close-up overcast | from afar overcast
  <preset>_knoppen.png    close-up per knob: basis, kleur, slijtage, vuil, nat (sun)
  overzicht_dichtbij.png  all close-ups (overcast);  overzicht_hero.png  all fixed hero views (sun)
"""
import pathlib
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "materials"))
R = ROOT / "renders" / "niveau2"
M = ROOT / "media" / "niveau2"
SUN, OVC = "kloofendal_48d_partly_cloudy_puresky", "kloofendal_overcast_puresky"
# Wikimedia Commons titles (all CC0, checked by fetch_assets.fetch_ref); the local file name follows from the title
REF_TITLES = {
    "baksteen": "File:Surfaces brick wall with mortar closeup view.JPG",
    "klinkers": "File:Een soortenrijke vorm van het Bryo-Saginetum tussen klinkers.jpg",
    "stoeptegels": "File:Sidewalk of Shariati ave 2. - Nishapur.jpg",
    "asfalt": "File:Asphalt texture on Bulevardul Bucureștii Noi in Bucharest.jpg",
    "beton": "File:Concrete wall - Arlington, MA - 01.jpg",
    "dakpannen": "File:Roof tiles with lichen-2.jpg",
    "metaal_roestig": "File:Rusty steel plate.jpg",
    "hout_kaal": "File:Weatherworn planks on top of wooden table.jpg",
    "hout_geverfd": "File:Reflection in a window with hand-blown glass 1.jpg",
    "glas": "File:Reflection in a window with hand-blown glass 1.jpg",
}
REFS = {k: pathlib.Path(t.split(":", 1)[1]).stem.replace(" ", "_") + ".jpg" for k, t in REF_TITLES.items()}
H = 540
FONT = ImageFont.load_default(size=22)


def fit(path, h=H, w=None):
    im = Image.open(path).convert("RGB")
    if w:  # centre-crop to w:h
        s = max(w / im.width, h / im.height)
        im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
        x, y = (im.width - w) // 2, (im.height - h) // 2
        return im.crop((x, y, x + w, y + h))
    return im.resize((round(im.width * h / im.height), h), Image.LANCZOS)


def row(items, out, h=H):
    ims = [(fit(p, h, w), label) for p, label, w in items]
    sheet = Image.new("RGB", (sum(i.width for i, _ in ims), h + 36), (20, 20, 20))
    d, x = ImageDraw.Draw(sheet), 0
    for im, label in ims:
        sheet.paste(im, (x, 36))
        d.text((x + 8, 6), label, fill=(235, 235, 235), font=FONT)
        x += im.width
    sheet.save(out)
    print("ok", out.relative_to(ROOT))


def grid(items, out, cols=4, w=640, h=360):
    rows = (len(items) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * w, rows * (h + 32)), (20, 20, 20))
    d = ImageDraw.Draw(sheet)
    for n, (p, label) in enumerate(items):
        x, y = (n % cols) * w, (n // cols) * (h + 32)
        if p.exists():
            sheet.paste(fit(p, h, w), (x, y + 32))
        d.text((x + 8, y + 4), label, fill=(235, 235, 235), font=FONT)
    sheet.save(out)
    print("ok", out.relative_to(ROOT))


def fetch():
    import matlib
    sys.path.insert(0, str(ROOT / "tools"))
    import fetch_assets
    for spec in matlib.MATERIALS.values():
        for tex in (spec.get("tex"), spec.get("rust")):
            if tex:
                fetch_assets.fetch_texture(tex, spec.get("res", "4k"))
    for title in sorted(set(REF_TITLES.values())):
        fetch_assets.fetch_ref(title)


def main():
    import matlib  # only for the preset list; works without Blender (bpy is not touched at import)
    M.mkdir(parents=True, exist_ok=True)
    for preset in matlib.PRESETS:
        items = []
        ref = REFS.get(preset)
        if ref:
            items.append((ROOT / "refs" / ref, "REFERENTIE (foto, CC0)", 720))
        else:
            items.append((R / OVC / f"{preset}_hero.png", "geen CC0-referentiefoto gevonden: hero, bewolkt", 720))
        items += [(R / SUN / f"{preset}_dichtbij.png", "RENDER dichtbij, zon", 960),
                  (R / OVC / f"{preset}_dichtbij.png", "RENDER dichtbij, bewolkt", 960),
                  (R / OVC / f"{preset}_veraf.png", "RENDER veraf (9 m), bewolkt", 960)]
        row(items, M / f"{preset}.png")
        k = [(R / SUN / f"{preset}_knob_{v}.png", v, 640) for v in ("basis", "kleur", "slijtage", "vuil", "nat")]
        if all(p.exists() for p, _, _ in k):
            row(k, M / f"{preset}_knoppen.png", h=360)
    # improvement rounds: each kept version (renders/niveau2_vN) next to the next one; the last round is the current renders
    V1, V2, V3 = (ROOT / "renders" / f"niveau2_v{n}" for n in (1, 2, 3))
    rounds = [(V1, V2, "V1", "V2", [("baksteen", "dichtbij", OVC), ("stoeptegels", "hero", SUN), ("dakpannen", "hero", SUN),
                                    ("hout_geverfd", "hero", SUN), ("metaal_geverfd", "hero", SUN),
                                    ("metaal_roestig", "dichtbij", OVC), ("glas", "hero", SUN)]),
              (V2, V3, "V2", "V3", [("baksteen", "groot", SUN), ("stoeptegels", "groot", SUN), ("asfalt", "groot", SUN),
                                   ("asfalt", "dichtbij", OVC), ("dakpannen", "dichtbij", OVC),
                                   ("metaal_geverfd", "hero", SUN)]),
              (V3, R, "V3", "V4", [("asfalt", "groot", SUN), ("asfalt", "dichtbij", OVC), ("baksteen", "groot", SUN),
                                   ("stoeptegels", "groot", SUN), ("stoeptegels", "dichtbij", SUN)]),
              (V2, R, "V2", "V4", [("asfalt", "groot", SUN), ("asfalt", "dichtbij", OVC)])]
    for old, new, la, lb, items in rounds:
        for preset, cam, hdri in items:
            a, b = old / hdri / f"{preset}_{cam}.png", new / hdri / f"{preset}_{cam}.png"
            if a.exists() and b.exists():
                row([(a, f"{la}  {preset}, {cam}", 960), (b, f"{lb}  {preset}, {cam}", 960)],
                    M / f"{la.lower()}_{lb.lower()}_{preset}_{cam}.png")
    # brick wall detail (centre crop, full resolution): the repeating stain grid is only visible at this size
    a, b = V2 / SUN / "baksteen_groot.png", R / SUN / "baksteen_groot.png"  # v2 (stain grid) vs now
    if a.exists() and b.exists():
        crops = [Image.open(p).convert("RGB").crop((300, 150, 1600, 800)) for p in (a, b)]
        sheet = Image.new("RGB", (1300, 2 * 686), (20, 20, 20))
        d = ImageDraw.Draw(sheet)
        for n, (im, label) in enumerate(zip(crops, ("V2: vlekkenraster herhaalt", "V4: lagen willekeurig verschoven (breed en hoog)"))):
            sheet.paste(im, (0, n * 686 + 36))
            d.text((8, n * 686 + 6), label, fill=(235, 235, 235), font=FONT)
        sheet.save(M / "v2_v4_baksteen_groot_detail.png")
    grid([(R / SUN / f"{p}_groot.png", f"{p}: 10 m vlak, 35 mm") for p in ("baksteen", "stoeptegels", "klinkers", "asfalt")],
         M / "herhaling_groot.png", cols=2, w=960, h=540)
    grid([(R / OVC / f"{p}_dichtbij.png", p) for p in matlib.PRESETS], M / "overzicht_dichtbij.png")
    grid([(R / SUN / f"{p}_hero.png", p) for p in matlib.PRESETS], M / "overzicht_hero.png")


if __name__ == "__main__":
    fetch() if "--fetch" in sys.argv else main()
