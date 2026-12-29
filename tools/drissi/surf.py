"""Drissi Works cars: surface toolkit (numpy only). A body is a control net of 3D points that a C2 spline goes through;
every detail (window, lamp, intake, panel gap) is a 2D outline from the design sheet cut into that surface, so edges are
sharp while the normals (and so the reflections) stay those of the untouched spline.

Axes: x forward, y left, z up, metres, z=0 on the road. Self-check: python surf.py"""
import numpy as np
from scipy.interpolate import CubicSpline


def _params(P, axis):
    d = np.sqrt(np.linalg.norm(np.diff(P, axis=axis), axis=-1))      # centripetal: no loops where points are close
    d = d.mean(axis=1 - axis)
    return np.r_[0, np.cumsum(d)] / d.sum()


def _eval(t, P, n, crease):
    """Spline along axis 0 of P; at a crease index the curve may bend sharply. n samples per unit of parameter."""
    knots = [0, *sorted(crease), len(t) - 1]
    out, dout = [], []
    for a, b in zip(knots[:-1], knots[1:]):
        m = max(3, int(round(n * (t[b] - t[a]))) + 1)
        s = np.linspace(t[a], t[b], m)
        cs = CubicSpline(t[a:b + 1], P[a:b + 1], bc_type="natural") if b - a > 1 else None
        v = cs(s) if cs else P[a] + (s - t[a])[(...,) + (None,) * (P.ndim - 1)] / (t[b] - t[a]) * (P[b] - P[a])
        out.append(v if a == 0 else v[1:])
    return np.concatenate(out)


class Mesh:
    def __init__(self, V, N, F, M=None):
        self.V, self.N, self.F = V, N, F
        self.M = np.array(["paint"] * len(F), dtype=object) if M is None else M

    def cut(self, d, eps=1e-5):
        """Split the triangles along d=0 (d: a value per vertex). Returns d for the new vertex list."""
        d = np.where(np.abs(d) < eps, eps, d)
        s = d[self.F] > 0
        n = s.sum(1)
        keep = (n == 0) | (n == 3)
        F, M = self.F[~keep], self.M[~keep]
        if not len(F):
            return d
        s = s[~keep]
        lone = np.where(s.sum(1) == 1, s.argmax(1), (~s).argmax(1))      # the corner that is alone on its side
        r = np.arange(len(F))
        a, b, c = F[r, lone], F[r, (lone + 1) % 3], F[r, (lone + 2) % 3]
        e = np.sort(np.r_[np.c_[a, b], np.c_[a, c]], 1)
        u, inv = np.unique(e, axis=0, return_inverse=True)
        inv = inv.reshape(-1)
        t = (d[u[:, 0]] / (d[u[:, 0]] - d[u[:, 1]]))[:, None]
        nv = len(self.V)
        lerp = lambda A: A[u[:, 0]] * (1 - t) + A[u[:, 1]] * t
        nn = lerp(self.N)
        nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-12
        ab, ac = nv + inv[:len(F)], nv + inv[len(F):]
        self.V, self.N = np.r_[self.V, lerp(self.V)], np.r_[self.N, nn]
        self.F = np.r_[self.F[keep], np.c_[a, ab, ac], np.c_[ab, b, c], np.c_[ab, c, ac]]
        self.M = np.r_[self.M[keep], M, M, M]
        return np.r_[d, np.zeros(len(u))]

    def inside(self, field, where=None):
        """Cut along field(V)=0 and return the mask of faces with field<0 (and where(centre, normal) true)."""
        d = field(self.V)
        if where is not None:      # only touch the triangles the outline is meant for
            c, n = self.centres()
            far = ~where(c, n)
            F, M = self.F[far], self.M[far]
            self.F, self.M = self.F[~far], self.M[~far]
            self.cut(d)
            k = len(self.F)
            self.F, self.M = np.r_[self.F, F], np.r_[self.M, M]
            m = field(self.V[self.F].mean(1)) < 0
            m[k:] = False
            return m
        self.cut(d)
        return field(self.V[self.F].mean(1)) < 0

    def centres(self):
        return self.V[self.F].mean(1), self.N[self.F].mean(1)

    def sink(self, mask, depth, mat=None, wall=None, along=None):
        """Push the masked faces in by depth (m) with walls around them: a real recess."""
        F = self.F[mask]
        if not len(F):
            return
        E = np.r_[F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]
        key = {tuple(e) for e in E}
        rim = np.array([e for e in E if (e[1], e[0]) not in key])
        used = np.unique(F)
        new = np.full(len(self.V), -1)
        new[used] = len(self.V) + np.arange(len(used))
        dirn = -self.N[used] if along is None else np.tile(np.asarray(along, float), (len(used), 1))
        if along is not None and along[1]:
            dirn[:, 1] *= np.sign(self.V[used, 1])
        self.V = np.r_[self.V, self.V[used] + dirn * depth]
        self.N = np.r_[self.N, self.N[used]]
        if mat:
            self.M[mask] = mat
        self.F[mask] = new[F]
        a, b = rim[:, 0], rim[:, 1]
        q = np.r_[self.V[a], self.V[b], self.V[new[b]], self.V[new[a]]]
        n = np.cross(self.V[b] - self.V[a], self.V[new[a]] - self.V[a])
        n = -n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)
        k, m = len(self.V), len(rim)
        self.V, self.N = np.r_[self.V, q], np.r_[self.N, -n, -n, -n, -n]
        i = k + np.arange(m)
        self.F = np.r_[self.F, np.c_[i, i + 2 * m, i + m], np.c_[i, i + 3 * m, i + 2 * m]]
        self.F[-2 * m:] = self.F[-2 * m:][:, [0, 2, 1]]
        self.M = np.r_[self.M, np.array([wall or mat or "zwart"] * (2 * m), dtype=object)]

    def drop(self, mask):
        self.F, self.M = self.F[~mask], self.M[~mask]

    def take(self, mask):
        return Mesh(self.V, self.N, self.F[mask].copy(), self.M[mask].copy())


