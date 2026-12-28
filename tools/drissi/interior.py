"""Interior built from real parts: seats with bolsters and stitching, dash, dials with needles, console, door cards.
Material slots: leer (main hide), leer2 (second hide), naad (stitching), dash, carbon, metaal, chroom, scherm*, zwart, stof."""
from parts import *


def seat(kind="sport", main="leer", side="leer2", stitch="naad", shell="carbon"):
    """Origin on the floor under the hip point; faces +x. kind: sport, race (thin shell, harness holes), comfort."""
    race, comf = kind == "race", kind == "comfort"
    #            x     z    half width  bolster thick   (centre line of the padding, front of the cushion -> headrest)
    K = np.array([(.36, .155, .215, .010, .050), (.33, .195, .235, .030, .085), (.20, .195, .250, .055, .100), (.02, .165, .250, .060, .100),
                  (-.11, .150, .245, .055, .100), (-.185, .205, .240, .060, .100), (-.225, .32, .240, .085, .095), (-.27, .47, .245, .085, .085),
                  (-.325, .62, .225, .055, .075), (-.36, .715, .150, .020, .060), (-.385, .79, .120, .012, .075), (-.41, .87, .115, .012, .070), (-.425, .925, .085, .0, .045)])
    if comf:
        K[:, 3] *= .55; K[:, 4] *= 1.15
    if race:
        K[:, 3] *= 1.25; K[:, 4] *= .55; K[9, 2], K[10, 2] = .19, .16
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(K[:, :2], axis=0), axis=1))]
    s = np.linspace(0, t[-1], 104)
    from scipy.interpolate import PchipInterpolator as pc
    C = pc(t, K)(s)
    T = np.gradient(C[:, :2], axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    nrm = np.c_[T[:, 1], -T[:, 0]]                                  # towards the person
    u = np.linspace(-1, 1, 33)
    G = np.zeros((len(s), 33 + 13, 3))
    for i, (x, z, w, b, th) in enumerate(C):
        a = np.clip((np.abs(u) - .52) / .34, 0, 1)
        h = b * (a * a * (3 - 2 * a)) - .5 * b * np.clip((np.abs(u) - .88) / .12, 0, 1) ** 2
        if not race and .10 < s[i] / t[-1] < .74:                   # stitched ribs across the middle
            h = h - .007 * np.abs(np.cos(np.pi * s[i] / .062)) ** 10 * (np.abs(u) < .55)
        h = h - .006 * np.exp(-((np.abs(u) - .56) / .035) ** 2)     # seam
        e = np.linspace(0, np.pi, 15)[1:-1]
        ys = np.r_[u * w, w * np.cos(e) * 1.0]
        hs = np.r_[h, -th * np.sin(e) ** .6]
        G[i] = np.c_[x + nrm[i, 0] * hs, ys, z + nrm[i, 1] * hs]
    m = grid(G, main, close=True)
    if (m.N[: 33] * [0, 0, 1]).sum() < 0 and False:
        pass
    c = np.repeat(np.c_[C[:, 0], 0 * s, C[:, 1]] - .03 * np.c_[nrm[:, 0], 0 * s, nrm[:, 1]], G.shape[1] + 1, 0)
    if (m.N * (m.V - c)).sum() < 0:
        m.N, m.F = -m.N, m.F[:, ::-1]
    n = G.shape[1]
    col = np.tile(np.arange(n), len(s) - 1)
    uu = np.r_[np.abs((u[:-1] + u[1:]) / 2), np.full(n - 32, 2)]
    k = np.where(uu[col] < .56, main, np.where(uu[col] < 1.5, side, shell)).astype(object)
    m.M = np.r_[k, k]
    o = [m, cap(G[0], (1, 0, 0), side), cap(G[-1], (0, 0, 1), side)]
    for sg in (-1, 1):                                              # stitching next to the seam
        j = 16 + int(round(sg * .60 * 16))
        p = G[4:-6, j] + np.c_[nrm[4:-6, 0], 0 * s[4:-6], nrm[4:-6, 1]] * .0015
        o.append(tube(p, RECT(.003, .002), stitch, up=(0, 1, 0)))
    if race:
        for y in (-.075, .075):
            o += [move(auto(box((0, 0, 0), (.09, .06, .012), "zwart")), rot("y", 100), (-.300, y, .67))]
        for y in (-.09, .09):                                       # red harness
            p = curve([(-.36, y * 1.0, .70), (-.265, y, .60), (-.185, y, .42), (-.12, y * .6, .27), (-.06, y * .25, .235)], 30)
            o.append(auto(tube(p, RECT(.055, .004), "riem", up=(1, 0, .2))))
        o.append(move(auto(lathe([(0, .012), (.03, .012), (.034, .0), (0, 0)], "metaal", 24, axis="z")), t=(-.055, 0, .235)))
    o += [auto(box((.05, y, .06), (.50, .035, .03), "zwart")) for y in (-.17, .17)]
    o.append(auto(box((.05, .262, .13), (.30, .02, .055), side)))
    return join(*o)


def dial(r, face="wijzerplaat", mark="wijzer", ring="chroom", needle="naald", sweep=(225, -45), at=.62, n=9):
    """Round gauge facing +z, drawn with real ticks and a needle."""
    o = [auto(lathe([(r * 1.0, -.03), (r * 1.10, .0), (r * 1.10, .008), (r * 1.03, .011), (r * .97, .006), (r * .95, .0)], ring, 40, axis="z")),
         auto(lathe([(0, .0), (r * .97, .0), (r * .97, -.002)], face, 40, axis="z"))]
    for i in range((n - 1) * 5 + 1):
        a = sweep[0] + (sweep[1] - sweep[0]) * i / ((n - 1) * 5)
        big = i % 5 == 0
        L = r * (.17 if big else .08)
        red = i > (n - 1) * 5 * .82
        o.append(move(box((r * .88 - L / 2, 0, .0012), (L, r * (.035 if big else .015), .0008), "scherm_rood" if red else mark), rot("z", a)))
    a = sweep[0] + (sweep[1] - sweep[0]) * at
    o.append(move(box((r * .33, 0, .004), (r * .95, r * .035, .0015), needle), rot("z", a)))
    o.append(auto(lathe([(0, .007), (r * .09, .007), (r * .11, .001)], "zwart", 20, axis="z")))
    return join(*o)


def screen(w, h, col="scherm_wit", kind="map", frame="zwart"):
    """Display facing +z, x to the right, y up: black glass with lit elements."""
    o = [auto(box((0, 0, -.005), (w, h, .010), frame, bev=.004)), box((0, 0, .0006), (w * .96, h * .93, .0008), "schermglas")]
    q = lambda x, y, a, b, m: o.append(box((x * w, y * h, .0014), (a * w, b * h, .0006), m, bev=.0001))
    if kind == "apps":
        cs = ["scherm_groen", "scherm_blauw", "scherm_wit", "scherm_rood", "scherm_blauw", "scherm_wit", "scherm_groen", "scherm_accent"]
        for i in range(8):
            q(-.24 + .20 * (i % 4), .2 - .38 * (i // 4), .125, .24, cs[i])
        q(-.43, 0, .015, .7, "scherm_wit")
    elif kind == "gauge":
        for x in (-.27, .27):
            for i in range(24):
                a = np.radians(220 - i * 260 / 23)
                r = min(h * .36, w * .17)
                o.append(move(box((r, 0, 0), (r * .18, r * .05, .0006), col if i < 17 else "scherm_rood"), rot("z", np.degrees(a)), (x * w, 0, .0014)))
            q(x, 0, .07, .13, "scherm_wit")
        q(0, .22, .10, .12, col); q(0, 0, .13, .04, "scherm_wit"); q(0, -.12, .10, .03, "scherm_wit"); q(0, -.25, .13, .03, col)
    else:
        q(-.30, .28, .25, .05, "scherm_wit"); q(-.32, .14, .20, .03, col); q(-.34, .04, .16, .03, col)
        for i, (x, y, a) in enumerate(((.16, .05, 20), (.10, -.12, -35), (.28, -.05, 65), (.2, .2, -10))):
            o.append(move(box((0, 0, 0), (w * .34, h * .022, .0006), col if i else "scherm_accent"), rot("z", a), (x * w, y * h, .0014)))
        for i in range(5):
            q(-.36 + .18 * i, -.36, .11, .09, col if i % 2 else "scherm_wit")
    return join(*o)


FACE = lambda tilt: rot("y", -90 + tilt) @ rot("z", -90)      # +z face -> looks to the rear (-x), y up stays up; tilt leans it back


def steering(style="round", r=.172, grip="leer2", spoke_="metaal", mark="DW", accent="naad"):
    """Facing the driver: built in the y-z plane, looking at -x."""
    a = np.linspace(0, 2 * np.pi, 72, endpoint=False)
    y, z = r * np.cos(a), r * np.sin(a)
    if style in ("flat", "yoke"):
        z = np.maximum(z, -r * .80) + .05 * r * np.minimum(0, z + r * .8) / r
        y = y * (1 - .04 * (np.abs(np.sin(a)) > .8))
    if style == "yoke":
        z = np.minimum(z, r * .62)
    k = 1 + .14 * (np.abs(np.sin(a)) < .45)
    o = [tube(np.c_[0 * a, y, z], [(.0145 * np.cos(q), .0165 * np.sin(q)) for q in np.linspace(0, 2 * np.pi, 14, endpoint=False)], grip, scale=k, up=(1, 0, 0), closed=True)]
    if style != "yoke":
        o.append(auto(box((0, 0, r + .0005), (.034, .022, .034), accent, bev=.006)))       # marker on top
    hub = lathe([(0, .030), (.045, .029), (.060, .022), (.066, .010), (.064, -.02), (0, -.03)], grip, 40, axis="z")
    o.append(move(auto(hub), rot("y", -90), (-.004, 0, 0)))
    for d in (0, 180, 270) if style != "round" else (15, 165, 270):
        p = [((.012 - .012 * (i / 5)), q * np.cos(np.radians(d)), q * np.sin(np.radians(d))) for i, q in enumerate(np.linspace(.05, r * (.80 if d == 270 and style != "round" else .97), 6))]
        o.append(auto(tube(p, RECT(.036, .012), spoke_, scale=np.linspace(1.2, .75, 6), up=(1, 0, 0))))
        if d != 270 and style != "round":
            for q in (-1, 1):
                o.append(auto(box((-.004, np.cos(np.radians(d)) * .092, q * .011), (.012, .034, .013), "zwart", bev=.003)))
    for sg in (-1, 1):
        o.append(auto(box((.035, sg * r * .74, .03), (.006, .04, .10), spoke_, rot("x", sg * -8))))
    o.append(move(badge((0, 0, 0), mark, .018, "chroom", rot("z", 180)), t=(-.036, 0, 0)))
    o.append(auto(tube([(.02, 0, 0), (.26, 0, -.02)], [(.035 * np.cos(q), .035 * np.sin(q)) for q in np.linspace(0, 2 * np.pi, 20, endpoint=False)], "zwart", up=(0, 1, 0))))
    return join(*o)


def gate(ball="chroom"):
    """Open metal shift gate with a lever, on a surface facing +z, driving direction +x."""
    o = [auto(box((0, 0, 0), (.115, .085, .008), "metaal", bev=.002))]
    for y in (-.024, 0, .024):
        o.append(box((0, y, .0043), (.078, .0085, .0008), "zwart", bev=.0001))
    o.append(box((0, 0, .0043), (.0085, .056, .0008), "zwart", bev=.0001))
    for x in (-.05, .05):
        for y in (-.036, .036):
            o.append(auto(lathe([(0, .007), (.004, .006), (.005, .004)], "chroom", 10, (x, y, 0), "z")))
    o.append(auto(tube([(0, 0, 0), (-.012, .002, .085)], [(.0055 * np.cos(q), .0055 * np.sin(q)) for q in np.linspace(0, 6.28, 12, endpoint=False)], "chroom", up=(1, 0, 0))))
    th = np.linspace(0, np.pi, 14)
    o.append(lathe(np.c_[.0215 * np.sin(th), .0215 * np.cos(th)], ball, 24, (-.014, .002, .103), "z"))
    return join(*o)


def knob(r, h, col="metaal", ring=None):
    a = 2 * np.pi / 48
    o = [auto(lathe([(0, h), (r * .82, h), (r * .92, h * .9), (r, h * .7), (r, 0)], col, 48, axis="z"))]
    for i in range(24):
        o.append(move(box((r, 0, h * .4), (.0015, r * .10, h * .6), "zwart", bev=.0002), rot("z", i * 15)))
    if ring:
        o.append(auto(lathe([(r * 1.10, .0), (r * 1.10, .003), (r * 1.02, .003)], ring, 40, axis="z")))
    return join(*o)


def vent(w=.13, h=.045, frame="metaal"):
    """Air vent facing +z."""
    o = [box((0, 0, -.012), (w, h, .004), "zwart")]
    o += [auto(box((0, s * h / 2, 0), (w + .006, .005, .016), frame)) for s in (-1, 1)] + [auto(box((s * w / 2, 0, 0), (.005, h, .016), frame)) for s in (-1, 1)]
    o += [auto(box((0, y * h, -.004), (w, .0025, .012), "zwart")) for y in (-.25, 0, .25)] + [auto(box((x * w, 0, -.007), (.002, h, .008), "zwart")) for x in (-.3, -.1, .1, .3)]
    return join(*o)


def dash(xf, zt, w, hump_y, hump=.05, top="dash", mid="carbon", low="leer", depth=.55, sweep=.10, hump_w=.19, drop=.0):
    """Dashboard across the car: xf = x of the face (looks to -x), zt = height of the top."""
    ys = np.linspace(-w, w, 81)
    pr = [(depth, -.05, top), (.20, -.006, top), (.05, .0, top), (.005, -.010, top), (-.010, -.030, top), (.002, -.055, top), (.022, -.070, mid), (.030, -.115, mid),
          (.018, -.128, low), (-.018, -.150, low), (-.022, -.200, low), (.02, -.255, low), (.12, -.30, "zwart"), (depth, -.32, "zwart")]
    G = np.zeros((len(ys), len(pr), 3))
    for i, y in enumerate(ys):
        b = np.exp(-abs((y - hump_y) / hump_w) ** 3)
        back = sweep * (y / w) ** 2
        for j, (x, z, _) in enumerate(pr):
            up = hump * b * (1 if 1 <= j <= 4 else .5 if j == 5 else 0) - drop * (1 - b) * (j < 6)
            fw = -.045 * b * (1 if 2 <= j <= 5 else 0)
            G[i, j] = (xf + x + (fw - back) * (j not in (0, 13)), y, zt + z + up)
    m = grid(G, top)
    n = len(pr) - 1
    k = np.array([p[2] for p in pr[1:]], dtype=object)[np.tile(np.arange(n), len(ys) - 1)]
    m.M = np.r_[k, k]
    if (m.N * [0, 0, 1])[::14].sum() < 0:
        m.N, m.F = -m.N, m.F[:, ::-1]
    return auto(m, 50)


def console(x0, z0, x1, z1, w0, w1, top="carbon", side="leer", floor=.12):
    """Tunnel from the dash (x0) to between the seats (x1): lit top plate, padded flanks."""
    n = 24
    x = np.linspace(x0, x1, n)
    s = (x0 - x) / (x0 - x1)
    z = z0 + (z1 - z0) * (3 * s ** 2 - 2 * s ** 3)
    w = w0 + (w1 - w0) * s
    pr = [(1.0, None), (1.0, -.05), (.97, -.018), (.88, -.002), (.80, .0), (.78, -.006), (-.78, -.006), (-.80, .0), (-.88, -.002), (-.97, -.018), (-1.0, -.05), (-1.0, None)]
    G = np.array([[(x[i], a * w[i] * (1.12 if b is None else 1), floor if b is None else z[i] + b) for a, b in pr] for i in range(n)])
    m = grid(G, side)
    k = np.array([side] * 5 + [top] + [side] * 5, dtype=object)[np.tile(np.arange(11), n - 1)]
    m.M = np.r_[k, k]
    if m.N[6::12, 2].sum() < 0:
        m.N, m.F = -m.N, m.F[:, ::-1]
    c = cap(G[-1], (-1, 0, 0), side)
    f = lambda xx: np.interp(-xx, -x, z) - .004
    return join(auto(m, 40), c), f, np.degrees(np.arctan2(z0 - z1, x0 - x1))


def door_card(xr, xf, zb, zt, y0, y1, top="dash", mid="leer", low="leer2", trim="metaal", glow=None, stitch="naad", cloth=None):
    """Left door panel (inside surface looks to -y): xr..xf, bottom zb, belt zt(x)."""
    X, Z = np.linspace(xr, xf, 48), np.linspace(0, 1, 40)
    G = np.zeros((48, 40, 3))
    f = zt if callable(zt) else (lambda x: zt)
    for i, x in enumerate(X):
        u = (x - xr) / (xf - xr)
        H = f(x) - zb
        z = zb + Z * H
        arm = .060 * np.exp(-((Z - (.60 + .10 * u)) / .07) ** 2) * np.clip((u - .02) * 9, 0, 1) * np.clip((.92 - u) * 5, 0, 1)
        dish = -.022 * np.exp(-((Z - (.36 + .06 * u)) / .13) ** 2)
        y = y0 + (y1 - y0) * Z - arm - dish - .02 * np.clip((Z - .9) / .1, 0, 1)
        G[i] = np.c_[np.full(40, x), y, z]
    m = grid(G, mid)
    if m.N[:, 1].sum() > 0:
        m.N, m.F = -m.N, m.F[:, ::-1]
    qu = lambda V: ((V[:, 2] - zb) / (np.array([f(x) for x in V[:, 0]]) - zb), (V[:, 0] - xr) / (xf - xr))
    m.M[:] = cloth or mid                                           # cut along the trim lines: straight material borders
    k = m.inside(lambda V: (lambda q, u: .7253 + .0778 * u - q)(*qu(V))); m.M[k] = top
    k = m.inside(lambda V: (lambda q, u: q - .2873 - .0455 * u)(*qu(V))); m.M[k] = low
    from scipy.interpolate import RegularGridInterpolator as RG
    gi = RG((np.linspace(0, 1, 48), np.linspace(0, 1, 40)), G)
    at = lambda uu, qq, off=0.0: gi((uu, qq)) - [0, off, 0]
    line = lambda a, b, qa, qb, off: [at(a + (b - a) * t, qa + (qb - qa) * t, off) for t in np.linspace(0, 1, 9)]
    o = [m, strip(line(.06, .96, .73, .80, .004), .010, .008, glow or trim), strip(line(.06, .94, .29, .33, .002), .003, .003, stitch)]
    p = line(.42, .66, .70, .72, .030)
    p[0] = p[0] + [0, .03, 0]; p[-1] = p[-1] + [0, .03, 0]
    o.append(strip(p, .016, .016, trim))
    g = at(.80, .40, .004)
    o.append(move(auto(lathe([(0, .003), (.075, .003), (.082, .006), (.088, .0)], "zwart", 40)), rot("x", 180), g))
    return join(*o)


def mirror_in(at):
    return join(move(auto(box((0, 0, 0), (.02, .20, .055), "zwart", bev=.008)), rot("y", -12), at), move(box((-.0115, 0, 0), (.001, .19, .046), "spiegel", bev=.0002), rot("y", -12), at),
                auto(tube([np.add(at, (.005, 0, .02)), np.add(at, (.07, 0, .06))], RECT(.018, .012), "zwart", up=(0, 1, 0))))


def pedals(x, y, z):
    o = []
    for dy, h, w in ((.10, .07, .05), (0, .07, .055), (-.09, .13, .045)):
        o.append(move(auto(box((0, 0, 0), (.008, w, h), "metaal")), rot("y", 25), (x, y + dy, z + .10)))
        o.append(auto(tube([(x + .005, y + dy, z + .10), (x + .10, y + dy, z + .28)], RECT(.012, .012), "zwart", up=(0, 1, 0))))
        for q in (-.3, 0, .3):
            o.append(move(box((-.0048, 0, q * h), (.002, w * .8, .006), "zwart"), rot("y", 25), (x, y + dy, z + .10)))
    return join(*o)


def tub(xb, xf, z, half, zside=.62, carpet="tapijt", bulk=.86, roofz=1.06, w1=.72, w2=.45, front_z=.74):
    """Closed cockpit: carpet, foot-well sides, front wall and rear bulkhead, so no daylight comes in from below."""
    o = [move(plate([(xf, half * .85), (xb, half), (xb, -half), (xf, -half * .85)], .012, carpet), t=(0, 0, z)),
         both(auto(tube([(xb, half, 0), (xf * .5 + xb * .5, half, 0), (xf, half * .85, 0)], [(.006, z), (-.006, z), (-.006, zside), (.006, zside)], carpet))),
         move(plate([(-half, z), (half, z), (half, front_z), (-half, front_z)], .02, "zwart", "x"), t=(xf, 0, 0)),
         move(plate([(-half, z), (half, z), (w1, bulk), (w2, roofz), (-w2, roofz), (-w1, bulk)], .02, "hemel", "x"), t=(xb, 0, 0))]
    return join(*o)
