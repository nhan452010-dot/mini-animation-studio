"""River front of Cai Rang: sheds on stilts, concrete town houses, coconut and nipa palms, water hyacinth, the road bridge."""

import numpy as np
from ..geo import Geo, box, catmull, cube_sphere, fbm, grid_quads, multi_ribbons, norm, rect_section, rot, smooth, sweep, tube
from .goods import blade
from .timber import antenna, beam, board, laundry, lathe, rope, sag, tin_plane, tin_plane_side

# material slots of the houses on stilts, in this order (see pieces.py)
ZINC, RUST, PAINTED, BOARDS, DARK, STILT, CLOTH1, CLOTH2, CLOTH3, CEMENT, DRUM, BOARDS2, FRAME = range(13)


def stilt_house(seed=0, W=6.0, D=6.5, floor=1.9, wall=2.6):
    """House over the water; the river side faces -y, x runs along the bank. Origin: water level under the front edge."""
    rng = np.random.default_rng(seed)
    g = Geo()
    wm = [BOARDS, BOARDS2, PAINTED][seed % 3]
    pt = rng.uniform(1.2, 1.9)
    for x in np.linspace(0, W, 5):
        for y in np.linspace(-pt, D, 5):
            beam(
                g,
                (x + rng.normal(0, 0.03), y, -1.8),
                (x + rng.normal(0, 0.03), y, floor),
                0.16 if y < 1 else 0.2,
                0.16,
                CEMENT if seed % 2 else STILT,
                up=(1, 0, 0),
            )
    for y in np.linspace(-pt, 1, 3):
        beam(g, (-0.15, y, floor - 0.10), (W + 0.15, y, floor - 0.10), 0.10, 0.16, STILT)
    for y in np.arange(-pt, 0.4, 0.17):
        board(g, np.array([W / 2, y, floor]), W + 0.1, 0.16, 0.03, DARK)
    board(g, np.array([W / 2, D / 2, floor + 0.02]), W, D, 0.05, STILT)
    bw = 0.15
    holes = [(W * 0.10, W * 0.34, 0.95, 2.05, 0), (W * 0.44, W * 0.62, 0.0, 2.12, 1), (W * 0.70, W * 0.92, 0.95, 2.05, 0)]
    if wm == PAINTED:
        tin_plane(g, 0, W, 0, floor + wall, 0.001, floor + 0.02, mat=wm, seed=seed)
    for x in np.arange(0, W, bw):
        xc = x + bw / 2
        h = [q for q in holes if q[0] < xc < q[1]]
        for za, zb in [(0, h[0][2]), (h[0][3], wall)] if h else [(0, wall)]:
            if zb - za > 0.02 and wm != PAINTED:
                board(g, np.array([xc, 0, floor + (za + zb) / 2]), bw - 0.004, 0.022, zb - za, wm)
    for a, b, z0, z1, door in holes:
        board(g, np.array([(a + b) / 2, 0.30, floor + (z0 + z1) / 2]), b - a, 0.02, z1 - z0, DARK)
        for xx in (a, b):
            beam(g, (xx, -0.02, floor + z0), (xx, -0.02, floor + z1), 0.06, 0.06, FRAME, up=(1, 0, 0))
        for zz in (z0, z1):
            beam(g, (a, -0.02, floor + zz), (b, -0.02, floor + zz), 0.06, 0.06, FRAME)
        if not door and rng.uniform() < 0.7:
            t = rng.uniform(0.6, 1.3)
            R = rot((0, 0, 1), -t)
            board(g, np.array([a, -0.03, floor + (z0 + z1) / 2]) + R @ np.array([(b - a) / 4, 0, 0]), (b - a) / 2, 0.02, z1 - z0, FRAME, R)
    for x in (0, W):
        for y in np.arange(0, D, 0.2):
            board(g, np.array([x, y + 0.1, floor + wall / 2]), 0.022, 0.195, wall, wm if wm != PAINTED else BOARDS)
    rise = rng.uniform(1.0, 1.5)
    tin_plane(g, -0.35, W + 0.35, -pt * 0.92 - 0.2, floor + wall - 0.12 - pt * 0.12, D * 0.45, floor + wall + rise, mat=ZINC, seed=seed)
    tin_plane(g, -0.35, W + 0.35, D + 0.4, floor + wall - 0.1, D * 0.45, floor + wall + rise, mat=RUST if seed % 2 else ZINC, seed=seed + 1)
    for x in np.linspace(0.1, W - 0.1, 4):
        beam(g, (x, -pt + 0.06, floor), (x, -pt + 0.06, floor + wall - 0.30), 0.07, 0.07, STILT, up=(1, 0, 0))
    for z in (floor + 0.45, floor + 0.88):
        beam(g, (0, -pt + 0.06, z), (W * 0.62, -pt + 0.06, z), 0.05, 0.05, STILT)
    for x in np.arange(0.1, W * 0.62, 0.22):
        beam(g, (x, -pt + 0.06, floor), (x, -pt + 0.06, floor + 0.88), 0.03, 0.03, STILT, up=(1, 0, 0))
    for i in range(12):
        z = floor - 0.1 - i * 0.26
        board(g, np.array([W * 0.82, -pt - 0.16 - i * 0.10, z]), 0.85, 0.20, 0.035, DARK)  # steps to the water
    for s in (-1, 1):
        beam(
            g,
            (W * 0.82 + s * 0.42, -pt - 0.1, floor),
            (W * 0.82 + s * 0.42, -pt - 0.16 - 1.35, floor - 3.2),
            0.06,
            0.14,
            STILT,
            up=(1, 0, 0),
        )
    if rng.uniform() < 0.8:  # washing line
        a, b = np.array([0.2, -pt + 0.1, floor + 1.75]), np.array([W * 0.6, -pt + 0.1, floor + 1.72])
        P = sag(a, b, 0.06)
        rope(g, P, 0.005, mat=STILT)
        for i in range(rng.integers(4, 8)):
            x = rng.uniform(0.4, W * 0.55)
            w = rng.uniform(0.18, 0.34)
            laundry(
                g, np.array([x, -pt + 0.1, floor + 1.69]), w, rng.uniform(0.5, 0.85), rng.choice([CLOTH1, CLOTH2, CLOTH3]), rng.integers(99)
            )
    return g


