"""Numpy mesh building: everything in the film is modelled in code, so geometry is kept as plain arrays."""

import numpy as np
from numba import njit, prange

UP = np.array([0.0, 0.0, 1.0])


def norm(a, axis=-1):
    return a / (np.linalg.norm(a, axis=axis, keepdims=True) + 1e-12)


class Geo:
    """Accumulates triangles/quads with a material index and per-vertex float attributes."""

    def __init__(self):
        self.V = []
        self.T = []
        self.Q = []
        self.TM = []
        self.QM = []
        self.n = 0
        self.A = {}

    def add(self, V, tris=None, quads=None, mat=0, **attrs):
        V = np.asarray(V, float).reshape(-1, 3)
        o = self.n
        self.V.append(V)
        self.n += len(V)
        if tris is not None and len(tris):
            t = np.asarray(tris, int).reshape(-1, 3) + o
            self.T.append(t)
            self.TM.append(np.broadcast_to(np.asarray(mat, int), (len(t),)).copy())
        if quads is not None and len(quads):
            q = np.asarray(quads, int).reshape(-1, 4) + o
            self.Q.append(q)
            self.QM.append(np.broadcast_to(np.asarray(mat, int), (len(q),)).copy())
        for k in set(self.A) | set(attrs):
            lst = self.A.setdefault(k, [])
            have = sum(len(x) for x in lst)
            if have < o:
                shp = np.shape(attrs[k])[1:] if k in attrs and np.ndim(attrs[k]) > 1 else ()
                lst.append(np.zeros((o - have,) + shp))
            v = attrs.get(k)
            if v is None:
                shp = lst[0].shape[1:]
                lst.append(np.zeros((len(V),) + shp))
            else:
                v = np.asarray(v, float)
                if v.ndim == 0:
                    v = np.full(len(V), float(v))
                lst.append(np.broadcast_to(v, (len(V),) + v.shape[1:]).copy())
        return self

    def merge(self, g, M=None, mat_offset=0, **attrs):
        V, T, Q, TM, QM, A = g.arrays()
        if M is not None:
            M = np.asarray(M, float)
            V = V @ M[:3, :3].T + M[:3, 3]
        A = dict(A)
        for k, v in attrs.items():
            A[k] = np.broadcast_to(np.asarray(v, float), (len(V),)).copy()
        o = self.n
        self.add(V, **A)
        if len(T):
            self.T.append(T + o)
            self.TM.append(TM + mat_offset)
        if len(Q):
            self.Q.append(Q + o)
            self.QM.append(QM + mat_offset)
        return self

    def arrays(self):
        V = np.concatenate(self.V) if self.V else np.zeros((0, 3))
        T = np.concatenate(self.T) if self.T else np.zeros((0, 3), int)
        Q = np.concatenate(self.Q) if self.Q else np.zeros((0, 4), int)
        TM = np.concatenate(self.TM) if self.TM else np.zeros(0, int)
        QM = np.concatenate(self.QM) if self.QM else np.zeros(0, int)
        A = {}
        for k, l in self.A.items():
            a = np.concatenate(l)
            if len(a) < len(V):
                a = np.concatenate([a, np.zeros((len(V) - len(a),) + a.shape[1:])])
            A[k] = a
        return V, T, Q, TM, QM, A

    def nfaces(self):
        return sum(len(t) for t in self.T) + 2 * sum(len(q) for q in self.Q)


# ---------- primitives (single) ----------
def frames(P, ref=None):
    """Parallel-transported frames along a path P (k,3): tangent, side, up."""
    P = np.asarray(P, float)
    T = norm(np.gradient(P, axis=0))
    ref = np.array([0.31, 0.12, 0.94]) if ref is None else np.asarray(ref, float)
    N = np.empty_like(P)
    n = ref - T[0] * (ref @ T[0])
    if np.linalg.norm(n) < 1e-3:
        n = np.cross(T[0], [1, 0, 0])
    N[0] = n / np.linalg.norm(n)
    for i in range(1, len(P)):
        n = N[i - 1] - T[i] * (N[i - 1] @ T[i])
        N[i] = n / (np.linalg.norm(n) + 1e-12)
    return T, np.cross(T, N), N


