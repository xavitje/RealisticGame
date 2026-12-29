"""Interior built from real parts: seats with bolsters and stitching, dash, dials with needles, console, door cards.
Material slots: leer (main hide), leer2 (second hide), naad (stitching), dash, carbon, metaal, chroom, scherm*, zwart, stof."""
from parts import *

RECT = lambda w, h, b=.25: rounded([(w / 2, h / 2), (-w / 2, h / 2), (-w / 2, -h / 2), (w / 2, -h / 2)], min(w, h) * b, 3 if min(w, h) * b < .0025 else 8)      # rounder corners than on the body: seen from up close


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

# ---- small building blocks; local frame of everything below: face looks to +z, x to the right, y up ----
CIRC = lambda r, n=16: [(r * np.cos(q), r * np.sin(q)) for q in np.linspace(0, 2 * np.pi, n, endpoint=False)]
FACE = lambda tilt: rot("y", -90 + tilt) @ rot("z", -90)      # +z face -> looks to the rear (-x), y up stays up; tilt leans it back
LIG = lambda tilt: rot("y", -tilt) @ rot("z", -90)            # lies on the console: +z up, y up on the picture = driving direction


def loft(rings, mat, deg=35):
    """Closed solid through rings of points (k, n, 3), outside out."""
    G = np.asarray(rings, float)
    m = join(grid(G, mat, close=True), cap(G[0], G[0].mean(0) - G[1:].mean((0, 1)), mat), cap(G[-1], G[-1].mean(0) - G[:-1].mean((0, 1)), mat))
    k = len(G) * (G.shape[1] + 1)
    s = m.F[:, 0] < k                                               # the side, without the caps
    V = m.V - G.mean((0, 1))
    if np.einsum("ij,ij->i", V[m.F[s, 0]], np.cross(V[m.F[s, 1]], V[m.F[s, 2]])).sum() < 0:
        m.F[s] = m.F[s][:, ::-1]
    return auto(m, deg)


def kussen(poly, h, mat, r=.002, dome=.0, foot=1.0, n=4):
    """Outline pushed up by h with a rolled top edge of radius r: buttons, pads, bezels, pillows."""
    P = np.asarray(poly, float)
    c = (P.max(0) + P.min(0)) / 2
    hw = (P.max(0) - P.min(0)) / 2
    z0, R = c, []
    lay = [(foot - 1, 0.)] + [(-(r / hw.min()) * (1 - np.cos(a)), h - r + r * np.sin(a)) for a in np.linspace(0, np.pi / 2, n)]
    for k, z in lay:
        sc = 1 + k * hw.min() / hw if k < 0 else 1 + k
        R.append(np.c_[(P - c) * sc + c, np.full(len(P), z)])
    if dome:
        top = R[-1]
        R += [np.c_[(top[:, :2] - c) * q + c, np.full(len(P), h + dome * (1 - q * q))] for q in (.75, .5, .25)]
    return loft(R, mat)


def knop(w, h, t, mat="zwart", r=.0012, at=(0, 0, 0), corner=.2):
    return move(kussen(RECT(w, h, corner), t, mat, r), t=at)


def frame(w, h, b, t, mat, r=.0, corner=.12, inner="zwart"):
    """Rectangular bezel: rolled ring of width b around an opening w x h."""
    a = RECT(w, h, corner)
    d = np.array([1 + 2 * b / w, 1 + 2 * b / h])
    q = lambda k, z: np.c_[np.asarray(a) * (1 + (d - 1) * k), np.full(len(a), z)]
    m = grid(np.array([q(0, -.012), q(0, t * .5), q(.12, t * .92), q(.35, t), q(.65, t), q(.88, t * .92), q(1, t * .5), q(1, -.004)]), mat, close=True)
    if m.N[len(a) * 3 + 3:len(a) * 4, 2].sum() < 0:
        m.N, m.F = -m.N, m.F[:, ::-1]
    return auto(m, 50)


def stiksels(path, up=(0, 0, 1), pitch=.0075, mat="naad", w=.0011, h=.0009, off=.0):
    """Real stitching: one thread per stitch along a path; up = normal of the surface (one, or one per path point)."""
    P = np.asarray(path, float)
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    s = np.arange(pitch / 2, d[-1], pitch)
    if len(s) < 2:
        return box(P[0], (1e-4, 1e-4, 1e-4), mat)
    I = lambda A: np.stack([np.interp(s, d, A[:, i]) for i in range(3)], 1)
    C, U = I(P), I(np.broadcast_to(np.asarray(up, float), P.shape))
    T = np.gradient(C, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    U = U - (U * T).sum(1, keepdims=True) * T
    U /= np.linalg.norm(U, axis=1, keepdims=True) + 1e-12
    S = np.cross(U, T)
    L = pitch * .38
    K = np.array([(-L, 0, -.0004), (-L * .6, -w, 0), (-L * .6, 0, h), (-L * .6, w, 0), (L * .6, -w, 0), (L * .6, 0, h), (L * .6, w, 0), (L, 0, -.0004)])
    F = np.array([(0, 1, 2), (0, 2, 3), (1, 4, 5), (1, 5, 2), (2, 5, 6), (2, 6, 3), (4, 7, 5), (5, 7, 6)])
    V = C[:, None] + K[None, :, :1] * T[:, None] + K[None, :, 1:2] * S[:, None] + (K[None, :, 2:] + off) * U[:, None]
    n = V - (C + off * U)[:, None]
    N = n / (np.linalg.norm(n, axis=2, keepdims=True) + 1e-12)
    F = (F[None] + 8 * np.arange(len(C))[:, None, None]).reshape(-1, 3)
    m = Mesh(V.reshape(-1, 3), N.reshape(-1, 3), F, np.array([mat] * len(F), dtype=object))
    a, b_, c = (m.V[m.F[:, i]] for i in range(3))
    bad = (np.cross(b_ - a, c - a) * m.N[m.F].mean(1)).sum(1) < 0
    m.F[bad] = m.F[bad][:, ::-1]
    return m


def geperforeerd(outer, hole, t, mat, wall=None):
    """Flat plate (top at z=0) with one real hole."""
    from mathutils.geometry import tessellate_polygon
    A, B = np.asarray(outer, float), np.asarray(hole, float)
    P = np.r_[A, B]
    T = np.array([list(x) for x in tessellate_polygon([[tuple(p) + (0,) for p in A], [tuple(p) + (0,) for p in B]])])
    q = P[T]
    e, g = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]
    neg = e[:, 0] * g[:, 1] - e[:, 1] * g[:, 0] < 0
    T[neg] = T[neg][:, ::-1]
    top = Mesh(np.c_[P, 0 * P[:, 0]], np.tile([0, 0, 1.], (len(P), 1)), T, np.array([mat] * len(T), dtype=object))
    o = [top]
    for R, s, m_ in ((A, 1, mat), (B, -1, wall or mat)):
        G = np.stack([np.c_[R, 0 * R[:, 0]], np.c_[R, 0 * R[:, 0] - t]])
        w = grid(G, m_, close=True)
        c = np.r_[R, R[:1], R, R[:1]].mean(0)
        area2 = (R[:, 0] * np.roll(R[:, 1], -1) - np.roll(R[:, 0], -1) * R[:, 1]).sum()
        d = np.roll(R, -1, 0) - np.roll(R, 1, 0)
        out = np.c_[d[:, 1], -d[:, 0]] * np.sign(area2) * s
        if (w.N[:len(R), :2] * out).sum() < 0:
            w.N, w.F = -w.N, w.F[:, ::-1]
        o.append(w)
    return join(*o)


