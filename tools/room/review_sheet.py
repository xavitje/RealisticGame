"""Review sheets for the window rooms: per row a real reference photo | our room by day | by night, 4 rows per sheet.
Run: python tools/room/review_sheet.py v4 woon_1,woon_2,...   -> renders/stad/audit2/interieur/v2/review_<tag>_<n>.jpg"""
import pathlib
import sys

from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parents[2]
V2 = ROOT / "renders" / "stad" / "audit2" / "interieur" / "v2"
REF = ROOT / "renders" / "stad" / "audit2" / "interieur" / "ref" / "foto"
KIND = dict(woon="woonkamer", slaap="slaapkamer", kinder="kinderkamer", student="slaapkamer", kantoor="kantoor",
            keuken="keuken", trap="trappenhuis", leeg="gang")
CW, CH = 620, 474


def cell(path):
    im = Image.open(path).convert("RGB")
    s = max(CW / im.width, CH / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)))
    x, y = (im.width - CW) // 2, (im.height - CH) // 2
    return im.crop((x, y, x + CW, y + CH))


def main(tag, cells):
    used = {}
    for n in range(0, len(cells), 4):
        rows = cells[n:n + 4]
        sheet = Image.new("RGB", (3 * CW + 40, len(rows) * (CH + 30) + 10), (24, 24, 24))
        d = ImageDraw.Draw(sheet)
        for r, c in enumerate(rows):
            refs = sorted(REF.glob(f"*_{KIND[c.split('_')[0]]}_*.jpg"))
            ref = refs[used.setdefault(c.split("_")[0], 0) % len(refs)]
            used[c.split("_")[0]] += 1
            y = 10 + r * (CH + 30)
            for i, (p, label) in enumerate(((ref, f"foto ({ref.stem})"), (V2 / "kamers" / f"{c}_dag.jpg", f"{c} dag"),
                                            (V2 / "kamers" / f"{c}_nacht.jpg", f"{c} nacht"))):
                sheet.paste(cell(p), (10 + i * (CW + 10), y + 20))
                d.text((12 + i * (CW + 10), y + 4), label, fill=(230, 230, 230))
        out = V2 / f"review_{tag}_{n // 4 + 1}.jpg"
        sheet.save(out, quality=88)
        print(out)


main(sys.argv[1], sys.argv[2].split(","))