def grid_quads(a, b, wrap_b=True, offset=0):
    """Quads of a (a rings) x (b points) tube grid."""
    i = np.arange(a - 1)[:, None]
    j = np.arange(b if wrap_b else b - 1)[None, :]
    j2 = (j + 1) % b if wrap_b else j + 1
    return np.stack([i * b + j, i * b + j2, (i + 1) * b + j2, (i + 1) * b + j], -1).reshape(-1, 4) + offset


def tube(P, R, n=8, prof=None, ref=None, cap=True, twist=None):
    """Swept tube. R: radius per ring, or (k,2) for elliptical (side, up). prof: (k|1, n) radial multiplier."""
    P = np.asarray(P, float)
    k = len(P)
    T, B, N = frames(P, ref)
    R = np.asarray(R, float)
    R = np.broadcast_to(R[..., None] if R.ndim < 2 else R, (k, 2)) if R.ndim < 2 or R.shape[-1] != 2 else R
    a = np.arange(n) * 2 * np.pi / n
    if twist is not None:
        a = a[None, :] + np.asarray(twist)[:, None]
    else:
        a = np.broadcast_to(a, (k, n))
    rr = np.ones((k, n)) if prof is None else np.broadcast_to(prof, (k, n))
    V = P[:, None] + (np.cos(a) * R[:, :1] * rr)[..., None] * B[:, None] + (np.sin(a) * R[:, 1:] * rr)[..., None] * N[:, None]
    V = V.reshape(-1, 3)
    Q = grid_quads(k, n)
    Tr = np.zeros((0, 3), int)
    if cap:
        V = np.concatenate([V, P[:1], P[-1:]])
        c0, c1 = k * n, k * n + 1
        j = np.arange(n)
        j2 = (j + 1) % n
        Tr = np.concatenate([np.stack([np.full(n, c0), j2, j], -1), np.stack([np.full(n, c1), (k - 1) * n + j, (k - 1) * n + j2], -1)])
    return V, Tr, Q


def multi_tubes(P, R, n=5):
    """Many tubes at once. P: (m,k,3), R: (m,k). Returns V, quads. Frames use a fixed reference (paths must not loop)."""
    P = np.asarray(P, float)
    m, k = P.shape[:2]
    T = norm(np.gradient(P, axis=1))
    ref = norm(np.array([0.213, 0.871, 0.442]))
    A = norm(np.cross(T, ref))
    B = np.cross(T, A)
    a = np.arange(n) * 2 * np.pi / n
    V = P[:, :, None] + R[:, :, None, None] * (
        np.cos(a)[None, None, :, None] * A[:, :, None] + np.sin(a)[None, None, :, None] * B[:, :, None]
    )
    q = grid_quads(k, n)
    Q = (q[None] + (np.arange(m) * k * n)[:, None, None]).reshape(-1, 4)
    return V.reshape(-1, 3), Q


def multi_ribbons(C, W):
    """Many ribbons. C: (m,k,3) centre line, W: (m,k,3) half-width vectors. 2 columns, quads."""
    m, k = C.shape[:2]
    V = np.stack([C - W, C + W], 2).reshape(-1, 3)
    i = np.arange(k - 1)
    q = np.stack([2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2], -1)
    Q = (q[None] + (np.arange(m) * 2 * k)[:, None, None]).reshape(-1, 4)
    return V, Q


