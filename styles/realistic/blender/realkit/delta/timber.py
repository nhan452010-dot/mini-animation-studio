"""Parts that boats and houses of the delta are built from: timber, planks, rope, bamboo, corrugated sheets, tyres, laundry.
Every part carries the attribute "uvw" in metres, x along the grain."""

import numpy as np
from ..geo import box, catmull, fbm, grid_quads, rect_section, rot, sweep, tube

# material slots of boats, in this order (see materials.Kit.boat)
SLOTS = (
    "hull inner deck trim cabin roof dark bamboo tyre rope metal frame eye plate net red white shutter tarp shade emblem straw"
).split()
(
    HULL,
    INNER,
    DECK,
    TRIM,
    CABIN,
    ROOF,
    DARK,
    BAMBOO,
    TYRE,
    ROPE,
    METAL,
    FRAME,
    EYE,
    PLATE,
    NET,
    RED,
    WHITE,
    SHUTTER,
    TARP,
    SHADE,
    EMBLEM,
    STRAW,
) = range(len(SLOTS))


def beam(g, p, q, w, h, mat, up=(0, 0, 1), r=0.0):
    """Squared timber from p to q."""
    p, q = np.asarray(p, float), np.asarray(q, float)
    V, T, Q, uv = sweep(np.linspace(p, q, 3), rect_section(w, h, 0.1 * min(w, h)), ref=up)
    o = abs(hash((round(float(p.sum()), 3), round(float(q.sum()), 3)))) % 97 * 0.37
    g.add(V, T, Q, mat=mat, uvw=np.column_stack([uv[:, 0] + o, uv[:, 1] + o, np.full(len(V), o)]))


def board(g, c, sx, sy, sz, mat, R=None, bevel=0.004, o=None):
    """Plank centred at c; the grain runs along its longest side."""
    V, T, Q = box(sx, sy, sz, bevel=bevel)
    a = int(np.argmax([sx, sy, sz]))
    b = [i for i in range(3) if i != a]
    o = abs(hash(tuple(np.round(c, 3)))) % 89 * 0.41 if o is None else o
    uvw = np.column_stack([V[:, a] + o, V[:, b[0]] + o * 1.7, V[:, b[1]] + o])
    V = V if R is None else V @ np.asarray(R).T
    g.add(V + c, T, Q, mat=mat, uvw=uvw)


def rope(g, P, r=0.011, mat=ROPE, n=6):
    V, T, Q = tube(np.asarray(P, float), r, n)
    g.add(V, T, Q, mat=mat, uvw=V)


def sag(a, b, s, n=14):
    """Slack line between two points, s = sag in metres."""
    k = np.linspace(0, 1, n)[:, None]
    P = np.asarray(a, float) * (1 - k) + np.asarray(b, float) * k
    P[:, 2] -= 4 * s * (k * (1 - k))[:, 0]
    return P


def tyre(g, c, r=0.27, w=0.085, yaw=0.0, mat=TYRE):
    a = np.linspace(0, 2 * np.pi, 33)[:-1]
    b = np.linspace(0, 2 * np.pi, 13)[:-1]
    A, Bb = np.meshgrid(a, b, indexing="ij")
    R = r - w + w * np.cos(Bb) * (1 + 0.06 * np.cos(24 * A) * (np.cos(Bb) > 0.3))
    V = np.stack([R * np.cos(A), w * 1.05 * np.sin(Bb), R * np.sin(A)], -1).reshape(-1, 3) @ rot((0, 0, 1), yaw).T + c
    i = np.arange(32)[:, None]
    j = np.arange(12)[None]
    Q = np.stack([i * 12 + j, i * 12 + (j + 1) % 12, (i + 1) % 32 * 12 + (j + 1) % 12, (i + 1) % 32 * 12 + j], -1).reshape(-1, 4)
    g.add(V, quads=Q, mat=mat, uvw=V)