def schroef(r=.004, at=(0, 0, 0)):
    """Phillips screw head."""
    return move(join(auto(lathe([(0, .0014), (r * .55, .0013), (r * .9, .0008), (r, 0), (r, -.002)], "chroom", 16, axis="z")),
                     *[move(box((0, 0, .0012), (r * 1.15, r * .26, .0010), "zwart", bev=.0001), rot("z", a)) for a in (25, 115)]), t=at)


def knob(r, h, col="metaal", ring=None):
    """Turned knob: base ring, knurled grip, recessed cap with a pointer."""
    q = np.arange(120) * 2 * np.pi / 120
    g = 1 - .045 * (np.arange(120) % 4 >= 2)
    R = [np.c_[r * g * k * np.cos(q), r * g * k * np.sin(q), 0 * q + z] for k, z in ((1.0, .0), (1.0, h * .80), (.97, h * .88))]
    o = [loft(R, col, 25), auto(lathe([(r * .60, h * .93), (r * .66, h * 1.0), (r * .86, h * 1.0), (r * .93, h * .95), (r * .94, h * .86)], "chroom", 40, axis="z")), auto(lathe([(0, h * .93), (r * .62, h * .93)], "zwart", 32, axis="z")),
         move(box((0, r * .30, h * .935), (.0014, r * .5, .0008), "wijzer", bev=.0001)), auto(lathe([(r * 1.18, .0), (r * 1.18, .0016), (r * 1.13, .0026), (r * 1.04, .0026), (r * 1.02, .0)], ring or "geborsteld", 48, axis="z"))]
    return join(*o)


def tuimel(up=1, col="chroom"):
    """Metal flick switch with a hex nut."""
    q = np.arange(6) * np.pi / 3
    a = np.radians(22 * up)
    p = np.array([(0, np.sin(a) * t, np.cos(a) * t) for t in np.linspace(.002, .024, 7)])
    return join(kussen(np.c_[.0075 * np.cos(q), .0075 * np.sin(q)], .0035, "geborsteld", .0006), auto(lathe([(0, .008), (.0042, .007), (.005, .003)], col, 16, axis="z")),
                auto(tube(p, CIRC(.0026, 10), col, scale=[.8, .75, .8, 1, 1.25, 1.35, 1.0], up=(1, 0, 0))))


def startknop(r=.017):
    return join(auto(lathe([(r * 1.32, 0), (r * 1.30, .004), (r * 1.18, .0055), (r * 1.06, .004), (r * 1.04, .001)], "geborsteld", 48, axis="z")),
                auto(lathe([(0, .0048), (r * .9, .0048), (r, .0036), (r, .0)], "riem", 40, axis="z")), picture(2 * r * .92, 2 * r * .92, "start", (0, 0, .0052)))


def knoppenrij(n, w, h, img=None, gap_=.0022, mat="zwart", rand="metaal"):
    """Row of n keys in a metal frame, printed with picture img (one key per symbol)."""
    c = (w - gap_ * (n + 1)) / n
    o = [frame(w, h + 2 * gap_, .0028, .0028, rand), box((0, 0, -.004), (w, h + 2 * gap_, .004), "zwart", bev=.0003)]
    for i in range(n):
        x = -w / 2 + gap_ + c / 2 + i * (c + gap_)
        o.append(knop(c, h, .0050, mat, .0012, (x, 0, -.0020)))
    if img:
        o.append(picture(w, w / n, img, (0, 0, .0033)))
    return join(*o)


def ventiel(w, h, n, depth=.02, tilt=18):                         # vanes of a rectangular vent
    o = []
    for y in np.linspace(-h / 2, h / 2, n + 2)[1:-1]:
        o.append(move(box((0, 0, 0), (w, .0022, .016), "zwart", bev=.0009), rot("x", tilt), (0, y, -.007)))
    for x in np.linspace(-w / 2, w / 2, max(3, int(w / .018)))[1:-1]:
        o.append(box((x, 0, -depth), (.0016, h, .010), "zwart", bev=.0006))
    return o


def vent(w=.13, h=.045, frame_="metaal", n=None):
    """Air vent facing +z: metal bezel, deep duct, tilted vanes, a slider and a thumb wheel."""
    v = w < h                                                       # upright vents: build lying, then turn
    a, b = (h, w) if v else (w, h)
    o = [frame(a, b, .0045, .0050, frame_), frame(a * .985, b * .96, .001, .0058, "chroom"), box((0, 0, -.034), (a, b, .004), "zwart")]
    for s in (-1, 1):
        o += [box((0, s * b / 2, -.017), (a, .002, .034), "zwart", bev=.0002), box((s * a / 2, 0, -.017), (.002, b, .034), "zwart", bev=.0002)]
    o += ventiel(a, b, n or max(2, int(round(b / .0105)) - 1))
    o += [knop(.012, .009, .010, frame_, .0015, (a * .12, 0, -.003)), move(auto(lathe([(.0085, -.0022), (.0092, -.001), (.0092, .001), (.0085, .0022)], "grijs", 28, axis="z")), rot("x", 90), (a / 2 - .006, 0, -.002))]
    m = join(*o)
    return move(m, rot("z", 90)) if v else m