def join(*ms):
    k, V, N, F, M = 0, [], [], [], []
    for m in ms:
        V.append(m.V); N.append(m.N); F.append(m.F + k); M.append(m.M)
        k += len(m.V)
    return Mesh(np.concatenate(V), np.concatenate(N), np.concatenate(F), np.concatenate(M))


def grid(S, mat="paint", flip=False, close=False):
    """Grid of points (a,b,3) -> Mesh, normals from the grid itself."""
    A = np.gradient(S, axis=0)
    B = np.gradient(S, axis=1)
    if close:
        B = (np.roll(S, -1, 1) - np.roll(S, 1, 1)) / 2
        S, A, B = (np.concatenate([X, X[:, :1]], 1) for X in (S, A, B))
    N = np.cross(A, B)
    N /= np.linalg.norm(N, axis=2, keepdims=True) + 1e-12
    a, b = S.shape[:2]
    i = np.arange(a * b).reshape(a, b)
    p, q, r, s = (x.reshape(-1) for x in (i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]))
    F = np.r_[np.c_[p, q, r], np.c_[p, r, s]]
    if flip:
        F, N = F[:, ::-1], -N
    return Mesh(S.reshape(-1, 3), N.reshape(-1, 3), F, np.array([mat] * len(F), dtype=object))


def net(P, step=0.02, mat="paint", crease_u=(), crease_v=(), mirror=True):
    """Control net P[i][k]=(x,y,z), k=0 on the centre line -> smooth two-sided surface with outward normals."""
    P = np.asarray(P, float)
    if mirror:
        K = P.shape[1]
        P = np.concatenate([P[:, :0:-1] * [1, -1, 1], P], 1)
        crease_v = [c + K - 1 for c in crease_v] + [K - 1 - c for c in crease_v if c]
    tu, tv = _params(P, 0), _params(P, 1)
    Lu = np.linalg.norm(np.diff(P, axis=0), axis=2).sum(0).max()
    Lv = np.linalg.norm(np.diff(P, axis=1), axis=2).sum(1).max()
    S = _eval(tu, P, Lu / step, crease_u)
    S = _eval(tv, S.transpose(1, 0, 2), Lv / step, crease_v).transpose(1, 0, 2)
    m = grid(S, mat)
    c = m.V - m.V.mean(0)
    if (m.N * c).sum() < 0:
        m.N, m.F = -m.N, m.F[:, ::-1]
    return m