def shed_row(seed=0, W=6.0, D=7.0, floor=2.1, wall=2.4):
    """House of the Can Tho river front: patched corrugated sheets on a thicket of thin crooked stilts, low mono-pitch or gable roof.
    Slots: 0 grey sheet, 1 rusty sheet, 2 painted sheet, 3 boards, 4 dark, 5 stilts, 6-8 cloth, 9 cement, 10 tarp."""
    rng = np.random.default_rng(seed + 70)
    g = Geo()
    floor = floor + rng.uniform(-0.25, 0.35)
    wall = wall + rng.uniform(-0.2, 0.4)
    for x in np.arange(-0.05, W + 0.1, 0.42):
        for y in (-0.9, -0.1, 1.4, 3.6, D):
            if rng.uniform() < 0.12:
                continue
            a = np.array([x + rng.normal(0, 0.10), y + rng.normal(0, 0.12), -1.8])
            b = np.array([x + rng.normal(0, 0.10), y + rng.normal(0, 0.08), floor + 0.02])
            V, T, Q = tube(np.linspace(a, b, 5) + rng.normal(0, 0.018, (5, 3)), rng.uniform(0.035, 0.062) * np.linspace(1.1, 0.9, 5), 6)
            g.add(V, T, Q, mat=5, uvw=V)
    for y in (-0.9, -0.1, 1.4):
        beam(g, (-0.15, y, floor - 0.06), (W + 0.15, y, floor - 0.06), 0.08, 0.12, 5)
    board(g, np.array([W / 2, D / 2 - 0.45, floor + 0.02]), W + 0.1, D + 0.9, 0.05, 5)
    por = rng.uniform() < 0.55
    y0 = -0.02 if por else -0.88
    holes = (
        []
        if W < 4
        else [(rng.uniform(0.3, W * 0.4), rng.uniform(0.7, 1.1), por), (rng.uniform(W * 0.55, W - 1.4), rng.uniform(0.7, 1.2), False)]
    )
    for x in np.arange(0, W - 0.02, 0.80):
        m = rng.choice([0, 1, 2, 3], p=[0.36, 0.34, 0.14, 0.16])
        x1 = min(x + 0.80, W)
        h = [q for q in holes if q[0] < x + 0.4 < q[0] + max(q[1], 0.8)]
        parts = (
            ([(floor, floor + 0.85), (floor + 1.75, floor + wall)] if not h[0][2] else [(floor + 2.0, floor + wall)])
            if h
            else [(floor, floor + wall)]
        )
        for za, zb in parts:
            if m == 3:
                for xx in np.arange(x, x1 - 0.01, 0.16):
                    board(g, np.array([xx + 0.08, y0, (za + zb) / 2 + rng.normal(0, 0.02)]), 0.155, 0.02, zb - za, 3)
            else:
                tin_plane(
                    g,
                    x,
                    x1 - 0.02,
                    y0 - 0.001,
                    zb + rng.normal(0, 0.02),
                    y0,
                    za - rng.uniform(0, 0.12),
                    mat=m,
                    seed=seed + int(x * 10),
                    amp=0.009,
                )
        if h:
            board(g, np.array([x + 0.4, y0 + 0.35, floor + 1.2]), 0.8, 0.02, 2.2, 4)
    for x in (0, W):
        tin_plane_side(g, x, y0, D, floor, floor + wall, rng.choice([0, 1]), seed)
    rise = rng.uniform(0.35, 0.95)
    rm = lambda: rng.choice([0, 1], p=[0.45, 0.55])
    yr = D * rng.uniform(0.4, 0.75)
    for x in np.arange(-0.3, W + 0.25, 0.82):
        tin_plane(
            g,
            x,
            min(x + 0.84, W + 0.32),
            y0 - rng.uniform(0.45, 0.75),
            floor + wall - 0.06,
            yr,
            floor + wall + rise,
            mat=rm(),
            seed=seed + int((x + 1) * 7),
        )
        tin_plane(
            g, x, min(x + 0.84, W + 0.32), D + 0.4, floor + wall - 0.1, yr, floor + wall + rise, mat=rm(), seed=seed + int((x + 1) * 9)
        )
    if por:
        for x in np.arange(0, W + 0.1, W / 3):
            beam(g, (x, -0.86, floor), (x, -0.86, floor + wall - 0.1), 0.06, 0.06, 5, up=(1, 0, 0))
        for z in (floor + 0.5, floor + 0.9):
            beam(g, (0, -0.86, z), (W, -0.86, z), 0.04, 0.05, 5)
    for i in range(rng.integers(2, 6)):
        x = rng.uniform(0.3, W - 0.5)
        laundry(
            g,
            np.array([x, y0 - 0.10 if not por else -0.90, floor + rng.uniform(1.4, 1.75)]),
            rng.uniform(0.2, 0.55),
            rng.uniform(0.5, 1.0),
            rng.integers(6, 9),
            rng.integers(99),
        )
    if rng.uniform() < 0.5:
        x = rng.uniform(0.4, W - 0.8)
        lathe(g, [(0, 0), (0.28, 0), (0.30, 0.1), (0.29, 0.8), (0.10, 0.88), (0, 0.88)], 10, 24, (x, -0.55, floor + 0.02))
    return g