def vent_rond(r=.036, ring="geborsteld", inner="chroom"):
    """Round jet vent: stepped metal bezel, inner eyeball ring, vanes and a hub."""
    o = [auto(lathe([(r * 1.20, -.006), (r * 1.20, .004), (r * 1.15, .0085), (r * 1.06, .0095), (r * 1.0, .006), (r * .98, -.004)], ring, 56, axis="z"), 40),
         auto(lathe([(r * .97, -.003), (r * .95, .0035), (r * .90, .0045), (r * .86, .001), (r * .84, -.02)], inner, 56, axis="z"), 40),
         auto(lathe([(r * .98, -.004), (r * .97, -.03)], "zwart", 40, axis="z")), auto(lathe([(0, -.03), (r, -.03)], "zwart", 32, axis="z"))]
    for y in (-.56, -.28, 0, .28, .56):
        L = 2 * r * .86 * np.sqrt(1 - y * y)
        o.append(move(box((0, 0, 0), (L, .0020, .013), "zwart", bev=.0008), rot("x", 14), (0, y * r, -.007)))
    o += [box((0, 0, -.012), (.0024, 2 * r * .84, .010), "zwart", bev=.0008), auto(lathe([(0, .002), (r * .12, .001), (r * .16, -.002), (r * .16, -.014)], inner, 24, axis="z"))]
    return join(*o)


def dial(r, img="toeren", at=.12, ring="chroom", needle="naald", start_=(225, -45)):
    """Deep round gauge: turned metal bezel, black cone, printed face, raised needle with a hub."""
    a = start_[0] + (start_[1] - start_[0]) * at
    o = [auto(lathe([(r * 1.17, -.016), (r * 1.17, .002), (r * 1.13, .0065), (r * 1.06, .0080), (r * 1.01, .0055), (r * .99, .001)], ring, 56, axis="z"), 40),
         auto(lathe([(r * .99, .003), (r * .93, -.008)], "zwart", 48, axis="z")), auto(lathe([(0, -.0085), (r * .96, -.0085)], "wijzerplaat", 48, axis="z")), picture(r * 1.86, r * 1.86, img, (0, 0, -.0078))]
    p = np.array([(-r * .20, 0), (-r * .20, 1), (0, 1.25), (r * .80, .25), (r * .80, -.25), (0, -1.25), (-r * .20, -1)]) * [1, r * .028]
    o.append(move(plate(p[1:], .0014, needle), rot("z", a), (0, 0, -.0035)))
    o.append(auto(lathe([(0, .001), (r * .10, .0005), (r * .135, -.0015), (r * .14, -.007)], "zwart", 28, axis="z")))
    o.append(auto(lathe([(0, .0014), (r * .045, .0012), (r * .05, .0006)], "chroom", 16, axis="z")))
    return join(*o)


SCHERM = dict(map=dict(kaart=1.714, kaart_breed=2.4, kaart_lint=3.8), apps=dict(klimaat=1.45, klimaat_hoog=.65, klimaat_vier=.86, klimaat_lint=2.8), gauge=dict(cluster=2.917, meter_snel=1.6), gauge2=dict(meter_toer=1.6))


def screen(w, h, col="scherm", kind="map", frame_="geborsteld", knoppen=False):
    """Display: brushed frame, black glass with a rolled edge, the picture and optionally a key strip under it."""
    n, k = min(SCHERM[kind].items(), key=lambda q: abs(np.log(q[1] / (w / h))))
    a, b = w * .955, h * .93
    a, b = (min(a, b * k), min(b, a / k))
    o = [kussen(RECT(w + .007, h + .007, .09), .0045, frame_, .0012), kussen(RECT(w, h, .08), .0062, "schermglas", .0016), picture(a, b, n, (0, 0, .0066)), kussen(RECT(w * .9, h * .9, .1), .004, "zwart")]
    o[-1] = move(o[-1], t=(0, 0, -.012))
    return join(*o)


def binnacle(w, h, reach=.06, back=.07, t=.012, mat="dash", stitch="naad"):
    """Leather-wrapped hood over the instruments, open to the driver, with a black back panel. Origin on the panel, face +z."""
    q = np.linspace(-.10, 1.10, 41) * np.pi
    n = 2.6
    A = np.c_[np.sign(np.cos(q)) * np.abs(np.cos(q)) ** (2 / n) * w / 2, np.sign(np.sin(q)) * np.abs(np.sin(q)) ** (2 / n) * h * .62 - h * .10]
    c = np.array([0, -h * .1])
    d = (A - c) / np.linalg.norm(A - c, axis=1, keepdims=True)
    lip = reach * (.25 + .75 * np.clip(np.sin(q), 0, 1) ** .7)
    pr = [(0, -.02, 0), (0, 1, 0)] + [(t / 2 - t / 2 * np.cos(e), 1, t / 2 * np.sin(e)) for e in np.linspace(0, np.pi, 8)[1:]] + [(t * 1.25, .55, 0), (t * 1.6, 0, -.02), (t * 1.8, 0, -back)]
    G = np.array([np.c_[A + d * o_, lip * f + z] for o_, f, z in pr])
    m = grid(G, mat)
    if (m.N.reshape(len(pr), 41, 3)[-3] * np.c_[d, 0 * d[:, :1]]).sum() < 0:
        m.N, m.F = -m.N, m.F[:, ::-1]
    N3 = np.c_[d, 0 * d[:, :1]]
    s = [stiksels(G[9] * (1 - k) + G[10] * k + N3 * .0006, N3, mat=stitch) for k in (.18, .42)]
    P = np.r_[A * .995, [[A[-1, 0], -h * .5], [A[0, 0], -h * .5]]]
    return join(auto(m, 50), *s, move(plate(P, .004, "zwart"), t=(0, 0, -.010)))