def bamboo_pole(g, P, r0, r1, mat=BAMBOO, n=10, seed=0):
    """Bamboo with swollen nodes along a path."""
    P = catmull(P, 90)
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    rng = np.random.default_rng(seed)
    nd = np.cumsum(rng.uniform(0.24, 0.38, 60))
    nd = nd[nd < L[-1]]
    Lf = np.sort(np.unique(np.concatenate([L, nd, nd - 0.012, nd + 0.012]).clip(0, L[-1])))
    P = np.stack([np.interp(Lf, L, P[:, k]) for k in range(3)], 1)
    d = np.abs(Lf[:, None] - nd[None]).min(1) if len(nd) else Lf * 0 + 1
    R = np.interp(Lf, [0, L[-1]], [r0, r1]) * (1 + 0.16 * np.exp(-((d / 0.010) ** 2)))
    V, T, Q = tube(P, R, n)
    k = len(Lf)
    u = np.r_[np.repeat(Lf, n), 0, L[-1]]
    node = np.r_[np.repeat(np.exp(-((d / 0.012) ** 2)), n), 0, 0]
    a = np.r_[np.tile(np.arange(n) / n * 0.2, k), 0, 0]
    g.add(V, T, Q, mat=mat, uvw=np.column_stack([u, a, np.full(len(V), seed * 1.3)]), node=node)


def corrugated(g, x0, x1, half, z_edge, z_mid, mat=ROOF, pitch=0.076, amp=0.010, nx=None, over=0.0, seed=0, thick=0.004):
    """Arched roof of corrugated sheets; ridges run across the boat (x = along the boat)."""
    rng = np.random.default_rng(seed)
    w = 0.80
    xs = np.arange(x0, x1, w)
    for i, xa in enumerate(xs):
        xb = min(xa + w + 0.06, x1)
        m = max(8, int((xb - xa) / pitch * 8))
        X = np.linspace(xa, xb, m)
        t = np.linspace(-1, 1, 25)
        dz = rng.normal(0, 0.006) + 0.008 * (i % 2)
        Xg, Tg = np.meshgrid(X, t, indexing="ij")
        Zg = z_edge + (z_mid - z_edge) * (1 - Tg**2) + amp * np.sin(Xg / pitch * 2 * np.pi) + dz
        Yg = Tg * half * (1 + rng.normal(0, 0.006))
        P = np.stack([Xg, Yg, Zg], -1).reshape(-1, 3)
        q = grid_quads(m, 25, wrap_b=False)
        uvw = np.stack([Xg, Yg, np.full_like(Xg, i * 1.7)], -1).reshape(-1, 3)
        g.add(P, quads=q[:, ::-1], mat=mat, uvw=uvw)
        g.add(P - [0, 0, thick], quads=q, mat=mat, uvw=uvw)


def tin_plane(g, x0, x1, ya, za, yb, zb, mat, pitch=0.076, amp=0.010, seed=0):
    """Flat sheet roof sloping from (ya, za) to (yb, zb); ridges run down the slope."""
    rng = np.random.default_rng(seed)
    w = 0.82
    for i, x in enumerate(np.arange(x0, x1, w)):
        X = np.linspace(x, min(x + w + 0.05, x1 + 0.05), 48)
        t = np.linspace(0, 1, 6)
        Xg, Tg = np.meshgrid(X, t, indexing="ij")
        d = rng.normal(0, 0.010) + 0.006 * (i % 2)
        e = rng.uniform(-0.05, 0.05)
        V = np.stack([Xg, ya + (yb - ya) * (Tg * (1 + e * 0.3)), za + (zb - za) * Tg + amp * np.sin(Xg / pitch * 6.283) + d], -1).reshape(
            -1, 3
        )
        q = grid_quads(48, 6, wrap_b=False)
        q = q if yb > ya else q[:, ::-1]
        uvw = np.stack([Xg, Tg * 3, np.full_like(Xg, i * 1.9 + seed)], -1).reshape(-1, 3)
        g.add(V, quads=q, mat=mat, uvw=uvw)
        g.add(V - [0, 0, 0.004], quads=q[:, ::-1], mat=mat, uvw=uvw)


def tin_plane_side(g, x, ya, yb, za, zb, mat, seed=0):
    """Corrugated side wall in the plane x = const."""
    n = int((yb - ya) / 0.012)
    y = np.linspace(ya, yb, n)
    V = np.concatenate([np.column_stack([x + 0.009 * np.sin(y / 0.076 * 6.283), y, 0 * y + z]) for z in (za, zb)])
    g.add(V, quads=grid_quads(2, n, wrap_b=False), mat=mat, uvw=np.column_stack([V[:, 1], V[:, 2], 0 * V[:, 0] + seed]), rnd=0.5)


