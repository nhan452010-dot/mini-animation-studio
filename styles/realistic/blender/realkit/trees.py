"""Broadleaf trees, shrubs and grass: recursive branching with folded leaf cards. CATALOG lists what a scene can plant.

The materials write the picture layer "sway" (1 = top of a tree): realkit/scene.py moves these parts in the wind."""

import numpy as np
from .geo import Geo, multi_tubes, norm, rot

BARK, LEAF = 0, 1


def foliage(g, rng, at, along, n, leaf, twig=0.42, per=5, spread=0.9, droop=0.30):
    """Adds n leaves to g. They sit on short side twigs (`per` at each point `at`, leaning towards `along`), so the crown
    gets clumps and gaps. A leaf is oval, folded along the midrib and bent down at the tip; leaf = half its length."""
    side = norm(along[:, None] * 0.8 + rng.normal(0, spread, (len(at), per, 3))) * (twig * rng.uniform(0.5, 1.2, (len(at), per, 1)))
    i, j, s = rng.integers(0, len(at), n), rng.integers(0, per, n), rng.uniform(0.1, 1, n)[:, None]
    root = at[i] + side[i, j] * s - np.array([0, 0, 0.25 * twig]) * s**2
    u = norm(norm(side[i, j]) * 0.7 + rng.normal(0, 0.6, (n, 3)) - [0, 0, droop])
    up = norm(rng.normal(0, 0.45, (n, 3)) + [0, 0, 0.9])
    w = norm(np.cross(u, up))
    up = np.cross(w, u)
    size = 2 * leaf * rng.uniform(0.55, 1.2, n)[:, None]
    # along the leaf, half width, height: midrib points 0 3 6 7, left edge 1 4, right edge 2 5
    shape = np.array(
        [
            (0, 0, 0),
            (0.32, 0.27, 0.07),
            (0.32, -0.27, 0.07),
            (0.32, 0, 0),
            (0.68, 0.21, 0.02),
            (0.68, -0.21, 0.02),
            (0.68, 0, -0.05),
            (1, 0, -0.17),
        ]
    )
    V = root[:, None] + size[:, None] * (u[:, None] * shape[:, :1] + w[:, None] * shape[:, 1:2] + up[:, None] * shape[:, 2:])
    T = np.array([(0, 3, 1), (0, 2, 3), (1, 3, 6), (1, 6, 4), (3, 2, 5), (3, 5, 6), (4, 6, 7), (6, 5, 7)])
    depth = np.linalg.norm((root - at.mean(0)) / (at.std(0) * 2 + 1e-3), axis=1)
    g.add(
        V.reshape(-1, 3),
        (T[None] + (np.arange(n) * 8)[:, None, None]).reshape(-1, 3),
        mat=LEAF,
        rnd=np.repeat(rng.uniform(0, 1, n), 8),
        dep=np.repeat(np.clip(depth, 0, 1.5), 8),
    )