def steering(style="round", r=.172, grip="leer2", spoke_="metaal", mark="DW", accent="naad", paddles="carbon"):
    """Wheel with thumb grips, seam stitching, air-bag pad, key clusters, paddles, stalks and a column shroud. Hub in the origin, looking at -x."""
    a = np.linspace(0, 2 * np.pi, 120, endpoint=False)
    y, z = r * np.cos(a), r * np.sin(a)
    if style in ("flat", "yoke"):
        z = np.maximum(z, -r * .82) + .05 * r * np.minimum(0, z + r * .82) / r
        y = y * (1 - .03 * (np.abs(np.sin(a)) > .8))
    if style == "yoke":
        z = np.minimum(z, r * .64) + .10 * np.maximum(0, z - r * .64)
    C = np.c_[y, z, 0 * a]                                          # local: x right, y up, z to the driver
    for _ in range(3):
        C = (np.roll(C, 1, 0) + 2 * C + np.roll(C, -1, 0)) / 4
    bump = lambda c, w_: np.exp(-(((a - np.radians(c) + np.pi) % (2 * np.pi) - np.pi) / np.radians(w_)) ** 2)
    k = 1 + .16 * (bump(28, 13) + bump(152, 13)) + .05 * (bump(0, 25) + bump(180, 25))
    rim = tube(C, [(.0150 * np.cos(q), .0172 * np.sin(q)) for q in np.linspace(0, 2 * np.pi, 20, endpoint=False)], grip, scale=k, up=(0, 0, 1), closed=True)
    side_ = np.array([0, 0, 1.])
    inn = np.cross(side_, np.roll(C, -1, 0) - np.roll(C, 1, 0))
    inn /= np.linalg.norm(inn, axis=1, keepdims=True)
    o = [rim, stiksels(C + inn * (.0152 * k)[:, None], inn, .0068, accent, .0035, .0007)]
    for d in (48, 132, 215, 325):                                   # seams between the hides on the rim
        i = int(d / 3)
        T = C[(i + 1) % 120] - C[i - 1]; T /= np.linalg.norm(T); S = np.cross(side_, T)
        o.append(tube([C[i] + k[i] * (S * .01505 * np.cos(q) + side_ * .01725 * np.sin(q)) for q in np.linspace(0, 2 * np.pi, 28, endpoint=False)], CIRC(.0008, 6), "zwart", up=T, closed=True))
    if style != "yoke":                                             # coloured marker at twelve
        i = 30
        o.append(tube([C[j] for j in range(i - 2, i + 3)], [(.01525 * np.cos(q), .01745 * np.sin(q)) for q in np.linspace(0, 2 * np.pi, 20, endpoint=False)], accent, up=(0, 0, 1)))
    # spokes: broad metal wings behind the pad; the lower one is split
    ln = -.010 * r / .17
    lo = C[90, 1]
    for s in (-1, 1):
        ang = 12 if style == "round" else 6
        e = np.array([s * r * .95 * np.cos(np.radians(ang)), r * .95 * np.sin(np.radians(ang)) - .012, -.003])
        q = curve([(s * .035, -.004, -.004), (s * r * .55, ln, .001), e], 12)
        o.append(auto(tube(q, RECT(.040, .011, .3), spoke_, scale=np.linspace(1.35, .95, len(q)), up=(0, 0, 1))))
        o.append(auto(tube(curve([(s * .022, -.03, -.004), (s * .024, lo * .62, .0), (s * .034, lo * .97, -.002)], 12), RECT(.017, .010, .3), spoke_, up=(0, 0, 1))))
        # keys on the spokes
        pod = move(join(kussen(RECT(.044, .034, .3), .009, "glans", .002), *[knop(.0125, .0095, .0125, "zwart", .001, (x, yy, 0)) for x in (-.0125, .0125) for yy in (-.0085, .0085)],
                        move(auto(lathe([(.0052, -.0035), (.006, -.0025), (.006, .0025), (.0052, .0035)], "chroom", 24, axis="z")), rot("y", 90), (0, 0, .010))), t=(s * r * .59, ln + .001, .004))
        o.append(pod)
        # paddles behind the rim
        pp = rounded([(s * r * .40, -.030), (s * r * .84, -.022), (s * r * .93, .030), (s * r * .86, .085), (s * r * .70, .090), (s * r * .62, .030), (s * r * .40, .018)], .012)
        o.append(move(plate(pp, .0035, paddles), t=(0, 0, -.034)))
        # stalks: light switch and wipers
        st = curve([(s * .03, -.022, -.060), (s * .08, -.024, -.062), (s * r * .90, -.030, -.052)], 14)
        o.append(auto(tube(st, CIRC(.0075, 14), "zwart", scale=np.linspace(.75, 1.15, len(st)), up=(0, 1, 0))))
        o.append(auto(tube([st[-3], st[-2] * [1.02, 1, 1]], CIRC(.0094, 14), "geborsteld", up=(0, 1, 0))))
    pad = rounded([(-.062, .034), (.062, .034), (.066, .004), (.040, -.052), (-.040, -.052), (-.066, .004)] if style != "round" else [(-.060, .046), (.060, .046), (.070, 0), (.052, -.050), (-.052, -.050), (-.070, 0)], .022, 8)
    o += [move(kussen(pad * 1.07, .016, "zwart", .003), t=(0, 0, -.004)), move(kussen(pad, .024, grip, .008, .003, n=6), t=(0, 0, -.002)),
          stiksels(np.c_[pad * .985, 0 * pad[:, 0] + .0165][list(range(len(pad))) + [0]], np.c_[pad / np.linalg.norm(pad, axis=1, keepdims=True), 0 * pad[:, 0] + .8][list(range(len(pad))) + [0]], .006, accent),
          move(kussen(np.array(CIRC(.0165, 40)), .003, "geborsteld", .001), t=(0, -.002, .0245)), move(badge((0, 0, 0), mark, .013, "zwart", t=.002), rot("y", -90) @ rot("x", 90) if False else np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], float), (0, -.002, .0285)),
          loft([np.c_[np.array(RECT(w_, h_, .4)) + [0, dy], np.full(len(RECT(w_, h_, .4)), zz)] for w_, h_, dy, zz in ((.075, .075, 0, -.022), (.086, .088, -.006, -.040), (.088, .096, -.010, -.090), (.080, .095, -.012, -.30))], "zwart")]
    R_ = FACE(0)
    return move(join(*o), R_)


def gate(ball="chroom", surround="leer"):
    """Open gate after the classic Italian ones: satin pedestal, polished plate with real slots, screws, chrome lever, ball with the pattern."""
    w, y_, L, c = .0052, (-.0235, 0, .0235), .036, .0056               # half slot width, lanes, half length, half cross bar
    H = []
    for y in y_: H += [(c, y - w), (L, y - w), (L, y + w), (c, y + w)]
    for y in y_[::-1]: H += [(-c, y + w), (-L, y + w), (-L, y - w), (-c, y - w)]
    H = rounded(H, [.0008, .004, .004, .0008] * 6, 5)
    ring_ = lambda a, b, z: np.c_[np.array(RECT(a, b, .16)), np.full(len(RECT(a, b, .16)), z)]
    o = [loft([ring_(.158, .122, .0), ring_(.158, .122, .003), ring_(.154, .118, .005), ring_(.146, .110, .006), ring_(.128, .096, .020), ring_(.124, .092, .023), ring_(.118, .086, .0238)], "geborsteld", 30),
         move(geperforeerd(np.array(RECT(.112, .081, .10)), H, .0035, "geborsteld", "chroom"), t=(0, 0, .0272)), box((0, 0, .0235), (.095, .070, .0008), "zwart", bev=.0002)]
    o += [schroef(.0046, (x, y, .0272)) for x in (-.048, .048) for y in (-.0325, .0325)]
    e = np.array(RECT(.172, .136, .14))
    o += [tube(np.c_[np.array(RECT(.160, .124, .16)), 0 * np.array(RECT(.160, .124, .16))[:, 0] + .001], CIRC(.0035, 8), surround, up=(0, 0, 1), closed=True), stiksels(np.c_[e, 0 * e[:, 0] + .001][list(range(len(e))) + [0]])]
    p = np.array([(-.018 - .010 * t, 0, .018 + .092 * t) for t in np.linspace(0, 1, 10)])      # lever in second gear
    o += [auto(tube(p, CIRC(.0060, 20), "chroom", scale=[1.15, 1.1, 1.05, 1, .95, .9, .86, .84, .84, .84], up=(1, 0, 0))), move(auto(lathe([(.0052, -.006), (.0085, -.005), (.0090, .000), (.0085, .003), (.0052, .006)], "geborsteld", 28, axis="z")), t=p[8] - [0, 0, .001])]
    th = np.linspace(.36, np.pi - .2, 20)
    top = p[-1] + [0, 0, .021]
    o += [lathe(np.c_[.0235 * np.sin(th), .0235 * np.cos(th)], ball, 40, top, "z"), auto(lathe([(0, .0222), (.0078, .0222), (.0083, .0219)], "chroom", 32, top, "z")), move(picture(.0135, .0135, "pook"), LIG(0), top + [0, 0, .0226])]
    return join(*o)