# ---- 2D outlines ----
def rounded(pts, r=0.0, n=6):
    """Closed polygon with corners rounded to radius r (a number or one per corner)."""
    P = np.asarray(pts, float)
    R = np.broadcast_to(r, len(P))
    out = []
    for i in range(len(P)):
        p, a, b = P[i], P[i - 1], P[(i + 1) % len(P)]
        da, db = a - p, b - p
        la, lb = np.linalg.norm(da), np.linalg.norm(db)
        h = min(R[i], la * .49, lb * .49)
        if h <= 0:
            out.append(p[None])
            continue
        t = np.linspace(0, 1, n)[:, None]
        out.append((1 - t) ** 2 * (p + da / la * h) + 2 * t * (1 - t) * p + t ** 2 * (p + db / lb * h))
    return np.concatenate(out)


def smooth(pts, n=12):
    """Closed smooth curve through the points."""
    P = np.asarray(pts, float)
    P = np.r_[P, P[:1]]
    t = np.r_[0, np.cumsum(np.sqrt(np.linalg.norm(np.diff(P, axis=0), axis=1)))]
    return CubicSpline(t, P, bc_type="periodic")(np.linspace(0, t[-1], n * (len(P) - 1), endpoint=False))


AX = dict(side=(0, 2), front=(1, 2), top=(0, 1))


def outline(poly, view, grow=0.0):
    """Signed distance (negative inside) to a 2D outline seen from side (x,z), front/rear (|y|,z) or top (x,|y|)."""
    P = np.asarray(poly, float)
    A, B = P, np.roll(P, -1, 0)
    ax = AX[view]

    def f(V):
        q = V[:, ax].copy()
        if view != "side":
            i = ax.index(1)
            q[:, i] = np.abs(q[:, i])
        best = np.full(len(q), np.inf)
        ins = np.zeros(len(q), bool)
        for a, b in zip(A, B):
            e = b - a
            w = q - a
            t = np.clip(w @ e / (e @ e + 1e-18), 0, 1)
            best = np.minimum(best, ((w - t[:, None] * e) ** 2).sum(1))
            c = (a[1] > q[:, 1]) != (b[1] > q[:, 1])
            with np.errstate(divide="ignore", invalid="ignore"):
                ins ^= c & (q[:, 0] < (b[0] - a[0]) * (q[:, 1] - a[1]) / (b[1] - a[1]) + a[0])
        return np.where(ins, -1, 1) * np.sqrt(best) - grow
    return f


def disc(cx, cz, r):
    return lambda V: np.hypot(V[:, 0] - cx, V[:, 2] - cz) - r


def curve(pts, n=40, crease=()):
    """Smooth open 3D curve through the points."""
    P = np.asarray(pts, float)
    t = _params(P[:, None], 0)
    return _eval(t, P, n, crease)


