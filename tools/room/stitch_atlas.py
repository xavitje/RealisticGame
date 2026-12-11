"""The 4 x 4 room atlas for M_Interior from the room renders (kamers/<cell>_<dag|nacht>.jpg, cell order of atlas.json):
each 1024 x 783 render stretched into a 1024 x 1024 cell, row by row (as atlas_v3).
Run: python tools/room/stitch_atlas.py v4c   -> renders/stad/audit2/interieur/v2/atlas_v4c_<dag|nacht>.jpg"""
import json
import pathlib
import sys

from PIL import Image

V2 = pathlib.Path(__file__).resolve().parents[2] / "renders" / "stad" / "audit2" / "interieur" / "v2"
tag = sys.argv[1]
cells = json.loads((V2 / "atlas.json").read_text(encoding="utf-8"))["cells"]
assert len(cells) == 16, cells
for kind in ("dag", "nacht"):
    a = Image.new("RGB", (4096, 4096))
    for i, c in enumerate(cells):
        a.paste(Image.open(V2 / "kamers" / f"{c}_{kind}.jpg").convert("RGB").resize((1024, 1024), Image.LANCZOS), ((i % 4) * 1024, (i // 4) * 1024))
    a.save(V2 / f"atlas_{tag}_{kind}.jpg", quality=92)
    print(V2 / f"atlas_{tag}_{kind}.jpg")
