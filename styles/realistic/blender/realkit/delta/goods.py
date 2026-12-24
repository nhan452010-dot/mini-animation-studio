"""Produce of the market and what carries it: fruit and vegetables, heaps, baskets, bunches on the sales pole (cay beo)."""

import numpy as np
from ..geo import Geo, catmull, cube_sphere, fbm, grid_quads, norm, rect_section, rot, smooth, sweep, tube, xform
from .timber import bamboo_pole

SKIN, LEAF, STEM = 0, 1, 2  # material slots of produce


def _ball(n=6):
    V, Q = cube_sphere(n)
    return norm(V * (1 - 0.18 * V**2)), Q


def blade(g, p, d, up, L, w, curl, mat=LEAF, k=6, fold=0.25, rnd=0.5, taper=1.0):
    """A leaf: folded strip from p along d that bends towards -up by curl radians."""
    d = norm(np.asarray(d, float))
    s = norm(np.cross(d, up))
    n = np.cross(s, d)
    t = np.linspace(0, 1, k)
    a = curl * t
    C = np.zeros((k, 3))
    C[1:] = np.cumsum((np.cos(a[:-1])[:, None] * d - np.sin(a[:-1])[:, None] * n) * L / (k - 1), 0)
    C += p
    W = w * np.sin(np.pi * np.clip(t * 0.86 + 0.14, 0, 1)) ** 0.8 * (1 - 0.25 * t * taper) + 0.0008
    W[-1] = 0.001
    up_ = np.sin(a)[:, None] * d + np.cos(a)[:, None] * n
    V = np.stack([C - s * W[:, None] + up_ * (W * fold)[:, None], C, C + s * W[:, None] + up_ * (W * fold)[:, None]], 1).reshape(-1, 3)
    g.add(V, quads=grid_quads(k, 3, wrap_b=False), mat=mat, rnd=rnd, tip=np.repeat(t, 3))


def pineapple(seed=0, crown=1.0):
    """Khom: spiral of eyes on a barrel, stiff crown."""
    rng = np.random.default_rng(seed)
    g = Geo()
    n, m = 40, 26
    th = np.arange(n) * 2 * np.pi / n
    t = np.linspace(0, 1, m)
    r = 0.056 * np.sin(np.pi * (t * 0.86 + 0.09)) ** 0.42
    t, r = np.r_[0.0, t, 1.0], np.r_[0.001, r, 0.001]  # closed at both ends
    m += 2
    T, A = np.meshgrid(t, th, indexing="ij")
    e = np.abs(np.sin((A * 8 + T * 22) / 2)) * np.abs(np.sin((A * 8 - T * 22) / 2))
    R = r[:, None] * (1 + 0.10 * (e**0.5 - 0.5))
    V = np.stack([R * np.cos(A), R * np.sin(A), T * 0.165], -1).reshape(-1, 3)
    g.add(V, quads=grid_quads(m, n), mat=SKIN, rnd=rng.uniform(), tip=e.ravel())
    for i in range(34):
        a = i * 2.4
        el = 1.25 - 1.15 * (i / 34) * min(1, crown * 1.1)
        L = (rng.uniform(0.07, 0.11) + 0.05 * (1 - i / 34)) * crown
        blade(
            g,
            np.array([0.014 * np.cos(a), 0.014 * np.sin(a), 0.158]),
            (np.cos(a) * np.cos(el), np.sin(a) * np.cos(el), np.sin(el)),
            (0, 0, 1),
            L,
            0.0085,
            rng.uniform(0.2, 0.8),
            k=5,
            rnd=rng.uniform(),
        )
    return g


