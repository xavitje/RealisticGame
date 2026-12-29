"""Wheels, mirrors, aero parts and lamps shared by the Drissi Works cars. Left side is +Y."""
from surf import *


def box(c, s, mat, R=None, bev=.0):
    """Box with bevelled edges along its length (x)."""
    hx, hy, hz = np.asarray(s, float) / 2
    b = min(bev or min(hy, hz) * .25, hy * .95, hz * .95)
    pr = [(hy, hz - b), (hy - b, hz), (-hy + b, hz), (-hy, hz - b), (-hy, -hz + b), (-hy + b, -hz), (hy - b, -hz), (hy, -hz + b)]
    m = flat(tube([(-hx, 0, 0), (hx, 0, 0)], pr, mat))
    return move(m, R, c)


def picture(w, h, name, c=(0, 0, 0)):
    """Image slot ui_<name> on a quad facing +z, x to the right, y up. Never mirror it: the corners carry the image."""
    V = np.array([(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)], float) + np.asarray(c, float)
    return Mesh(V, np.tile([0, 0, 1.], (4, 1)), np.array([(0, 1, 2), (0, 2, 3)]), np.array(["ui_" + name] * 2, dtype=object))


def flat(m):
    """Hard edges: own corners and face normals per triangle."""
    V = m.V[m.F]
    n = np.cross(V[:, 1] - V[:, 0], V[:, 2] - V[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-15
    return Mesh(V.reshape(-1, 3), np.repeat(n, 3, 0), np.arange(len(V) * 3).reshape(-1, 3), m.M.copy())


def auto(m, deg=35):
    """Smooth normals, except over edges sharper than deg."""
    f = flat(m)
    _, inv = np.unique(np.round(f.V, 5), axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    w = np.repeat(area(m), 3)
    order = np.argsort(inv)
    N, out, cosd = f.N, f.N.copy(), np.cos(np.radians(deg))
    st = np.r_[0, np.flatnonzero(np.diff(inv[order])) + 1, len(order)]
    for a, b in zip(st[:-1], st[1:]):
        i = order[a:b]
        s = (N[i] @ N[i].T) > cosd
        out[i] = (s * w[i]) @ N[i]
    f.N = out / (np.linalg.norm(out, axis=1, keepdims=True) + 1e-15)
    return f


def plate(poly, t, mat, axis="z"):
    """Flat outline with thickness t (centred), hard edges."""
    P = np.asarray(poly, float)
    lo, hi = np.c_[P, np.full(len(P), -t / 2)], np.c_[P, np.full(len(P), t / 2)]
    from mathutils.geometry import tessellate_polygon
    T = np.array([list(x) for x in tessellate_polygon([[tuple(p) + (0,) for p in P]])])
    A = P[T]
    e, g = A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]
    if (e[:, 0] * g[:, 1] - e[:, 1] * g[:, 0]).sum() < 0:
        T = T[:, ::-1]
    n = len(P)
    i = np.arange(n); j = (i + 1) % n
    ccw = (P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1]).sum() > 0
    W = np.r_[np.c_[i, j, j + n], np.c_[i, j + n, i + n]]
    F = np.r_[T[:, ::-1], T + n, W if ccw else W[:, ::-1]]
    V = np.r_[lo, hi]
    m = Mesh(V, V * 0, F, np.array([mat] * len(F), dtype=object))
    R = {"z": np.eye(3), "y": np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]]), "x": np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0]])}[axis]
    m.V = m.V @ R.T
    return flat(m)


RECT = lambda w, h, b=.25: rounded([(w / 2, h / 2), (-w / 2, h / 2), (-w / 2, -h / 2), (w / 2, -h / 2)], min(w, h) * b, 3)


def spoke(path, w, h, mat, scale=None):
    """Bar along a path in the wheel plane; w wide in the plane, h deep."""
    return tube(path, RECT(w, h), mat, scale=scale, up=(0, 1, 0))


