"""Images for the crew's plan board (planbord.py): the museum floor plans as one A1 print (1:200), photos, sticky notes
and cork. Everything is made here from our own model and renders; no downloads.

1. blender -b --factory-startup -P tools/props/planbord_tex.py          cuts the museum export 1.35 m above both floors
2. python tools/props/planbord_tex.py                                    draws assets/props/planbord/*.png + planbord.json

planbord.json gives the game, for both floors, where a museum-local point (m) lies on the print (cm from its lower left
corner), plus the places of the cameras, guard rounds and keypad doors. Those are NOT drawn: the game pins them on
once the players have found them.
"""
import json
import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "assets" / "props" / "planbord"
SNEDE = OUT / "snede.json"
sys.path.insert(0, str(ROOT / "tools" / "buildings"))
FLOORS = {"bg": 1.6, "1e": 7.6}          # museum.py PL, F1
A1 = (84.1, 59.4)                        # cm, landscape
CM = 0.5                                 # cm on paper per metre: 1:200
ORG = {"bg": (2.6, 4.6), "1e": (37.4, 4.6)}     # where museum-local (0, 0) lies on the sheet, cm from the lower left
PX = 8192 / A1[0]                        # px per cm


def cut():
    """In Blender: the section of every mesh at eye height, as segments in museum-local metres."""
    import bmesh
    import bpy
    from mathutils import Matrix
    import museum_heist
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for f in ("museum", "museum_glas"):
        bpy.ops.import_scene.fbx(filepath=str(ROOT / "unreal" / "export" / "museum" / f"{f}.fbx"))
    f = museum_heist.to_city()
    o, a = f(0, 0), f(1, 0)
    inv = (Matrix.Translation((*o, 0)) @ Matrix.Rotation(math.atan2(a[1] - o[1], a[0] - o[0]), 4, "Z")).inverted()
    out = {k: [] for k in FLOORS}
    for ob in [x for x in bpy.data.objects if x.type == "MESH"]:
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bm.transform(inv @ ob.matrix_world)
        for k, z0 in FLOORS.items():
            z = z0 + 1.35
            for fc in bm.faces:
                p = []
                for e in fc.edges:
                    v, w = e.verts[0].co, e.verts[1].co
                    if (v.z - z) * (w.z - z) < 0:
                        p.append(v.lerp(w, (z - v.z) / (w.z - v.z)))
                mat = ob.data.materials[fc.material_index].name
                for i in range(0, len(p) - 1, 2):
                    out[k].append([round(c, 3) for c in (p[i].x, p[i].y, p[i + 1].x, p[i + 1].y)] + [mat])
        bm.free()
    OUT.mkdir(parents=True, exist_ok=True)
    SNEDE.write_text(json.dumps(out))
    print("[planbord] segments", {k: len(v) for k, v in out.items()}, flush=True)


def rings(segs):
    """Closed outlines: segments chained by their shared end points."""
    ends = {}
    for i, s in enumerate(segs):
        for p in ((s[0], s[1]), (s[2], s[3])):
            ends.setdefault((round(p[0], 2), round(p[1], 2)), []).append(i)
    used, out = set(), []
    for i, s in enumerate(segs):
        if i in used:
            continue
        used.add(i)
        start, at = (round(s[0], 2), round(s[1], 2)), (round(s[2], 2), round(s[3], 2))
        ring = [start, at]
        while at != start:
            nxt = next((j for j in ends[at] if j not in used), None)
            if nxt is None:
                break
            used.add(nxt)
            t = segs[nxt]
            a, b = (round(t[0], 2), round(t[1], 2)), (round(t[2], 2), round(t[3], 2))
            at = b if a == at else a
            ring.append(at)
        if at == start and len(ring) > 3:
            out.append(ring[:-1])
    return out


WALL = ("Mus_wall", "Mus_brick", "Mus_stone", "Mus_redwall", "Mus_greenwall", "Mus_sandwall", "Mus_wctile", "Mus_velvet")