def tree(seed, h=9.0, spread=0.62, leaves=130000, leaf=0.044, trunk=0.34, bare=0.0, crown=0.32, char=0.0):
    rng = np.random.default_rng(seed)
    g = Geo()
    paths = {}
    tips = []

    def grow(p, d, L, r, lvl):
        k = 7
        P = [p]
        dd = d.copy()
        for i in range(k - 1):
            dd = norm(dd + rng.normal(0, 0.10 + 0.05 * lvl, 3) + np.array([0, 0, 0.06 if lvl < 2 else -0.01]))
            P.append(P[-1] + dd * L / (k - 1))
        P = np.array(P)
        R = np.linspace(r, r * (0.62 if lvl < 4 else 0.3), k)
        if lvl == 0:
            R[0] *= 1.45
            R[1] *= 1.10
        paths.setdefault(k, []).append((P, R))
        if lvl >= 4 or r < 0.012:
            for i in range(2, k):
                tips.append((P[i], norm(P[i] - P[i - 1]), lvl))
            return
        if lvl >= 3:
            for i in range(3, k):
                tips.append((P[i], dd, lvl))
        n = {0: 5, 1: 4, 2: 4, 3: 4}[lvl]
        base = rng.uniform(0, 6.28)
        for j in range(n):
            t = rng.uniform(crown if lvl == 0 else 0.30, 1.0) if j else 1.0
            i = min(int(t * (k - 1)), k - 2)
            q = P[i] + (P[i + 1] - P[i]) * (t * (k - 1) - i)
            a = base + 2.4 * j + rng.normal(0, 0.3)
            el = rng.uniform(0.45, 1.05) if j else rng.uniform(0.05, 0.3)
            ax = norm(np.cross(dd, [np.cos(a), np.sin(a), 0.1]))
            nd = rot(ax, el * (spread / 0.62)) @ dd
            grow(q, nd, L * rng.uniform(0.58, 0.80), max(0.010, r * rng.uniform(0.48, 0.66) * (1.1 if j == 0 else 1)), lvl + 1)

    grow(np.zeros(3), np.array([rng.normal(0, 0.05), rng.normal(0, 0.05), 1.0]), h * 0.40, trunk, 0)
    P = np.array([p for p, _ in paths[7]])
    R = np.array([r for _, r in paths[7]])
    V, Q = multi_tubes(P, R, 7)
    g.add(V, quads=Q, mat=BARK, rnd=0.5)
    if leaves and tips:
        foliage(g, rng, np.array([t[0] for t in tips]), np.array([t[1] for t in tips]), int(leaves * (1 - bare)), leaf)
    return g


def bush(seed, r=1.0, leaves=26000, leaf=0.026):
    rng = np.random.default_rng(seed)
    g = Geo()
    m = 44
    a = rng.uniform(0, 6.28, m)
    el = rng.uniform(0.5, 1.5, m)
    d = np.stack([np.cos(a) * np.cos(el), np.sin(a) * np.cos(el), np.sin(el)], 1)
    s = np.linspace(0, 1, 6)
    P = d[:, None] * (s * r)[None, :, None] * rng.uniform(0.6, 1.1, (m, 1, 1)) + rng.normal(0, 0.03, (m, 6, 3)) * s[None, :, None]
    V, Q = multi_tubes(P, np.linspace(0.02, 0.005, 6)[None].repeat(m, 0) * r, 5)
    g.add(V, quads=Q, mat=BARK, rnd=0.5)
    out = norm(P[:, 2:] - P[:, 1:-1]).reshape(-1, 3)
    at = P[:, 2:].reshape(-1, 3)
    at[:, 2] = np.maximum(at[:, 2], 0.06)
    foliage(g, rng, at, out, leaves, leaf, twig=0.30 * r, per=9, droop=0.1)
    return g


def grass_tuft(seed, n=46, h=0.26, r=0.10, dry=0.5):
    """A tuft of meadow grass, a few seed heads included."""
    rng = np.random.default_rng(seed)
    g = Geo()
    a = rng.uniform(0, 6.28, n)
    b = np.stack([np.cos(a), np.sin(a), 0 * a], 1) * (r * np.sqrt(rng.uniform(0, 1, n)))[:, None]
    s = np.linspace(0, 1, 5)
    L = h * rng.uniform(0.45, 1.25, n)
    az = a + rng.normal(0, 0.8, n)
    d = np.stack([np.cos(az), np.sin(az), 0 * az], 1)
    bend = rng.uniform(0.1, 1.0, n)
    C = (
        b[:, None]
        + np.array([0, 0, 1.0])[None, None] * (L[:, None] * (s - 0.25 * bend[:, None] * s**2.4))[..., None]
        + d[:, None] * (L[:, None] * bend[:, None] * 0.75 * s**2)[..., None]
    )
    w = (
        np.stack([-np.sin(az), np.cos(az), 0 * az], 1)[:, None]
        * (rng.uniform(0.0018, 0.0036, n)[:, None] * np.array([0.8, 1, 0.85, 0.55, 0.06]))[..., None]
    )
    V = np.stack([C - w, C + w], 2).reshape(-1, 3)
    i = np.arange(4)
    q = np.stack([2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2], -1)
    Q = (q[None] + (np.arange(n) * 10)[:, None, None]).reshape(-1, 4)
    g.add(V, quads=Q, mat=0, rnd=np.repeat(np.clip(rng.normal(dry, 0.28, n), 0, 1), 10), hgt=np.tile(np.repeat(s, 2), n))
    return g