def wheel(R=.362, W=.27, rim=.262, style="twin", n=5, col="velg", lip="velg", accent=None, disc_=True, dish=.035):
    """One wheel, hub in the origin, outside on +Y. Tyre with tread grooves, hollow rim, spokes, nuts, brake disc."""
    h, o = W / 2, []
    tread = []
    for g in np.linspace(-.62, .62, 4) * h:
        tread += [(R, g - .008), (R - .007, g - .006), (R - .007, g + .006), (R, g + .008)]
    mid = (R + rim) / 2
    side = [(rim - .004, -h * .80), (rim + .004, -h * .90), (rim + .009, -h * .955), (rim + .013, -h * .930), (rim + .017, -h * .965), (mid - .004, -h * 1.0), (mid + .006, -h * 1.0), (mid + .014, -h * .985), (mid + .0155, -h * .970), (mid + .017, -h * .980), (R - .022, -h * .95), (R - .006, -h * .84)]
    o.append(auto(lathe(side + tread + [(r, -y) for r, y in side[::-1]], "rubber", 96), 30))
    o.append(move(picture(2 * R, 2 * R, "band"), rot("x", -90) @ rot("z", 180), (0, h * 1.0 + .0008, 0)))
    for i in range(72):                                             # sipes across the shoulders
        for s in (-1, 1):
            o.append(move(box((0, s * h * .74, R - .0012), (.0028, h * .20, .0040), "zwart", bev=.0003), rot("z", 0) if False else rot("y", 5 * i + (2.5 if s > 0 else 0))))
    y0 = h * .82
    o.append(auto(lathe([(rim - .012, -y0), (rim + .004, -y0), (rim + .004, y0 + .004), (rim - .006, y0 + .008), (rim - .014, y0), (rim - .020, y0 - .03),
                    (rim - .034, y0 - .06), (rim - .034, -y0 + .02), (rim - .012, -y0)], lip, 96), 40))
    if accent:
        o.append(auto(lathe([(rim + .002, y0 + .006), (rim + .001, y0 + .011), (rim - .006, y0 + .011), (rim - .008, y0 + .006)], accent, 96)))
    yo = y0 - .012                                          # outer face of the spokes at the rim
    ri = rim - .018

    def P(r, a, dy=0.0):
        k = 1 - (r / ri)
        return (r * np.cos(a), yo - dish * np.sin(np.pi * min(1, k * 1.15) / 2) ** 1.5 + dy, r * np.sin(a))
    S, st = [], np.linspace(.045, ri, 10)
    if style == "twin":                                     # n pairs of straight spokes
        for i in range(n):
            a = 2 * np.pi * i / n + np.pi / 2
            for s in (-1, 1):
                pth = [P(r, a + s * (np.pi / n) * (.10 + .15 * (r / ri))) for r in st]
                S.append(spoke(pth, .030, .034, col, np.linspace(1.15, .9, 10)))
            S.append(spoke([P(r, a, -.012) for r in np.linspace(.04, ri * .45, 5)], .05, .02, col, np.linspace(1, .5, 5)))
    elif style == "y":                                      # n spokes that split in two
        for i in range(n):
            a = 2 * np.pi * i / n + np.pi / 2
            S.append(spoke([P(r, a) for r in np.linspace(.04, ri * .52, 6)], .034, .036, col))
            for s in (-1, 1):
                pth = [P(r, a + s * (np.pi / n) * .62 * (r / ri - .45) / .55) for r in np.linspace(ri * .45, ri, 7)]
                S.append(spoke(pth, .022, .032, col))
    elif style == "blade":                                  # n curved turbine blades
        for i in range(n):
            a = 2 * np.pi * i / n
            pth = [P(r, a + .55 * (r / ri) ** 1.6) for r in st]
            S.append(spoke(pth, .030, .026, col, np.linspace(.75, 1.25, 10)))
    elif style == "mesh":                                   # printed lattice: crossing curves with rings of nodes
        for i in range(n):
            a = 2 * np.pi * i / n
            for s in (-1, 1):
                pth = [P(r, a + s * .40 * np.sin(np.pi * r / ri) * (1 - .35 * r / ri)) for r in np.linspace(.045, ri, 14)]
                S.append(spoke(pth, .015, .026, col))
            S.append(spoke([P(r, a + np.pi / n) for r in np.linspace(ri * .55, ri, 5)], .013, .022, col))
    elif style == "aero":                                   # almost closed disc with fine slots
        S.append(auto(lathe([(.0, yo - .004), (.05, yo - .004), (.055, yo - .010), (ri * .9, yo - .004), (ri * .93, yo - .008), (ri + .004, yo - .008), (ri + .004, yo - .02), (0, yo - .02)], col, 96)))
        for i in range(n):
            a = 2 * np.pi * i / n
            S.append(spoke([P(r, a + .5 * r / ri, .012 + dish * np.sin(np.pi * min(1, (1 - r / ri) * 1.15) / 2) ** 1.5 - .012) for r in np.linspace(.075, ri * .88, 8)], .006, .008, "zwart"))
    elif style == "five":                                   # broad five-spoke with a slot in each spoke
        for i in range(n):
            a = 2 * np.pi * i / n + np.pi / 2
            for s in (-1, 1):
                S.append(spoke([P(r, a + s * (.10 + .10 * (r / ri))) for r in st], .034, .036, col, np.linspace(.8, 1.25, 10)))
    elif style == "airless":                                # Terra: no air, an open woven lattice up to the tread
        for k, (r0, r1, m, tw) in enumerate(((.10, rim * .62, 20, .32), (rim * .58, rim, 28, .24))):
            for i in range(m):
                a = 2 * np.pi * i / m
                for s in (-1, 1):
                    S.append(spoke([(r * np.cos(b), yo - .01 - .02 * (1 - r / rim), r * np.sin(b)) for r, b in zip(np.linspace(r0, r1, 6), a + s * np.linspace(0, tw, 6))], .0105, .05, "metaal2"))
        S.append(auto(lathe([(.0, yo - .002), (.085, yo - .002), (.11, yo - .015), (.11, yo - .07), (0, yo - .07)], col, 48)))
    o += S
    yc = yo - dish
    if style != "airless":
        o.append(auto(lathe([(.0, yc + .012), (.027, yc + .012), (.032, yc + .006), (.034, yc - .004), (.062, yc - .006), (.068, yc - .014), (.068, yc - .06), (0, yc - .06)], col, 40)))
        o.append(auto(lathe([(.0, yc + .0145), (.024, yc + .0145), (.026, yc + .012)], accent or "chroom", 32)))
        for i in range(5):
            a = 2 * np.pi * (i + .5) / 5
            o.append(auto(lathe([(.0, .012), (.007, .012), (.0085, .008), (.0085, -.004)], "chroom", 8, (.049 * np.cos(a), yc - .004, .049 * np.sin(a)))))
    if disc_:
        yd = -.005
        o.append(auto(lathe([(.07, yd + .016), (.075, yd + .016), (.198, yd + .016), (.200, yd + .012), (.200, yd - .012), (.198, yd - .016), (.07, yd - .016)], "remschijf", 64)))
        o.append(auto(lathe([(0, yd + .05), (.075, yd + .05), (.082, yd + .014), (0, yd + .014)], "zwart", 32)))
        for i in range(12):                                         # drilled in swept rows
            for j in range(4):
                a, q = 2 * np.pi * i / 12 + .13 * j, .100 + .026 * j
                o.append(lathe([(0, .0), (.0040, .0)], "zwart", 8, (q * np.cos(a), yd + .0164, q * np.sin(a))))
        for i in range(10):
            a = 2 * np.pi * (i + .5) / 10
            o.append(auto(lathe([(0, .004), (.004, .004), (.005, .0)], "chroom", 8, (.070 * np.cos(a), yd + .049, .070 * np.sin(a)))))
    v = np.radians(63)                                              # valve
    o.append(auto(tube([(q * np.cos(v), y0 + .004 - .012 * i, q * np.sin(v)) for i, q in enumerate((rim - .035, rim - .012))], [(.0032 * np.cos(t), .0032 * np.sin(t)) for t in np.linspace(0, 6.28, 9)[:-1]], "zwart", up=(0, 1, 0))))
    o.append(auto(lathe([(0, -y0 + .035), (rim - .03, -y0 + .035), (rim - .03, -y0 + .03), (0, -y0 + .03)], "zwart", 48)))
    return join(*o)


