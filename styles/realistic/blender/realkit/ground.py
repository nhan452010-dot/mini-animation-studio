"""Ground: rolling land with a grass, earth or sand surface, paths and a shore; grass tufts and distant woods stand on it."""

import numpy as np
from . import bl
from .geo import Geo, fbm, grid_quads, smooth

# share of bare earth, colour pairs (dark, light) of earth and of the cover between it
GROUNDS = {
    "meadow": dict(
        about="Green meadow with some dry blades",
        bare=0.0,
        dirt=((0.135, 0.092, 0.056), (0.265, 0.195, 0.125)),
        cover=((0.052, 0.072, 0.022), (0.125, 0.135, 0.042)),
        dry=0.40,
    ),
    "dry-grass": dict(
        about="Late summer grass, straw-coloured",
        bare=0.12,
        dirt=((0.17, 0.12, 0.075), (0.32, 0.24, 0.155)),
        cover=((0.13, 0.105, 0.042), (0.30, 0.235, 0.105)),
        dry=0.78,
    ),
    "earth": dict(
        about="Trodden yard or field road",
        bare=1.0,
        dirt=((0.135, 0.092, 0.056), (0.265, 0.195, 0.125)),
        cover=((0.052, 0.072, 0.022), (0.125, 0.135, 0.042)),
        dry=0.5,
    ),
    "mud": dict(
        about="Silty river bank with patches of green",
        bare=0.45,
        dirt=((0.060, 0.042, 0.026), (0.135, 0.098, 0.060)),
        cover=((0.045, 0.080, 0.018), (0.10, 0.15, 0.035)),
        dry=0.15,
    ),
    "sand": dict(
        about="Beach or river sand",
        bare=1.0,
        dirt=((0.36, 0.28, 0.185), (0.56, 0.46, 0.32)),
        cover=((0.13, 0.12, 0.06), (0.25, 0.22, 0.11)),
        dry=0.7,
    ),
}


def rolling(x, y, hills=1.0, seed=0.0):
    """Default land: nearly flat within 30 m of the origin, soft hills further out, ridges on the horizon."""
    n = lambda s, o: fbm(np.stack([x / s + o + seed, y / s - o, 0 * x + 0.37 * o], -1), 3)
    r = np.hypot(x, y)
    return hills * (
        0.10 * n(9.0, 7.7)
        + 2.2 * n(70.0, 3.1) * smooth(25, 110, r)
        + smooth(160, 900, r) * (34 + 62 * n(420.0, 11.0) + 9 * n(150.0, 5.0))
        + smooth(900, 3200, r) * (120 + 330 * n(1100.0, 2.4))
    )


def path_distance(x, y, paths):
    """Distance to the nearest of the polylines."""
    P = np.stack([np.asarray(x, float), np.asarray(y, float)], -1)
    d = np.full(P.shape[:-1], 1e9)
    for line in paths:
        L = np.asarray(line, float)
        for a, b in zip(L[:-1], L[1:]):
            v = b - a
            t = np.clip(((P - a) @ v) / (v @ v), 0, 1)
            d = np.minimum(d, np.linalg.norm(P - a - t[..., None] * v, axis=-1))
    return d