def materials(bl, autumn=0.15, char=0.0):
    def bark(n):
        p = n.coord("Object")
        a = n.noise(n.v("MULTIPLY", p, (9, 9, 1.6)), 2.4, 6, 0.65)
        c = n.mix(n.mr(a, 0.3, 0.7), (0.045, 0.034, 0.025, 1), (0.17, 0.135, 0.10, 1))
        c = n.mix(char, c, (0.012, 0.010, 0.009, 1))
        n.out(n.principled(Base_Color=c, Roughness=0.9, Normal=n.bump(a, 1.0, 0.03)))

    def leaf(n):
        r = n.attr("rnd")
        n.attr("dep")
        o = n.info("Random")
        c = n.mix(r, (0.045, 0.085, 0.018, 1), (0.115, 0.155, 0.035, 1))
        c = n.mix(n.mr(r, 1 - autumn, 1.0), c, (0.32, 0.20, 0.045, 1))
        c = n.mix(n.mul(o, 0.45), c, (0.13, 0.125, 0.03, 1))
        c = n.mix(char, c, (0.02, 0.015, 0.012, 1))
        n.out(
            n.mixs(
                0.42 * (1 - char),
                n.principled(Base_Color=c, Roughness=0.48, Specular_IOR_Level=0.35),
                n.bsdf("trans", n.mix(1.0, c, (1.9, 2.1, 0.9, 1), "MULTIPLY")),
            ),
            aovs=dict(sway=n.mr(n.sep(n.coord("Object"))[2], 0.0, 9.0, 0.15, 1.0)),
        )

    def grass(n):
        r = n.attr("rnd")
        h = n.attr("hgt")
        o = n.info("Random")
        c = n.ramp(r, [(0, (0.060, 0.105, 0.022)), (0.45, (0.125, 0.165, 0.040)), (0.75, (0.33, 0.27, 0.10)), (1, (0.55, 0.42, 0.19))])
        c = n.mix(n.mr(h, 0.35, 0, 0, 0.55), c, (0.045, 0.040, 0.015, 1))
        c = n.mix(n.mul(o, 0.3), c, (0.24, 0.20, 0.07, 1))
        c = n.mix(char, c, (0.012, 0.010, 0.008, 1))
        n.out(
            n.mixs(
                0.38 * (1 - char),
                n.principled(Base_Color=c, Roughness=0.42, Specular_IOR_Level=0.4),
                n.bsdf("trans", n.mix(1.0, c, (1.5, 1.5, 1.0, 1), "MULTIPLY")),
            ),
            aovs=dict(sway=n.mul(h, 0.5)),
        )

    return dict(bark=bl.material("bark", bark), leaf=bl.material("leaf", leaf), grass=bl.material("grass", grass))


# name -> (builder, arguments, height in metres)
CATALOG = {
    "oak": (tree, dict(seed=4), 9.0),
    "ash": (tree, dict(seed=7, h=10.5, spread=0.58), 10.5),
    "apple": (tree, dict(seed=23, h=6.2, spread=0.72, leaves=75000), 6.0),
    "poplar": (tree, dict(seed=19, h=12.5, spread=0.40, leaves=170000), 12.5),
    "bare": (tree, dict(seed=11, h=8.2, spread=0.66, leaves=0), 8.0),
    "bush": (bush, dict(seed=2, r=1.2), 1.2),
    "shrub": (bush, dict(seed=5, r=0.7, leaves=11000), 0.7),
}
LOW = dict(leaves=2600, leaf=0.26)  # a tree for woods more than about 150 m away


def slots(M):
    """Material list in the order of the mesh slots BARK, LEAF."""
    return [M["bark"], M["leaf"]]