def tread_blocks(R, W, n=44, mat="rubber"):
    """Coarse off-road blocks on the tyre."""
    o = []
    for i in range(n):
        a = 360 * i / n
        for y, da, s in ((-.34, 0, 1), (-.02, .5, 1), (.30, 0, 1), (-.47, .5, .7), (.47, .5, .7)):
            m = box((0, y * W, R + .004), (.030, W * .24, .020), mat, bev=.004)
            o.append(move(m, rot("y", a + da * 360 / n)))
    return join(*o)


def caliper(hub, y, col, R=.20, front=True):
    """Fixed to the body, at the back of the front disc / front of the rear disc."""
    a0 = np.radians(200 if front else -20)
    A = a0 + np.linspace(-.42, .42, 9)
    pth = [((R - .018) * np.cos(a), 0, (R - .018) * np.sin(a)) for a in A]
    m = tube(pth, RECT(.075, .06, .3), col, up=(0, 1, 0), scale=1 - .25 * np.abs(np.linspace(-1, 1, 9)) ** 3)
    ex = []
    for i in (2, 4, 6):                                             # pistons, bridge and bolts on the outside
        q = np.array([(R - .018) * np.cos(A[i]), .030, (R - .018) * np.sin(A[i])])
        ex.append(auto(lathe([(0, .006), (.013, .006), (.017, .003), (.018, -.004)], col, 24, q)))
    for i in (0, 8):
        ex.append(auto(lathe([(0, .008), (.006, .008), (.0075, .004), (.0075, -.02)], "chroom", 8, ((R - .018) * np.cos(A[i]), .022, (R - .018) * np.sin(A[i])))))
    return move(join(auto(m), *ex), t=(hub[0], y, hub[2]))


