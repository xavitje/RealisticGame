"""From smooth surfaces to a car: arches with a folded edge, liners, floor, glazed cabin with a lining, panel gaps."""
from parts import *


def arches(b, hubs, R, gap=.03, inner=.56, fold=.035, mat="paint", flare=None):
    """Cut the wheel openings, fold the edge inwards and put a dark liner behind them."""
    o = []
    for x in hubs:
        m = b.inside(disc(x, R, R + gap), lambda c, n: (np.abs(c[:, 0] - x) < R + .25) & (np.abs(c[:, 1]) > inner))
        k = len(m)
        b.sink(m, fold, None, mat, along=(0, -1, 0))
        b.drop(np.r_[m, np.zeros(len(b.F) - k, bool)])
        c = b.V[b.F].mean(1)                                         # the open lower edge got a fold too: a strip across the wheel
        b.drop((np.hypot(c[:, 0] - x, c[:, 2] - R) < R + gap - .008) & (np.abs(c[:, 1]) > inner))
        a = np.linspace(-.35, np.pi + .35, 40)
        r = R + gap + .012
        for sg in (1, -1):
            g = np.array([[(x + r * np.cos(q), sg * y, max(R + r * np.sin(q), .10)) for y in (inner - .06, .70, .80, .90)] for q in a])
            hit = grid(g, "zwart")
            if (hit.N * (hit.V - [x, 0, R])).sum() > 0:
                hit.N, hit.F = -hit.N, hit.F[:, ::-1]
            o.append(hit)
            c = np.r_[g[:, 0]]
            o.append(cap(c, (0, sg, 0), "zwart"))
    return join(*o)


def trim_wide(liner, b, hubs, R, margin=.012):
    """Keep the liners inside the bodywork: clamp their outer edge to the local half width."""
    v = b.V[(b.V[:, 2] > .2) & (b.V[:, 2] < .75)]
    for x in np.unique(np.round(liner.V[:, 0], 2)):
        near = v[np.abs(v[:, 0] - x) < .05]
        if len(near):
            w = np.abs(near[:, 1]).max() - margin
            i = np.abs(liner.V[:, 0] - x) < .0051
            liner.V[i, 1] = np.clip(liner.V[i, 1], -w, w)


def footprint(C, inset=.02):
    """Outline on the ground of the cabin surface: front row, belt, rear row (x, |y|)."""
    C = [[tuple(p) for p in r] for r in C]
    p = [(q[0], q[1]) for q in C[0]] + [(r[-1][0], r[-1][1]) for r in C[1:]] + [(q[0], q[1]) for q in C[-1][-2::-1]]
    P = np.array(p + [(x, -y) for x, y in p[::-1] if y > 1e-6])
    e = curve(np.r_[[(x, y, 0) for x, y in p]], 160)[:, :2]
    return outline(np.r_[e, [[e[-1, 0], -1], [e[0, 0], -1]]], "top", -inset)


def lining(c, glass=("glas", "glas_donker"), t=.018, mat="hemel"):
    """Inside skin behind everything that is not glass: roof lining and pillars."""
    k = ~np.isin(c.M, glass)
    return Mesh(c.V - c.N * t, -c.N, c.F[k][:, ::-1], np.array([mat] * k.sum(), dtype=object))


def paint_in(m, poly, view, mat, where=None, grow=0.0):
    k = m.inside(outline(poly, view, grow), where)
    m.M[k] = mat
    return k


def gap(m, poly, view, w=.0035, d=.008, where=None, mat="zwart"):
    """Panel gap: a real groove along a closed outline."""
    f = outline(poly, view)
    band = lambda V: np.abs(f(V)) - w / 2
    a = lambda V: f(V) - w / 2
    m.inside(a, where)
    m.inside(lambda V: f(V) + w / 2, where)
    c, n = m.centres()
    k = band(c) < 0
    if where is not None:
        k &= where(c, n)
    m.sink(k, d, mat, mat)


