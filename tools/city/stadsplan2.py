"""Stadsplan v2 (Rafi 02-12-2026): Dutch street patterns, more house types, a real ring road, Snelweg A, city edges
and the sea behind the harbour (stad - ring - haven - zee).

Usage: python tools/city/stadsplan2.py [--png media/stad/stadsplan2.png]
Writes assets/city/stadsplan_v2.json (same frame and fields as stadsplan.json, plus 'rand', 'sea', 'coast', 'piers',
'interchanges') and two maps: the whole region and the city. stadsplan.json (the city now in Unreal) is untouched until
Rafi approves this map; then the generators switch over.

What changes against v1 (stadsplan.py):
- streets per district come from four Dutch patterns instead of one straight grid():
  stagger()  19th-century (De Pijp): long, gently bent streets along old ditch directions; cross streets staggered
  organic()  old town (Jordaan, Delft): a jittered lattice of curving streets, alleys only where kept
  tuin()     garden suburb (tuindorp): curved lanes round a green, radial lanes staggered, small hofjes
  vinex()    1995-2010 new town: a ring lane, curved woonerven, water through the middle
- the ring is a smooth irregular loop with a green strip and a parallel city road on the inside; only main roads
  cross it (interchanges S101..)
- north of the ring: harbour, then a sea dike with two piers and a harbour mouth to open sea (the IJ and the ferry go)
- outside the ring: a new-build district (SW), allotments, sports park, greenhouses, farms with poplar rows,
  wind turbines, polder ditches, Snelweg A to the south-east (~3 km, knooppunt, viaduct, fuel station)
- blocks carry a main house type plus a mix (modern infill, corner shops), 13 types instead of 6
"""
import argparse
import json
import math
import pathlib
import random

from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union, nearest_points

import stadsplan as sp

ROOT = sp.ROOT
OUT = ROOT / "assets" / "city" / "stadsplan_v2.json"
FRAME = box(-2400, -2300, 3400, 2000)          # the whole map: city, harbour, sea, polder, Snelweg A
sp.CITY = FRAME                                # loose_ends() checks against the module global
sp.SPEED["woonerf"] = 15
sp.WIDTH["woonerf"] = 6
sp.SPEED["parallel"] = 40
sp.WIDTH["parallel"] = 10
GREEN = 45.0                                   # ring + embankment + noise wall strip inside the ring line
rng = random.Random(20261202)

# house types: floors (min, max); the generator (city_scene.py) gets the new ones in the Blender step
TYPES = {
    "grachtenpand": (3, 5), "winkelpand_1900": (4, 6), "woonblok_19e": (3, 5), "portiekblok_30": (3, 4),
    "bedrijfshal": (1, 2), "pakhuis_1880": (4, 6),
    "galerijflat_60": (4, 10), "rijtjes_70": (2, 3), "tweekap": (2, 2), "vinex_rij": (3, 3),
    "appartement_modern": (5, 9), "invul_modern": (4, 6), "boerderij": (1, 2),
}
TYPE_COL = {
    "grachtenpand": "#d9b48a", "winkelpand_1900": "#e8c9a6", "woonblok_19e": "#d39a7c", "portiekblok_30": "#c98b6b",
    "bedrijfshal": "#b9b4ad", "pakhuis_1880": "#9f8f80", "galerijflat_60": "#e3d26f", "rijtjes_70": "#d7a96b",
    "tweekap": "#c6b36a", "vinex_rij": "#e09a73", "appartement_modern": "#c58fb8", "boerderij": "#b08a5a",
}
TYPE_NL = {
    "grachtenpand": "grachtenpand", "winkelpand_1900": "winkelpand (1900)", "woonblok_19e": "woonblok (19e eeuw)",
    "portiekblok_30": "portiekflat (jaren 30)", "bedrijfshal": "bedrijfshal", "pakhuis_1880": "pakhuis (1880)",
    "galerijflat_60": "galerijflat (jaren 60)", "rijtjes_70": "rijtjeshuizen (jaren 70)", "tweekap": "twee-onder-een-kap",
    "vinex_rij": "Vinex-rijtjes (1995-2010)", "appartement_modern": "modern appartement (na 2010)",
    "boerderij": "boerderij",
}


# ---------------------------------------------------------------- helpers
def chaikin(pts, n=3, closed=False):
    for _ in range(n):
        out = []
        m = len(pts) if closed else len(pts) - 1
        for i in range(m):
            a, b = pts[i], pts[(i + 1) % len(pts)]
            out += [(0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]),
                    (0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1])]
        pts = out if closed else [pts[0]] + out + [pts[-1]]
    return pts


def parts(g):
    return [s for s in getattr(g, "geoms", [g]) if isinstance(s, LineString) and not s.is_empty]


def clip(lines, area, name, kind, minlen=30):
    out = []
    for i, l in enumerate(lines):
        for seg in parts(l.intersection(area)):
            if seg.length > minlen:
                out.append(dict(name=f"{name} {i + 1}", kind=kind, line=seg))
    return out


def to_ring(p0, p1, ring_line):
    """The main road from p0 through p1, cut where it first meets the ring."""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    n = math.hypot(dx, dy)
    far = (p0[0] + dx / n * 3000, p0[1] + dy / n * 3000)
    ray = LineString([p0, far])
    hit = ray.intersection(ring_line)
    pts = [g for g in getattr(hit, "geoms", [hit]) if isinstance(g, Point)]
    q = min(pts, key=lambda g: g.distance(Point(p0)))
    return [p0, (q.x, q.y)]


# ---------------------------------------------------------------- the four street patterns
def stagger(area, origin, rot, gap, cross, bend, name, cname):
    """19th-century extension (De Pijp, Oud-West): long streets every `gap` m, gently bent; cross streets every
    `cross` m, half of them carried on into the next strip, the rest new: T-junctions and blocks of unequal length."""
    a = affinity.rotate(area, -rot, origin=origin)
    x0, y0, x1, y1 = a.bounds
    rows, y = [], y0 - rng.uniform(0, gap[1])
    while y < y1 + gap[1]:
        rows.append((y, rng.uniform(0, bend), rng.uniform(300, 800), rng.uniform(0, 6.3)))
        y += rng.uniform(*gap)
    def yat(r, x):
        yy, amp, wl, ph = r
        return yy + amp * math.sin(x / wl * 6.283 + ph)
    longs = [LineString([(x, yat(r, x)) for x in range(int(x0) - 40, int(x1) + 60, 20)]) for r in rows]
    cross_l, prev = [], []
    for k in range(len(rows) - 1):
        xs = [x for x in prev if rng.random() < 0.5]
        x = x0 - rng.uniform(0, cross[1])
        while x < x1 + cross[1]:
            if all(abs(x - q) > cross[0] * 0.7 for q in xs):
                xs.append(x)
            x += rng.uniform(*cross)
        xs.sort()
        for x in xs:
            sk = rng.uniform(-6, 6)
            cross_l.append(LineString([(x, yat(rows[k], x)), (x + sk, yat(rows[k + 1], x + sk))]))
        prev = xs
    back = lambda ls: [affinity.rotate(l, rot, origin=origin) for l in ls]
    return clip(back(longs), area, name, "straat") + clip(back(cross_l), area, cname, "straat", 20)