def laundry(g, p, w, h, mat, seed=0, yaw=0.0):
    """A shirt or cloth hanging from a line, softly folded."""
    rng = np.random.default_rng(int(seed))
    n, m = 15, 12
    u = np.linspace(-1, 1, n)
    v = np.linspace(0, 1, m)
    U, V = np.meshgrid(u, v, indexing="ij")
    k = 1 - 0.25 * np.sin(np.pi * np.clip(V, 0, 1)) * (rng.uniform() < 0.5)
    X = (
        np.stack(
            [U * w * k, (0.035 * np.sin(U * 6 + seed) + 0.02 * np.sin(U * 13 + 2 * seed)) * (0.3 + V) + 0.10 * V**2 * np.sin(seed), -V * h],
            -1,
        ).reshape(-1, 3)
        @ rot((0, 0, 1), yaw).T
    )
    q = grid_quads(n, m, wrap_b=False)
    g.add(X + p, quads=q, mat=mat, rnd=rng.uniform(), uvw=X)


def lathe(g, prof, mat, n=36, at=(0, 0, 0), rnd=0.5):
    """Surface of revolution of (radius, height) points."""
    P = np.asarray(prof, float)
    a = np.arange(n) * 2 * np.pi / n
    V = np.stack([np.outer(P[:, 0], np.cos(a)), np.outer(P[:, 0], np.sin(a)), np.repeat(P[:, 1:2], n, 1)], -1).reshape(-1, 3) + at
    g.add(V, quads=grid_quads(len(P), n), mat=mat, rnd=rnd, uvw=V)
    return g


def antenna(g, at, h=2.6, seed=0, mat=METAL):
    """Television aerial on a thin mast."""
    r = np.random.default_rng(seed)
    at = np.asarray(at, float)
    V, T, Q = tube(np.array([at, at + [0.03, 0, h]]), 0.014, 6)
    g.add(V, T, Q, mat=mat, uvw=V)
    a = r.uniform(0, 6.28)
    d = np.array([np.cos(a), np.sin(a), 0])
    e = np.array([-d[1], d[0], 0])
    c = at + [0.03, 0, h - 0.1]
    V, T, Q = tube(np.array([c - d * 0.55, c + d * 0.55]), 0.010, 5)
    g.add(V, T, Q, mat=mat, uvw=V)
    for k in np.linspace(-0.5, 0.5, 7):
        l = 0.40 - 0.22 * (k + 0.5)
        V, T, Q = tube(np.array([c + d * k - e * l, c + d * k + e * l]), 0.005, 4)
        g.add(V, T, Q, mat=mat, uvw=V)


def ladder(g, a, b, w=0.36, mat=TRIM):
    a, b = np.asarray(a, float), np.asarray(b, float)
    for s in (-1, 1):
        beam(g, a + [0, s * w / 2, 0], b + [0, s * w / 2, 0], 0.035, 0.06, mat)
    n = int(np.linalg.norm(b - a) / 0.27)
    for i in range(1, n + 1):
        p = a + (b - a) * i / (n + 0.6)
        beam(g, p - [0, w / 2, 0], p + [0, w / 2, 0], 0.07, 0.025, mat)


def tarp(g, x0, x1, w, za, zb, seed=0, mat=TARP, drop=0.18, stripe=0.16):
    """Awning on two poles: slack striped sheet from the house roof (x0, za) out over the hold (x1, zb)."""
    n, m = 40, 26
    t = np.linspace(0, 1, n)
    v = np.linspace(-1, 1, m)
    T_, V_ = np.meshgrid(t, v, indexing="ij")
    z = (
        za
        + (zb - za) * T_
        - 0.10 * np.sin(np.pi * T_) * (1 - 0.4 * V_**2)
        - drop * np.abs(V_) ** 4
        + 0.018 * np.sin(9 * V_ + 7 * T_ + seed)
        + 0.025 * fbm(np.stack([T_ * 3, V_ * 3, 0 * T_ + seed], -1), 2)
    )
    X = np.stack([x0 + (x1 - x0) * T_ + 0.02 * np.sin(5 * V_ + seed), w * V_, z], -1).reshape(-1, 3)
    g.add(X, quads=grid_quads(n, m, wrap_b=False), mat=mat, uvw=X, rnd=(np.floor((X[:, 1] + 5) / stripe) % 2))
    for s in (-1, 1):
        p = np.array([x1 - 0.03, s * (w - 0.06), zb - 0.02])
        V, T, Q = tube(np.array([[p[0] - 0.05, s * (w + 0.02), za - 1.9], p]), 0.020, 7)
        g.add(V, T, Q, mat=BAMBOO, uvw=V, node=np.zeros(len(V)))
        rope(g, sag(p, p + [0.9, s * 0.25, -1.0], 0.05), 0.005)