def pook(grip="leer", stitch="naad", cap_="geborsteld", glow="sfeer"):
    """Automatic selector: metal surround with a lit P R N D strip, leather boot, a sculpted grip with stitching and a release button."""
    S = lambda a, b, z, x=0., q=.45: np.c_[np.array(RECT(a, b, q)) + [x, 0], np.full(len(RECT(a, b, q)), z)]
    pl = np.array(RECT(.150, .092, .25))
    o = [kussen(np.array(RECT(.158, .100, .25)), .005, "geborsteld", .0016), kussen(pl, .0068, "glans", .0012), move(picture(.086, .0215, "prnd"), rot("z", 0), (0, .0335, .0074)),
         move(kussen(RECT(.012, .0022, .4), .0010, glow, .0003), t=(.0325, .0235, .0066))]
    rib = []
    for i, z in enumerate(np.linspace(.006, .030, 13)):             # folded leather boot
        f = 1 - .42 * i / 12 + (.05 if i % 2 else -.03)
        rib.append(S(.072 * f, .046 * f, z, .010 - .012 * i / 12))
    o.append(loft(rib, grip, 60))
    z = np.linspace(0, 1, 15)
    ax = lambda t: -.004 - .020 * t + .006 * np.sin(np.pi * t)
    L_ = np.interp(z, [0, .15, .45, .75, .92, 1], [.026, .030, .044, .054, .050, .036]); W_ = np.interp(z, [0, .15, .45, .75, .92, 1], [.022, .026, .032, .038, .035, .024])
    G = [S(l, w_, .030 + .078 * t, ax(t), .48) for t, l, w_ in zip(z, L_, W_)]
    o += [auto(lathe([(.0125, .024), (.0150, .026), (.0150, .033), (.0128, .035)], cap_, 32, (-.003, 0, 0), "z")), loft(G, grip, 60)]
    n = len(G[0])
    for j in (int(np.argmax(G[0][:, 1])), int(np.argmin(G[0][:, 1]))):   # seams left and right
        l = np.array([g[j] for g in G[1:-1]])
        o.append(stiksels(l, (0, np.sign(l[0, 1]), 0), .0055, stitch))
    o += [move(kussen(np.array(RECT(.030, .021, .45)), .0035, cap_, .0012, .0015), rot("y", 4), (ax(1) - .001, 0, .1072)), move(kussen(np.array(RECT(.010, .013, .4)), .006, cap_, .0012), rot("y", 90), (ax(.72) + .0245, 0, .084))]
    return move(join(*o), rot("z", 0))


def cupholder(r=.037, n=2, mat="geborsteld"):
    """Row of holders along x with metal rims and rubber fingers."""
    o = [kussen(np.array(RECT(n * 2.35 * r + .008, 2.5 * r, .3)), .003, "glans", .001)]
    for i in range(n):
        x = (i - (n - 1) / 2) * 2.3 * r
        o += [auto(lathe([(r * 1.10, .0), (r * 1.09, .0045), (r * 1.03, .006), (r, .0035), (r * .97, -.05)], mat, 48, (x, 0, .001), "z")), auto(lathe([(0, .0032), (r * .98, .0032)], "zwart", 40, (x, 0, 0), "z")),
              *[move(kussen(RECT(.010, .018, .4), .010, "rubber", .003), rot("z", q) @ rot("y", 0), (x + r * .86 * np.cos(np.radians(q)), r * .86 * np.sin(np.radians(q)), .0)) for q in (30, 150, 270)]]
    return join(*o)


def armsteun(l, w, h=.05, mat="leer", stitch="naad"):
    """Padded arm rest lid on the console, x along the car, with a double seam and a split."""
    P = np.array(RECT(l, w, .22))
    o = [kussen(P * .985, h * .35, "zwart", .002), move(kussen(P, h * .65, mat, h * .30, .004, n=7), t=(0, 0, h * .37))]
    for k in (.70, .77):
        q = np.array([(x, k * w / 2 * s, h * 1.02 + .0012) for s in (1,) for x in np.linspace(-l * .42, l * .42, 40)])
        o += [stiksels(q, mat=stitch), stiksels(q * [1, -1, 1], mat=stitch)]
    o.append(move(knop(.026, .012, .006, "geborsteld"), rot("y", 90), (l / 2 - .002, 0, h * .6)))
    return join(*o)


def handrem(l=.19, grip="leer", stitch="naad"):
    """Hand brake lever: leather sleeve, metal end, chrome button."""
    p = np.array([(-t * l * .97, 0, .012 + .045 * t) for t in np.linspace(0, 1, 9)]) * [-1, 1, 1]
    return join(kussen(np.array(RECT(.09, .045, .4)), .012, grip, .006), auto(tube(p, RECT(.022, .028, .45), grip, scale=[.75, .85, 1, 1.05, 1.08, 1.05, 1.05, 1.02, .9], up=(0, 0, 1))),
                stiksels(p[1:-1] + [0, 0, -.0148], (0, 0, -1), mat=stitch), stiksels(p[1:-1] + [0, 0, .0150], mat=stitch), move(auto(lathe([(.0, .012), (.005, .012), (.0062, .010), (.0062, .003), (.0115, .002), (.0118, -.008)], "chroom", 24, axis="z")), rot("y", 77), p[-1]))