def organic(area, origin, rot, s, jit, keep, name, cname):
    """Old town (Jordaan, Delft, Haarlem): a lattice of nodes moved up to jit*s; the rows become long curving streets
    (sometimes broken off), the columns short alleys kept with chance `keep`."""
    a = affinity.rotate(area, -rot, origin=origin)
    x0, y0, x1, y1 = a.bounds
    ni, nj = int((x1 - x0) / s) + 3, int((y1 - y0) / (s * 0.75)) + 3
    N = {(i, j): (x0 - s + i * s + rng.uniform(-jit, jit) * s, y0 - s + j * s * 0.75 + rng.uniform(-jit, jit) * s * 0.75)
         for i in range(ni) for j in range(nj)}
    rows, cols = [], []
    for j in range(nj):
        chain = [N[(0, j)]]
        for i in range(1, ni):
            if rng.random() < 0.12 and len(chain) > 2:       # the street stops; another one starts
                rows.append(LineString(chaikin(chain, 2)))
                chain = [N[(i - 1, j)]] if rng.random() < 0.5 else []
            chain.append(N[(i, j)])
        if len(chain) > 1:
            rows.append(LineString(chaikin(chain, 2)))
    for i in range(ni):
        for j in range(nj - 1):
            if rng.random() < keep:
                (ax, ay), (bx, by) = N[(i, j)], N[(i, j + 1)]
                m = ((ax + bx) / 2 + rng.uniform(-0.08, 0.08) * s, (ay + by) / 2)
                cols.append(LineString(chaikin([(ax, ay), m, (bx, by)], 2)))
    back = lambda ls: [affinity.rotate(l, rot, origin=origin) for l in ls]
    return clip(back(rows), area, name, "straat") + clip(back(cols), area, cname, "straat", 20)


def tuin(area, center, sx, sy, radii, name, cname):
    """Garden suburb (Tuindorp Oostzaan, Watergraafsmeer): curved lanes round the green at `center`, radial lanes
    staggered between the rings, a hofje (green court) here and there."""
    cx, cy = center
    rings, rads, hofjes = [], [], []
    for r in radii:
        ph, ph2 = rng.uniform(0, 6.3), rng.uniform(0, 6.3)
        ox, oy = rng.uniform(-25, 25), rng.uniform(-35, 35)      # eccentric: no two lanes share a centre
        f = lambda t: 1 + 0.07 * math.sin(2 * t + ph) + 0.04 * math.sin(5 * t + ph2)
        pts = [(cx + ox + sx * r * math.cos(t) * f(t), cy + oy + sy * r * math.sin(t) * f(t))
               for t in [k / 96 * 6.2832 for k in range(97)]]
        for k in range(0, 96, 12):                               # a lane is broken off here and there
            if rng.random() > 0.22 or r < 100:
                rings.append(LineString(pts[k:k + 13]))
    for k in range(len(radii) - 1):
        r0, r1 = radii[k], radii[k + 1]
        n = max(4, int(6.283 * (r0 + r1) / 2 / 135))
        off = rng.uniform(0, 6.283 / n)
        for m in range(n):
            t = off + m * 6.283 / n + rng.uniform(-0.25, 0.25)
            rads.append(LineString([(cx + sx * (r0 - 5) * math.cos(t), cy + sy * (r0 - 5) * math.sin(t)),
                                    (cx + sx * (r1 + 5) * math.cos(t), cy + sy * (r1 + 5) * math.sin(t))]))
            if rng.random() < 0.18:
                tm, rm = t + 3.1416 / n, (r0 + r1) / 2
                hofjes.append(Point(cx + sx * rm * math.cos(tm), cy + sy * rm * math.sin(tm)).buffer(16))
    # rings were closed loops; clip() splits them where they leave the area
    return clip(rings, area, name, "straat") + clip(rads, area, cname, "straat", 20), \
        [h for h in hofjes if area.buffer(-10).contains(h)]


def park_pond(cx=-780, cy=-620, a=140, b=70, rot=-20, seed=21):
    """The park lake: the old 140 x 70 m oval with a natural shore (bays, a headland, a narrow end), not a perfect
    ellipse. The shore stays put where the theehuis terrace reaches over the water (north-east of the centre)."""
    rng = random.Random(seed)
    waves = [(k, rng.uniform(0.6, 1.0) * amp, rng.uniform(0, 2 * math.pi)) for k, amp in ((1, 0.12), (2, 0.22), (3, 0.16), (5, 0.07), (8, 0.03))]
    tea = math.atan2(-566.6 - cy, -715.4 - cx)
    pts = []
    for i in range(160):
        t = 2 * math.pi * i / 160
        x, y = a * math.cos(t), b * math.sin(t)
        r = math.radians(rot)
        wx, wy = x * math.cos(r) - y * math.sin(r), x * math.sin(r) + y * math.cos(r)
        ang = math.atan2(wy, wx)
        f = 1 + sum(amp * math.sin(k * t + ph) for k, amp, ph in waves)
        d = abs((ang - tea + math.pi) % (2 * math.pi) - math.pi)
        keep = min(1.0, max(0.0, (d - math.radians(12)) / math.radians(20)))   # 1 away from the theehuis
        f = 1 + (f - 1) * keep
        pts.append((cx + wx * f, cy + wy * f))
    return Polygon(pts).buffer(6).buffer(-6)                 # round off any sharp kinks


def vinex(area, canal_pts):
    """1995-2010 new town (IJburg, Leidsche Rijn): a ring lane just inside the edge, water through the middle, and in
    each half curved woonerven at their own angle (cul-de-sacs at the water are real here)."""
    inner = area.buffer(-40)
    loop = LineString(chaikin(list(inner.exterior.coords)[:-1], 2, closed=True) + [inner.exterior.coords[0]])
    inner = Polygon(loop.coords)
    canal = LineString(chaikin(canal_pts, 3)).buffer(14, cap_style=2)
    pond = affinity.scale(Point(*inner.centroid.coords[0]).buffer(1), 55, 38)
    water = unary_union([canal.intersection(area.buffer(-5)), pond])
    roads = [dict(name="Wijkweg (rondweg)", kind="hoofdweg", line=loop)]
    halves = [h for h in getattr(inner.difference(canal), "geoms", [inner.difference(canal)])]
    for k, half in enumerate(sorted(halves, key=lambda h: -h.area)[:3]):
        rot = [28, -18, 60][k]
        c = half.centroid.coords[0]
        a = affinity.rotate(half, -rot, origin=c)
        x0, y0, x1, y1 = a.bounds
        for r in stagger(half.difference(water.buffer(8)), c, rot, (50, 62), (85, 150), 14,
                         f"Woonerf {'ABC'[k]}", f"Hofje {'ABC'[k]}"):
            roads.append(dict(r, kind="woonerf"))
    return roads, water, loop