def box(sx, sy, sz, center=(0, 0, 0), bevel=0.0):
    """Axis-aligned box, optionally with one-segment bevels."""
    c = np.asarray(center, float)
    h = np.array([sx, sy, sz]) / 2
    if bevel <= 0:
        s = np.array([[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1], [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]], float)
        Q = [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]]
        return s * h + c, np.zeros((0, 3), int), np.array(Q)
    b = min(bevel, 0.45 * min(sx, sy, sz))
    V = []
    idx = {}
    for x in (-1, 1):
        for y in (-1, 1):
            for z in (-1, 1):
                for ax in range(3):
                    p = np.array([x, y, z], float) * (h - b)
                    p[ax] = np.array([x, y, z], float)[ax] * h[ax]
                    idx[(x, y, z, ax)] = len(V)
                    V.append(p)
    Q = []
    Tr = []

    def quad(a, b_, c_, d):
        Q.append([a, b_, c_, d])

    for ax in range(3):
        o = [i for i in range(3) if i != ax]
        for s in (-1, 1):

            def key(u, v):
                k = [0, 0, 0]
                k[ax] = s
                k[o[0]] = u
                k[o[1]] = v
                return (*k, ax)

            quad(idx[key(-1, -1)], idx[key(1, -1)], idx[key(1, 1)], idx[key(-1, 1)])
    for ax in range(3):
        o = [i for i in range(3) if i != ax]
        for u in (-1, 1):
            for v in (-1, 1):

                def key(t, a_):
                    k = [0, 0, 0]
                    k[ax] = t
                    k[o[0]] = u
                    k[o[1]] = v
                    return (*k, a_)

                quad(idx[key(-1, o[0])], idx[key(1, o[0])], idx[key(1, o[1])], idx[key(-1, o[1])])
    for x in (-1, 1):
        for y in (-1, 1):
            for z in (-1, 1):
                Tr.append([idx[(x, y, z, 0)], idx[(x, y, z, 1)], idx[(x, y, z, 2)]])
    V = np.array(V)
    Q = np.array(Q)
    Tr = np.array(Tr)
    # orient outward
    fc = V[Q].mean(1)
    fn = np.cross(V[Q[:, 1]] - V[Q[:, 0]], V[Q[:, 2]] - V[Q[:, 0]])
    fl = (fc * fn).sum(1) < 0
    Q[fl] = Q[fl][:, ::-1]
    fc = V[Tr].mean(1)
    fn = np.cross(V[Tr[:, 1]] - V[Tr[:, 0]], V[Tr[:, 2]] - V[Tr[:, 0]])
    fl = (fc * fn).sum(1) < 0
    Tr[fl] = Tr[fl][:, ::-1]
    return V + c, Tr, Q


def icosphere(sub=2):
    t = (1 + 5**0.5) / 2
    V = np.array(
        [
            [-1, t, 0],
            [1, t, 0],
            [-1, -t, 0],
            [1, -t, 0],
            [0, -1, t],
            [0, 1, t],
            [0, -1, -t],
            [0, 1, -t],
            [t, 0, -1],
            [t, 0, 1],
            [-t, 0, -1],
            [-t, 0, 1],
        ],
        float,
    )
    F = np.array(
        [
            [0, 11, 5],
            [0, 5, 1],
            [0, 1, 7],
            [0, 7, 10],
            [0, 10, 11],
            [1, 5, 9],
            [5, 11, 4],
            [11, 10, 2],
            [10, 7, 6],
            [7, 1, 8],
            [3, 9, 4],
            [3, 4, 2],
            [3, 2, 6],
            [3, 6, 8],
            [3, 8, 9],
            [4, 9, 5],
            [2, 4, 11],
            [6, 2, 10],
            [8, 6, 7],
            [9, 8, 1],
        ]
    )
    V = norm(V)
    for _ in range(sub):
        E = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1)
        U, inv = np.unique(E, axis=0, return_inverse=True)
        inv = inv.reshape(-1)
        M = norm(V[U].mean(1))
        o = len(V)
        V = np.concatenate([V, M])
        n = len(F)
        a, b, c = inv[:n] + o, inv[n : 2 * n] + o, inv[2 * n :] + o
        F = np.concatenate(
            [np.stack([F[:, 0], a, c], 1), np.stack([F[:, 1], b, a], 1), np.stack([F[:, 2], c, b], 1), np.stack([a, b, c], 1)]
        )
    return V, F