def recess(m, poly, view, d, mat="zwart", wall=None, where=None, along=None):
    k = m.inside(outline(poly, view), where)
    m.sink(k, d, mat, wall, along)
    return k


def merk(b, x, z, h, mat="chroom", text="DW"):
    """Badge on the nose, laid on the skin."""
    k = np.flatnonzero((np.abs(b.V[:, 1]) < .02) & (b.N[:, 0] > .02))
    i = k[np.argmin((b.V[k, 0] - x) ** 2 + (b.V[k, 2] - z) ** 2)]
    n = b.N[i]
    return badge((b.V[i, 0] + .001 * n[0], 0, b.V[i, 2] + .001 * n[2]), text, h, mat, rot("y", -np.degrees(np.arctan2(n[2], n[0]))))


EXTRA = []                                                          # loose parts made while cutting; build() collects them


def lamp(m, house, light, view, where, d=.012, mat="lamp_voor", glass=True):
    """Housing sunk into the skin with lit elements, projector lenses and a clear cover that keeps the shape of the body."""
    k = m.inside(outline(house, view), where)
    u, inv = np.unique(m.F[k], return_inverse=True)
    cover = Mesh(m.V[u] - m.N[u] * .0008, m.N[u].copy(), inv.reshape(-1, 3), np.array(["glas"] * k.sum(), dtype=object))
    recess(m, house, view, d + .016, "lamp_huis", "zwart", where)
    for l in light:
        paint_in(m, l, view, mat, where)
    if not glass or view != "front":
        return
    H = np.asarray(house)
    y0, y1 = H[:, 0].min(), H[:, 0].max()
    o = [cover]
    from scipy.spatial import cKDTree
    T = cKDTree(cover.V[:, 1:])
    inside, lit = outline(house, view), [outline(l, view) for l in light]
    g = np.array([(0, y, z) for y in np.linspace(y0, y1, 60) for z in np.linspace(H[:, 1].min(), H[:, 1].max(), 30)])
    free = np.minimum(-inside(g), np.min([f(g) for f in lit], 0)) if light else -inside(g)      # room around each spot, outside the strip light
    for _ in range(3):
        i = int(np.argmax(free))
        r = min(.017, free[i] * .85)
        if r < .006:
            break
        j = T.query(g[i, 1:])[1]
        n, p = cover.N[j], cover.V[j]
        Z = (n + [2, 0, 0]) / np.linalg.norm(n + [2, 0, 0])
        X = np.cross([0, 0, 1], Z); X /= np.linalg.norm(X)
        q = np.linspace(0, np.pi / 2, 8)
        lens = join(auto(lathe([(r * 1.0, -.014), (r, -.002), (r * .93, .0), (r * .84, -.003)], "chroom", 32, axis="z")), lathe(np.c_[r * .85 * np.sin(q), r * .45 * np.cos(q) - .006], "koplens", 28, axis="z"))
        o.append(both(move(lens, np.c_[X, np.cross(Z, X), Z], p - n * .010)))
        free = np.minimum(free, np.hypot(g[:, 1] - g[i, 1], g[:, 2] - g[i, 2]) - r * 1.25)
    EXTRA.extend(o)