def concrete_house(seed=0, W=6.5, D=10.0, floors=2):
    """Narrow concrete town house behind the sheds: barred windows, balcony, parapet, steel water tank, aerials.
    Slots: 0 wall, 1 stained cement, 2 dark glass, 3 frames, 4 steel, 5 trim colour, 6 plants, 7 tarp."""
    rng = np.random.default_rng(seed + 130)
    g = Geo()
    fh = 3.4
    z0 = 1.3
    H = floors * fh
    V, T, Q = box(W, D, H, (W / 2, D / 2, z0 + H / 2), 0.02)
    g.add(V, T, Q, mat=0, uvw=V)
    for x in np.linspace(0.3, W - 0.3, 4):
        for y in (0.3, D / 2, D - 0.3):
            V, T, Q = box(0.3, 0.3, 3.4, (x, y, z0 - 1.6), 0.01)
            g.add(V, T, Q, mat=1, uvw=V)
    n = 2 if W < 6 else 3
    for f in range(floors):
        z = z0 + f * fh
        V, T, Q = box(W + 0.24, 0.5, 0.16, (W / 2, 0.0, z + fh - 0.08), 0.01)
        g.add(V, T, Q, mat=5 if f % 2 else 1, uvw=V)
        door = rng.integers(n) if f else 0
        for i in range(n):
            xc = W * (i + 0.5) / n
            w, a, b = (1.0, 0.02, 2.25) if i == door else (1.25, 0.95, 2.25)
            V, T, Q = box(w, 0.10, b - a, (xc, -0.02, z + (a + b) / 2), 0.005)
            g.add(V, T, Q, mat=2, uvw=V)
            for xx in (xc - w / 2, xc, xc + w / 2):
                beam(g, (xx, -0.09, z + a), (xx, -0.09, z + b), 0.06, 0.05, 3, up=(1, 0, 0))
            for zz in (a, b, a + (b - a) * 0.7):
                beam(g, (xc - w / 2, -0.09, z + zz), (xc + w / 2, -0.09, z + zz), 0.06, 0.05, 3)
            if i != door:
                for xx in np.linspace(xc - w / 2, xc + w / 2, 9)[1:-1]:
                    beam(g, (xx, -0.13, z + a), (xx, -0.13, z + b), 0.016, 0.016, 4, up=(1, 0, 0))
        if f:
            V, T, Q = box(W, 1.1, 0.14, (W / 2, -0.55, z), 0.01)
            g.add(V, T, Q, mat=1, uvw=V)
            for x in np.linspace(0.05, W - 0.05, int(W / 0.14)):
                beam(g, (x, -1.06, z + 0.05), (x, -1.06, z + 0.95), 0.025, 0.025, 4 if seed % 2 else 5, up=(1, 0, 0))
            beam(g, (0, -1.06, z + 0.97), (W, -1.06, z + 0.97), 0.05, 0.05, 4 if seed % 2 else 5)
            for x in rng.uniform(0.4, W - 0.4, rng.integers(1, 5)):
                lathe(g, [(0, 0), (0.11, 0), (0.15, 0.22), (0, 0.22)], 5, 24, (x, -0.8, z + 0.07))
                V = rng.normal(0, 1, (60, 3))
                V /= np.linalg.norm(V, axis=1)[:, None]
                plant(g, np.array([x, -0.8, z + 0.55]), 0.28, 6, rng)
    zt = z0 + H
    for a, b in (((0, 0), (W, 0)), ((0, 0), (0, D)), ((W, 0), (W, D)), ((0, D), (W, D))):
        beam(g, (*a, zt + 0.35), (*b, zt + 0.35), 0.14, 0.75, 0)
    x, y = rng.uniform(1.2, W - 1.2), D * 0.5
    a = np.linspace(0, 2 * np.pi, 25)[:-1]
    r = 0.55
    L = np.linspace(-0.8, 0.8, 9)
    P = np.array([(r * (1 if abs(l) < 0.75 else 0.8)) for l in L])
    V = np.stack([np.repeat(L[:, None], 24, 1) + x, y + np.outer(P, np.cos(a)), zt + 1.55 + np.outer(P, np.sin(a))], -1).reshape(-1, 3)
    g.add(V, quads=grid_quads(9, 24), mat=4, uvw=V, rnd=0.5)
    for xx in (x - 0.5, x + 0.5):
        beam(g, (xx, y, zt), (xx, y, zt + 1.05), 0.06, 0.8, 4, up=(1, 0, 0))

    for k in range(rng.integers(1, 3)):
        antenna(g, (rng.uniform(0.3, W - 0.3), rng.uniform(0.5, D - 0.5), zt), rng.uniform(3.0, 5.5), seed + k, 4)
    return g