def mirror(at, size=(.12, .20, .11), stalk=(-.02, -.13, -.07), col="paint", thin=False):
    """Left mirror: smooth shell, glass, stalk down to the door."""
    L, W, H = size
    s, a = np.linspace(-1, 1, 15), np.linspace(0, 2 * np.pi, 28, endpoint=False)
    G = np.zeros((15, 28, 3))
    for i, u in enumerate(s):                       # from the back (glass side) to the rounded nose
        k = (1 - max(0, (u + .55) / 1.55) ** 2.2) ** .5 if u > -.55 else 1 - .10 * ((-.55 - u) / .45) ** 2
        ca, sa = np.cos(a), np.sin(a)
        sq = (np.abs(ca) ** 3 + np.abs(sa) ** 3) ** (-1 / 3)
        G[i] = np.c_[np.full(28, u * L / 2), ca * sq * W / 2 * k, sa * sq * H / 2 * k * (1 + .12 * ca)]
    m = grid(G, col, close=True, flip=True)
    if (m.N * m.V).sum() < 0:
        m.N, m.F = -m.N, m.F[:, ::-1]
    g = cap(G[0] * [1, .9, .9] + [0.001, 0, 0], (-1, 0, 0), "spiegel")
    r = cap(G[0], (-1, 0, 0), "zwart")
    r.V[:, 0] += .002
    p = np.asarray(stalk, float)
    st = tube(curve([(0, -W * .30, -H * .30), p * [.6, .55, .6] + [0, -W * .1, -H * .2], p], 8), RECT(.05, .018), "zwart" if not thin else col, up=(1, 0, 0))
    return move(join(m, r, move(g, t=(-.003, 0, 0)), auto(st)), t=at)


def strip(path, w, h, mat, up=(0, 0, 1), n=40):
    """Trim strip with a rounded rectangular section along a smooth path."""
    return auto(tube(curve(path, n), RECT(w, h), mat, up=up))