def lobed(r, h, k, depth, seed=0, dip=0.25, noise=0.03, stem=0.03):
    """Squash, tomato or onion like body with k lobes."""
    rng = np.random.default_rng(seed)
    g = Geo()
    n, m = 48, 18
    th = np.arange(n) * 2 * np.pi / n
    p = np.linspace(0.02, np.pi - 0.02, m)
    P, A = np.meshgrid(p, th, indexing="ij")
    R = r * np.sin(P) ** 0.85 * (1 - depth * (1 - np.abs(np.cos(k * A / 2)) ** 0.6) * np.sin(P))
    Z = h / 2 * np.cos(P) * (1 - dip * np.exp(-((np.sin(P) / 0.35) ** 2)))
    V = np.stack([R * np.cos(A), R * np.sin(A), Z], -1).reshape(-1, 3)
    V *= (1 + noise * fbm(V / r * 1.5 + seed * 9, 2))[:, None]
    g.add(V, quads=grid_quads(m, n)[:, ::-1], mat=SKIN, rnd=rng.uniform(), tip=np.repeat(np.linspace(0, 1, m), n))
    if stem:
        V, T, Q = tube(
            np.array([(0, 0, h * 0.36), (0, 0.003, h * 0.5), (0.012, 0.008, h * 0.5 + stem)]),
            np.array([0.013, 0.009, 0.010]) * max(0.6, r / 0.12),
            7,
        )
        g.add(V, T, Q, mat=STEM, rnd=0.5)
    return g


def melon(r=0.105, el=1.22, seed=0):
    """Watermelon (dua hau), slightly long; stripes come from the material."""
    rng = np.random.default_rng(seed)
    g = Geo()
    V, Q = _ball(8)
    V = V * [1, 1, el]
    V = V * r * (1 + 0.02 * fbm(V * 1.3 + seed, 2))[:, None]
    a = np.arctan2(V[:, 1], V[:, 0])
    g.add(V, quads=Q, mat=SKIN, rnd=rng.uniform(), tip=0.5, uvw=np.column_stack([a, V[:, 2] / r, np.full(len(V), seed * 1.0)]))
    V, T, Q = tube(np.array([(0, 0, r * el), (0.004, 0, r * el + 0.02), (0.018, 0.006, r * el + 0.032)]), 0.0035, 5)
    g.add(V, T, Q, mat=STEM)
    return g


def dragonfruit(r=0.048, el=1.3, seed=0):
    """Thanh long: smooth egg with fleshy scales that point to the top."""
    rng = np.random.default_rng(seed)
    g = Geo()
    V, Q = _ball(7)
    g.add(V * r * [1, 1, el], quads=Q, mat=SKIN, rnd=rng.uniform(), tip=0.5)
    for i in range(26):
        z = -0.72 + 1.66 * i / 25
        a = i * 2.4 + rng.normal(0, 0.12)
        out = np.array([np.cos(a), np.sin(a), 0]) * np.sqrt(1 - z * z)
        n = norm(out + [0, 0, z / el])
        along = norm(np.array([0, 0, 1.0]) - n[2] * n + 1e-6 * out)
        L = rng.uniform(0.026, 0.034) * (1 + 0.5 * max(z, 0))
        blade(
            g,
            (out + [0, 0, z * el]) * r * 0.985,
            norm(along + 0.35 * n),
            n,
            L,
            0.0095,
            rng.uniform(-0.7, -0.2),
            k=5,
            fold=0.5,
            rnd=rng.uniform(),
        )
    return g


def tuber(L=0.17, r=0.034, seed=0, bend=0.3, knots=0.08):
    """Sweet potato, cassava, carrot, radish: tapering root."""
    rng = np.random.default_rng(seed)
    g = Geo()
    k = 16
    t = np.linspace(0, 1, k)
    a = bend * rng.uniform(-1, 1)
    P = np.column_stack([(t - 0.5) * L, a * L * 0.5 * (t - 0.5) ** 2 + 0.008 * np.sin(5 * t + seed), 0.3 * a * L * (t - 0.5) ** 2])
    R = r * np.sin(np.pi * np.clip(t * 0.94 + 0.03, 0, 1)) ** 0.62 * (1 + 0.12 * np.sin(4 * t + seed))
    prof = 1 + knots * fbm(
        np.stack(
            [
                np.repeat(t[:, None], 12, 1) * 6,
                np.cos(np.arange(12) * np.pi / 6)[None].repeat(k, 0),
                np.sin(np.arange(12) * np.pi / 6)[None].repeat(k, 0) + seed,
            ],
            -1,
        ),
        3,
    )
    V, T, Q = tube(P, R, 12, prof=prof)
    g.add(V, T, Q, mat=SKIN, rnd=rng.uniform(), tip=np.r_[np.repeat(t, 12), 0, 1])
    return g