def plant(g, c, r, mat, rng, n=70, l=0.13):

    for _ in range(n):
        d = rng.normal(0, 1, 3)
        d[2] = abs(d[2]) * 0.8
        d /= np.linalg.norm(d)
        blade(g, c + d * r * rng.uniform(0.2, 0.9), d + rng.normal(0, 0.3, 3), (0, 0, 1), l, l * 0.28, 0.5, mat=mat, k=4, rnd=rng.uniform())


def coconut_palm(seed=0, h=9.0, fronds=24):
    """Coconut palm. Slots: 0 trunk, 1 leaflets, 2 nuts and dry fronds."""
    rng = np.random.default_rng(seed)
    g = Geo()
    ln = rng.normal(0, 0.16, 2) + np.array([0, -0.10])
    t = np.linspace(0, 1, 40)
    P = np.stack([ln[0] * h * t**1.6, ln[1] * h * t**1.6, h * t], 1)
    R = (0.15 - 0.055 * t + 0.10 * np.exp(-t * 14)) * (1 + 0.035 * np.sin(t * 40 * np.pi))
    V, T, Q = tube(P, R, 12)
    g.add(V, T, Q, mat=0, uvw=V, rnd=0.5)
    top = P[-1]
    C, Wd, rn = [], [], []
    for i in range(fronds):
        a = i * 2.4 + rng.normal(0, 0.15)
        k = i / fronds
        el = 1.25 - 1.75 * k + rng.normal(0, 0.08)
        L = rng.uniform(3.2, 4.1) * (1 - 0.18 * (k < 0.2))
        s = np.linspace(0, 1, 16)
        e = el - (1.05 + 0.5 * k) * s**1.4
        d = np.stack([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)], 1)
        M = top + np.concatenate([[[0, 0, 0]], np.cumsum(d[:-1] * L / 15, 0)])
        V, T, Q = tube(M, 0.022 * (1 - 0.8 * s), 5)
        g.add(V, T, Q, mat=1, rnd=0.8, tip=0.4)
        m = 92
        u = np.linspace(0.10, 1.0, m)
        c = np.stack([np.interp(u, s, M[:, j]) for j in range(3)], 1)
        tg = norm(np.stack([np.interp(u, s, d[:, j]) for j in range(3)], 1))
        sd = norm(np.cross(tg, [0, 0, 1.0]))
        upv = np.cross(sd, tg)
        for sg in (-1, 1):
            l = 0.78 * np.sin(np.pi * (u * 0.82 + 0.12)) ** 0.7 * rng.uniform(0.85, 1.1, m)
            dr = norm(sd * sg + tg * 0.55 + upv * (0.10 + rng.normal(0, 0.10, m)[:, None]))
            q = np.stack(
                [
                    c,
                    c + dr * (l * 0.5)[:, None] - [0, 0, 0.02],
                    c + dr * l[:, None] - np.array([0, 0, 1.0]) * (l * (0.28 + 0.3 * rng.uniform(0, 1, m)))[:, None],
                ],
                1,
            )
            C.append(q)
            wv = norm(tg * 0.8 - upv * 0.3)
            Wd.append(np.stack([wv * 0.010, wv * 0.020, wv * 0.003], 1))
            rn.append(np.full(m, min(1, max(0, (k - 0.85) * 6)) if k > 0.85 else rng.uniform(0, 0.5)))
    C, Wd, rn = np.concatenate(C), np.concatenate(Wd), np.concatenate(rn)
    V, Q = multi_ribbons(C, Wd)
    g.add(V, quads=Q, mat=1, rnd=np.repeat(rn, 6), tip=np.tile([0, 0, 0.5, 0.5, 1, 1], len(C)))

    for i in range(rng.integers(5, 11)):
        a = rng.uniform(0, 6.28)
        V, Q = cube_sphere(4)
        g.add(
            norm(V) * [0.10, 0.10, 0.125] + top + [np.cos(a) * 0.24, np.sin(a) * 0.24, -0.18 - rng.uniform(0, 0.22)],
            quads=Q,
            mat=2,
            rnd=rng.uniform(),
        )
    return g