def rot(axis, ang):
    axis = norm(np.asarray(axis, float))
    K = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
    return np.eye(3) + np.sin(ang) * K + (1 - np.cos(ang)) * K @ K


def xform(R=None, t=(0, 0, 0), s=1.0):
    M = np.eye(4)
    R = np.eye(3) if R is None else np.asarray(R, float)
    M[:3, :3] = R * np.asarray(s, float)
    M[:3, 3] = t
    return M


# ---------- noise ----------
_P = np.random.default_rng(7).permutation(256)
_P = np.concatenate([_P, _P, _P])
_G = norm(np.random.default_rng(8).normal(size=(256, 3)))


@njit(cache=True, parallel=True)
def _perlin(p, P, G, out):
    """The same sum as in perlin(), compiled: water needs it for millions of points a picture."""
    for m in prange(len(p)):
        cx, cy, cz = np.floor(p[m, 0]), np.floor(p[m, 1]), np.floor(p[m, 2])
        fx, fy, fz = p[m, 0] - cx, p[m, 1] - cy, p[m, 2] - cz
        ix, iy, iz = int(cx) & 255, int(cy) & 255, int(cz) & 255
        u = fx * fx * fx * (fx * (fx * 6 - 15) + 10)
        v = fy * fy * fy * (fy * (fy * 6 - 15) + 10)
        w = fz * fz * fz * (fz * (fz * 6 - 15) + 10)
        z0 = z1 = 0.0
        for dz in range(2):
            y0 = y1 = 0.0
            for dy in range(2):
                a, b = P[P[P[ix] + iy + dy] + iz + dz] & 255, P[P[P[ix + 1] + iy + dy] + iz + dz] & 255
                q = G[a, 0] * fx + G[a, 1] * (fy - dy) + G[a, 2] * (fz - dz)
                r = G[b, 0] * (fx - 1) + G[b, 1] * (fy - dy) + G[b, 2] * (fz - dz)
                y0, y1 = y1, q + u * (r - q)
            z0, z1 = z1, y0 + v * (y1 - y0)
        out[m] = 1.6 * (z0 + w * (z1 - z0))


def perlin(p):
    """Gradient noise at points p (...,3), about [-1, 1]."""
    p = np.asarray(p, float)
    if p.size > 30000:
        out = np.empty(p.shape[:-1])
        _perlin(np.ascontiguousarray(p).reshape(-1, 3), _P, _G, out.reshape(-1))
        return out
    i = np.floor(p).astype(int)
    f = p - i
    i &= 255
    u = f * f * f * (f * (f * 6 - 15) + 10)

    def g(dx, dy, dz):
        h = _P[_P[_P[i[..., 0] + dx] + i[..., 1] + dy] + i[..., 2] + dz] & 255
        G = _G[h]
        return G[..., 0] * (f[..., 0] - dx) + G[..., 1] * (f[..., 1] - dy) + G[..., 2] * (f[..., 2] - dz)

    def L(a, b, t):
        return a + t * (b - a)

    x0 = L(L(g(0, 0, 0), g(1, 0, 0), u[..., 0]), L(g(0, 1, 0), g(1, 1, 0), u[..., 0]), u[..., 1])
    x1 = L(L(g(0, 0, 1), g(1, 0, 1), u[..., 0]), L(g(0, 1, 1), g(1, 1, 1), u[..., 0]), u[..., 1])
    return 1.6 * L(x0, x1, u[..., 2])