def _fillet(P, keep, n=5, k=.40):
    """Round the inner points of a stack of polylines (ny, nc, 3), except those marked in keep. Returns points and their place on the control line."""
    out, s = [P[:, :1]], [0.]
    for j in range(1, P.shape[1] - 1):
        a, p, b = P[:, j - 1], P[:, j], P[:, j + 1]
        if keep[j]:
            out.append(p[:, None]); s.append(j)
            continue
        A, B = p + (a - p) * k, p + (b - p) * k
        for t in np.linspace(0, 1, n):
            out.append(((1 - t) ** 2 * A + 2 * t * (1 - t) * p + t * t * B)[:, None]); s.append(j - k + 2 * k * t)
    return np.concatenate(out + [P[:, -1:]], 1), np.array(s + [P.shape[1] - 1.])


def dash(xf, zt, w, hump_y, hump=.05, top="dash", mid="carbon", low="leer", depth=.55, sweep=.10, hump_w=.19, drop=.0, box_=True, trim="geborsteld", stitch="naad"):
    """Dashboard across the car: xf = x of the face (looks to -x), zt = height of the top. Padded top with a rolled, double stitched edge,
    inlay between two metal pin stripes, padded knee roll, glove box, defroster slots and a speaker grille."""
    global _D
    _D = xf, zt, w, sweep
    ys = np.linspace(-w, w, 121)
    pr = [(depth, -.05, top), (.20, -.006, top), (.05, .0, top), (.000, -.004, top), (-.014, -.028, top), (.000, -.056, top), (.022, -.066, mid), (.028, -.146, mid),
          (.014, -.155, low), (-.020, -.174, low), (-.024, -.215, low), (.02, -.262, low), (.12, -.30, "zwart"), (depth, -.32, "zwart")]
    G = np.zeros((len(ys), len(pr), 3))
    for i, y in enumerate(ys):
        b = np.exp(-abs((y - hump_y) / hump_w) ** 3)
        back = sweep * (y / w) ** 2
        for j, (x, z, _) in enumerate(pr):
            up = hump * b * (1 if 1 <= j <= 4 else .5 if j == 5 else 0) - drop * (1 - b) * (j < 6)
            fw = -.045 * b * (1 if 2 <= j <= 5 else 0)
            G[i, j] = (xf + x + (fw - back) * (j not in (0, 13)), y, zt + z + up)
    S, sp = _fillet(G, [False] * 5 + [True, True, True, True] + [False] * 5)
    m = grid(S, top)
    k = np.array([pr[int(np.ceil(q - 1e-9))][2] for q in (sp[:-1] + sp[1:]) / 2], dtype=object)[np.tile(np.arange(len(sp) - 1), len(ys) - 1)]
    m.M = np.r_[k, k]
    N = m.N.reshape(len(ys), len(sp), 3)
    if (N[:, 6] * [0, 0, 1]).sum() < 0:
        m.N, m.F, N = -m.N, m.F[:, ::-1], -N
    from scipy.interpolate import RegularGridInterpolator as RG
    gp, gn = RG((ys, sp), S), RG((ys, sp), N)

    def lijn(y0, y1, s0, s1=None, off=.0, n=60):
        q = np.c_[np.linspace(y0, y1, n), np.linspace(s0, s0 if s1 is None else s1, n)]
        nn = gn(q); nn /= np.linalg.norm(nn, axis=1, keepdims=True)
        return gp(q) + nn * off, nn
    o = [auto(m, 40)]
    for s0 in (2.62, 2.80):                                         # double seam along the roll
        p, n = lijn(-w * .985, w * .985, s0, off=.0004, n=160); o.append(stiksels(p, n, mat=stitch))
    p, n = lijn(-w * .985, w * .985, 2.71, off=-.0002, n=120); o.append(tube(p, CIRC(.0009, 6), "zwart", up=(0, 0, 1)))
    for s0, r in ((5.98, .0024), (7.06, .0024)):                    # pin stripes around the inlay
        p, n = lijn(-w * .99, w * .99, s0, off=.0006, n=120); o.append(tube(p, CIRC(r, 10), trim, up=(0, 0, 1)))
    p, n = lijn(-w * .985, w * .985, 8.75, off=.0006, n=160); o.append(stiksels(p, n, mat=stitch))
    for a, b in ((-.80, -.30), (-.22, .22), (.30, .80)):              # defroster slots at the foot of the windscreen
        for s0 in (.80, .86, .92):
            p, n = lijn(a * w, b * w, s0, off=.0004, n=24); o.append(auto(tube(p, RECT(.0050, .0016), "zwart", up=(0, 0, 1))))
        for s0 in (.755, .965):
            p, n = lijn(a * w - .004, b * w + .004, s0, off=.0006, n=24); o.append(auto(tube(p, RECT(.0026, .0022), "grijs", up=(0, 0, 1))))
    c = -np.sign(hump_y or 1) * w * .42
    p, n = lijn(c, c + 1e-3, 1.55, off=.0012, n=2)                   # speaker in the top
    Z = n[0]; X = np.cross([0, 1, 0], Z); X /= np.linalg.norm(X); R_ = np.c_[X, np.cross(Z, X), Z]
    o.append(move(join(auto(lathe([(0, .0016), (.036, .0010), (.038, 0)], "luidspreker", 48, axis="z")), auto(lathe([(.037, 0), (.0385, .0018), (.0415, .0018), (.043, -.002)], "grijs", 48, axis="z"))), R_, p[0]))
    if box_:                                                        # glove box: lid gap, latch
        sd = -np.sign(hump_y or 1)
        a, b = sd * .20, sd * w * .86
        l = np.r_[lijn(a, b, 8.45, off=.0002, n=30)[0], lijn(b, b, 8.45, 10.75, .0002, 16)[0], lijn(b, a, 10.75, off=.0002, n=30)[0], lijn(a, a, 10.75, 8.45, .0002, 16)[0]]
        o.append(tube(l, CIRC(.0017, 6), "zwart", up=(.3, .2, .9), closed=True))
        p, n = lijn((a + b) / 2 - .001, (a + b) / 2, 9.35, off=.0, n=2)
        o.append(move(join(knop(.058, .017, .004, "geborsteld", .0015), knop(.046, .008, .0046, "zwart", .001)), FACE(0), p[0]))
    return join(*o)


def op(part, y, dz=-.106, out=.004, tilt=2):
    """Mount a part on the inlay of the dashboard that was built last, turned along with its sweep."""
    xf, zt, w, sweep = _D
    return move(part, rot("z", -np.degrees(np.arctan(2 * sweep * y / w ** 2))) @ FACE(tilt), (xf + .025 - sweep * (y / w) ** 2 - out, y, zt + dz))