def nipa(seed=0, n=11, L=4.2):
    """Dua nuoc: nipa palm clump, fronds rising straight out of the mud. Slots as for the coconut palm."""
    rng = np.random.default_rng(seed)
    g = Geo()
    C, Wd, rn = [], [], []
    for i in range(n):
        a = i * 2.4 + rng.normal(0, 0.3)
        el = rng.uniform(0.95, 1.40)
        l = L * rng.uniform(0.65, 1.05)
        s = np.linspace(0, 1, 14)
        e = el - 0.85 * s**1.8 * rng.uniform(0.6, 1.2)
        d = np.stack([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)], 1)
        M = np.array([rng.normal(0, 0.25), rng.normal(0, 0.25), -0.2]) + np.concatenate([[[0, 0, 0]], np.cumsum(d[:-1] * l / 13, 0)])
        V, T, Q = tube(M, 0.040 * (1 - 0.85 * s), 6)
        g.add(V, T, Q, mat=1, rnd=0.6, tip=0.2)
        m = 54
        u = np.linspace(0.20, 1.0, m)
        c = np.stack([np.interp(u, s, M[:, j]) for j in range(3)], 1)
        tg = norm(np.stack([np.interp(u, s, d[:, j]) for j in range(3)], 1))
        sd = norm(np.cross(tg, [0, 0, 1.0]))
        up = np.cross(sd, tg)
        for sg in (-1, 1):
            q = 0.80 * np.sin(np.pi * (u * 0.75 + 0.20)) ** 0.6 * rng.uniform(0.8, 1.1, m)
            dr = norm(sd * sg + tg * 0.75 + up * (0.25 + rng.normal(0, 0.12, m)[:, None]))
            C.append(np.stack([c, c + dr * (q * 0.5)[:, None], c + dr * q[:, None] - np.array([0, 0, 1.0]) * (q * 0.14)[:, None]], 1))
            wv = norm(tg - up * 0.2)
            Wd.append(np.stack([wv * 0.018, wv * 0.034, wv * 0.004], 1))
            rn.append(np.full(m, rng.uniform(0, 0.6)))
    C, Wd, rn = np.concatenate(C), np.concatenate(Wd), np.concatenate(rn)
    V, Q = multi_ribbons(C, Wd)
    g.add(V, quads=Q, mat=1, rnd=np.repeat(rn, 6), tip=np.tile([0, 0, 0.5, 0.5, 1, 1], len(C)))
    return g