# ---------------------------------------------------------------- the plan
def build():
    foot, core, houses, wijk_water, wijk_roads = sp.wijk()

    # ---------------- ring: smooth irregular loop, harbour outside it in the north
    ring_pts = chaikin([(-1010, -280), (-975, -880), (-560, -1035), (120, -995), (760, -1020), (1035, -640),
                        (1030, 60), (1000, 560), (640, 700), (40, 672), (-560, 700), (-955, 620), (-1050, 160)], 4, True)
    ring_poly = Polygon(ring_pts)
    ring_line = LineString(ring_pts + [ring_pts[0]])
    town = ring_poly.buffer(-GREEN)                    # the city proper; the strip is ring, slopes and noise wall
    parallel = LineString(town.exterior.coords)

    # ---------------- sea, coast, harbour water
    coast = LineString(chaikin([(-2600, 1180), (-1700, 1130), (-900, 1160), (-300, 1150), (300, 1150), (900, 1170),
                                (1700, 1120), (2600, 1190), (3600, 1150)], 3))
    sea = Polygon(list(coast.coords) + [(3600, 2600), (-2600, 2600)])
    pier_w = LineString(chaikin([(-820, 1150), (-760, 1330), (-560, 1480), (-280, 1560)], 3))
    pier_e = LineString(chaikin([(720, 1150), (650, 1340), (380, 1500), (60, 1570)], 3))
    piers = unary_union([pier_w.buffer(11), pier_e.buffer(11)])
    water = []
    water.append(("Voorhaven", box(-800, 1000, 700, 1170)))
    water.append(("Westerhaven", box(-640, 790, -420, 1010)))
    water.append(("Oosterhaven", box(180, 770, 420, 1010)))
    water.append(("Jachthaven", box(560, 890, 760, 1010)))
    water.append(("Amstel (Rokin)", sp.P((20, 560), (100, 560), (45, 700), (45, 1010), (-10, 1010), (-10, 700))))
    water.append(("Amstel", sp.P((430, -170), (480, -170), (480, -230), (545, -600), (570, -1000), (600, -1400),
                                 (640, -2300), (580, -2300), (540, -1400), (510, -1000), (485, -600))))
    def canal(x0, y0, slope, length, w, name):
        x1, y1 = x0 - length, y0 + slope * length
        water.append((name, LineString([(x0 + 5, y0 - slope * 5), (x1, y1)]).buffer(w / 2, cap_style=2)))
        return (x1, y1)
    canal(-495, 314, 0.46, 230, 24, "Herengracht (west)")
    canal(-456, 68, 0.13, 250, 26, "Keizersgracht (west)")
    canal(-495, -122, 0.05, 230, 24, "Prinsengracht (west)")
    water.append(("Parkvijver", park_pond()))

    # ---------------- districts inside the ring (same places as v1, so key buildings stay put)
    D = {}
    D["park"] = sp.P((-960, -960), (-560, -960), (-560, -330), (-960, -330))
    D["gordel"] = box(-560, -1000, 430, -330).difference(D["park"])
    D["bedrijven"] = box(430, -1000, 1000, -300)
    D["tuinstad"] = box(430, -300, 1050, 700)
    D["grachten_west"] = box(-760, -330, -300, 420)
    D["oude_stad"] = box(-1050, -330, -760, 700).union(box(-760, 420, -280, 700))
    D["stadshart"] = box(-280, 420, 430, 700)
    D = {k: unary_union(sp.polys(v.intersection(town).difference(core))) for k, v in D.items()}
    rest = town.difference(core).difference(unary_union(list(D.values())))
    for piece in sp.polys(rest):
        k = max((k for k in D if k != "park"), key=lambda k: piece.buffer(0.5).intersection(D[k]).area)
        D[k] = unary_union([D[k], piece.buffer(0.01)])
    D["haven"] = box(-950, 600, 950, 1150).difference(ring_poly.buffer(30)).difference(sea)
    vinex_area = Polygon(chaikin([(-1650, -1260), (-1110, -1080), (-1090, -230), (-1450, -260), (-1800, -760)], 3, True))
    D["nieuwbouw"] = vinex_area

    # ---------------- roads
    roads = [dict(name="Ringweg A10-achtig (2x2)", kind="ring", line=ring_line),
             dict(name="Ringparallelweg", kind="parallel", line=parallel)]
    def road(name, kind, pts):
        roads.append(dict(name=name, kind=kind, line=LineString(pts)))
    def radial(name, p0, p1):
        road(name, "hoofdweg", to_ring(p0, p1, ring_line))
    radial("Utrechtseweg", (108, -467), (116, -900))
    radial("Vijzelweg", (-20, -440), (-38, -900))
    radial("Stadsweg", (-497, -19), (-950, 40))
    radial("Amstelweg", (330, -60), (950, -60))
    radial("Tuinlaan", (460, 380), (950, 380))
    radial("Parklaan", (-560, -330), (-560, -950))
    road("Havenstraat", "hoofdweg", [(-150, 480), (-150, 992)])            # under the ring to the harbour
    road("Muntkade", "hoofdweg", [(110, 580), (125, 992)])
    road("Oostkade", "straat", [(762, 995), (935, 995)])
    # the old dike through the Gordel, crooked like a real one; the market square sits on it
    dike = LineString(chaikin([(-560, -610), (-330, -655), (-60, -700), (200, -760), (430, -790)], 3))
    roads.append(dict(name="Marktstraat (oude dijk)", kind="hoofdweg", line=dike))
    radial("Marktbrug", (430, -790), (1000, -745))
    # outside the ring
    road("Polderweg (N201)", "hoofdweg", [(-1010, -150), (-1400, -170), (-1800, -120), (-2400, -60)])
    dk = nearest_points(ring_line, Point(600, -1020))[0]
    road("Dijkweg langs de Amstel", "hoofdweg", [(dk.x, dk.y), (660, -1400), (700, -1900), (720, -2300)])
    kn = nearest_points(ring_line, Point(880, -930))[0]
    hw = chaikin([(kn.x, kn.y), (1150, -1150), (1500, -1380), (2000, -1620), (2600, -1880), (3400, -2120)], 3)
    road("Snelweg A (naar de volgende stad)", "snelweg", hw)
    hwl = LineString(hw)
    on = lambda x, y: hwl.interpolate(hwl.project(Point(x, y))).coords[0]
    road("Afrit tankstation A", "straat", [on(1985, -1580), (2100, -1585), on(2230, -1640)])
    road("Zeedijkweg", "straat", [(-2400, 1110), (-1700, 1065), (-1100, 1080), (-935, 995)])
    road("Kustweg oost", "straat", [(935, 995), (1100, 1080), (1700, 1060), (2600, 1130), (3400, 1090)])
    # harbour quays
    road("Westerkade", "kade", [(-655, 680), (-655, 990)])
    road("Oosterkade", "kade", [(165, 650), (165, 990)])
    hv = ring_poly.buffer(38).exterior.intersection(box(-935, 600, 935, 1000))
    for k, seg in enumerate(parts(hv)):
        if seg.length > 200:
            roads.append(dict(name="Havenweg", kind="straat", line=seg))
            a, b = seg.coords[0], seg.coords[-1]
            for e in (a, b):
                road("Havenrand", "straat", [e, (e[0], 995)])
    road("Jachthavenkade", "kade", [(545, 760), (545, 990)])
    # quays along the three extended canals (both sides)
    for nm, x0, y0, slope, w in (("Herengracht", -495, 314, 0.46, 24), ("Keizersgracht", -456, 68, 0.13, 26),
                                 ("Prinsengracht", -495, -122, 0.05, 24)):
        for side in (1, -1):
            off = side * (w / 2 + 4)
            n = (-slope / math.hypot(1, slope), -1 / math.hypot(1, slope))
            road(f"{nm} (west)", "kade", [(x0 + n[0] * off, y0 + n[1] * off),
                                          (x0 - 240 + n[0] * off, y0 + slope * 240 + n[1] * off)])

    # streets per district: the Dutch patterns
    g = D["gordel"]
    roads += stagger(g.intersection(box(-560, -1000, -200, -330)), (-380, -600), 7, (68, 92), (120, 230), 7,
                     "Gordelstraat W", "Dwarsstraat W")
    roads += stagger(g.intersection(box(-200, -1000, 130, -330)), (-40, -600), -5, (62, 84), (110, 200), 5,
                     "Gordelstraat M", "Dwarsstraat M")
    roads += stagger(g.intersection(box(130, -1000, 430, -330)), (280, -600), 13, (70, 95), (130, 240), 8,
                     "Gordelstraat O", "Dwarsstraat O")
    roads += [dict(name="Slootstraat 1", kind="hoofdweg", line=LineString([(-200, -340), (-205, -990)])),
              dict(name="Slootstraat 2", kind="straat", line=LineString([(130, -480), (128, -990)]))]
    tr, hofjes = tuin(D["tuinstad"], (720, 160), 0.62, 1.0, [80, 175, 275, 380, 490], "Tuinlaan", "Hofweg")
    roads += tr
    roads += sp.grid(D["bedrijven"], (720, -640), 3, 230, 170, "Industrieweg", "Werfweg", kind="hoofdweg")
    roads += organic(D["oude_stad"].intersection(box(-1050, -330, -760, 700)), (-900, 180), -12, 82, 0.28, 0.55,
                     "Oudestraat", "Steeg")
    roads += organic(D["oude_stad"].intersection(box(-760, 420, -280, 700)), (-520, 560), 4, 95, 0.22, 0.6,
                     "Zandstraat", "Gang")
    roads += organic(D["stadshart"], (80, 560), -3, 115, 0.15, 0.7, "Kalverstraat", "Nes")
    roads += sp.grid(D["grachten_west"], (-620, 60), -7.4, 85, 400, "Museumdwarsstraat", "-", kind="straat")
    roads = [r for r in roads if not r["name"].startswith("- ")]
    roads += sp.grid(D["haven"].intersection(box(-950, 600, 950, 996)), (0, 760), 0, 260, 120,
                     "Pakhuisstraat", "Havendwarsweg")
    vroads, vwater, vloop = vinex(vinex_area, [(-1700, -500), (-1450, -640), (-1300, -700), (-1120, -900)])
    water.append(("Vinexvaart en vijver", vwater))
    # the new town hangs on the Polderweg (two entries)
    roads += vroads
    pw = next(r["line"] for r in roads if r["name"].startswith("Polderweg"))
    for x in (-1250, -1550):
        v = LineString([(x, -1300), (x, 200)])
        p = max([g for g in getattr(v.intersection(vloop), "geoms", [v.intersection(vloop)])], key=lambda g: g.y)
        q = v.intersection(pw)
        road("Entree nieuwbouw", "hoofdweg", [(p.x, p.y), (q.x, q.y)])

    all_water = unary_union([w for _, w in water] + [wijk_water])
    # streets never run through water (main roads keep their bridges)
    wet = all_water.buffer(5)
    dry = []
    for r in roads:
        if r["kind"] in ("ring", "parallel", "snelweg", "hoofdweg", "kade"):
            dry.append(r); continue
        for part in parts(r["line"].difference(wet)):
            if part.length > 25:
                dry.append(dict(r, line=part))
    # 28-12: a grid road that runs lengthwise in the Amstel is no bridge (Industrieweg 2 lay 558 m in the water)
    roads = [r for r in dry if r["kind"] != "hoofdweg" or r["line"].intersection(all_water).length < 200]
    # border streets between neighbouring districts inside the ring
    inner = [k for k in D if k not in ("haven", "nieuwbouw")]
    for i, a in enumerate(inner):
        for b in inner[i + 1:]:
            shared = D[a].boundary.intersection(D[b].buffer(1.0))
            for seg in parts(shared):
                if seg.length < 40:
                    continue
                for part in parts(seg.difference(all_water.buffer(4))):
                    near = unary_union([r["line"] for r in roads]).buffer(6)
                    if part.length > 40 and part.difference(near).length > 0.5 * part.length:
                        roads.append(dict(name=f"Grensstraat {a}-{b}", kind="straat", line=part))
    # plots for the big key buildings: local streets stop short of them
    plots = [sp.rect(-860, 450, 74, 64, -12), sp.rect(-880, -40, 58, 84, -12), sp.rect(640, 520, 64, 38)]
    reserve = unary_union([q.buffer(8, join_style=2) for q in plots])
    cut = []
    for r in roads:
        if r["kind"] in ("straat", "woonerf"):
            cut += [dict(r, line=q) for q in parts(r["line"].difference(reserve)) if q.length > 25]
        else:
            cut.append(r)
    roads = cut + [dict(name="Rondom " + n, kind="straat", line=LineString(q.buffer(8, join_style=2).exterior.coords))
                   for n, q in zip(("politiebureau", "parkeergarage", "school"), plots)]
    woonerf = [r for r in roads if r["kind"] == "woonerf"]
    main = [r for r in roads if r["kind"] != "woonerf"]
    ring_only = [r for r in main if r["kind"] in ("ring", "parallel", "snelweg") or r["line"].is_ring]
    rest_r = [r for r in main if r not in ring_only]
    targets = wijk_roads + [r["line"] for r in ring_only + woonerf]
    # local streets meet each other and the parallel road, never the ring itself
    rest_r += sp.connect(rest_r, targets, foot, core, all_water.union(ring_poly.exterior.buffer(GREEN - 8)))
    sp.trim_stubs(rest_r, targets, foot, all_water)
    # whatever is still loose: a short link to the nearest street, if it stays dry and short
    lines, ends = sp.loose_ends(rest_r, targets, foot, water=all_water)
    for i, pt, _ in ends:
        others = unary_union([l for j, l in enumerate(lines) if j != i] + [ring_line.buffer(GREEN - 5).exterior])
        q = nearest_points(pt, others)[1]
        seg = LineString([pt, q])
        if 0.5 < seg.length < 90 and not seg.intersects(all_water) and not seg.crosses(ring_line):
            rest_r.append(dict(name="aansluiting", kind="straat", line=seg))
    roads = ring_only + rest_r + woonerf
    for r in roads:
        r["width"] = sp.WIDTH.get(r["kind"], 8)
        r["bridge"] = r["line"].intersects(all_water)

    # interchanges: where a main road meets or crosses the ring
    inter, nr = [], 101
    for r in roads:
        if r["kind"] != "hoofdweg":
            continue
        hit = r["line"].intersection(ring_line)
        pts = [h for h in getattr(hit, "geoms", [hit]) if isinstance(h, Point)]
        pts += [Point(e) for e in (r["line"].coords[0], r["line"].coords[-1]) if Point(e).distance(ring_line) < 0.5]
        for p in pts:
            if all(p.distance(Point(q)) > 80 for _, q, _ in inter):
                inter.append((f"S{nr}", (p.x, p.y), r["name"]))
                nr += 1
    snel = next(r for r in roads if r["kind"] == "snelweg")
    kp = snel["line"].interpolate(0)
    inter.append(("Knooppunt Havenstad", (kp.x, kp.y), "Snelweg A"))

    squares = [("Stadsplein", sp.rect(-855, 255, 120, 85, -12)), ("Museumplein", sp.rect(-745, 92, 80, 120, -8)),
               ("Gordelplein (markt)", affinity.rotate(sp.rect(-60, -700, 140, 40), -9, origin=(-60, -700))),
               ("Tuinstadplein", affinity.scale(Point(720, 160).buffer(1), 42, 66)),
               ("Kerkpleintje", sp.rect(-955, -200, 45, 35, -12)), ("Vismarkt", sp.rect(-420, 600, 50, 30, 4)),
               ("Winkelplein nieuwbouw", sp.rect(-1330, -520, 60, 45, 28))]

    # ---------------- parks and green
    parks = [("Stadspark", D["park"].difference(all_water)),
             ("Amstelplantsoen", sp.rect(520, -150, 50, 120, 10).difference(all_water)),
             ("Groenstrook langs de ring", ring_poly.buffer(30).difference(town).difference(all_water))]
    parks += [(f"Hofje {i + 1}", h) for i, h in enumerate(hofjes)]
    parks.append(("Speelveld nieuwbouw", sp.rect(-1480, -880, 70, 50, 28).difference(all_water)))

    # ---------------- blocks with house types
    open_space = unary_union([r["line"].buffer(r["width"] / 2 + sp.SIDEWALK, cap_style=2) for r in roads] +
                             [all_water.buffer(6)] + [p for _, p in parks] + [s for _, s in squares] +
                             [l.buffer(3 + sp.SIDEWALK) for l in wijk_roads] + [houses.buffer(1.5)])
    blocks = []
    ring_zone = ring_line.buffer(GREEN + 110)
    def kind_of(d, p):
        c = p.centroid
        roll = rng.random()
        if d == "oude_stad":
            return ("winkelpand_1900" if roll < 0.35 else "grachtenpand"), 0.10
        if d == "grachten_west":
            return "grachtenpand", 0.06
        if d == "stadshart":
            return ("appartement_modern" if roll < 0.12 else "winkelpand_1900"), 0.08
        if d == "gordel":
            if ring_zone.contains(c) and roll < 0.75:
                return "galerijflat_60", 0.0
            return "woonblok_19e", 0.07
        if d == "tuinstad":
            r = math.hypot((c.x - 720) / 0.62, c.y - 160)
            if r < 240:
                return "portiekblok_30", 0.03
            return ("tweekap" if roll < 0.35 else "rijtjes_70" if r > 380 else "portiekblok_30"), 0.02
        if d == "bedrijven":
            return "bedrijfshal", 0.0
        if d == "haven":
            return ("appartement_modern" if c.x < -300 and roll < 0.6 else "pakhuis_1880"), 0.05
        if d == "nieuwbouw":
            if vwater.distance(c) < 60 and roll < 0.5:
                return "appartement_modern", 0.0
            return ("tweekap" if roll < 0.25 else "vinex_rij"), 0.0
        raise KeyError(d)
    for d, area in D.items():
        if d == "park":
            continue
        for poly in sp.polys(area.difference(open_space)):
            for p in sp.polys(poly.buffer(-0.01).buffer(0.01)):
                if p.area >= sp.MIN_BLOCK:
                    t, infill = kind_of(d, p)
                    mix = [["invul_modern", infill]] if infill else []
                    if d in ("oude_stad", "gordel", "stadshart") and p.area > 2500:
                        mix.append(["hoekwinkel", 0.5])            # chance that a corner gets a shop front
                    blocks.append(dict(district=d, type=t, mix=mix, floors=list(TYPES[t]), poly=p))

    # ---------------- key buildings (as v1; the ferry goes, the marina moves into its new basin)
    B = []
    def bld(bid, name, kind, district, spec, note="", free=False):
        poly = spec if free else sp.place(blocks, district, *spec)
        B.append(dict(id=bid, name=name, kind=kind, district=district, poly=poly, note=note, free=free))
    bld("museum", "Museum (oude beurs, 1890)", "hoofdgebouw", "grachten_west", (-640, 108, 64, 100),
        "kelder aan de gracht, laadperron aan de achterkant, binnenplaats met glazen dak")
    bld("basis", "Basis van de crew", "rijtjeshuis", "grachten_west", (-640, 68, 7, 16),
        "zelfde gevelgenerator en hoogte als de buren, niets wijkt af; alleen het interieur is speelbaar")
    bld("politie_hoofd", "Hoofdbureau politie (1925)", "hoofdgebouw", "oude_stad", (-860, 450, 60, 50),
        "binnenplaats met politieauto's, poort aan de Hofstraat")
    bld("politiepost", "Politiepost Gordel", "buiten", "gordel", (250, -600, 20, 14), "kleine post, jaren 90")
    bld("parkeergarage", "Parkeergarage (5 lagen)", "hoofdgebouw", "oude_stad", (-880, -40, 45, 70),
        "in- en uitrit aan de Stadsweg")
    bld("tank_stad", "Tankstation (stad)", "speelbaar", "tuinstad", (900, 300, 40, 30), "aan de parallelweg")
    bld("tank_snelweg", "Tankstation (snelweg)", "speelbaar", "bedrijven", (860, -870, 60, 45),
        "bij de oprit, met vrachtwagenpomp")
    bld("autosloop", "Autosloop", "speelbaar", "bedrijven", (620, -860, 90, 70))
    bld("bouwmarkt", "Bouwmarkt", "speelbaar", "bedrijven", (820, -540, 70, 50))
    bld("warenhuis", "Warenhuis", "buiten", "stadshart", (-150, 600, 60, 40))
    bld("kleding", "Kledingwinkel", "winkel", "stadshart", (-60, 585, 14, 18))
    bld("telefoon", "Telefoonwinkel", "winkel", "stadshart", (-205, 515, 10, 16))
    bld("hotel", "Hotel", "buiten", "oude_stad", (-880, 330, 40, 30))
    bld("restaurant", "Restaurant met terras", "winkel", "oude_stad", (-790, 300, 16, 18))
    bld("gereedschap", "Gereedschapszaak", "winkel", "gordel", (-300, -660, 12, 16))
    bld("heler", "Pandjeshuis (de heler)", "winkel", "gordel", (180, -755, 10, 16))
    bld("kapper", "Kapper", "winkel", "gordel", (-120, -745, 8, 14))
    bld("snackbar", "Snackbar", "winkel", "gordel", (40, -665, 8, 14))
    bld("cafe_gordel", "Bruin cafe", "winkel", "gordel", (-430, -745, 9, 14))
    bld("kerk", "Kerk (herkenningspunt)", "buiten", "gordel", (-200, -860, 25, 55))
    bld("supermarkt", "Supermarkt", "winkel", "tuinstad", (780, 230, 30, 22))
    bld("school", "School", "buiten", "tuinstad", (640, 520, 50, 25))
    bld("theehuis", "Theehuis", "winkel", "park", sp.rect(-715.4, -566.6, 16, 12, -30.2),
        "aan de vijver: terras tot over de waterkant", free=True)
    bld("havenkantoor", "Havenkantoor", "buiten", "haven", (-300, 820, 30, 20))
    bld("jachthaven", "Jachthaven", "buiten", "haven", sp.rect(660, 950, 160, 40),
        "steigers in het bekken, sloepen en speedboten: van hier vaar je naar zee", free=True)
    bld("vuurtoren", "Vuurtoren", "buiten", "haven", Point(-300, 1555).buffer(7), "op de kop van de westpier", free=True)
    bld("supermarkt_nb", "Supermarkt nieuwbouw", "winkel", "nieuwbouw", (-1330, -470, 35, 25))
    marks = [("juwelier", "Juwelier (latere kraak)", (-150, 105)), ("cafe_wijk", "Bruin cafe", (60, -300))]
    tram = [("Lijn 1: Stadsplein - Munt - Gordel", LineString([(-855, 255), (-760, 300), (-500, 380), (-430, 400),
                                                              (60, 470), (105, 300), (108, -467), (115, -700), (-60, -700)])),
            ("Lijn 2: Munt - haven", LineString([(60, 470), (110, 580), (125, 980)]))]
    exits = [("Snelweg A (later de reis)", hw[-1], "zuidoost"), ("Polderweg N201", (-2400, -60), "west"),
             ("Dijkweg langs de Amstel", (720, -2300), "zuid"), ("Havenmond (per boot naar zee)", (-110, 1600), "noord")]

    # ---------------- the edges: what lies round the city
    rand = []
    def area(name, kind, poly):
        rand.append(dict(name=name, kind=kind, geom=poly.difference(all_water)))
    area("Volkstuinen", "volkstuin", sp.P((-1480, 260), (-1090, 240), (-1060, 640), (-1420, 700)))
    area("Sportpark (voetbal, tennis)", "sportpark", sp.P((-720, -1400), (-160, -1360), (-180, -1100), (-680, -1120)))
    area("Kassen", "kassen", sp.P((1180, -260), (1700, -230), (1680, 360), (1170, 330)))
    area("Transformatorstation", "trafo", sp.rect(1240, -500, 130, 90, 4))
    area("Zeedijk", "dijk", coast.buffer(28).difference(sea).union(coast.buffer(28).intersection(sea).difference(box(-800, 1000, 700, 1200))))
    area("Strandje", "strand", sp.P((-1900, 1150), (-1300, 1140), (-1300, 1200), (-1900, 1215)))
    area("Benzinestation A", "tankstation", sp.rect(2120, -1610, 90, 40, -24))
    for w0, w1 in (((-1110, -1000), (-1110, -260)), ((1060, -560), (1060, 520))):
        rand.append(dict(name="Geluidswal", kind="geluidswal", geom=LineString([w0, w1])))
    farms = [(1700, -900), (2300, -500), (-300, -1750), (-2000, -1100), (-2100, 500), (1400, 700), (2700, -1300)]
    for i, (x, y) in enumerate(farms):
        rand.append(dict(name=f"Boerderij {i + 1}", kind="boerderij", geom=sp.rect(x, y, 30, 18, rng.uniform(-15, 15))))
        a = rng.uniform(0, 3.14)
        rand.append(dict(name=f"Populierenrij {i + 1}", kind="bomenrij",
                         geom=LineString([(x - 160 * math.cos(a), y - 160 * math.sin(a)), (x + 160 * math.cos(a), y + 160 * math.sin(a))])))
    mills = [(1500, 1350), (1900, 1380), (2300, 1350), (2700, 1390), (3100, 1360), (2900, -400), (3100, -700)]
    for i, p in enumerate(mills):
        rand.append(dict(name=f"Windmolen {i + 1}", kind="windmolen", geom=Point(p)))
    rand.append(dict(name="Dorpje in de verte (kerktoren)", kind="dorp", geom=Point(3100, -1000).buffer(120)))
    rand.append(dict(name="Viaduct over de vaart", kind="viaduct", geom=Point(*LineString(hw).interpolate(0.42, normalized=True).coords[0]).buffer(30)))
    # polder ditches: long narrow parcels; the directions are the same old lines the Gordel streets follow
    built = unary_union([ring_poly.buffer(60), vinex_area.buffer(40), sea.buffer(60), D["haven"].buffer(40)] +
                        [r["geom"].buffer(15) for r in rand if r["kind"] in ("volkstuin", "sportpark", "kassen", "dorp")] +
                        [r["line"].buffer(14) for r in roads if r["kind"] in ("snelweg", "hoofdweg")] + [all_water.buffer(10)])
    ditches = []
    for (x0, y0, x1, y1), rot in (((-2400, -2300, -1000, 1150), 7), ((-1000, -2300, 1000, -1000), -5),
                                  ((1000, -2300, 3400, 1150), 13), ((-2400, -2300, 3400, -1800), -5)):
        sector = box(x0, y0, x1, y1).difference(built)
        c = ((x0 + x1) / 2, (y0 + y1) / 2)
        y = y0 - 2000
        while y < y1 + 2000:
            l = affinity.rotate(LineString([(x0 - 2000, y), (x1 + 2000, y)]), rot, origin=c)
            ditches += [s for s in parts(l.intersection(sector)) if s.length > 80]
            y += rng.uniform(70, 110)

    return dict(foot=foot, core=core, wijk_water=wijk_water, wijk_roads=wijk_roads, water=water, all_water=all_water,
                districts=D, roads=roads, squares=squares, parks=parks, blocks=blocks, buildings=B, marks=marks,
                tram=tram, exits=exits, ring_poly=ring_poly, ring_line=ring_line, town=town, sea=sea, coast=coast,
                piers=piers, rand=rand, ditches=ditches, interchanges=inter, houses=houses)