def tube(path, prof, mat, scale=None, up=(0, 0, 1), closed=False, caps=True):
    """Sweep a closed 2D profile (side, up) along a 3D path."""
    C, prof = np.asarray(path, float), np.asarray(prof, float)
    T = (np.roll(C, -1, 0) - np.roll(C, 1, 0)) if closed else np.gradient(C, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    S = np.cross(np.asarray(up, float), T)
    S /= np.linalg.norm(S, axis=1, keepdims=True) + 1e-12
    U = np.cross(T, S)
    k = np.ones(len(C)) if scale is None else np.asarray(scale, float)
    G = C[:, None] + (S[:, None] * prof[None, :, :1] + U[:, None] * prof[None, :, 1:]) * k[:, None, None]
    if closed:
        G = np.concatenate([G, G[:1]])
    m = grid(G, mat, close=True)
    c = m.V - np.repeat(np.r_[C, C[:1]] if closed else C, len(prof) + 1, 0)
    if (m.N * c).sum() < 0:
        m.N, m.F = -m.N, m.F[:, ::-1]
    if closed or not caps:
        return m
    return join(m, cap(G[0], -T[0], mat), cap(G[-1], T[-1], mat))


def cap(ring, n, mat):
    c = ring.mean(0)
    k = len(ring)
    V = np.r_[ring, c[None]]
    i = np.arange(k)
    F = np.c_[i, (i + 1) % k, np.full(k, k)]
    if np.cross(V[F[:, 1]] - V[F[:, 0]], c - V[F[:, 0]]).sum(0) @ n < 0:
        F = F[:, ::-1]
    return Mesh(V, np.tile(np.asarray(n, float), (k + 1, 1)), F, np.array([mat] * k, dtype=object))


def lathe(prof, mat, n=64, at=(0, 0, 0), axis="y"):
    """Turn a profile [(radius, offset along the axis)] around the y axis (wheels) or z axis."""
    p = np.asarray(prof, float)
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    x, z, y = p[:, None, 0] * np.cos(a), p[:, None, 0] * np.sin(a), np.repeat(p[:, 1:], n, 1)
    S = np.stack([x, y, z] if axis == "y" else [x, z, y], -1) + np.asarray(at, float)
    return grid(S, mat, close=True, flip=axis == "y")


def move(m, R=None, t=(0, 0, 0), flip_y=False):
    V, N, F = m.V.copy(), m.N.copy(), m.F.copy()
    if flip_y:
        V[:, 1] *= -1; N[:, 1] *= -1; F = F[:, ::-1]
    if R is not None:
        V, N = V @ np.asarray(R).T, N @ np.asarray(R).T
    return Mesh(V + np.asarray(t, float), N, F, m.M.copy())


def both(m):
    """The part and its mirror image on the other side."""
    return join(m, move(m, flip_y=True))


def rot(axis, deg):
    c, s = np.cos(np.radians(deg)), np.sin(np.radians(deg))
    return np.array({"x": [[1, 0, 0], [0, c, -s], [0, s, c]], "y": [[c, 0, s], [0, 1, 0], [-s, 0, c]],
                     "z": [[c, -s, 0], [s, c, 0], [0, 0, 1]]}[axis])


def area(m):
    a, b, c = (m.V[m.F[:, i]] for i in range(3))
    return np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2


if __name__ == "__main__":
    P = [[(x, y, 1 - .2 * x * x - .2 * y * y) for y in (0, .5, 1)] for x in (1, .5, 0, -.5, -1)]
    m = net(P, .05)
    a0 = area(m).sum()
    ins = m.inside(outline(rounded([(-.3, .2), (.3, .2), (.3, .6), (-.3, .6)], .05), "top"))
    assert abs(area(m).sum() - a0) < 1e-9, "cutting must not change the surface"
    flat = area(Mesh(m.V * [1, 1, 0], m.N, m.F[ins])).sum()
    assert abs(flat - 2 * .24) < .01, flat
    assert (m.N[:, 2] > 0).all()
    fn = np.cross(m.V[m.F[:, 1]] - m.V[m.F[:, 0]], m.V[m.F[:, 2]] - m.V[m.F[:, 0]])
    assert (fn[:, 2] > -1e-12).all(), "faces must look outwards"
    z0 = m.V[m.F[ins]][..., 2].mean()
    m.sink(ins, .1, "glas")
    assert abs(z0 - m.V[m.F[:len(ins)][ins]][..., 2].mean() - .1) < .01 and (m.M == "glas").any()
    t = tube([(0, 0, 0), (0, 0, 1)], [(.1, 0), (0, .1), (-.1, 0), (0, -.1)], "x", up=(1, 0, 0))
    assert abs((t.V[t.F[:, 0]] * np.cross(t.V[t.F[:, 1]], t.V[t.F[:, 2]])).sum() / 6 - .02) < 1e-6, "tube closed, outward"
    w = lathe([(.0, .1), (.3, .1), (.3, -.1), (.0, -.1)], "x", 128)
    print("wheel volume", (w.V[w.F[:, 0]] * np.cross(w.V[w.F[:, 1]], w.V[w.F[:, 2]])).sum() / 6)
    print("ok")