def bridge(span=170.0, deck=9.5, width=12.0, seed=0):
    """Concrete girder road bridge across the river (along x), centred at the origin; the middle bays rise for boats. Slots: 0 concrete, 1 dark steel, 2 lamp."""
    g = Geo()
    xs = np.linspace(-span / 2 - 60, span / 2 + 60, 60)
    z = deck - 4.2 * np.clip(np.abs(xs) / (span / 2 + 60), 0, 1) ** 2

    def slab(y, w, h, dz, mat=0):
        P = np.column_stack([xs, 0 * xs + y, z + dz])
        V, T, Q, uv = sweep(P, rect_section(w, h, 0.02), ref=(0, 0, 1))
        g.add(V, T, Q, mat=mat, uvw=V)

    slab(0, width, 0.35, 0.0)
    for y in np.linspace(-width / 2 + 1, width / 2 - 1, 5):
        slab(y, 0.5, 1.5, -0.9)
    for y in (-width / 2 + 0.15, width / 2 - 0.15):
        slab(y, 0.25, 0.50, 0.4)
        slab(y, 0.10, 0.08, 1.15, 1)
    for x in np.arange(-span / 2 - 58, span / 2 + 58, 2.0):
        zz = float(np.interp(x, xs, z))
        for y in (-width / 2 + 0.15, width / 2 - 0.15):
            V, T, Q = box(0.08, 0.08, 0.75, (x, y, zz + 0.8))
            g.add(V, T, Q, mat=1, uvw=V)
    for x in np.arange(-span / 2, span / 2 + 1, span / 5):
        zz = float(np.interp(x, xs, z)) - 1.65
        V, T, Q = box(1.6, width - 0.6, 0.9, (x, 0, zz - 0.45), 0.06)
        g.add(V, T, Q, mat=0, uvw=V)
        for y in (-3.2, 3.2):
            V, T, Q = tube(np.array([(x, y, -4), (x, y, zz - 0.9)]), 0.75, 20)
            g.add(V, T, Q, mat=0, uvw=V)
        V, T, Q = box(3.4, width - 1.0, 1.3, (x, 0, 0.25), 0.08)
        g.add(V, T, Q, mat=0, uvw=V)
    for x in np.arange(-span / 2 - 40, span / 2 + 41, 26.0):
        zz = float(np.interp(x, xs, z))
        P = catmull(
            np.array(
                [(x, width / 2 - 0.2, zz), (x, width / 2 - 0.2, zz + 6.5), (x, width / 2 - 0.6, zz + 7.8), (x, width / 2 - 2.0, zz + 8.2)]
            ),
            14,
        )
        V, T, Q = tube(P, 0.07, 7)
        g.add(V, T, Q, mat=1, uvw=V)
        V, T, Q = box(0.30, 0.8, 0.10, (x, width / 2 - 2.3, zz + 8.2), 0.02)
        g.add(V, T, Q, mat=2, uvw=V)
    return g


