"""Everyday things on the boats: pots, stove, bowls, kettles, crates, stools, parasol, oars, buckets, flower pots."""

import numpy as np
from ..geo import Geo, box, grid_quads, norm, rot, smooth, tube
from .goods import blade
from .timber import beam, lathe

# material slots, in this order (see materials.Kit.gear)
SLOTS = "alu clay bowl red plastic-blue green glass woods parasol foam dark soup".split()
ALU, CLAY, BOWL, RED, BLUE, GREEN, GLASS, WOOD, CLOTH, FOAM, BLACK, SOUP = range(len(SLOTS))


def pot(g, at, r=0.19, h=0.24, lid=False, mat=ALU, soup=True):
    lathe(
        g,
        [
            (0, 0),
            (r * 0.92, 0),
            (r, 0.02),
            (r, h),
            (r + 0.012, h + 0.004),
            (r + 0.012, h + 0.010),
            (r - 0.004, h + 0.008),
            (r - 0.006, 0.02),
            (0, 0.015),
        ],
        mat,
        at=at,
    )
    for s in (-1, 1):
        a = np.linspace(0, np.pi, 9)
        V, T, Q = tube(np.stack([s * (r + 0.035 * np.sin(a)), 0.05 * np.cos(a), 0 * a + h * 0.78], 1) + at, 0.006, 6)
        g.add(V, T, Q, mat=mat, uvw=V)
    if lid:
        lathe(
            g,
            [(r + 0.012, h + 0.012), (r * 0.6, h + 0.040), (0.02, h + 0.052), (0.018, h + 0.075), (0.026, h + 0.082), (0, h + 0.086)],
            mat,
            at=at,
        )
    elif soup:
        lathe(g, [(r - 0.006, h * 0.82), (0, h * 0.82)], SOUP, at=at)


def stove(g, at):
    lathe(g, [(0, 0), (0.13, 0), (0.17, 0.14), (0.175, 0.20), (0.155, 0.205), (0.12, 0.10), (0, 0.09)], CLAY, at=at)


def bowls(g, at, n=8, r=0.085):
    for i in range(n):
        lathe(
            g,
            [
                (0, 0.012),
                (0.04, 0.010),
                (0.04, 0),
                (0.044, 0),
                (r * 0.8, 0.035),
                (r, 0.062),
                (r - 0.004, 0.062),
                (r * 0.75, 0.036),
                (0, 0.016),
            ],
            BOWL,
            28,
            np.asarray(at) + [0, 0, i * 0.022],
            rnd=i * 0.13 % 1,
        )


def ladle(g, at):
    """Soup ladle held at the top of its handle (at); the bowl hangs in front and to the left of it."""
    at = np.asarray(at, float)
    cup = at + [0.10, -0.20, -0.26]
    lathe(g, [(0, 0), (0.035, 0.004), (0.050, 0.022), (0.052, 0.040)], ALU, 20, cup)
    V, T, Q = tube(np.array([cup + [-0.045, 0.02, 0.035], cup + [-0.06, 0.05, 0.10], at, at + [-0.012, 0.024, 0.05]]), 0.005, 6)
    g.add(V, T, Q, mat=ALU, uvw=V)


def kettle(g, at, r=0.10):
    lathe(
        g,
        [
            (0, 0),
            (r, 0),
            (r * 1.05, 0.03),
            (r * 0.85, 0.12),
            (r * 0.4, 0.155),
            (r * 0.38, 0.165),
            (0.012, 0.175),
            (0.012, 0.19),
            (0, 0.195),
        ],
        ALU,
        at=at,
    )
    V, T, Q = tube(np.array([(r * 0.85, 0, 0.06), (r * 1.4, 0, 0.10), (r * 1.75, 0, 0.165)]) + at, np.array([0.022, 0.015, 0.011]), 8)
    g.add(V, T, Q, mat=ALU, uvw=V)
    a = np.linspace(0, np.pi, 12)
    V, T, Q = tube(np.stack([r * 0.8 * np.cos(a), 0 * a, 0.12 + 0.13 * np.sin(a)], 1) + at, 0.006, 6)
    g.add(V, T, Q, mat=BLACK, uvw=V)


def crate(g, at, s=(0.52, 0.36, 0.26), mat=RED, yaw=0.0):
    R = rot((0, 0, 1), yaw)
    at = np.asarray(at, float)

    def b(c, d):
        V, T, Q = box(*d, np.array(c), 0.004)
        g.add(V @ R.T + at, T, Q, mat=mat, uvw=V)

    b((0, 0, 0.01), (s[0], s[1], 0.015))
    for sx in (-1, 1):
        for z in np.linspace(0.04, s[2] - 0.015, 5):
            b((sx * s[0] / 2, 0, z), (0.012, s[1], 0.030))
            b((0, sx * s[1] / 2, z), (s[0], 0.012, 0.030))
        for sy in (-1, 1):
            b((sx * s[0] / 2, sy * s[1] / 2, s[2] / 2), (0.030, 0.030, s[2]))
        for y in np.linspace(-0.3, 0.3, 3):
            b((sx * s[0] / 2, y * s[1], s[2] / 2), (0.014, 0.018, s[2]))
            b((y * s[0], sx * s[1] / 2, s[2] / 2), (0.018, 0.014, s[2]))