# ---------------------------------------------------------------- self-test
def check(c):
    errs, out = [], {}
    D, W = c["districts"], c["all_water"]
    road_buf = unary_union([r["line"].buffer(r["width"] / 2) for r in c["roads"]])
    for b in c["buildings"]:
        p = b["poly"]
        if p is None:
            errs.append(f"{b['id']} past nergens in {b['district']}")
            continue
        if b["free"]:
            continue
        if not D[b["district"]].buffer(1).contains(p):
            errs.append(f"{b['id']} ligt niet in {b['district']}")
        if p.intersects(W):
            errs.append(f"{b['id']} staat in het water")
        if p.intersection(road_buf).area > 1:
            errs.append(f"{b['id']} staat op een weg")
        if p.intersects(c["core"]):
            errs.append(f"{b['id']} raakt de bestaande Wijk")
    for b in c["blocks"]:
        if b["poly"].intersection(W).area > 1:
            errs.append(f"blok in {b['district']} overlapt water")
        if b["district"] != "haven" and b["district"] != "nieuwbouw" and b["poly"].intersects(c["ring_line"].buffer(20)):
            errs.append(f"blok in {b['district']} ligt op de ring")
    for d in D:
        if d != "park" and not any(b["district"] == d for b in c["blocks"]):
            errs.append(f"wijk {d} heeft geen blokken")
    fixed = [r for r in c["roads"] if r["kind"] in ("ring", "parallel", "snelweg", "woonerf") or r["line"].is_ring]
    main = [r for r in c["roads"] if r not in fixed]
    _, ends = sp.loose_ends(main, c["wijk_roads"] + [r["line"] for r in fixed],
                            c["foot"], water=c["all_water"], squares=[q for _, q in c["squares"]])
    for i, pt, _ in ends:
        errs.append(f"los straateinde bij ({pt.x:.0f}, {pt.y:.0f}) [{main[i]['name'] if i < len(main) else 'wijk/woonerf'}]")
    route = sp.drive_times(c)
    pts = {b["id"]: b["poly"].centroid.coords[0] for b in c["buildings"] if b["poly"] is not None}
    exit_at = {e[0]: e[1] for e in c["exits"]}
    trips = [("politie_hoofd", "museum"), ("politiepost", "museum")] + \
            [("museum", e[0]) for e in c["exits"] if not e[0].startswith("Havenmond")] + \
            [("museum", "jachthaven"), ("basis", "museum"), ("museum", "parkeergarage"), ("museum", "tank_snelweg"),
             ("museum", "supermarkt_nb")]
    for a, b in trips:
        if pts.get(a, exit_at.get(a)) is None or pts.get(b, exit_at.get(b)) is None:
            continue
        t, dist = route(pts.get(a, exit_at.get(a)), pts.get(b, exit_at.get(b)))
        if t is None:
            errs.append(f"geen route van {a} naar {b}")
        else:
            out[f"{a} -> {b}"] = dict(meter=round(dist), seconden=round(t))
    return errs, out


