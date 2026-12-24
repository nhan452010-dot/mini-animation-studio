"""Hair as real strands: hairstyles, eyebrows, eyelashes, stubble. Points are in the space of the resting head (metres, facing -y).

Head hair is stiff and follows the skull. Brows, lashes and stubble are tied to the skin (class Bound) and move with every expression."""

import numpy as np
from scipy.spatial import cKDTree
from ..geo import fbm, norm, smooth
from . import body, data, face, register, skin

DOWN = np.array([0.0, 0.0, -1.0])


class Bound:
    """Strands (m, k, 3) tied to the nearest triangles of a mesh; at(V) gives them on the moved mesh."""

    def __init__(self, strands, V, tri, bary):
        self.tri, self.bary = tri, bary
        A, o = self._frame(V)
        self.local = np.einsum("mij,mki->mkj", A, strands - o[:, None])

    def _frame(self, V):
        P = V[self.tri]
        o = (P * self.bary[..., None]).sum(1)
        x = norm(P[:, 1] - P[:, 0])
        n = norm(np.cross(x, P[:, 2] - P[:, 0]))
        return np.stack([x, np.cross(n, x), n], -1), o

    def at(self, V):
        A, o = self._frame(V)
        return np.einsum("mij,mkj->mki", A, self.local) + o[:, None]


def roots(V, F, density, n, rng):
    """About n random points on the skin where density(rest positions) in 0..1 says so: (points, normals, triangles, weights, rest positions).
    Rest positions are on the average head: a hairline or a brow is described once for all faces."""
    rest = data.head()["V"]
    T = np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]])
    T = T[density(rest[T].mean(1)) > 0.001] if len(T) else T
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    i = rng.choice(len(T), int(n * 1.6), p=area / area.sum())
    u, v = rng.uniform(0, 1, (2, len(i)))
    flip = u + v > 1
    u, v = np.where(flip, 1 - u, u), np.where(flip, 1 - v, v)
    w = np.stack([1 - u - v, u, v], 1)
    R = (rest[T[i]] * w[..., None]).sum(1)
    keep = np.flatnonzero(rng.uniform(0, 1, len(i)) < density(R))[:n]
    t, w = T[i[keep]], w[keep]
    N = body.normals(V, F)
    return (V[t] * w[..., None]).sum(1), norm((N[t] * w[..., None]).sum(1)), t, w, R[keep]


class Skull:
    """The scalp as seen from the middle of the head: direction -> radius, and the nearest skin for collisions."""

    def __init__(self, V):
        F = register.scan_skin()
        rest = data.head()["V"]
        self.c = V[face.LM[[27, 0, 16]]].mean(0) * [0, 1, 1] + [0, 0.012, 0.035]
        ids = np.unique(F)
        ear = (np.abs(rest[ids, 0]) > 0.077) & (rest[ids, 2] < 0.052)
        inside = ids[~ear & (rest[ids, 2] > -0.10)]
        d = V[inside] - self.c
        self.r = np.linalg.norm(d, axis=1)
        self.dirs = cKDTree(d / self.r[:, None])
        N = body.normals(V, F)
        self.tree, self.P, self.N = cKDTree(V[ids]), V[ids], N[ids]

    def radius(self, d):
        dist, j = self.dirs.query(d, 10)
        w = np.exp(-((dist / 0.06) ** 2)) + 1e-9
        return (self.r[j] * w).sum(-1) / w.sum(-1)

    def push(self, q, gap):
        """Move points that are closer than gap to the skin outwards."""
        dist, j = self.tree.query(q)
        h = ((q - self.P[j]) * self.N[j]).sum(-1)
        near = dist < 0.05
        return q + self.N[j] * np.where(near, np.maximum(gap - h, 0), 0)[..., None], self.N[j]