def stool(g, at, mat=BLUE, h=0.26, w=0.27):
    at = np.asarray(at, float)
    V, T, Q = box(w, w, 0.022, at + [0, 0, h], 0.008)
    g.add(V, T, Q, mat=mat, uvw=V)
    for sx in (-1, 1):
        for sy in (-1, 1):
            V, T, Q = tube(np.array([(sx * w * 0.55, sy * w * 0.55, 0), (sx * w * 0.42, sy * w * 0.42, h)]) + at, 0.014, 6)
            g.add(V, T, Q, mat=mat, uvw=V)
        V, T, Q = box(w * 0.96, 0.012, 0.05, at + [0, sx * w * 0.46, h - 0.05], 0.003)
        g.add(V, T, Q, mat=mat, uvw=V)
        V, T, Q = box(0.012, w * 0.96, 0.05, at + [sx * w * 0.46, 0, h - 0.05], 0.003)
        g.add(V, T, Q, mat=mat, uvw=V)


def bucket(g, at, mat=GREEN, r=0.15, h=0.26):
    lathe(g, [(0, 0.01), (r * 0.78, 0.01), (r, h), (r + 0.008, h), (r + 0.008, h - 0.012), (r * 0.80, 0), (0, 0)], mat, at=at)
    a = np.linspace(0, np.pi, 14)
    V, T, Q = tube(np.stack([r * np.cos(a), 0.10 * np.sin(a), h - 0.02 - 0.02 * np.sin(a)], 1) + at, 0.004, 5)
    g.add(V, T, Q, mat=ALU, uvw=V)


def flowerpot(g, at, rng, k=1.0):
    """Clay pot with a small bougainvillea. Slots: 0 clay, 1 leaf, 2 flower, 3 twig."""

    at = np.asarray(at, float)
    r, h = 0.13 * k, 0.20 * k
    lathe(
        g,
        [
            (0, 0.01),
            (r * 0.72, 0),
            (r, h - 0.03),
            (r * 1.10, h - 0.03),
            (r * 1.10, h),
            (r * 0.95, h),
            (r * 0.92, h - 0.025),
            (0, h - 0.025),
        ],
        0,
        28,
        at,
        rnd=rng.uniform(),
    )
    for _ in range(9):  # arching twigs, leaves below, flowers towards the tips
        a = rng.uniform(0, 6.283)
        d = np.array([np.cos(a), np.sin(a), 0])
        l = k * rng.uniform(0.30, 0.52)
        t = np.linspace(0, 1, 9)[:, None]
        P = (
            at
            + [0, 0, h - 0.03]
            + d * l * 0.75 * t**1.4
            + np.array([0, 0, 1.0]) * l * (1.25 * t - 0.55 * t**2.4)
            + rng.normal(0, 0.006, (9, 3)) * t
        )
        V, T, Q = tube(P, np.linspace(0.006, 0.002, 9) * k, 5)
        g.add(V, T, Q, mat=3, uvw=V)
        for u in rng.uniform(0.18, 1.0, 26):
            p = P[int(u * 8)] + rng.normal(0, 0.018, 3) * k
            e = norm(d * 0.5 + rng.normal(0, 0.7, 3) + [0, 0, 0.2])
            f = u > 0.52 and rng.uniform() < 0.72
            if not f:
                blade(g, p, e, (0, 0, 1), 0.060 * k, 0.032 * k, 0.5, mat=1, k=4, rnd=rng.uniform())
                continue
            for q in range(3):
                c = np.cos(2.094 * q)
                s_ = np.sin(2.094 * q)
                x = norm(np.cross(e, [0.3, 0.2, 1.0]))
                y = np.cross(e, x)
                blade(g, p, norm(e * 0.7 + c * x + s_ * y), e, 0.038 * k, 0.034 * k, -0.4, mat=2, k=4, rnd=rng.uniform())