def blade(edge, depth, t, mat, z=None):
    """Horizontal blade (splitter, skirt, spoiler lip): outer edge [(x,y,z)], reaching depth inwards."""
    E = curve(edge, 50)
    C = np.array([0, 0, 0.])
    n = np.gradient(E, axis=0)
    inn = np.c_[-n[:, 1], n[:, 0], 0 * n[:, 0]]
    inn /= np.linalg.norm(inn, axis=1, keepdims=True) + 1e-12
    mid = E[len(E) // 2]
    if (inn * -E).sum() < 0:
        inn = -inn
    d = np.broadcast_to(np.asarray(depth, float), (len(E),))[:, None]
    up = np.array([0, 0, t])
    G = np.stack([E + inn * d - up / 2, E + inn * .012 - up / 2, E - up * .2, E + up * .2, E + inn * .012 + up / 2, E + inn * d + up / 2], 1)
    m = grid(G, mat, close=True)
    c = m.V - np.repeat(G.mean(1), 7, 0)
    if (m.N * c).sum() < 0:
        m.F = m.F[:, ::-1]
    return auto(join(m, cap(G[0], G[0].mean(0) - G[1].mean(0), mat), cap(G[-1], G[-1].mean(0) - G[-2].mean(0), mat)))


def fan(at, r, mat="metaal", ring="zwart", n=13):
    """Round fan facing backwards (-x)."""
    o = [auto(lathe([(r, -.03), (r, .012), (r * .95, .016), (r * .91, .010), (r * .91, -.03)], ring, 48)), auto(lathe([(0, .012), (r * .2, .012), (r * .24, .004), (r * .24, -.02)], mat, 24)),
         auto(lathe([(0, -.028), (r * .92, -.028)], "zwart", 32))]
    for i in range(n):
        a = 2 * np.pi * i / n
        o.append(tube([(q * np.cos(a + b), 0, q * np.sin(a + b)) for q, b in zip(np.linspace(r * .2, r * .92, 6), np.linspace(0, .45, 6))], RECT(.004, .022), mat, up=(np.sin(a), .8, np.cos(a))))
    return move(join(*o), rot("z", 90), at)


def fin(poly, y, t, mat):
    return move(plate(poly, t, mat, "y"), t=(0, y, 0))


def pipe(c, r, L, mat="uitlaat", n=32, glow=None):
    """Exhaust end pointing backwards."""
    o = [move(auto(lathe([(r * .86, -L), (r * .86, .0), (r * .93, .004), (r, .0), (r, -L)], mat, n)), rot("z", 90), c)]
    o.append(move(auto(lathe([(0, -L * .8), (r * .86, -L * .8), (r * .86, -L * .81)], glow or "zwart", n)), rot("z", 90), c))
    return join(*o)


# ---- letters as geometry ----
def badge(at, text, h, mat="chroom", R=None, t=.004):
    """DW / X1 mark built from bars, in the y-z plane facing +x (before R)."""
    S = dict(D=[[(0, 0), (0, 1), (.45, 1), (.75, .7), (.75, .3), (.45, 0), (0, 0)]], W=[[(0, 1), (.28, 0), (.55, .8), (.82, 0), (1.1, 1)]],
             X=[[(0, 0), (.8, 1)], [(0, 1), (.8, 0)]], R=[[(0, 0), (0, 1), (.6, 1), (.7, .75), (.6, .5), (0, .5)], [(.35, .5), (.7, 0)]])
    S["1"] = [[(0, .75), (.3, 1), (.3, 0)]]
    o, x = [], 0
    wid = sum(max(p[0] for l in S[c] for p in l) + .25 for c in text) - .25
    for c in text:
        for l in S[c]:
            pth = [(0, (x + a - wid / 2 + (b - .5) * .18) * h, (b - .5) * h) for a, b in l]
            for p, q in zip(pth[:-1], pth[1:]):
                o.append(auto(tube([p, q], RECT(t, h * .15), mat, up=(1, 0, 0))))
        x += max(p[0] for l in S[c] for p in l) + .25
    m = join(*o)
    return move(m, R, at)