def to_json(c, errs, times):
    def ring(p):
        return [[round(x, 2), round(y, 2)] for x, y in p.exterior.coords]
    def flat(g):
        return [ring(p) for p in sp.polys(g)]
    def line(l):
        return [[round(x, 2), round(y, 2)] for x, y in l.coords]
    def geom(g):
        if isinstance(g, Point):
            return dict(point=[round(g.x, 1), round(g.y, 1)])
        if isinstance(g, LineString):
            return dict(line=line(g))
        return dict(poly=flat(g))
    return dict(
        name="havenstad", version=2, frame="zelfde lokale meters als grachtengordel_oost/scene.json",
        bounds=list(FRAME.bounds), ring=line(c["ring_line"]), coast=line(c["coast"]), sea=flat(c["sea"]),
        piers=flat(c["piers"]), districts=[dict(id=k, poly=flat(v)) for k, v in c["districts"].items()],
        water=[dict(name=n, poly=flat(p)) for n, p in c["water"]],
        roads=[dict(name=r["name"], kind=r["kind"], width=r["width"], bridge=r["bridge"], line=line(r["line"]))
               for r in c["roads"]],
        squares=[dict(name=n, poly=ring(p)) for n, p in c["squares"]],
        parks=[dict(name=n, poly=flat(p)) for n, p in c["parks"]],
        blocks=[dict(district=b["district"], type=b["type"], mix=b["mix"], floors=b["floors"], poly=ring(b["poly"]))
                for b in c["blocks"]],
        buildings=[dict(id=b["id"], name=b["name"], kind=b["kind"], district=b["district"], note=b["note"],
                        poly=ring(b["poly"])) for b in c["buildings"] if b["poly"] is not None],
        wijk_marks=[dict(id=i, name=n, at=list(p)) for i, n, p in c["marks"]],
        tram=[dict(name=n, line=line(l)) for n, l in c["tram"]],
        exits=[dict(name=n, at=list(p), dir=d) for n, p, d in c["exits"]],
        interchanges=[dict(name=n, at=[round(p[0], 1), round(p[1], 1)], road=r) for n, p, r in c["interchanges"]],
        rand=[dict(name=r["name"], kind=r["kind"], **geom(r["geom"])) for r in c["rand"]],
        ditches=[line(l) for l in c["ditches"]],
        checks=dict(errors=errs, drive_times=times))