def wissers(c, n=2):
    """Wipers parked along the foot of the windscreen, resting on the glass."""
    from scipy.interpolate import LinearNDInterpolator
    f = c.F[(c.M == "glas") | (c.M == "glas_donker")]
    k = np.unique(f)
    k = k[(c.N[k, 0] > .10) & (c.N[k, 2] > .2)]
    V = c.V[k]
    k, V = k[V[:, 0] > V[:, 0].max() - .75], V[V[:, 0] > V[:, 0].max() - .75]
    z, half = LinearNDInterpolator(V[:, :2], V[:, 2]), np.abs(V[:, 1]).max()
    foot = lambda y: V[np.abs(V[:, 1] - y) < .03][:, 0].max()
    o = []
    for a, b in ([(.62, -.06), (-.02, -.70)] if n == 2 else [(.60, -.55)]):
        ys = np.linspace(a, b, 26) * half
        x = np.array([foot(y) for y in ys])
        x = np.polyval(np.polyfit(ys, x, 3), ys) - np.linspace(.022, .070, 26)
        p = np.c_[x, ys, z(np.c_[x, ys])]
        p = p[~np.isnan(p[:, 2])]
        if len(p) < 8:
            continue
        o += [auto(tube(p + [0, 0, .003], RECT(.005, .008), "rubber", up=(0, 0, 1))), auto(tube(p + [0, 0, .010], RECT(.012, .006), "zwart", scale=.55 + .45 * np.sin(np.linspace(.15, np.pi - .15, len(p))), up=(0, 0, 1)))]
        m_ = p[len(p) // 2]
        piv = p[0] + [foot(p[0, 1]) - p[0, 0] + .015, 0, 0]; piv[2] -= .012
        o.append(auto(tube(curve([piv, piv * .5 + m_ * .5 + [0, 0, .022], m_ + [0, 0, .016]], 10), RECT(.016, .007), "zwart", scale=np.linspace(1.2, .8, len(curve([piv, piv * .5 + m_ * .5 + [0, 0, .022], m_ + [0, 0, .016]], 10))), up=(0, 0, 1))))
        o.append(auto(lathe([(0, .012), (.010, .011), (.013, .006), (.013, -.01)], "zwart", 20, piv, "z")))
    return o


def kenteken(P, z, back=True):
    """Dutch plate in a black holder, flat against the furthest point of the nose or tail at height z."""
    V = np.concatenate([P[k].V for k in ("body", "ext")])
    s = -1 if back else 1
    k = (np.abs(V[:, 1]) < .255) & (np.abs(V[:, 2] - z) < .05)
    x = s * (s * V[k][:, 0]).max() + s * .010
    R_ = np.array([[0, 0, s], [s, 0, 0], [0, 1, 0]], float)
    pl = join(plate(RECT(.532, .122, .1), .012, "zwart"), picture(.520, .110, "plaat", (0, 0, .0068)))
    return move(pl, R_, (x, 0, z))


front = lambda x0: (lambda c, n: (c[:, 0] > x0) & (n[:, 0] > .05))
rear = lambda x0: (lambda c, n: (c[:, 0] < x0) & (n[:, 0] < -.05))
side = lambda y0=.3, ny=.15: (lambda c, n: (np.abs(c[:, 1]) > y0) & (np.abs(n[:, 1]) > ny))
topw = lambda nz=.2: (lambda c, n: n[:, 2] > nz)


def floor(xs, half, z, mat="zwart"):
    p = [(x, h) for x, h in zip(xs, half)]
    return plate(p + [(x, -h) for x, h in p[::-1]], .012, mat) if z is None else move(plate(p + [(x, -h) for x, h in p[::-1]], .012, mat), t=(0, 0, z))


def louvre(m, x0, x1, n, yin, yout, slant=.05, frac=.55, d=.03, where=None, mat="zwart"):
    """Row of n slanted vents in a top surface, both sides."""
    for i in range(n):
        x = x0 + (x1 - x0) * (i + .1) / n
        w = (x1 - x0) / n * frac
        a, b = (yin(x), yout(x)) if callable(yin) else (yin, yout)
        recess(m, rounded([(x, a), (x + w, a), (x + w + slant, b), (x + slant, b)], .008), "top", d, mat, None, where)


def skin(m, poly, view, where=None):
    """Height of the skin inside an outline as a function of the 2D view coordinates."""
    from scipy.interpolate import LinearNDInterpolator, NearestNDInterpolator
    f, ax = outline(poly, view), AX[view]
    c, n = m.centres()
    s = f(c) < -.001
    if where is not None:
        s &= where(c, n)
    V = m.V[np.unique(m.F[s])]
    o3 = ({0, 1, 2} - set(ax)).pop()
    if view != "side":
        V = V[V[:, 1] > -.02]
    else:
        V = V[V[:, 1] > 0]
    q, u = np.unique(np.round(V[:, ax], 4), axis=0, return_index=True)
    L, K = LinearNDInterpolator(q, V[u][:, o3]), NearestNDInterpolator(q, V[u][:, o3])

    def h(p):
        z = L(p)
        return np.where(np.isnan(z), K(p), z)
    h.off = lambda p: np.linalg.norm(q[K.tree.query(p)[1]] - p, axis=1)      # distance to the nearest point of the skin
    return h, f, ax, o3


def ribs(m, poly, view, lines, r, mat, lift=.0, where=None):
    """Real bars laid over a (sunken) part of the skin, both sides. lines: 2D polylines in the view; clipped to poly."""
    h, f, ax, o3 = skin(m, poly, view, where)
    out = []
    for l in lines:
        l = np.asarray(l, float)
        t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(l, axis=0), axis=1))]
        k = np.r_[np.arange(0, t[-1], .012), t[-1]]
        l = np.c_[np.interp(k, t, l[:, 0]), np.interp(k, t, l[:, 1])]
        P3 = np.zeros((len(l), 3))
        P3[:, ax] = l
        inn = (f(P3) < 0) & (h.off(l) < .018)                        # never past the edge of the car
        for run in np.split(np.arange(len(l)), np.where(np.diff(inn.astype(int)))[0] + 1):
            if not inn[run[0]] or len(run) < 3:
                continue
            p = P3[run]
            p[:, o3] = h(l[run]) + lift
            if len(p) > 5:
                p = p[np.unique(np.r_[np.arange(0, len(p), 2), len(p) - 1])]
            up = [0, 0, 0]; up[o3] = 1
            out.append(tube(p, [(r, 0), (0, r), (-r, 0), (0, -r)], mat, up=up))
    return both(join(*out))