def cabbage(r=0.095, seed=0):
    """White cabbage: a tight heart in overlapping wavy leaves."""
    rng = np.random.default_rng(seed)
    g = Geo()
    for i in range(9):
        a0 = i * 2.4
        tl = rng.uniform(0.1, 0.5) + 0.10 * (i // 3)
        n = 13
        u = np.linspace(-1, 1, n)
        A, B_ = np.meshgrid(u, u, indexing="ij")
        rr = r * (1 + 0.045 * (i // 3) + 0.012 * i % 3)
        q = norm(np.stack([A * 1.05, B_ * 1.05, 1.0 - 0.30 * (A**2 + B_**2)], -1))
        edge = np.maximum(np.abs(A), np.abs(B_))
        q = (
            q
            * (
                rr
                * (
                    1
                    + 0.10 * smooth(0.6, 1, edge)
                    + 0.05 * smooth(0.5, 1, edge) * np.sin(9 * np.arctan2(A, B_) + i)
                    + 0.02 * fbm(q * 4 + i, 2)
                )
            )[..., None]
        )
        M = rot((0, 0, 1), a0) @ rot((0, 1, 0), 1.35 - tl)
        g.add(q.reshape(-1, 3) @ M.T, quads=grid_quads(n, n, wrap_b=False), mat=SKIN, rnd=rng.uniform(), tip=edge.ravel())
    V, Q = _ball(5)
    g.add(V * r * 0.98, quads=Q, mat=SKIN, rnd=0.5, tip=0.0)
    return g


def greens(L=0.34, seed=0, n=16, w=0.045):
    """Bundle of leafy greens (cai, rau) tied at the foot."""
    rng = np.random.default_rng(seed)
    g = Geo()
    for i in range(n):
        a = rng.uniform(0, 6.28)
        s = rng.uniform(0.05, 0.5)
        d = (np.cos(a) * s, np.sin(a) * s, 1.0)
        l = L * rng.uniform(0.75, 1.1)
        V, T, Q = tube(
            np.array([(0, 0, 0), np.array(d) * l * 0.22, np.array(d) * l * 0.45]) + rng.normal(0, 0.006, 3),
            np.array([0.006, 0.005, 0.003]),
            5,
        )
        g.add(V, T, Q, mat=STEM, rnd=rng.uniform())
        blade(
            g,
            np.array(d) * l * 0.30,
            d,
            (np.cos(a + 0.6), np.sin(a + 0.6), 0.2),
            l * 0.72,
            w * rng.uniform(0.7, 1.2),
            rng.uniform(0.3, 1.3),
            k=7,
            fold=0.35,
            rnd=rng.uniform(),
        )
    return g


def onions(seed=0, n=16, L=0.36):
    """Hank of dried onions or garlic: bulbs hanging from their plaited leaves (hanh tim, toi)."""
    rng = np.random.default_rng(seed)
    g = Geo()
    for i in range(n):
        a = i * 2.4
        z = -L * (0.35 + 0.65 * i / n)
        p = np.array([np.cos(a) * 0.035, np.sin(a) * 0.035, z])
        V, Q = _ball(4)
        q = V * 0.021 * rng.uniform(0.8, 1.15)
        q[:, 2] *= 1.05
        q[:, 2] += 0.012 * np.maximum(V[:, 2], 0) ** 4
        g.add(q @ rot((rng.normal(), rng.normal(), 0), 0.4).T + p, quads=Q, mat=SKIN, rnd=rng.uniform(), tip=(V[:, 2] + 1) / 2)
        V, T, Q = tube(np.array([p + [0, 0, 0.02], p * [0.5, 0.5, 1] + [0, 0, 0.08], (0, 0, z * 0.4)]), np.array([0.005, 0.004, 0.003]), 5)
        g.add(V, T, Q, mat=STEM, rnd=rng.uniform())
    V, T, Q = tube(np.array([(0, 0, 0.02), (0, 0, -L * 0.5), (0, 0, -L * 0.95)]), np.array([0.010, 0.014, 0.006]), 7)
    g.add(V, T, Q, mat=STEM, rnd=0.3)
    return g


def coconut(seed=0):
    """Green drinking coconut (dua xiem)."""
    rng = np.random.default_rng(seed)
    g = Geo()
    V, Q = _ball(7)
    a = np.arctan2(V[:, 1], V[:, 0])
    V = V * (0.082 * (1 - 0.06 * np.cos(3 * a) * (1 - V[:, 2] ** 2)))[:, None] * [1, 1, 1.18]
    g.add(V, quads=Q, mat=SKIN, rnd=rng.uniform(), tip=0.5)
    for i in range(5):
        a = i * 1.257
        blade(g, np.array([0, 0, 0.092]), (np.cos(a), np.sin(a), 0.1), (0, 0, 1), 0.034, 0.017, 0.8, mat=STEM, k=4, rnd=rng.uniform())
    return g


def bananas(seed=0, hands=4):
    """Bunch of bananas on its stalk, hanging."""
    rng = np.random.default_rng(seed)
    g = Geo()
    V, T, Q = tube(np.array([(0, 0, 0.12), (0, 0, 0), (0.01, 0, -hands * 0.085)]), 0.014, 8)
    g.add(V, T, Q, mat=STEM, rnd=0.4)
    for h in range(hands):
        for i in range(12):
            a = i / 12 * 6.28 + h * 0.4
            z = -h * 0.085 - 0.02 * (i % 2)
            d = np.array([np.cos(a), np.sin(a), 0])
            t = np.linspace(0, 1, 8)
            P = d * (0.02 + 0.075 * np.sin(t * 1.5))[:, None] + np.array([0, 0, 1.0]) * (z - 0.03 + 0.105 * t**1.6)[:, None]
            V, T, Q = tube(P, 0.0155 * np.array([0.35, 0.75, 1, 1, 1, 0.9, 0.6, 0.25]), 7)
            g.add(V, T, Q, mat=SKIN, rnd=rng.uniform(), tip=np.r_[np.repeat(t, 7), 0, 1])
    return g


def basket(r=0.27, h=0.20, seed=0):
    """Woven bamboo basket (thung, can xe) built from its strips."""
    g = Geo()
    rows = 13
    n = 46
    th = np.linspace(0, 2 * np.pi, n * 3 + 1)
    for i in range(rows):
        z = h * (i + 0.5) / rows
        R = r * (0.74 + 0.26 * (z / h) ** 0.6) + 0.004 * np.sin(n / 2 * th + np.pi * (i % 2))
        P = np.column_stack([R * np.cos(th), R * np.sin(th), np.full_like(th, z)])
        V, T, Q, uv = sweep(P, rect_section(0.0035, h / rows * 0.92, 0.001), ref=(0, 0, 1))
        g.add(V, T, Q, mat=0, uvw=np.column_stack([uv, np.full(len(V), i)]), rnd=(i * 0.37) % 1)
    for a in np.arange(n) * 2 * np.pi / n:
        z = np.linspace(0, h, 5)
        R = r * (0.74 + 0.26 * (z / h) ** 0.6)
        P = np.column_stack([R * np.cos(a), R * np.sin(a), z])
        V, T, Q, uv = sweep(P, rect_section(0.004, 0.012, 0.001), ref=(np.cos(a), np.sin(a), 0))
        g.add(V, T, Q, mat=0, uvw=np.column_stack([uv, np.full(len(V), a)]), rnd=0.5)
    for z, k in ((h, 0.009), (0.006, 0.007)):
        R = r * (0.74 + 0.26 * (z / h) ** 0.6)
        P = np.column_stack([R * np.cos(th), R * np.sin(th), np.full_like(th, z)])
        V, T, Q = tube(P, k, 7)
        g.add(V, T, Q, mat=0, uvw=V, rnd=0.2)
    a = np.linspace(0, 2 * np.pi, 33)[:-1]
    V = np.concatenate([[[0, 0, 0.012]], np.column_stack([r * 0.74 * np.cos(a), r * 0.74 * np.sin(a), 0 * a + 0.012])])
    g.add(V, [[0, i + 1, (i + 1) % 32 + 1] for i in range(32)], mat=0, uvw=V, rnd=0.4)
    return g


KINDS = dict(
    pineapple=dict(make=lambda s: pineapple(s, 0.62), r=0.062, lie=True, h=0.100, len=0.235),
    pumpkin=dict(make=lambda s: lobed(0.115, 0.145, 10, 0.16, s), r=0.112, h=0.130),
    watermelon=dict(make=lambda s: melon(0.108, 1.2, s), r=0.112, lie=True, h=0.185, len=0.25),
    cabbage=dict(make=lambda s: cabbage(0.095, s), r=0.105, h=0.165),
    potato=dict(make=lambda s: tuber(0.17, 0.036, s), r=0.044, lie=True, h=0.052, len=0.15),
    cassava=dict(make=lambda s: tuber(0.34, 0.030, s, 0.2, 0.05), r=0.045, lie=True, h=0.052, len=0.32),
    tomato=dict(make=lambda s: lobed(0.036, 0.058, 5, 0.06, s, stem=0), r=0.037, h=0.052),
    onion=dict(make=lambda s: lobed(0.024, 0.044, 3, 0.02, s, dip=-0.3, stem=0.012), r=0.024, h=0.036),
    coconut=dict(make=lambda s: coconut(s), r=0.084, h=0.140),
    orange=dict(make=lambda s: lobed(0.037, 0.071, 1, 0, s, noise=0.015, stem=0), r=0.038, h=0.060),
    jicama=dict(make=lambda s: lobed(0.055, 0.085, 4, 0.12, s, stem=0.03), r=0.058, h=0.075),
    mango=dict(make=lambda s: tuber(0.115, 0.040, s, 0.3, 0.02), r=0.045, lie=True, h=0.062, len=0.10),
    carrot=dict(make=lambda s: tuber(0.18, 0.019, s, 0.1, 0.03), r=0.026, lie=True, h=0.030, len=0.16),
    pomelo=dict(make=lambda s: lobed(0.085, 0.185, 1, 0, s, dip=-0.18, noise=0.012, stem=0.01), r=0.086, h=0.14),
    greens=dict(make=lambda s: greens(0.34, s), r=0.11, lie=True, h=0.10, len=0.30),
    dragonfruit=dict(make=lambda s: dragonfruit(seed=s), r=0.052, h=0.08),
)


def heap(kind, X0, X1, Y0, Y1, top, base=0.0, seed=0, lim=2600):
    """Stack one kind over the rectangle up to a mounded height field top(x, y). Returns points, prototype index, 3x3 matrices."""
    rng = np.random.default_rng(seed)
    K = KINDS[kind]
    r, h = K["r"], K["h"]
    P = []
    layers = int(np.ceil(max(0.02, float(top(np.array(0.0), np.array(0.0), True)) - base) / h)) + 1
    sx, sy = (max(K["len"] * 0.95, r * 2), r * 2.02) if K.get("lie") else (r * 2.02, r * 1.75)
    for l in range(layers):
        ox, oy = (l % 2) * sx * 0.5, (l % 2) * sy * 0.5
        x = np.arange(X0 + r + ox, X1 - r * 0.6, sx)
        y = np.arange(Y0 + r + oy, Y1 - r * 0.6, sy)
        X, Y = np.meshgrid(x, y, indexing="ij")
        if not K.get("lie"):
            X = X + (np.arange(Y.shape[1]) % 2) * r
        X = X.ravel() + rng.normal(0, r * 0.13, X.size)
        Y = Y.ravel() + rng.normal(0, r * 0.10, Y.size)
        Zt = top(X, Y)
        z = base + r * 0.92 + l * h + rng.normal(0, h * 0.06, len(X))
        keep = (z < Zt) & (z + h * 2.3 > Zt) & (X < X1) & (Y < Y1)
        P.append(np.column_stack([X, Y, z])[keep])
    P = np.concatenate(P)
    P = P if len(P) <= lim else P[rng.choice(len(P), lim, False)]
    n = len(P)
    a = rng.uniform(0, 6.28, n)
    R = np.zeros((n, 3, 3))
    for i in range(n):
        if K.get("lie"):
            R[i] = (
                rot(
                    (0, 0, 1),
                    rng.normal(0, 0.16 if kind in ("pineapple", "watermelon") else 0.42)
                    + (np.pi if rng.uniform() < (0.86 if kind == "pineapple" else 0.5) else 0),
                )
                @ rot((0, 1, 0), rng.normal(0, 0.12) + (np.pi / 2 if kind in ("pineapple", "watermelon", "greens") else 0))
                @ (rot((0, 0, 1), a[i]) if kind in ("pineapple", "watermelon", "greens") else rot((1, 0, 0), a[i]))
            )
        else:
            R[i] = rot((0, 0, 1), a[i]) @ rot((1, 0, 0), rng.normal(0, 0.28))
    if kind == "pineapple":  # heaped by the middle of the fruit without its crown
        P -= np.einsum("nij,j->ni", R, np.array([0, 0, 0.12]))
    return P, rng.integers(0, 4, n), R * rng.uniform(0.88, 1.10, n)[:, None, None]


def mound(X0, X1, Y0, Y1, base, height, seed=0, flat=0.55):
    """Height field of a heap with rounded shoulders; f(0, 0, True) gives the maximum."""

    def f(x, y, peak=False):
        if peak:
            return base + height * 1.12
        u = np.clip(np.minimum((x - X0) / (X1 - X0), (X1 - x) / (X1 - X0)) / (0.5 * (1 - flat) + 1e-6), 0, 1)
        v = np.clip(np.minimum((y - Y0) / (Y1 - Y0), (Y1 - y) / (Y1 - Y0)) / (0.5 * (1 - flat) + 1e-6), 0, 1)
        return base + height * (0.35 + 0.65 * np.minimum(u, v) ** 0.7) * (1 + 0.12 * fbm(np.stack([x * 1.3, y * 1.3, 0 * x + seed], -1), 2))

    return f


def beo(items, H=4.6, lean=(0.10, 0.05), seed=0, spread=0.10, z0=1.35):
    """Cay beo: bamboo pole with samples of the cargo tied along it. items: list of kind names from top to bottom.
    Returns (pole geometry, [(kind, position, 3x3)] of what hangs, top point)."""
    rng = np.random.default_rng(seed)
    g = Geo()
    t = np.linspace(0, 1, 7)
    P = np.column_stack([lean[0] * H * t**1.15, lean[1] * H * t**1.15, -0.35 + (H + 0.35) * t])
    bamboo_pole(g, P, 0.031, 0.016, mat=0, seed=seed)
    C = catmull(P, 200)
    zs = np.maximum(H - 0.12 - np.r_[0, np.cumsum(rng.uniform(0.28, 0.85, len(items) - 1))], z0)
    out = []
    for i, (k, z) in enumerate(zip(items, zs)):
        c = C[np.argmin(np.abs(C[:, 2] - z))]
        a = rng.uniform(0, 6.28) if i else 0.0
        d = np.array([np.cos(a), np.sin(a), 0])
        L = rng.uniform(0.05, 0.13)
        q = c + d * (0.05 + spread * rng.uniform(0.3, 1)) - [0, 0, L]
        V, T, Q = tube(np.array([c + [0, 0, 0.012], c + d * 0.035 - [0, 0, 0.01], q]), 0.0032, 5)
        g.add(V, T, Q, mat=1, uvw=V)
        for dz in (-0.008, 0.0, 0.008):
            th = np.linspace(0, 6.28, 13)
            V, T, Q = tube(np.column_stack([0.030 * np.cos(th) + c[0], 0.030 * np.sin(th) + c[1], 0 * th + c[2] + dz]), 0.0032, 5)
            g.add(V, T, Q, mat=1, uvw=V)
        out.append((k, q, rot((0, 0, 1), rng.uniform(0, 6.28)) @ rot((1, 0, 0), rng.normal(0, 0.12))))
    return g, out, C[-1]


def hanging(kind, seed=0):
    """What dangles from the pole for one kind: single fruit or a tied bunch, hung from its origin. Slots as in the produce library."""
    rng = np.random.default_rng(seed + 11)
    g = Geo()
    if kind in ("onion", "garlic"):
        return onions(seed)
    if kind == "banana":
        return bananas(seed, 3)
    if kind == "pineapple":
        g.merge(pineapple(seed), xform(None, (0, 0, -0.19)))
        return g
    if kind == "greens":
        g.merge(greens(0.32, seed), xform(rot((1, 0, 0), np.pi), (0, 0, 0)))
        return g
    if kind in ("pumpkin", "watermelon", "cabbage", "pomelo", "coconut"):
        r = dict(pumpkin=0.085, watermelon=0.14, cabbage=0.115, pomelo=0.10, coconut=0.105)[kind]
        g.merge(KINDS[kind]["make"](seed), xform(None, (0, 0, -r - 0.02)))
        for a in np.arange(4) * np.pi / 2 + 0.4:
            t = np.linspace(0, np.pi, 10)
            R = KINDS[kind]["r"] * 1.03
            V, T, Q = tube(
                np.stack([R * np.sin(t) * np.cos(a), R * np.sin(t) * np.sin(a), -r - 0.02 + (r + 0.012) * np.cos(t)], 1), 0.0024, 4
            )
            g.add(V, T, Q, mat=STEM, rnd=0.9)
        return g
    for i in range(dict(potato=6, cassava=4, carrot=8, jicama=6, mango=5, tomato=8, orange=7, dragonfruit=3).get(kind, 5)):
        a = i * 2.4
        L = KINDS[kind].get("len", KINDS[kind]["r"] * 2)
        z = -L * 0.55 - 0.05 - 0.045 * (i % 3) - (0.05 * i if kind in ("tomato", "orange", "jicama", "dragonfruit") else 0)
        q = np.array([np.cos(a), np.sin(a), 0]) * KINDS[kind]["r"] * 0.85
        M = rot((np.cos(a + 1.57), np.sin(a + 1.57), 0), 0.12) @ (
            rot((0, 1, 0), np.pi / 2) if KINDS[kind].get("lie") else rot((1, 0, 0), rng.normal(0, 0.3))
        )
        g.merge(KINDS[kind]["make"](seed + i), xform(M, q + [0, 0, z]))
        V, T, Q = tube(np.array([(0, 0, 0), q * 0.6 + [0, 0, (z + L * 0.5) * 0.5], q + [0, 0, z + L * 0.42]]), 0.003, 4)
        g.add(V, T, Q, mat=STEM, rnd=0.8)
    return g