def material(kind):
    g = GROUNDS[kind]
    c4 = lambda c: tuple(c) + (1,)
    d0, d1 = map(np.array, g["dirt"])
    g0, g1 = g["cover"]

    def f(n):
        p = n.geo()
        a = n.noise(p, 0.9, 5, 0.62)
        b = n.noise(p, 7.0, 6, 0.68)
        fine = n.noise(p, 46.0, 4, 0.7)
        pebble = n.mul(n.mr(n.voro(p, 11.0, "F1"), 0.30, 0.16), n.mr(n.noise(p, 2.3, 3), 0.50, 0.62))
        if kind == "sand":
            pebble = n.mul(pebble, 0.15)
        dirt = n.mix(n.mr(b, 0.3, 0.7), c4(d0), c4(d1))
        dirt = n.mix(n.mr(a, 0.5, 0.72, 0, 0.6), dirt, c4(d0 * 0.77))
        dirt = n.mix(n.mr(fine, 0.55, 0.8, 0, 0.5), dirt, c4(d1 * 1.4))
        dirt = n.mix(pebble, dirt, (0.33, 0.30, 0.255, 1))
        cover = n.mix(n.mr(b, 0.3, 0.7), c4(g0), c4(g1))
        cover = n.mix(n.mr(a, 0.42, 0.7, 0, 0.7), cover, (0.21, 0.175, 0.065, 1))
        c = n.mix(n.add(n.sub(1.0, n.attr("dirt")), n.mul(n.sub(b, 0.5), 0.5)), dirt, cover)
        wet = n.attr("wet")
        c = n.mix(n.mul(wet, 0.62), c, n.mix(1.0, c, (0.30, 0.27, 0.24, 1), "MULTIPLY"))
        h = n.add(n.add(n.mul(b, 0.55), n.mul(fine, 0.16)), n.mul(pebble, 0.5))
        n.out(n.principled(Base_Color=c, Roughness=n.mixf(wet, 0.93, 0.42), Specular_IOR_Level=0.3, Normal=n.bump(h, 0.9, 0.05)))

    return bl.material("ground_" + kind, f)


def mesh(name, kind, height, cam, fwd=0.0, half=np.pi, paths=(), width=2.4, level=None, near=0.5, far=6000, na=720, nr=560):
    """Fan of terrain around the camera (fwd: azimuth it looks at, half: half angle), so that detail follows the view."""
    a = np.linspace(-half, half, na) + fwd
    r = np.concatenate([[0.0], near * (far / near) ** np.linspace(0, 1, nr - 1)])
    A, R = np.meshgrid(a, r)
    X, Y = cam[0] + np.sin(A) * R, cam[1] + np.cos(A) * R
    Z = height(X, Y)
    rough = fbm(np.stack([X * 0.45, Y * 0.45, 0 * X], -1), 4)
    dirt = np.full(X.shape, float(GROUNDS[kind]["bare"]))
    if paths:
        dirt = np.maximum(dirt, smooth(width * 0.5 + 0.5, width * 0.5 - 0.6, path_distance(X, Y, paths) + 0.8 * rough))
    wet = np.zeros(X.shape)
    if level is not None:
        wet = smooth(level + 0.16, level + 0.03, Z + 0.05 * rough)
        dirt = np.maximum(dirt, smooth(level + 0.42, level + 0.12, Z + 0.16 * rough))
    g = Geo()
    g.add(np.stack([X, Y, Z], -1).reshape(-1, 3), quads=grid_quads(nr, na, wrap_b=False)[:, ::-1], dirt=dirt.ravel(), wet=wet.ravel())
    return bl.mesh(name, g, [material(kind)])


def spread(rng, n, cam, fwd, half, r0, r1, power=0.75):
    """n random places in a fan before the camera, denser near it."""
    a = rng.uniform(-half, half, n) + fwd
    r = r0 * (r1 / r0) ** (rng.uniform(0, 1, n) ** power)
    return cam[0] + np.sin(a) * r, cam[1] + np.cos(a) * r, r


def upright(rng, n, scale, stretch=0.0):
    """Random turns about the vertical with a scale: (n, 3, 3)."""
    a = rng.uniform(0, 6.283, n)
    M = np.zeros((n, 3, 3))
    M[:, 0, 0] = np.cos(a) * scale
    M[:, 0, 1] = -np.sin(a) * scale
    M[:, 1, 0] = np.sin(a) * scale
    M[:, 1, 1] = np.cos(a) * scale
    M[:, 2, 2] = scale * rng.uniform(1 - stretch, 1 + stretch, n)
    return M