LABELS = {
    "bg": [(32, 6.5, "ENTREEHAL"), (50.5, 6.6, "MUSEUMWINKEL"), (21.3, 6.5, "GARDEROBE"), (15.6, 7.6, "WC"), (6, 6.5, "TRAP"),
           (6.4, 22, "EGYPTE I"), (6.4, 40, "EGYPTE II"), (6.4, 59.7, "EGYPTE III"), (6.4, 78, "MESOPOTAMIË"),
           (57.6, 22, "GRIEKENLAND"), (57.6, 40, "ROME"), (57.6, 59.7, "AMFOREN"), (57.6, 78, "ROMEINSE\nBEELDEN"),
           (32, 23.2, "SCHATKAMER"), (32, 57.5, "CAFÉ"), (32, 75, "BINNENHOF"), (7, 93.5, "KANTINE"), (44, 94, "DEPOT"),
           (32, 91.5, "LADEN / LOSSEN"), (58.5, 93, "BEVEILIGING")],
    "1e": [(32, 5.5, "WISSELEXPOSITIE"), (6.4, 22, "SCHILDERIJEN\n1600"), (6.4, 40, "SCHILDERIJEN\n1700"),
           (6.4, 59.7, "SCHILDERIJEN\n1800"), (6.4, 78, "MODERN"), (57.6, 22, "MEESTER-\nWERKEN"), (57.6, 40, "HET\nTOPSTUK"),
           (57.6, 59.7, "PORTRETTEN"), (57.6, 78, "LAND-\nSCHAPPEN"), (32, 94, "KANTOREN"), (32, 50, "VIDE\n(glazen dak)"), (32, 85, "GALERIJ")],
}