def cells(m, poly, view, d, mat, where=None, lift=.0012, fade=.10):
    """Hexagonal cells woven into the skin, fading out to the edge of the outline (Anima)."""
    h, f, ax, o3 = skin(m, poly, view, where)
    P = np.asarray(poly, float)
    a, b = P.min(0), P.max(0)
    out = []
    for j, y in enumerate(np.arange(a[1], b[1], d * .87)):
        for x in np.arange(a[0] + (j % 2) * d / 2, b[0], d):
            p = np.zeros((1, 3)); p[0, ax] = (x, y)
            s = np.clip(-f(p)[0] / fade, 0, 1)
            if s < .12:
                continue
            q = np.zeros((6, 3))
            w = np.radians(30 + 60 * np.arange(6))
            q[:, ax] = np.c_[x + np.cos(w) * d * .46 * s, y + np.sin(w) * d * .46 * s]
            q[:, o3] = h(q[:, ax])
            n = np.cross(q[2] - q[0], q[4] - q[0]); n /= np.linalg.norm(n) + 1e-12
            n *= np.sign(n[o3]) if view != "front" else np.sign(n[0])
            out.append(cap(q + n * lift, n, mat))
    return both(join(*out))


def weave(x0, x1, z0, z1, d, wave=0.0, slope=1.0):
    """Two families of diagonal (slightly wavy) lines: the printed Drissi lattice."""
    s = np.linspace(-.5, 1.5, 60)
    H, o = (z1 - z0), []
    for k in np.arange(x0 - 2 * H / slope, x1 + 2 * H / slope, d):
        for sg in (1, -1):
            o.append(np.c_[k + sg * s * H / slope + wave * np.sin(s * H / d * np.pi), z0 + s * H])
    return o