def sequentieel(grip="leer2"):
    """Racing shifter: tall lever with a turned knob, boot and a reverse lock-out ring."""
    S = lambda a, z, x=0.: np.c_[np.array(RECT(a * 1.25, a, .4)) + [x, 0], np.full(len(RECT(a, a, .4)), z)]
    p = np.array([(-.03 * t, 0, .02 + .125 * t) for t in np.linspace(0, 1, 8)])
    return join(frame(.086, .066, .005, .004, "geborsteld"), loft([S(.066 * (1 - .62 * i / 12) + (.003 if i % 2 else 0), .001 + .048 * i / 12, -.010 * i / 12) for i in range(13)], grip, 60), *[schroef(.0034, (x, y, .004)) for x in (-.046, .046) for y in (-.036, .036)],
                auto(tube(p, CIRC(.0065, 18), "chroom", up=(1, 0, 0))), move(auto(lathe([(.007, -.014), (.012, -.012), (.012, -.006), (.0075, -.004)], "accent", 28, axis="z")), t=p[-2]),
                move(auto(lathe([(0, .040), (.013, .040), (.0165, .036), (.0150, .020), (.0165, .004), (.013, .0), (0, 0)], "zwart", 32, axis="z")), rot("y", -13), p[-1] - [0, 0, .008]), move(picture(.017, .017, "vlak"), LIG(13), p[-1] + [-.0075, 0, .0315]))


def console(x0, z0, x1, z1, w0, w1, top="carbon", side="leer", floor=.12, trim="geborsteld", stitch="naad"):
    """Tunnel from the dash (x0) to between the seats (x1): inlaid top plate in a metal border, padded and stitched flanks."""
    n = 60
    x = np.linspace(x0, x1, n)
    s = (x0 - x) / (x0 - x1)
    z = z0 + (z1 - z0) * (3 * s ** 2 - 2 * s ** 3)
    w = w0 + (w1 - w0) * s
    pr = [(1.10, None), (1.04, -.10), (1.0, -.040), (.985, -.018), (.95, -.006), (.90, .0), (.84, .0015), (.80, .0005), (.785, -.005)]
    pr = pr + [(-a, b) for a, b in pr[::-1]]
    G = np.array([[(x[i], a * w[i] * (1.03 if b is None else 1), floor if b is None else z[i] + b) for a, b in pr] for i in range(n)])
    m = grid(G, side)
    k = np.array([side] * 8 + [top] + [side] * 8, dtype=object)[np.tile(np.arange(17), n - 1)]
    m.M = np.r_[k, k]
    if m.N[8::18, 2].sum() < 0:
        m.N, m.F = -m.N, m.F[:, ::-1]
    c = cap(G[-1], (-1, 0, 0), side)
    f = lambda xx: np.interp(-xx, -x, z) - .004
    L = lambda a, dz: np.c_[x, a * w, z + dz]
    o = [auto(m, 40), c]
    for sg in (-1, 1):
        o += [auto(tube(L(sg * .788, -.0022), RECT(.0034, .0050), trim, up=(0, 0, 1))), stiksels(L(sg * .875, .0014), mat=stitch), stiksels(L(sg * .925, -.0022), (0, sg * .4, 1), mat=stitch),
              tube(L(sg * 1.017, -.066), CIRC(.0010, 6), "zwart", up=(0, 0, 1)), stiksels(L(sg * 1.025, -.076), (0, sg, 0), mat=stitch)]
    return join(*o), f, np.degrees(np.arctan2(z0 - z1, x0 - x1))