class River:
    """A straight river that flows along y: water between two banks that wander a little. left, right: metres from x = 0 to the water's
    edge. Give `height` to Scene.ground, and stand houses along edge(side, y)."""

    def __init__(self, left=44.0, right=26.0, seed=2):
        self.width, self.seed = {-1: left, 1: right}, seed

    def edge(self, side, y):
        """Metres from x = 0 to the water's edge at y. side: -1 left, 1 right."""
        y = np.asarray(y, float)
        wander = fbm(np.stack([y / 38.0, 0 * y + side + self.seed, 0 * y], -1), 2)
        return self.width[side] + 2.6 * wander + 0.00012 * np.maximum(y - 60, 0) ** 2

    def height(self, x, y):
        """Land over the water level: muddy slope, a flat bank, and the river bed."""
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        d = np.where(x < 0, -x - self.edge(-1, y), x - self.edge(1, y))
        lump = 0.16 * fbm(np.stack([y / 2.2, d / 2.2, 0 * y + self.seed], -1), 3) * smooth(-6, 0, d)
        return -3.0 + 1.8 * smooth(-14, -4, d) + 1.35 * smooth(-4, 1.2, d) + 1.0 * smooth(1, 7, d) + lump


def hyacinth(seed=0, r=0.30, n=70, flower=0.12):
    """Luc binh: a raft of glossy round leaves on swollen stalks, a few lilac flower spikes. Slots: 0 leaf, 1 stalk, 2 flower."""
    rng = np.random.default_rng(seed)
    g = Geo()
    for i in range(n):
        a = rng.uniform(0, 6.283)
        q = r * np.sqrt(rng.uniform())
        p = np.array([q * np.cos(a), q * np.sin(a), -0.01])
        b = rng.uniform(0, 6.283)
        tl = rng.uniform(0.15, 0.75)
        d = norm(np.array([np.cos(b) * tl, np.sin(b) * tl, 1.0]))
        L = rng.uniform(0.07, 0.19)
        e = p + d * L
        V, T, Q = tube(np.array([p, p + d * L * 0.35, p + d * L * 0.7, e]), np.array([0.006, 0.012, 0.007, 0.004]), 6)
        g.add(V, T, Q, mat=1, rnd=rng.uniform())
        m, k = 9, 5
        w = rng.uniform(0.032, 0.058)
        s = norm(np.cross(d, [0, 0, 1.0]) + 1e-9)
        fw = norm(np.cross(s, d) * -0.3 + d * 0.55 + np.array([np.cos(b), np.sin(b), 0]) * 0.8)
        nr = norm(np.cross(s, fw))
        u = np.linspace(-1, 1, m)
        v = np.linspace(0, 1, k)
        Vv = []
        for vv in v:
            ww = w * np.sin(np.pi * (vv * 0.80 + 0.17)) ** 0.55
            Vv.append(e + fw * vv * w * 2.1 + s * (u * ww)[:, None] + nr * ((u**2) * w * 0.28 + 0.15 * w * vv**2)[:, None])
        g.add(np.concatenate(Vv), quads=grid_quads(k, m, wrap_b=False), mat=0, rnd=rng.uniform(), tip=np.repeat(v, m) * 0.7)
    for i in range(rng.poisson(n * flower * 0.12)):
        a = rng.uniform(0, 6.283)
        q = r * 0.8 * np.sqrt(rng.uniform())
        p = np.array([q * np.cos(a), q * np.sin(a), 0.10])
        V, T, Q = tube(np.array([p, p + [0, 0, 0.12]]), 0.004, 5)
        g.add(V, T, Q, mat=1, rnd=0.5)
        for j in range(26):
            b = j * 2.4
            blade(
                g,
                p + [0, 0, 0.06 + 0.07 * j / 26],
                (np.cos(b), np.sin(b), 0.35),
                (0, 0, 1),
                0.034,
                0.012,
                0.5,
                mat=2,
                k=4,
                rnd=rng.uniform(),
            )
    return g