def glass_case(g, at, s=(0.62, 0.34, 0.42)):
    """Small aluminium and glass cabinet of the noodle and bread sellers."""
    at = np.asarray(at, float)
    hx, hy = s[0] / 2, s[1] / 2
    for x in (-hx, hx):
        for y in (-hy, hy):
            beam(g, at + [x, y, 0], at + [x, y, s[2]], 0.018, 0.018, ALU, up=(1, 0, 0))
    for z in (0, s[2] * 0.5, s[2]):
        for y in (-hy, hy):
            beam(g, at + [-hx, y, z], at + [hx, y, z], 0.018, 0.018, ALU)
        for x in (-hx, hx):
            beam(g, at + [x, -hy, z], at + [x, hy, z], 0.018, 0.018, ALU)
        V, T, Q = box(s[0], s[1], 0.006, at + [0, 0, z])
        g.add(V, T, Q, mat=ALU, uvw=V)
    for y in (-hy, hy):
        V, T, Q = box(s[0] - 0.02, 0.003, s[2] - 0.02, at + [0, y, s[2] / 2])
        g.add(V, T, Q, mat=GLASS, uvw=V)
    for x in (-hx, hx):
        V, T, Q = box(0.003, s[1] - 0.02, s[2] - 0.02, at + [x, 0, s[2] / 2])
        g.add(V, T, Q, mat=GLASS, uvw=V)
    for i, x in enumerate(np.arange(-hx + 0.085, hx - 0.06, 0.15)):  # nests of white noodles and greens inside
        for j, y in enumerate(np.arange(-hy + 0.085, hy - 0.06, 0.15)):
            lathe(
                g,
                [(0, 0), (0.052, 0.004), (0.060, 0.025), (0.035, 0.045), (0, 0.048)],
                BOWL if (i + j) % 3 else CLOTH,
                16,
                at + [x, y, s[2] * 0.5 + 0.006],
                rnd=0.9,
            )


def parasol(g, at, r=1.05, h=2.05, tilt=(0.10, 0.06), n=8, mat=CLOTH):
    """Big market umbrella with eight ribs and a slack hem."""
    at = np.asarray(at, float)
    M = rot((0, 1, 0), tilt[0]) @ rot((1, 0, 0), tilt[1])
    V, T, Q = tube(np.array([(0, 0, 0), (0, 0, h * 0.5), (0, 0, h + 0.06)]), 0.017, 8)
    g.add(V @ M.T + at, T, Q, mat=ALU, uvw=V)
    m = 12
    k = n * 8
    a = np.arange(k) * 2 * np.pi / k
    t = np.linspace(0, 1, m)
    A, Tt = np.meshgrid(a, t, indexing="xy")
    seg = np.abs(np.cos(A * n / 2))
    R = r * Tt * (1 - 0.06 * (1 - seg) * Tt)
    Z = h - 0.46 * r * Tt**1.7 - 0.05 * r * (1 - seg) * Tt**2
    V = np.stack([R * np.cos(A), R * np.sin(A), Z], -1)
    hem = V[-1] * [1.004, 1.004, 1] - np.array([0, 0, 0.10]) + np.array([0, 0, 0.012]) * np.sin(a * n * 1.5)[:, None]
    V = np.concatenate([V.reshape(-1, 3), hem])
    g.add(
        V @ M.T + at,
        quads=grid_quads(m + 1, k),
        mat=mat,
        uvw=np.column_stack([np.tile(a, m + 1), np.repeat(np.r_[t, 1.1], k), 0 * V[:, 0]]),
        rnd=np.floor(np.tile(a, m + 1) / (2 * np.pi / n) + 0.5) % 2,
    )
    for i in range(n):
        b = i * 2 * np.pi / n
        P = np.stack([r * t * np.cos(b), r * t * np.sin(b), h - 0.46 * r * t**1.7 - 0.012], 1)
        V, T, Q = tube(P, 0.0045, 5)
        g.add(V @ M.T + at, T, Q, mat=ALU, uvw=V)


def oar(L=3.1):
    """Oar along +z: grip at z = 0, blade at the far end, flat in the x-z plane. Slot 0 wood."""
    g = Geo()
    V, T, Q = tube(np.array([(0, 0, -0.06), (0, 0, 0.4), (0, 0, L * 0.7), (0, 0, L - 0.2)]), np.array([0.017, 0.019, 0.021, 0.014]), 9)
    g.add(V, T, Q, mat=0, uvw=V[:, [2, 0, 1]])
    k = 12
    t = np.linspace(0, 1, k)
    w = 0.085 * smooth(-0.15, 0.45, t) * (1 - 0.25 * smooth(0.85, 1.0, t))
    z = L - 0.95 + t * 0.95
    V = np.concatenate([np.stack([s * w, o * (0.011 - 0.006 * t), z], 1) for s, o in ((-1, 0), (0, 1), (1, 0), (0, -1))])
    Q = [[i + a * k, i + ((a + 1) % 4) * k, i + 1 + ((a + 1) % 4) * k, i + 1 + a * k] for a in range(4) for i in range(k - 1)]
    g.add(V, quads=Q, mat=0, uvw=V[:, [2, 0, 1]])
    g.add(V[[k - 1, 2 * k - 1, 3 * k - 1, 4 * k - 1]], quads=[[0, 1, 2, 3]], mat=0)
    return g


def crossbar(g, p, L=0.21):
    """T-shaped oar grip, level when the blade stands upright."""
    V, T, Q = tube(np.array([p - np.array([0, L / 2, 0]), p + np.array([0, L / 2, 0])]), 0.014, 8)
    g.add(V, T, Q, mat=0, uvw=V)