def fbm(p, oct=4, lac=2.03, gain=0.5, ridged=False):
    p = np.asarray(p, float)
    s = np.zeros(p.shape[:-1])
    a = 1.0
    t = 0.0
    for o in range(oct):
        n = perlin(p + 17.3 * o)
        s += a * ((1 - 2 * np.abs(n)) if ridged else n)
        t += a
        a *= gain
        p = p * lac
    return s / t


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def catmull(P, n, closed=False):
    """Resample a control polygon as a centripetal-ish Catmull-Rom curve with n points."""
    P = np.asarray(P, float)
    m = len(P)
    t = np.linspace(0, m - 1, n)
    i = np.clip(np.floor(t).astype(int), 0, m - 2)
    f = (t - i)[:, None]
    p0 = P[np.clip(i - 1, 0, m - 1)]
    p1 = P[i]
    p2 = P[i + 1]
    p3 = P[np.clip(i + 2, 0, m - 1)]
    p0 = np.where((i == 0)[:, None], 2 * p1 - p2, p0)
    p3 = np.where((i == m - 2)[:, None], 2 * p2 - p1, p3)
    return 0.5 * ((2 * p1) + (-p0 + p2) * f + (2 * p0 - 5 * p1 + 4 * p2 - p3) * f**2 + (-p0 + 3 * p1 - 3 * p2 + p3) * f**3)


def sweep(P, S, ref=None, cap=True, scale=None):
    """Sweep a closed 2D section S (n,2) [side, up] along path P. scale: per-ring multiplier. Also returns (len, around) coords."""
    P = np.asarray(P, float)
    k = len(P)
    S = np.asarray(S, float)
    n = S.shape[-2]
    T, B, N = frames(P, ref)
    SS = np.broadcast_to(S, (k, n, 2)).copy()
    if scale is not None:
        SS *= np.asarray(scale, float).reshape(k, 1, -1)
    V = (P[:, None] + SS[..., :1] * B[:, None] + SS[..., 1:] * N[:, None]).reshape(-1, 3)
    Q = grid_quads(k, n)
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    per = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(SS[0], axis=0), axis=1))])
    uv = np.stack([np.repeat(L, n), np.tile(per, k)], 1)
    Tr = np.zeros((0, 3), int)
    if cap:
        V = np.concatenate([V, P[:1], P[-1:]])
        uv = np.concatenate([uv, [[0, 0]], [[L[-1], 0]]])
        j = np.arange(n)
        j2 = (j + 1) % n
        a, b = k * n, k * n + 1
        Tr = np.concatenate([np.stack([np.full(n, a), j2, j], -1), np.stack([np.full(n, b), (k - 1) * n + j, (k - 1) * n + j2], -1)])
    return V, Tr, Q, uv


def rect_section(w, h, bev=0.012):
    a, b = w / 2, h / 2
    c = min(bev, 0.4 * min(a, b))
    return np.array([[a, -b + c], [a, b - c], [a - c, b], [-a + c, b], [-a, b - c], [-a, -b + c], [-a + c, -b], [a - c, -b]])


def cube_sphere(n=4):
    """Unit cube-sphere with n x n quads per side (shared vertices)."""
    pts = {}
    V = []
    Q = []

    def vid(p):
        key = tuple(np.round(p, 5))
        if key not in pts:
            pts[key] = len(V)
            V.append(p)
        return pts[key]

    t = np.linspace(-1, 1, n + 1)
    for ax in range(3):
        for s in (-1, 1):
            o = [(ax + 1) % 3, (ax + 2) % 3]
            for i in range(n):
                for j in range(n):
                    q = []
                    for a, b in ((0, 0), (1, 0), (1, 1), (0, 1)):
                        p = np.zeros(3)
                        p[ax] = s
                        p[o[0]] = t[i + a]
                        p[o[1]] = t[j + b]
                        q.append(vid(p))
                    Q.append(q if s > 0 else q[::-1])
    return np.array(V), np.array(Q)