def settle(c, b, C, depth=.006, reach=.07):
    """Let the edge of the cabin follow the bodywork exactly, just below it, so there is no slit along the glass."""
    from scipy.interpolate import LinearNDInterpolator
    d = -footprint(C, 0)(c.V)                                    # distance to the edge, seen from above
    k = np.where(b.N[:, 2] > .15)[0]
    q, u = np.unique(np.round(b.V[k][:, :2], 4), axis=0, return_index=True)
    top = LinearNDInterpolator(q, b.V[k][u][:, 2])
    e = d < .012
    from scipy.spatial import cKDTree
    z = top(c.V[e][:, :2])
    ok = ~np.isnan(z)
    dz = c.V[e][ok][:, 2] - (z[ok] - depth)
    w, i = cKDTree(c.V[e][ok][:, :2]).query(c.V[:, :2], k=6)
    w = 1 / (w + .01) ** 2
    c.V[:, 2] -= (dz[i] * w).sum(1) / w.sum(1) * np.exp(-(np.maximum(d, 0) / reach) ** 1.5)


def verfijn(m, x, z, w, h, n=2):
    """Split the side triangles around a small detail in four, n times, so its outline cuts cleanly."""
    for _ in range(n):
        c = m.V[m.F].mean(1)
        k = (np.abs(c[:, 0] - x) < w / 2 + .03) & (np.abs(c[:, 2] - z) < h / 2 + .03) & (np.abs(c[:, 1]) > .5)
        F = m.F[k]
        e, inv = np.unique(np.sort(np.r_[F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]], 1), axis=0, return_inverse=True)
        a, b, d = (len(m.V) + inv.reshape(-1)).reshape(3, -1)
        N = m.N[e].mean(1)
        m.V, m.N = np.r_[m.V, m.V[e].mean(1)], np.r_[m.N, N / np.linalg.norm(N, axis=1, keepdims=True)]
        m.F = np.r_[m.F[~k], np.c_[F[:, 0], a, d], np.c_[a, F[:, 1], b], np.c_[d, b, F[:, 2]], np.c_[a, b, d]]
        m.M = np.r_[m.M[~k], np.tile(m.M[k], 4)]


move2 = lambda P, x, y: np.asarray(P) + [x, y]


def build(C, step=.02):
    """Build a car module and tuck the front of its dashboard under the windscreen. Use this, not C.build()."""
    from scipy.interpolate import LinearNDInterpolator, NearestNDInterpolator
    EXTRA.clear()
    P = C.build(step)
    S = getattr(C, "SPEC", {})
    for x, z, w, h_ in S.get("luikjes", ()):                       # flush door handle and filler flap: grooves in the skin
        verfijn(P["body"], x, z, w, h_)
        gap(P["body"], move2(rounded([(-w / 2, -h_ / 2), (w / 2, -h_ / 2), (w / 2, h_ / 2), (-w / 2, h_ / 2)], min(w, h_) * .35), x, z), "side", .004, .006, side(.5, .3))
    e = [*EXTRA, *(wissers(P["cabin"], S.get("wissers", 2)) if S.get("wissers", 2) else []), *[kenteken(P, z, b) for b, z in S.get("platen", ())]]
    P["ext"] = join(P["ext"], *e)
    r = np.asarray(C.CABIN[0], float) + [-.03, 0, -.045]             # seal under the foot of the windscreen: no daylight past the ends of the dashboard
    r = np.r_[r, np.asarray(C.CABIN[1], float)[-1:] + [0, -.012, -.040]]
    P["interior"] = join(P["interior"], both(tube(curve(r, 30), [(.03 * np.cos(q), .03 * np.sin(q)) for q in np.linspace(0, 2 * np.pi, 10, endpoint=False)], "zwart", up=(0, 0, 1))))
    c, i, front = P["cabin"], P["interior"], C.CABIN[0][0][0]
    k = c.N[:, 2] > .05
    q, z = np.round(c.V[k][:, :2], 5), c.V[k][:, 2]
    top = LinearNDInterpolator(q, z)(i.V[:, :2])
    top = np.where(np.isnan(top), NearestNDInterpolator(q, z)(i.V[:, :2]), top) - .025      # corners beside the glass follow its edge
    hit = (i.V[:, 0] > front - .35) & (i.V[:, 2] > top) & (i.V[:, 2] < top + .10)
    i.V[hit, 2] = top[hit]
    return P