def draw():
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    import museum_heist
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    F = "C:/Windows/Fonts/"
    rng = np.random.default_rng(40)
    OUT.mkdir(parents=True, exist_ok=True)

    def font(name, cm, px=PX):
        return ImageFont.truetype(F + name, int(cm * px))

    # ---- the print
    W, H = int(A1[0] * PX), int(A1[1] * PX)
    im = Image.new("RGB", (W, H), (247, 246, 241))
    d = ImageDraw.Draw(im)

    def px(x, y):                                   # cm from the lower left -> pixels
        return x * PX, H - y * PX

    segs = json.loads(SNEDE.read_text())
    for k in FLOORS:
        ox, oy = ORG[k]

        def mp(p):
            return px(ox + p[0] * CM, oy + p[1] * CM)
        solid = []
        for mat in sorted({s[4] for s in segs[k]}):
            sel = [s for s in segs[k] if s[4] == mat and max(s[1], s[3]) < 101.5]
            if mat in WALL:
                solid += [p if p.is_valid else p.buffer(0) for p in map(Polygon, rings(sel))]
            else:
                glass = mat in ("Gevel_glass", "Mus_frame")
                for s in sel:
                    d.line([mp(s[:2]), mp(s[2:4])], fill=(70, 70, 76) if glass else (150, 150, 152), width=3 if glass else 4)
        walls = unary_union([p for p in solid if p.area < 60.0])
        print("[planbord]", k, "solids", len(solid), "too big", [round(p.area) for p in solid if p.area >= 60],
              "wall area", round(walls.area, 1), flush=True)
        for g in getattr(walls, "geoms", [walls]):
            if g.is_empty or g.geom_type != "Polygon":
                continue
            d.polygon([mp(p) for p in g.exterior.coords], fill=(38, 38, 42))
            for h in g.interiors:
                d.polygon([mp(p) for p in h.coords], fill=(247, 246, 241))
        for s in segs[k]:                           # one-sided walls have no closed outline: the line itself
            if s[4] in WALL and max(s[1], s[3]) < 101.5:
                d.line([mp(s[:2]), mp(s[2:4])], fill=(38, 38, 42), width=7)
        if k == "1e":                               # the gallery's edge (balustrade, below the cut) round the open hall
            c = [(17.5, 17.5), (46.5, 17.5), (46.5, 82.5), (17.5, 82.5), (17.5, 17.5)]
            for (xa, ya), (xb, yb) in zip(c, c[1:]):
                n = int(math.hypot(xb - xa, yb - ya))
                for i in range(n):
                    q = [(xa + (xb - xa) * t_, ya + (yb - ya) * t_) for t_ in (i / n, (i + 0.6) / n)]
                    d.line([mp(q[0]), mp(q[1])], fill=(90, 90, 94), width=5)
        f = font("arial.ttf", 0.42)
        for x, y, t in LABELS[k]:
            bb = d.multiline_textbbox(mp((x, y)), t, font=f, anchor="mm", align="center", spacing=8)
            d.rectangle([bb[0] - 14, bb[1] - 10, bb[2] + 14, bb[3] + 10], fill=(247, 246, 241))
            d.multiline_text(mp((x, y)), t, font=f, fill=(20, 20, 24), anchor="mm", align="center", spacing=8)
        for (p, q, t, off) in (((0, -5.2), (64, -5.2), "64.00", (0, -0.35)), ((-1.5, 0), (-1.5, 100), "100.00", (-0.3, 0))):
            d.line([mp(p), mp(q)], fill=(60, 60, 64), width=3)
            for e in (p, q):
                a, b = mp(e)
                d.line([a - 16, b + 16, a + 16, b - 16], fill=(20, 20, 20), width=6)
            mx, my = mp(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2))
            lab = Image.new("L", (int(2.2 * PX), int(0.5 * PX)), 0)
            ImageDraw.Draw(lab).text((lab.width / 2, lab.height / 2), t, font=font("arial.ttf", 0.32), fill=255, anchor="mm")
            lab = lab.rotate(90, expand=True) if off[0] else lab
            im.paste((40, 40, 44), (int(mx + off[0] * PX - lab.width / 2), int(my - lab.height / 2 - (0 if off[0] else 0.3 * PX))), lab)
        d.text(px(ox + 16, 57.0), {"bg": "BEGANE GROND", "1e": "EERSTE VERDIEPING"}[k], font=font("arialbd.ttf", 0.8),
               fill=(20, 20, 24), anchor="mm")
    # border, title block, north arrow, scale bar
    d.rectangle([*px(0.9, A1[1] - 0.9), *px(A1[0] - 0.9, 0.9)], outline=(20, 20, 24), width=9)
    x0 = 71.6
    d.line([px(x0, 0.9), px(x0, A1[1] - 0.9)], fill=(20, 20, 24), width=6)
    y = 10.6
    for head, val, big in (("PROJECT", "MUSEUM", 0.9), ("ONDERDEEL", "PLATTEGRONDEN", 0.52), ("SCHAAL", "1:200", 0.52), ("FORMAAT", "A1", 0.52)):
        d.line([px(x0, y), px(A1[0] - 0.9, y)], fill=(20, 20, 24), width=5)
        d.text(px(x0 + 0.4, y - 0.25), head, font=font("arial.ttf", 0.24), fill=(60, 60, 64))
        d.text(px(x0 + 0.4, y - 0.75), val, font=font("arialbd.ttf", big), fill=(20, 20, 24))
        y -= 2.4
    d.text(px(x0 + 0.5, 56.6), "RENVOOI", font=font("arialbd.ttf", 0.42), fill=(20, 20, 24))
    for i, (kind, t) in enumerate((("w", "dragende wand"), ("g", "glas / kozijn"), ("m", "vaste inrichting"))):
        yy = 55.0 - i * 1.1
        a, b = px(x0 + 0.5, yy), px(x0 + 2.0, yy - 0.5)
        d.rectangle([*a, *b], fill=(38, 38, 42) if kind == "w" else None, outline=(70, 70, 76) if kind == "g" else (150, 150, 152), width=4)
        d.text(px(x0 + 2.4, yy - 0.25), t, font=font("arial.ttf", 0.36), fill=(20, 20, 24), anchor="lm")
    cx, cy = px(x0 + 5.8, 47.0)
    r = 1.6 * PX
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(20, 20, 24), width=5)
    d.polygon([(cx, cy - r * 1.2), (cx - r * 0.35, cy + r * 0.7), (cx, cy + r * 0.4)], fill=(20, 20, 24))
    d.polygon([(cx, cy - r * 1.2), (cx + r * 0.35, cy + r * 0.7), (cx, cy + r * 0.4)], outline=(20, 20, 24))
    d.text((cx, cy - r * 1.55), "ACHTERZIJDE", font=font("arial.ttf", 0.3), fill=(20, 20, 24), anchor="mm")
    d.text((cx, cy + r * 1.35), "GRACHT", font=font("arial.ttf", 0.3), fill=(20, 20, 24), anchor="mm")
    for i in range(4):
        a, b = px(x0 + 0.8 + i * 2.5, 41.6), px(x0 + 0.8 + (i + 1) * 2.5, 41.3)
        d.rectangle([*a, *b], fill=(20, 20, 24) if i % 2 == 0 else (247, 246, 241), outline=(20, 20, 24), width=3)
        d.text(px(x0 + 0.8 + i * 2.5, 42.0), str(i * 5), font=font("arial.ttf", 0.26), fill=(20, 20, 24), anchor="mm")
    d.text(px(x0 + 10.8, 42.0), "20 m", font=font("arial.ttf", 0.26), fill=(20, 20, 24), anchor="mm")

    # red felt-tip by hand: a loop round the treasury, a line in from the front door
    ink = Image.new("L", (W, H), 0)
    di = ImageDraw.Draw(ink)

    def stroke(pts, w=0.17):
        for i, (p, q) in enumerate(zip(pts, pts[1:])):
            ww = w * PX * (1 + 0.14 * math.sin(i * 0.31))
            di.line([p, q], fill=255, width=int(ww))
            di.ellipse([q[0] - ww / 2, q[1] - ww / 2, q[0] + ww / 2, q[1] + ww / 2], fill=255)

    ox, oy = ORG["bg"]
    ring = []
    for i in range(150):
        t = i / 149 * 2 * math.pi * 1.1 + 2.0
        rr = 1.0 + 0.05 * math.sin(2 * t + 1) + 0.05 * i / 149
        ring.append(px(ox + (32 + 8.6 * rr * math.cos(t)) * CM, oy + (27.2 + 7.6 * rr * math.sin(t)) * CM))
    stroke(ring)
    d_hand = ImageFont.truetype(F + "segoeprb.ttf", int(1.0 * PX))
    di.text(px(ox + 35.6 * CM, oy + 36.8 * CM), "KROON!", font=d_hand, fill=255)
    ink = ink.filter(ImageFilter.GaussianBlur(1.6))
    a = np.asarray(im, np.float32) / 255
    k = (np.asarray(ink, np.float32) / 255)[..., None] * 0.9
    a *= 1 - k + k * np.array([0.80, 0.07, 0.06], np.float32)            # ink multiplies: black lines stay visible
    # toner noise, and grime along the folds (A1 folded to A4: 3 vertical, 1 horizontal)
    a *= 1 + rng.normal(0, 0.008, (H, W, 1)).astype(np.float32)
    folds = np.zeros((H, W), np.float32)
    for q in (1, 2, 3):
        folds = np.maximum(folds, np.exp(-((np.arange(W) - W * q / 4) / 5.0) ** 2)[None, :].astype(np.float32))
    folds = np.maximum(folds, np.exp(-((np.arange(H) - H / 2) / 5.0) ** 2)[:, None].astype(np.float32))
    wob = np.asarray(Image.fromarray((rng.random((60, 85)) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32) / 255
    a *= 1 - (folds * (0.05 + 0.13 * wob))[..., None]
    Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).save(OUT / "plattegrond.png")

    # ---- cork: pressed granules, two sizes (jittered cells), 60 x 45 cm, tiles
    cw, ch = 4096, 3072
    yy, xx = np.mgrid[0:ch, 0:cw].astype(np.float32)

    def cells(size):
        nx, ny = cw // size, ch // size
        jx, jy, val = (rng.random((ny, nx)).astype(np.float32) for _ in range(3))
        gx, gy = (xx // size).astype(np.int32), (yy // size).astype(np.int32)
        d1, d2 = np.full((ch, cw), 1e9, np.float32), np.full((ch, cw), 1e9, np.float32)
        v = np.zeros((ch, cw), np.float32)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                cx_, cy_ = gx + dx, gy + dy
                ix, iy = cx_ % nx, cy_ % ny
                q = np.hypot((cx_ + jx[iy, ix]) * size - xx, (cy_ + jy[iy, ix]) * size - yy)
                near = q < d1
                d2 = np.where(near, d1, np.minimum(d2, q))
                v = np.where(near, val[iy, ix], v)
                d1 = np.where(near, q, d1)
        return v, np.clip((d2 - d1) / size, 0, 1)

    v1, e1 = cells(32)                              # 4.7 mm granules
    v2, e2 = cells(16)                              # 2.3 mm
    v3, _ = cells(8)
    pick = np.clip((v1 - 0.45) * 12, 0, 1)          # some spots coarse, the rest fine
    v, e = v2 * (1 - pick) + v1 * pick, e2 * (1 - pick) + e1 * pick
    v = np.clip(v * 0.8 + v3 * 0.2, 0, 1)
    stops = np.array([[0.26, 0.16, 0.10], [0.53, 0.38, 0.25], [0.66, 0.50, 0.35], [0.74, 0.58, 0.42], [0.82, 0.68, 0.52]])
    col = np.stack([np.interp(v, [0.0, 0.10, 0.45, 0.8, 1.0], stops[:, c]) for c in range(3)], -1)
    seam = np.clip(e * 7, 0, 1)
    col *= (0.66 + 0.34 * seam)[..., None]
    col *= 1 + rng.normal(0, 0.035, (ch, cw, 1))
    Image.fromarray((np.clip(col, 0, 1) * 255).astype(np.uint8)).save(OUT / "kurk.png")
    hgt = seam * (0.55 + 0.45 * v) + rng.normal(0, 0.03, (ch, cw))
    Image.fromarray((np.clip(hgt, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8)).save(OUT / "kurk_hoogte.png")

    # ---- photo prints 15 x 10 cm (white border), from our own renders
    R = ROOT / "renders"

    def photo(name, src, box, size=(15.0, 10.0), grade=1.0):
        p = Image.open(R / src).convert("RGB").crop(box)
        w, h = int(size[0] * 110), int(size[1] * 110)
        m = int(0.5 * 110)
        s = max((w - 2 * m) / p.width, (h - 2 * m) / p.height)
        p = p.resize((int(p.width * s) + 1, int(p.height * s) + 1), Image.LANCZOS)
        l, t = (p.width - (w - 2 * m)) // 2, (p.height - (h - 2 * m)) // 2
        p = p.crop((l, t, l + w - 2 * m, t + h - 2 * m))
        q = np.asarray(p, np.float32) / 255
        q = np.clip(q * grade, 0, 1) * 0.93 + 0.035                         # print black is not black
        q += rng.normal(0, 0.012, q.shape[:2] + (1,))
        sheet = Image.new("RGB", (w, h), (244, 243, 239))
        sheet.paste(Image.fromarray((np.clip(q, 0, 1) * 255).astype(np.uint8)), (m, m))
        sheet.save(OUT / f"foto_{name}.png")

    def full(src):
        return (0, 0, *Image.open(R / src).size)
    for n, src in (("ingang", "stad/museum/ingang.png"), ("laadperron", "stad/museum/laadperron.png"),
                   ("gracht", "stad/museum/gracht.png"), ("dienstdeur", "stad/museum/dienstdeur.png")):
        photo(n, src, full(src))
    for n, src in (("bewaker1", "kraak/stap40_foto_henk.jpg"), ("bewaker2", "kraak/stap40_foto_bram.jpg")):
        cx = {"bewaker1": 930, "bewaker2": 860}[n]                       # out of the game: unarmed, radio on the hip
        photo(n, src, (cx - 330, 110, cx + 330, 110 + 880), size=(10.0, 13.0), grade=1.25)

    # ---- sticky notes 7.6 cm, by hand
    notes = {"kroon": ("De kroon:\n12 miljoen!\nschatkamer", (250, 226, 92)), "auto": ("Vluchtauto\nklaarzetten\naan de gracht", (250, 226, 92)),
             "camera": ("Wie doet de\ncamera's??", (246, 150, 172)), "dicht": ("Pas na\nsluitingstijd\nnaar binnen", (150, 214, 120)),
             "bewaker": ("Bewaker.\nHoe laat loopt\nhij zijn ronde?", (250, 226, 92))}
    for n, (t, c) in notes.items():
        s = 1024
        shade = np.linspace(1.0, 0.965, s, dtype=np.float32)[:, None, None]
        b = np.full((s, s, 3), c, np.float32) * shade * (1 + rng.normal(0, 0.008, (s, s, 1)))
        p = Image.fromarray(np.clip(b, 0, 255).astype(np.uint8))
        lay = Image.new("L", (s, s), 0)
        f = ImageFont.truetype(F + ("segoepr.ttf" if n != "camera" else "Inkfree.ttf"), 132 if n != "camera" else 168)
        dl = ImageDraw.Draw(lay)
        while dl.multiline_textbbox((0, 0), t, font=f, spacing=0)[2] > s * 0.86:
            f = f.font_variant(size=f.size - 4)
        dl.multiline_text((s / 2, s * 0.52), t, font=f, fill=235, anchor="mm", align="center", spacing=0, stroke_width=2)
        lay = lay.rotate(float(rng.uniform(1, 4)), resample=Image.BICUBIC)
        p.paste((24, 28, 62), (0, 0), lay)
        p.save(OUT / f"geeltje_{n}.png")

    # ---- the places for the game, cm on the print
    mus = json.loads((ROOT / "unreal" / "export" / "museum" / "museum.json").read_text(encoding="utf-8"))
    f = museum_heist.to_city()
    o, a = f(0, 0), f(1, 0)
    th = math.atan2(a[1] - o[1], a[0] - o[0])

    def paper(x, y, z):
        k = "1e" if z > 7.0 else "bg"
        return {"floor": k, "cm": [round(ORG[k][0] + x * CM, 2), round(ORG[k][1] + y * CM, 2)]}

    def local(p):
        dx, dy = p[0] - o[0], p[1] - o[1]
        return math.cos(th) * dx + math.sin(th) * dy, -math.sin(th) * dx + math.cos(th) * dy, p[2]
    data = dict(paper_cm=A1, cm_per_m=CM, origin_cm=ORG, cameras=[paper(*local(c["pos"])) for c in mus["cctv"]],
                keypads=[dict(paper(*local(c["pos"])), code=c["code"]) for c in mus["doors"] if c["kind"] == "keypad"],
                guards=[dict(name=g["name"], points=[paper(x, y, g["floor"]) for x, y, _ in g["points"]]) for g in museum_heist.GUARDS])
    for p in data["cameras"] + data["keypads"] + [q for g in data["guards"] for q in g["points"]]:
        assert 0 < p["cm"][0] < x0 and 0 < p["cm"][1] < A1[1], p       # every marker falls on the drawing
    (OUT / "planbord.json").write_text(json.dumps(data, indent=1))
    print("[planbord] images and planbord.json in", OUT, flush=True)


def game():
    """The images for Unreal (power of two, so they stream and have mips), pine as an image, the cork's height as a normal
    map, and the sticky notes the game hangs up itself. From the images of draw(); planbord.py --export reads them."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    import museum_heist
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    F = "C:/Windows/Fonts/"
    out = ROOT / "unreal" / "export" / "planbord" / "tex"
    out.mkdir(parents=True, exist_ok=True)
    for f in sorted(OUT.glob("*.png")):
        size = {"plattegrond": (8192, 4096), "kurk": (2048, 2048), "kurk_hoogte": (2048, 2048)}.get(f.stem, (1024, 1024))
        Image.open(f).convert("L" if f.stem == "kurk_hoogte" else "RGB").resize(size, Image.LANCZOS).save(out / f.name)
    h = np.asarray(Image.open(out / "kurk_hoogte.png"), np.float32) / 255 * 0.7          # mm, over 60 x 45 cm
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * 600 / 2048)
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * 450 / 2048)
    n = np.stack([-dx, dy, np.ones_like(h)], -1)                                          # OpenGL (glTF): green is up
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    Image.fromarray(((n * 0.5 + 0.5) * 255).astype(np.uint8)).save(out / "kurk_normaal.png")
    rng = np.random.default_rng(41)
    g = np.zeros((512, 2048), np.float32)
    for ny, nx, w in ((24, 6, 0.5), (90, 10, 0.3), (256, 24, 0.2)):                       # grain: long along u, fine across
        g += w * np.asarray(Image.fromarray((rng.random((ny, nx)) * 255).astype(np.uint8)).resize((2048, 512), Image.BICUBIC), np.float32) / 255
    t = np.clip((g - 0.35) / 0.3, 0, 1)[..., None]
    lin = np.array([0.36, 0.19, 0.075]) * (1 - t) + np.array([0.62, 0.41, 0.20]) * t
    Image.fromarray((np.clip(lin, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)).save(out / "grenen.png")
    yellow, pink, green, blue = (250, 226, 92), (246, 150, 172), (150, 214, 120), (150, 200, 240)
    notes = {"camera": ("camera", pink), "code": ("cijfer-\nslot", yellow), "pas": ("pasje\nnodig", yellow), "beveiliging": ("beveili-\ngings-\nruimte", green),
             "briefje": ("briefje\nmet code", green), "bewaker": ("bewaker", blue)}
    notes.update({f"ronde_{q['body'].lower()}": (f"ronde\n{q['body']}", blue) for q in museum_heist.GUARDS if not q.get("monitors")})
    for k, (text, c) in notes.items():
        s = 512
        b = np.full((s, s, 3), c, np.float32) * np.linspace(1.0, 0.965, s, dtype=np.float32)[:, None, None] * (1 + rng.normal(0, 0.008, (s, s, 1)))
        p = Image.fromarray(np.clip(b, 0, 255).astype(np.uint8))
        lay = Image.new("L", (s, s), 0)
        f = ImageFont.truetype(F + "segoeprb.ttf", 170)
        dl = ImageDraw.Draw(lay)
        while (bb := dl.multiline_textbbox((0, 0), text, font=f, spacing=-20))[2] > s * 0.92 or bb[3] > s * 0.95:
            f = f.font_variant(size=f.size - 4)
        dl.multiline_text((s / 2, s * 0.5), text, font=f, fill=245, anchor="mm", align="center", spacing=-20)
        p.paste((24, 28, 62), (0, 0), lay.rotate(float(rng.uniform(-2, 3)), resample=Image.BICUBIC))
        p.save(out / f"spel_{k}.png")
    print("[planbord] game images in", out, flush=True)


if __name__ == "__main__":
    try:
        import bpy  # noqa: F401
        cut()
    except ImportError:
        draw() if "game" not in sys.argv else None
        game()