def door_card(xr, xf, zb, zt, y0, y1, top="dash", mid="leer", low="leer2", trim="geborsteld", glow=None, stitch="naad", cloth=None):
    """Left door panel (inside surface looks to -y): xr..xf, bottom zb, belt zt(x). Padded top, inlay, arm rest with switches,
    leather pull handle, metal door release in its cup, speaker with a metal grille, pocket."""
    X, Z = np.linspace(xr, xf, 64), np.linspace(0, 1, 56)
    G = np.zeros((64, 56, 3))
    f = zt if callable(zt) else (lambda x: zt)
    for i, x in enumerate(X):
        u = (x - xr) / (xf - xr)
        H = f(x) - zb
        z = zb + Z * H
        arm = .060 * np.exp(-((Z - (.58 + .10 * u)) / .065) ** 2) * np.clip((u - .02) * 9, 0, 1) * np.clip((.92 - u) * 5, 0, 1)
        dish = -.022 * np.exp(-((Z - (.36 + .06 * u)) / .13) ** 2)
        pocket = .024 * np.clip((.19 - Z) / .03, 0, 1) * np.clip((Z - .02) / .03, 0, 1) * np.clip((u - .10) * 12, 0, 1) * np.clip((.66 - u) * 12, 0, 1)
        y = y0 + (y1 - y0) * Z - arm - dish - pocket - .02 * np.clip((Z - .9) / .1, 0, 1)
        G[i] = np.c_[np.full(56, x), y, z]
    m = grid(G, mid)
    if m.N[:, 1].sum() > 0:
        m.N, m.F = -m.N, m.F[:, ::-1]
    qu = lambda V: ((V[:, 2] - zb) / (np.array([f(x) for x in V[:, 0]]) - zb), (V[:, 0] - xr) / (xf - xr))
    m.M[:] = cloth or mid                                           # cut along the trim lines: straight material borders
    k = m.inside(lambda V: (lambda q, u: .7253 + .0778 * u - q)(*qu(V))); m.M[k] = top
    k = m.inside(lambda V: (lambda q, u: q - .2873 - .0455 * u)(*qu(V))); m.M[k] = low
    from scipy.interpolate import RegularGridInterpolator as RG
    gi = RG((np.linspace(0, 1, 64), Z), G)
    at = lambda uu, qq, off=0.0: gi((np.clip(uu, 0, 1), qq)) - [0, off, 0]
    line = lambda a, b, qa, qb, off, n=9: np.array([at(a + (b - a) * t, qa + (qb - qa) * t, off) for t in np.linspace(0, 1, n)])
    V_ = rot("x", 90)                                               # a part facing +z now faces the cabin (-y), y up
    L = xf - xr
    o = [m, strip(line(.05, .97, .735, .805, .0035), .020, .006, "carbon" if trim == "carbon" else trim), strip(line(.05, .97, .722, .792, .0035), .0026, .006, glow or "chroom"), strip(line(.06, .94, .29, .33, .0008), .0022, .002, "zwart")]
    for q0, q1, a, b in ((.300, .340, .06, .94), (.755, .825, .04, .97), (.945, .945, .03, .97), (.955, .955, .03, .97)):
        o.append(stiksels(line(a, b, q0, q1, .0006, 60), (0, -1, .2), mat=stitch))
    o.append(stiksels(line(.10, .82, .598, .670, .0004, 60) + [0, 0, .004], (0, -.7, .7), mat=stitch))
    # pull handle: leather sleeve between two metal feet
    p = line(.30, .58, .715, .735, .030)
    p[0] += [0, .034, 0]; p[-1] += [0, .034, 0]
    pc = curve(p, 24)
    o += [auto(tube(pc, RECT(.017, .021, .45), low, up=(0, 0, 1))), stiksels(pc[3:-3] + [0, -.0087, 0], (0, -1, 0), .006, stitch)]
    o += [auto(tube([pc[i], pc[i + 3]], RECT(.0195, .0235, .45), "geborsteld", up=(0, 0, 1))) for i in (1, len(pc) - 5)]
    # door release in a cup
    g = at(.80, .865, .001)
    o += [move(join(kussen(np.array(RECT(.098, .036, .45)), .0035, "geborsteld", .0012), kussen(np.array(RECT(.088, .027, .45)), .0040, "zwart", .001), move(kussen(np.array(RECT(.062, .011, .4)), .012, "chroom", .003), rot("y", -7), (-.008, .001, 0))), V_, g)]
    # window switches lying on the arm rest
    g = at(.68, .69, .0); g[2] += .004; g[1] = at(.68, .652)[1] + .026
    o.append(move(join(kussen(np.array(RECT(.118, .038, .3)), .006, "glans", .0015), *[move(join(knop(.021, .024, .006, "zwart", .0015), knop(.019, .0045, .0082, "geborsteld", .001, (0, .008, 0))), t=(x, 0, .004)) for x in (-.041, -.014, .014, .041)]), rot("y", -3), g))
    # speaker
    g = at(.83, .375, .005)
    r = min(.080, .11 * L)
    o.append(move(join(auto(lathe([(r * .93, .001), (r * .95, .006), (r * 1.02, .007), (r * 1.07, .003), (r * 1.08, -.012)], "geborsteld", 56, axis="z")), auto(lathe([(0, .0058), (r * .5, .0050), (r * .95, .001)], "luidspreker", 48, axis="z")), *[schroef(.0032, (r * 1.0 * np.cos(q), r * 1.0 * np.sin(q), .0062)) for q in np.radians([45, 135, 225, 315])]), V_, g))
    g = at(.955, .90, .003)                                          # tweeter
    o.append(move(join(auto(lathe([(.017, 0), (.018, .003), (.021, .003), (.022, -.004)], "geborsteld", 32, axis="z")), auto(lathe([(0, .003), (.0175, .001)], "luidspreker", 28, axis="z"))), V_, g))
    return join(*o)


def mirror_in(at):
    P = np.array(RECT(.215, .062, .45))
    m = join(kussen(P, .030, "zwart", .012, .002, foot=.97, n=6), move(kussen(P * .955, .0022, "spiegel", .0008), rot("y", 180), (0, 0, .0)), move(knop(.012, .010, .012, "grijs"), rot("x", 90), (0, -.028, .010)))
    return join(move(m, FACE(-12) @ rot("y", 180), at), auto(tube(curve([np.add(at, (.018, 0, .010)), np.add(at, (.050, 0, .030)), np.add(at, (.075, 0, .064))], 8), CIRC(.0085, 14), "zwart", up=(0, 1, 0))))


def pedals(x, y, z, side_="leer"):
    """Drilled metal pads with rubber studs on forged arms, plus a foot rest."""
    o = []
    for dy, h, w in ((.10, .070, .058), (.005, .070, .062), (-.09, .145, .050)):
        n = max(2, int(h / .022))
        pad = [kussen(np.array(RECT(w, h, .18)), .007, "geborsteld", .002)]
        for i in range(n):
            for u in (-.27, .27):
                q = (u * w, (i - (n - 1) / 2) * .0215)
                pad.append(auto(lathe([(0, .0095), (.0042, .0092), (.0055, .0070)] if (i + (u > 0)) % 2 else [(0, .0074), (.0052, .0074), (.0062, .0070)], "rubber" if (i + (u > 0)) % 2 else "zwart", 16, (*q, 0), "z")))
        o.append(move(join(*pad), FACE(28), (x, y + dy, z + .10)))
        o.append(auto(tube(curve([(x + .006, y + dy, z + .10), (x + .05, y + dy, z + .16), (x + .10, y + dy, z + .30)], 8), RECT(.012, .020), "grijs", up=(0, 1, 0))))
    o.append(move(join(kussen(np.array(RECT(.060, .17, .15)), .010, "geborsteld", .002), *[knop(.044, .006, .0125, "rubber", .001, (0, (i - 3) * .021, 0)) for i in range(7)]), FACE(38), (x + .05, y + .185, z + .10)))
    return join(*o)


def tub(xb, xf, z, half, zside=.62, carpet="tapijt", bulk=.86, roofz=1.06, w1=.72, w2=.45, front_z=.74, mat_y=None, stitch="naad"):
    """Closed cockpit: carpet, foot-well sides, front wall and rear bulkhead, so no daylight comes in from below. With bound floor mats."""
    o = [move(plate([(xf, half * .85), (xb, half), (xb, -half), (xf, -half * .85)], .012, carpet), t=(0, 0, z)),
         both(auto(tube([(xb, half, 0), (xf * .5 + xb * .5, half, 0), (xf, half * .85, 0)], [(.006, z), (-.006, z), (-.006, zside), (.006, zside)], carpet))),
         move(plate([(-half, z), (half, z), (half, front_z), (-half, front_z)], .02, "zwart", "x"), t=(xf, 0, 0)),
         move(plate([(-half, z), (half, z), (w1, bulk), (w2, roofz), (-w2, roofz), (-w1, bulk)], .02, "hemel", "x"), t=(xb, 0, 0))]
    P = np.array(RECT(.52, half * .52, .2))
    e = np.c_[P, 0 * P[:, 0] + .016]
    o.append(both(move(join(kussen(P, .014, carpet, .003), tube(e - [0, 0, .003], CIRC(.0042, 8), "leer2", up=(0, 0, 1), closed=True), knop(.062, .026, .0165, "geborsteld", .001, (-.19, 0, 0))), t=(xf - .46, half * .52, z + .004))))
    return join(*o)