# ---------------------------------------------------------------- maps
def draw(c, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon as MPoly, Patch
    from matplotlib.lines import Line2D
    BG = "#dfe8c6"
    def fill(ax, g, **kw):
        for p in sp.polys(g):
            ax.add_patch(MPoly(list(p.exterior.coords), closed=True, **kw))
            for h in p.interiors:
                ax.add_patch(MPoly(list(h.coords), closed=True, fc=kw.get("hole", BG), ec="none", zorder=kw.get("zorder", 1)))

    def base(ax, detail):
        ax.set_facecolor(BG)
        for l in c["ditches"]:
            ax.plot(*l.xy, color="#8fb4c9", lw=0.5 if detail else 0.35, zorder=1)
        fill(ax, c["sea"], fc="#7fb2d8", ec="none", zorder=1)
        fill(ax, c["town"].buffer(GREEN), fc="#e9e3d6", ec="none", zorder=1.1)
        fill(ax, c["districts"]["haven"], fc="#d6d0c6", ec="none", zorder=1.1)
        fill(ax, c["districts"]["nieuwbouw"], fc="#ebe1d2", ec="none", zorder=1.1)
        kc = {"volkstuin": "#a9c98a", "sportpark": "#8fc27a", "kassen": "#d8e6ea",
              "trafo": "#b0b0b0", "dijk": "#9cbf78", "strand": "#ecdcae", "tankstation": "#c9c3ba", "boerderij": "#a5714a",
              "dorp": "#cdb89c", "viaduct": "#888888"}
        for r in c["rand"]:
            g = r["geom"]
            if r["kind"] in kc:
                fill(ax, g, fc=kc[r["kind"]], ec="#6b6b6b" if r["kind"] in ("kassen", "boerderij") else "none",
                     lw=0.4, zorder=1.3)
            elif r["kind"] == "bomenrij":
                ax.plot(*g.xy, color="#3d6b2e", lw=2.2 if detail else 1.6, ls=(0, (1, 1.2)), zorder=1.4)
            elif r["kind"] == "geluidswal":
                ax.plot(*g.xy, color="#5d7a46", lw=3, zorder=2.5)
            elif r["kind"] == "windmolen":
                ax.plot(g.x, g.y, marker="1", ms=14, mew=2, color="#444", zorder=6)
        for n, p in c["parks"]:
            fill(ax, p, fc="#b7d3a0", ec="none", zorder=1.5)
        fill(ax, c["core"], fc="#e9ddc8", ec="#8a6b4a", lw=1.0, ls="--", zorder=1.6)
        scene = json.loads((sp.WIJK / "scene.json").read_text(encoding="utf-8"))
        for b in scene["buildings"]:
            for r in b["roof"][:1]:
                ax.add_patch(MPoly([q[:2] for q in r], closed=True, fc=TYPE_COL["grachtenpand"], ec="none", zorder=1.7))
        for b in c["blocks"]:
            fill(ax, b["poly"], fc=TYPE_COL[b["type"]], ec="#6e5e50", lw=0.25, zorder=2)
        for n, p in c["squares"]:
            fill(ax, p, fc="#ddd6c8", ec="#9a8f80", lw=0.5, zorder=2.1)
        fill(ax, c["all_water"], fc="#7fb2d8", ec="none", zorder=2.2)
        fill(ax, c["piers"], fc="#8b8b86", ec="#555", lw=0.5, zorder=2.3)
        for l in c["wijk_roads"]:
            ax.plot(*l.xy, color="#ffffff", lw=1.0 if detail else 0.5, solid_capstyle="round", zorder=3)
        W = {"ring": 5, "snelweg": 5.5, "hoofdweg": 2.6, "parallel": 2.2, "straat": 1.4, "kade": 1.3, "woonerf": 1.1}
        for r in c["roads"]:
            w = W[r["kind"]] * (1 if detail else 0.6)
            colr = {"ring": "#f2b705", "snelweg": "#e05a2a"}.get(r["kind"], "#fbf8f1")
            if r["kind"] in ("ring", "snelweg", "hoofdweg"):
                ax.plot(*r["line"].xy, color="#6d5f3c", lw=w + 1.3, zorder=3.4, solid_capstyle="round")
            ax.plot(*r["line"].xy, color=colr, lw=w, zorder=3.5, solid_capstyle="round")
        for n, l in c["tram"]:
            ax.plot(*l.xy, color="#c0392b", lw=1.1, ls=(0, (4, 2)), zorder=4)
        for n, (x, y), r in c["interchanges"]:
            ax.plot(x, y, "o", ms=9 if detail else 6, mfc="white", mec="#333", mew=1.4, zorder=5)
            if detail or n.startswith("Knoop"):
                ax.text(x + 18, y + 18, n, fontsize=8 if detail else 9, weight="bold", zorder=9, color="#333",
                        bbox=dict(fc="white", ec="none", alpha=0.7, pad=1))

    # ---- 1: the whole region
    fig, ax = plt.subplots(figsize=(16, 12.5))
    base(ax, False)
    for b in c["buildings"]:
        if b["id"] == "vuurtoren" and b["poly"] is not None:
            ax.plot(*b["poly"].centroid.coords[0], marker="^", ms=11, color="#c33", mec="k", zorder=7)
    L = {"ZEE": (300, 1800, 26, "#124"), "Haven": (-700, 880, 12, "#222"), "havenmond": (-110, 1640, 10, "#124"),
         "vuurtoren": (-420, 1600, 9, "#c33"), "Stad binnen de ring": (-300, -150, 13, "#222"),
         "Nieuwbouwwijk\n(1995-2010)": (-1440, -720, 11, "#222"), "Volkstuinen": (-1270, 470, 9, "#244"),
         "Sportpark": (-440, -1250, 9, "#244"), "Kassen": (1430, 50, 9, "#244"),
         "Trafo": (1240, -580, 8, "#244"), "Snelweg A\nnaar de volgende stad": (2650, -1700, 11, "#a33"),
         "Benzinestation": (2150, -1500, 8, "#244"),
         "viaduct over de vaart": (1700, -1350, 8, "#244"), "Polderweg N201": (-2000, -20, 10, "#333"),
         "Dijkweg langs\nde Amstel": (900, -2000, 9, "#333"), "Zeedijk met fietspad": (-1900, 1060, 9, "#244"),
         "strand": (-1600, 1230, 8, "#244"), "windmolens": (2300, 1500, 10, "#244"), "dorpje": (3100, -1180, 9, "#244"),
         "polder met sloten, boerderijen\nen populierenrijen": (-1700, -1700, 10, "#244"), "Ringweg 2x2": (1130, 300, 10, "#7a5a00")}
    for t, (x, y, s, col) in L.items():
        ax.text(x, y, t, ha="center", va="center", fontsize=s, color=col, weight="bold", zorder=10,
                bbox=dict(fc="white", ec="none", alpha=0.65, pad=1.5))
    for n, (x, y), d in c["exits"]:
        dx, dy = {"zuidoost": (0.95, -0.3), "west": (-1, 0), "zuid": (0, -1), "noord": (0, 1)}[d]
        ax.annotate("", xy=(x, y), xytext=(x - dx * 160, y - dy * 160), zorder=8,
                    arrowprops=dict(arrowstyle="-|>", lw=2.4, color="#c0392b"))
    ax.plot([2700, 3200], [-2230, -2230], color="black", lw=3)
    ax.text(2950, -2190, "500 m", ha="center", fontsize=10)
    ax.set_xlim(*FRAME.bounds[0::2]); ax.set_ylim(*FRAME.bounds[1::2])
    ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
    ax.set_title("Havenstad v2, de hele kaart (5,8 x 4,3 km, noorden boven): stad - ring - haven - zee",
                 fontsize=16, weight="bold")
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path.with_name(path.stem + "_overzicht.png"), dpi=100, bbox_inches="tight")
    plt.close(fig)

    # ---- 2: the city with its streets and house types
    fig, ax = plt.subplots(figsize=(19, 15))
    fig.subplots_adjust(right=0.74)
    base(ax, True)
    key_col = {"hoofdgebouw": "#7b2d8b", "rijtjeshuis": "#7b2d8b", "speelbaar": "#1f5fa8", "winkel": "#1f8a5a",
               "buiten": "#444444"}
    legend = []
    for i, b in enumerate([b for b in c["buildings"] if b["poly"] is not None], 1):
        fill(ax, b["poly"], fc=key_col[b["kind"]], ec="black", lw=0.6, zorder=6)
        x, y = b["poly"].centroid.coords[0]
        ax.text(x + 12, y + 10, str(i), fontsize=8, fontweight="bold", zorder=7, clip_on=True,
                bbox=dict(boxstyle="round,pad=0.15", fc="white", ec=key_col[b["kind"]], lw=0.8))
        legend.append(f"{i:>2} {b['name']}")
    L2 = {"Oude stad": (-905, 520), "Stadshart": (250, 590), "Grachten-west\n(museum)": (-690, -250),
          "De Wijk (blijft)": (-160, -120), "De Gordel (19e eeuw)": (-150, -940), "Tuinstad\n(jaren 30)": (930, -200),
          "Bedrijven": (760, -420), "Stadspark": (-900, -900), "Haven": (-820, 760), "Nieuwbouwwijk": (-1450, -330),
          "Voorhaven": (-500, 1100), "Amstel": (575, -1150)}
    for t, (x, y) in L2.items():
        ax.text(x, y, t, ha="center", va="center", fontsize=12, weight="bold", color="#222", zorder=10,
                bbox=dict(fc="white", ec="none", alpha=0.7, pad=1.5))
    types_used = sorted({b["type"] for b in c["blocks"]} | {"grachtenpand"}, key=list(TYPE_COL).index)
    h1 = [Patch(fc=TYPE_COL[t], ec="#6e5e50", label=TYPE_NL[t]) for t in types_used]
    h1 += [Patch(fc="#b7d3a0", label="park, groenstrook, hofje"), Patch(fc="#7fb2d8", label="water"),
           Line2D([], [], color="#f2b705", lw=5, label="ringweg 2x2"), Line2D([], [], color="#fbf8f1", lw=2.6,
           label="hoofdweg / parallelweg", path_effects=None), Line2D([], [], color="#e05a2a", lw=5, label="Snelweg A"),
           Line2D([], [], color="#c0392b", lw=1.2, ls="--", label="tram"),
           Line2D([], [], marker="o", ls="", mfc="white", mec="#333", ms=9, label="afrit / knooppunt"),
           Line2D([], [], color="#5d7a46", lw=3, label="geluidswal")]
    leg = ax.legend(handles=h1, loc="upper left", bbox_to_anchor=(1.01, 1.0), fontsize=10, title="Huistypes en wegen",
                    title_fontsize=11, frameon=False)
    ax.add_artist(leg)
    fig.text(0.755, 0.52, "Gebouwen\n" + "\n".join(legend), fontsize=9, va="top", family="monospace")
    ax.plot([700, 900], [-1560, -1560], color="black", lw=3)
    ax.text(800, -1530, "200 m", ha="center", fontsize=10)
    ax.set_xlim(-1850, 1150); ax.set_ylim(-1600, 1250)
    ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
    ax.set_title("Havenstad v2, de stad: Nederlandse stratenpatronen en huistypes (noorden boven)", fontsize=16,
                 weight="bold")
    fig.savefig(path.with_name(path.stem + "_stad.png"), dpi=100, bbox_inches="tight")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--png", default=str(ROOT / "media" / "stad" / "stadsplan2.png"))
    a = ap.parse_args()
    c = build()
    errs, times = check(c)
    OUT.write_text(json.dumps(to_json(c, errs, times), ensure_ascii=False), encoding="utf-8")
    draw(c, pathlib.Path(a.png))
    by = {}
    for b in c["blocks"]:
        by[b["type"]] = by.get(b["type"], 0) + 1
    print(f"{len(c['blocks'])} blokken, {len(c['roads'])} wegen, {len(c['buildings'])} sleutelgebouwen")
    print("  types:", by)
    for k, v in times.items():
        print(f"  {k}: {v['meter']} m, {v['seconden']} s")
    for e in errs:
        print("FOUT:", e)


if __name__ == "__main__":
    main()