def _clump(X, rng, size, amount, tail=1.3):
    """Pull neighbouring strands together towards their tips."""
    m, k = X.shape[:2]
    lead = rng.choice(m, max(1, m // size), replace=False)
    j = cKDTree(X[lead, 0]).query(X[:, 0])[1]
    w = (amount * rng.uniform(0.5, 1, m))[:, None, None] * (np.linspace(0, 1, k) ** tail)[None, :, None]
    return X * (1 - w) + (X[lead][j] + (X[:, :1] - X[lead][j][:, :1]) * 0.25) * w


def _wave(X, rng, size):
    m, k = X.shape[:2]
    s = np.linspace(0, 1, k)
    a, b = rng.uniform(0, 6.28, (2, m, 1))
    f = rng.uniform(4, 9, (m, 1))
    off = np.stack([np.sin(s * f + a), np.cos(s * f * 0.8 + b), np.sin(s * f * 0.6 + b)], -1) * s[None, :, None]
    return X + off * (rng.exponential(1, m) * size)[:, None, None]


def _scalp(high):
    """Density of the hair over the head: thin and uneven along the hairline."""
    return lambda R: smooth(-0.006, 0.014, skin.hairline(R, high) + 0.0045 * fbm(R * 130, 2))


def short(V, n=42000, top=0.038, side=0.012, part=1, fringe=0.7, seed=0, high=0.0):
    """Short hair: longer on top, combed to one side (part: 1 or -1), cut close around the ears."""
    rng = np.random.default_rng(seed)
    skull = Skull(V)
    P, N, _, _, R = roots(V, register.scan_skin(), _scalp(high), n, rng)
    up = smooth(0.060, 0.105, R[:, 2]) * smooth(0.10, 0.02, R[:, 1] - 0.02)
    L = (side + (top - side) * up) * rng.uniform(0.7, 1.12, len(P))
    fwd = np.array([0, -1.0, 0])
    aside = np.array([1.0, 0, 0]) * part
    whorl = rng.normal(0, 0.5, (40, 3))[cKDTree(P[:40]).query(P)[1]] * [1, 1, 0]  # locks that fall a little differently
    ahead = np.clip(up + rng.normal(0, 0.45, len(P)) * smooth(-0.02, 0.05, R[:, 1]), 0, 1)[
        :, None
    ]  # at the crown both ways overlap: no bare spot
    comb = ahead * (aside * 0.7 + fwd * fringe + whorl) + (1 - ahead) * (DOWN * 1.0 - fwd * 0.35)
    k = 9
    d = norm(N * (0.55 + 0.35 * up[:, None]) + comb * 0.8 + rng.normal(0, 0.12, P.shape))
    X = [P - N * 0.0006]
    layer = 0.0012 + (0.002 + 0.011 * up) * rng.uniform(0, 1, len(P))
    for i in range(1, k):
        q, nn = skull.push(X[-1] + d * (L / (k - 1))[:, None], layer * min(1, i / 3))
        X.append(q)
        flat = comb - (comb * nn).sum(1, keepdims=True) * nn * 0.8
        d = norm(d * 0.72 + flat * 0.30 + DOWN * 0.10)
    return [(_wave(_clump(np.stack(X, 1), rng, 70, 0.75), rng, 0.0016), 0.00008)]


def _fringe(skull, P, N, R, length, rng, k=12):
    """Thin locks that fall over the forehead."""
    L = length * rng.uniform(0.75, 1.1, len(P)) * (1 + 6 * np.abs(R[:, 0]))
    aside = np.stack([R[:, 0] * 9 + rng.normal(0, 0.10, len(P)), 0 * L, 0 * L], 1)
    d, X = norm(N * 0.8 + np.array([0, -0.5, 0.25])), [P - N * 0.0006]
    layer = rng.uniform(0.003, 0.008, len(P))
    for i in range(1, k):
        q, _ = skull.push(X[-1] + d * (L / (k - 1))[:, None], layer * min(1, i / 3))
        X.append(q)
        d = norm(d * 0.55 + (DOWN + aside) * 0.45)
    return _wave(_clump(np.stack(X, 1), rng, 55, 0.8), rng, 0.0008)


def _sides(skull, P, N, R, length, rng, k=18):
    """Soft locks that fall from the temples past the cheeks."""
    L = length * rng.uniform(0.6, 1.08, len(P))
    out = np.sign(P[:, :1]) * np.array([1.0, 0, 0])
    d, X = norm(N * 0.5 + np.array([0, -0.45, 0.25])), [P - N * 0.0006]
    layer = rng.uniform(0.003, 0.009, len(P))
    for i in range(1, k):
        s = i / (k - 1)
        q, _ = skull.push(X[-1] + d * (L / (k - 1))[:, None], layer * min(1, i / 3))
        X.append(q)
        d = norm(d * 0.62 + (DOWN + out * (0.02 - 0.45 * s**2) + np.array([0, -0.15 + 0.25 * s, 0])) * 0.38)
    return _wave(_clump(np.stack(X, 1), rng, 70, 0.72), rng, 0.0022)


def tied(V, n=30000, knot="tail", length=0.24, seed=0, loose=420, high=0.0, at=(0.0, 0.93, -0.30), volume=0.009, bangs=0.0, sides=0.0):
    """Hair combed back and tied low: knot "tail" or "bun". volume: metres it stands up above the forehead. bangs: length of a light
    fringe. sides: length of the locks in front of the ears; from the front they tell tied hair from short hair."""
    rng = np.random.default_rng(seed)
    skull = Skull(V)
    P, N, _, _, R = roots(V, register.scan_skin(), _scalp(high), n, rng)
    g = norm(np.array(at, float))
    d0 = norm(P - skull.c)
    k = 14
    t = np.linspace(0, 1, k)[None, :, None]
    ang = np.arccos(np.clip(d0 @ g, -1, 1))[:, None, None]
    D = (np.sin((1 - t) * ang) * d0[:, None] + np.sin(t * ang) * g) / np.maximum(np.sin(ang), 1e-3)
    sag = np.sin(np.pi * t) * 0.10 * smooth(0.02, 0.07, np.abs(P[:, 0]))[:, None, None] * smooth(0.10, 0.02, R[:, 2])[:, None, None]
    D = norm(D + DOWN * sag)
    r0 = np.linalg.norm(P - skull.c, axis=1)[:, None]
    base = skull.radius(D.reshape(-1, 3)).reshape(len(P), k)
    layer = (0.0008 + 0.0075 * rng.beta(1.2, 1.6, len(P)))[:, None]
    grown = smooth(0, 0.22, t[..., 0])
    body = np.sin(np.pi * np.clip(t[..., 0] * 1.25, 0, 1)) ** 0.7 * smooth(0.055, 0.10, R[:, 2])[:, None]
    lock = 0.75 + 0.5 * fbm(R * [70, 25, 25], 2)[:, None]  # strands lie in locks, not in a smooth sheet
    rad = r0 * (1 - grown) + (base + layer + volume * body * lock) * grown
    X = skull.c + D * rad[..., None]
    end = skull.c + g * (skull.radius(g[None])[0] + 0.012)
    disk = np.sqrt(rng.uniform(0, 1, len(P)))[:, None] * np.stack([np.cos(a := rng.uniform(0, 6.28, len(P))), 0 * a, np.sin(a)], 1) * 0.009
    w = smooth(0.72, 1.0, t)
    X = X * (1 - w) + (end + disk)[:, None] * w
    X[:, 0] = P - N * 0.0006
    X = _wave(_clump(X, rng, 40, 0.45, 0.6), rng, 0.0007)
    out = [(X, 0.00006)]
    if bangs:
        i = np.flatnonzero((skin.hairline(R, high) < 0.020) & (np.abs(R[:, 0]) < 0.045) & (R[:, 1] < 0))
        i = i[rng.uniform(0, 1, len(i)) < 0.75]
        out.append((_fringe(skull, P[i], N[i], R[i], bangs, rng), 0.00005))
    if sides:
        x = np.abs(R[:, 0])
        i = np.flatnonzero((skin.hairline(R, high) < 0.016) & (x > 0.050) & (x < 0.075) & (R[:, 1] < 0) & (R[:, 2] > 0.055))
        out.append((_sides(skull, P[i], N[i], R[i], sides, rng), 0.00005))
    m = n // 3
    a, q = rng.uniform(0, 6.28, m), np.sqrt(rng.uniform(0, 1, m))
    if knot == "bun":  # strands wound round a flattened ball
        s = np.linspace(0, 1, 22)[None]
        turn = a[:, None] + s * rng.uniform(3.0, 6.0, (m, 1))
        lat = (rng.uniform(-1.25, 1.25, m)[:, None] + 0.35 * np.sin(turn * 0.5 + a[:, None])).clip(-1.4, 1.4)
        shell = 1 - 0.14 * rng.uniform(0, 1, (m, 1)) ** 2 + 0.05 * np.sin(3 * turn + 4 * lat)
        ball = np.stack([np.cos(lat) * np.cos(turn) * 0.036, np.sin(lat) * 0.024 + 0.016, np.cos(lat) * np.sin(turn) * 0.036], -1)
        out.append((end + ball * shell[..., None], 0.00006))
    else:
        s = np.linspace(0, 1, 18)
        L = length * rng.uniform(0.72, 1.05, m)
        thick = 0.0085 + 0.012 * np.sin(np.pi * np.minimum(s * 1.15, 1)) * (1 - 0.35 * s)
        axis = np.stack([0 * s, 0.026 * np.minimum(s * 6, 1), 0 * s], 1)[None] + DOWN * (L[:, None] * s**1.05)[..., None]
        ring = np.stack([np.cos(a), 0.8 * np.sin(a), 0 * a], 1)[:, None] * (q[:, None] * thick)[..., None]
        tail = end + np.array([0, 0.004, 0]) + axis + ring
        flat, _ = skull.push(tail.reshape(-1, 3), 0.006)
        out.append((_wave(flat.reshape(tail.shape), rng, 0.003), 0.00006))
        band = np.linspace(0, 2 * np.pi, 40)
        turns = np.stack([np.cos(band) * 0.0105, 0 * band + 0.012, np.sin(band) * 0.0105], 1)
        out.append((end + turns[None] + np.array([0, 1.0, 0]) * np.linspace(-0.004, 0.004, 9)[:, None, None], 0.0013))
    i = rng.choice(len(P), loose, replace=False)  # short hairs that escape at the forehead and temples
    i = i[skin.hairline(R[i], high) < 0.022]
    fly = (
        X[i, : k // 2 + 1]
        + norm(N[i] + rng.normal(0, 0.5, (len(i), 3)))[:, None] * (np.linspace(0, 1, k // 2 + 1) ** 1.5 * 0.007)[None, :, None]
    )
    out.append((_wave(fly, rng, 0.0018), 0.00004))
    return out


def loose(V, n=30000, length=0.30, seed=0, part=0.012, high=0.0):
    """Long straight hair that falls from a parting."""
    rng = np.random.default_rng(seed)
    skull = Skull(V)
    P, N, _, _, R = roots(V, register.scan_skin(), _scalp(high), n, rng)
    side = np.sign(P[:, 0] - part + rng.normal(0, 0.0012, len(P)))[:, None]
    k = 22
    L = np.maximum(length - np.maximum(0.10 - R[:, 2], 0) * 0.9, 0.05) * rng.uniform(0.9, 1.03, len(P))
    flow = side * np.array([1.0, 0, 0]) + np.array([0, 0.45, -0.25])
    d = norm(N * 0.35 + flow)
    X = [P - N * 0.0006]
    layer = 0.0010 + 0.010 * rng.beta(1.2, 1.5, len(P))
    for i in range(1, k):
        q, nn = skull.push(X[-1] + d * (L / (k - 1))[:, None], layer * min(1, i / 3))
        X.append(q)
        over = smooth(0.02, 0.10, q[:, 2:3] - skull.c[2] + 0.02)
        aim = flow * over + (DOWN + np.array([0, 0.25, 0])) * (1.15 - over)
        aim = aim - np.minimum((aim * nn).sum(1, keepdims=True), 0) * nn
        d = norm(d * 0.45 + norm(aim) * 0.55)
    return [(_wave(_clump(np.stack(X, 1), rng, 60, 0.45), rng, 0.0016), 0.00006)]


STYLES = {"short": short, "tied": tied, "loose": loose, "none": lambda V, **k: []}


# ---------------------------------------------------------------- hair that moves with the face
def _brow(R, thick):
    """Density and direction of the eyebrows at rest positions R."""
    x = np.abs(R[:, 0])
    s = (x - 0.011) / 0.041
    mid = np.interp(s, [0, 0.25, 0.62, 1.0], [0.0520, 0.0555, 0.0585, 0.0510])
    half = np.interp(s, [0, 0.15, 0.6, 1.0], [0.0036, 0.0046, 0.0036, 0.0012]) * thick
    return s, (R[:, 2] - mid) / half


def brows(V, n=520, thick=1.0, seed=0):
    rng = np.random.default_rng(seed + 5)

    def density(R):
        s, h = _brow(R, thick)
        return (
            smooth(1.25, 0.45, np.abs(h))
            * smooth(-0.03, 0.10, s)
            * smooth(1.04, 0.90, s)
            * (R[:, 1] < -0.05)
            * (0.55 + 0.45 * smooth(0, 0.3, s))
        )

    P, N, t, w, R = roots(V, register.scan_skin(), density, int(1.3 * n * thick), rng)
    s, h = _brow(R, thick)
    lift = np.interp(s, [0, 0.3, 0.7, 1], [1.5, 0.55, 0.0, -0.45]) - 0.5 * np.clip(h, -1, 1) * smooth(0.1, 0.4, s)
    d = np.stack([np.sign(R[:, 0]) * np.interp(s, [0, 0.2, 1], [0.25, 0.8, 1.0]), 0 * s, lift], 1) + rng.normal(0, 0.2, P.shape)
    d = norm(d - (d * N).sum(1, keepdims=True) * N)
    L = np.interp(s, [0, 0.4, 1], [0.0070, 0.0085, 0.0060]) * rng.uniform(0.6, 1.1, len(P))
    u = np.linspace(0, 1, 5)[None, :, None]
    X = P[:, None] - N[:, None] * 0.0003 + d[:, None] * u * L[:, None, None] + N[:, None] * (0.0011 * np.sin(u * 2.6))
    return Bound(X, V, t, w), 0.000045


def stubble(V, n=9000, length=0.0011, seed=0):
    rng = np.random.default_rng(seed + 6)

    def density(R):
        x, z = np.abs(R[:, 0]), R[:, 2]
        jaw = smooth(-0.012, -0.024, z + 0.35 * np.clip(x - 0.032, 0, 1)) * smooth(-0.125, -0.095, z) * smooth(0.010, -0.015, R[:, 1])
        lip = smooth(0.031, 0.025, x) * smooth(-0.026, -0.022, z) * smooth(-0.008, -0.012, z) * (R[:, 1] < -0.08)
        mouth = np.hypot(x / 0.029, (z + 0.034) / 0.012) < 1
        chin = smooth(0.026, 0.018, x) * smooth(-0.048, -0.054, z) * (R[:, 1] < -0.06)
        return np.where(mouth, 0, np.maximum.reduce([jaw * 0.45, lip, chin]))

    P, N, t, w, R = roots(V, register.scan_skin(), density, n, rng)
    d = norm(DOWN * 0.8 + N * 0.7 + rng.normal(0, 0.25, P.shape))
    X = P[:, None] + d[:, None] * (np.linspace(-0.2, 1, 3)[None, :, None] * (length * rng.uniform(0.4, 1.2, len(P)))[:, None, None])
    return Bound(X, V, t, w), 0.00004


class Lashes:
    """Eyelashes on the lash strips of the scanned head, which already follow the lids."""

    def __init__(self, V, upper=130, lower=42, length=0.8, curl=0.0034, seed=0):
        H = data.head()
        rng = np.random.default_rng(seed + 7)
        m = H["part"] == "EyeLashes"
        F, FT = H["F"][m], H["FT"][m]
        uv = np.zeros((len(H["V"]), 2))
        uv[F.ravel()] = H["uv"][FT.ravel()]
        self.quads, self.w, lift = [], [], []
        for eye in (0, 1):
            for strip in range(6):  # 0-2 lower lid, 3-5 upper lid
                ids = 25351 + 684 * eye + 114 * (5 - strip) + np.arange(114)
                order = np.lexsort((np.round(uv[ids, 0], 3), -np.round(uv[ids, 1], 3)))
                grid = ids[order].reshape(6, 19)  # rows from the root to the tip
                n = (upper if strip > 2 else lower) // 3
                x = np.clip((np.arange(n) + rng.uniform(0.1, 0.9, n)) / n * 17.2 + 0.4, 0, 17.99)
                reach = 5 * length * rng.uniform(0.75, 1.05, n) * (1 if strip > 2 else 0.7)
                for a, r in zip(x, reach):
                    v = np.linspace(0, r, 6)
                    lean = np.clip(a + rng.normal(0, 0.5) * np.linspace(0, 1, 6), 0, 17.99)
                    i, j = np.minimum(v.astype(int), 4), lean.astype(int)
                    fi, fj = v - i, lean - j
                    self.quads.append(np.stack([grid[i, j], grid[i, j + 1], grid[i + 1, j], grid[i + 1, j + 1]], 1))
                    lift.append((v / 5) ** 1.6 * (curl if strip > 2 else 0))
                    self.w.append(np.stack([(1 - fi) * (1 - fj), (1 - fi) * fj, fi * (1 - fj), fi * fj], 1))
        self.quads, self.w = np.array(self.quads), np.array(self.w)
        self.lift = np.array(lift)[..., None] * [0, 0, 1.0]

    def at(self, V):
        return (V[self.quads] * self.w[..., None]).sum(2) + self.lift
