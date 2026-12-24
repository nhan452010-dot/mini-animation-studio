"""Hats and head scarves, in the space of the resting head (metres, facing -y). They are rigid with the skull, and the hair under them
gives way.

    head=dict(style=..., wear=[("non-la", dict(ribbon=(.46, .11, .17)))])     # in an entry of cast.CAST"""

import numpy as np
from ..geo import catmull, fbm, grid_quads, norm, rot, smooth, tube
from . import face, fabrics
from .hair import Skull


class Wear:
    """parts: (name, vertices, quads, attributes, material, thickness). tuck: function that keeps hair (n, 3) under the hat."""

    def __init__(self, parts, tuck):
        self.parts, self.tuck = parts, tuck


def _dir(azimuth, elevation):
    """Direction from the middle of the head. azimuth 0 = the face, positive to the person's left."""
    return np.stack([np.sin(azimuth) * np.cos(elevation), -np.cos(azimuth) * np.cos(elevation), np.sin(elevation)], -1)


def _angles(d):
    return np.arctan2(d[..., 0], -d[..., 1]), np.arcsin(np.clip(d[..., 2], -1, 1))


def _cover(skull, rim, gap, points=72, rings=18, lump=None, top=0.0):
    """A shell over the skull above the elevation rim(azimuth). Returns vertices as a grid (rings, points), with its angles."""
    a = np.arange(points) * 2 * np.pi / points
    u = np.linspace(0, 1, rings)[:, None]
    e = rim(a)[None] * (1 - u) + 1.555 * u
    d = _dir(np.broadcast_to(a, e.shape), e)
    r = skull.radius(d.reshape(-1, 3)).reshape(e.shape)
    r = r + gap + top * smooth(0.3, 1.0, u) + (0 if lump is None else lump(a[None], u))
    return skull.c + d * r[..., None], a, u


def _press(skull, rim, gap):
    """Keeps hair above the rim within `gap` metres of the skin."""

    def tuck(X):
        v = X - skull.c
        r = np.linalg.norm(v, axis=-1)
        d = v / np.maximum(r, 1e-6)[:, None]
        a, e = _angles(d)
        above = smooth(-0.40, 0.0, e - rim(a))
        i = np.flatnonzero((above > 0) & (r > 0.06))
        most = skull.radius(d[i]) + gap
        out = X.copy()
        less = np.minimum(most - r[i], 0) * above[i]
        out[i] += d[i] * less[:, None]
        return out

    return tuck


def _ribbon(C, across, width, thick=0.0):
    """A flat band along the points C. across: direction over its width, one per point."""
    V = np.stack([C - across * width / 2, C + across * width / 2], 1).reshape(-1, 3)
    return V, grid_quads(len(C), 2, wrap_b=False)


def non_la(V, ribbon=(0.46, 0.11, 0.17), radius=0.205, height=0.175, tilt=0.20, seed=0):
    """The conical palm-leaf hat with sixteen rings and a cloth ribbon under the chin. tilt: radians, positive shows more of the face."""
    skull = Skull(V)
    up = skull.c[2] + skull.radius(np.array([[0, 0, 1.0]]))[0]
    R, tip = rot((1, 0, 0), -tilt), np.array([0, skull.c[1] + 0.036, up + 0.086])
    head = (V - tip) @ R
    r = np.hypot(head[:, 0], head[:, 1])
    tip = tip + R @ [0, 0, max(0.0, np.max((head[:, 2] + height * (r / radius) ** 0.97)[r < radius * 0.9]) + 0.007)]  # clear of every head
    n, m = 96, 50
    a = np.arange(n) * 2 * np.pi / n
    t = np.linspace(0.012, 1, m)
    drop = height * t**0.97 - 0.0016 * np.abs(np.sin(t * 16 * np.pi))
    P = np.stack([np.outer(radius * t, np.cos(a)), np.outer(radius * t, np.sin(a)), np.repeat(-drop[:, None], n, 1)], -1)
    P[..., 2] += 0.0022 * np.sin(a * 24)[None] * t[:, None]
    X = P.reshape(-1, 3) @ R.T + tip
    lay = lambda inside: np.stack([np.tile(a, m), np.repeat(t, n), np.full(m * n, inside)], 1)
    leaf = fabrics.palm_leaf(seed)
    F = grid_quads(m, n)
    parts = [
        ("hat", X, F, {"print": lay(0.0)}, leaf, 0.0),
        ("hat_in", X - R @ [0, 0, 0.004], F[:, ::-1], {"print": lay(1.0)}, leaf, 0.0),
    ]
    rim = np.stack([radius * np.cos(a), radius * np.sin(a), 0 * a - height], 1) @ R.T + tip
    T, _, Q = tube(np.concatenate([rim, rim[:1]]), 0.0035, 6, cap=False)
    parts.append(("hat_rim", T, Q, {"print": np.stack([np.repeat(np.r_[a, 6.28], 6), np.full(len(T), 0.2), 0 * T[:, 0]], 1)}, leaf, 0.0))
    if ribbon is not None:
        inside = lambda x, y: tip + R @ np.array([x, y, -height * (np.hypot(x, y) / radius) ** 0.97 - 0.006])
        chin = V[face.LM[8]]
        jaw = V[face.LM[[14, 11]]]
        q = [
            inside(0.098, 0.0),
            jaw[0] + [0.004, -0.004, 0.02],
            jaw[1] + [0.002, -0.004, -0.004],
            [0.010, chin[1] + 0.022, chin[2] - 0.011],
        ]
        q = np.array(q + [p * np.array([-1, 1, 1]) for p in q[::-1]])
        C = catmull(q, 48)
        free, _ = skull.push(C, 0.0035)
        C[3:-3] = free[3:-3]
        for _ in range(3):
            C[1:-1] = 0.5 * C[1:-1] + 0.25 * (C[:-2] + C[2:])
        away = norm(C - np.array([0, skull.c[1], C[:, 2].mean()]))
        W, G = _ribbon(C, norm(np.cross(norm(np.gradient(C, axis=0)), away)), 0.016)
        parts.append(("hat_ribbon", W, G, {}, fabrics.fabric("cotton", ribbon), 0.0010))

    def tuck(X):
        """Down below the cone."""
        q = (X - tip) @ R
        r = np.hypot(q[:, 0], q[:, 1])
        most = -height * np.minimum(r / radius, 1) ** 0.97 - 0.009
        q[:, 2] = np.where(r < radius, np.minimum(q[:, 2], most), q[:, 2])
        return q @ R.T + tip

    return Wear(parts, tuck)


def cap(V, colour=(0.055, 0.10, 0.20), peak=None, fabric="cotton", seed=0):
    """Baseball cap of six panels. peak: its colour, else that of the cap."""
    skull = Skull(V)
    rim = lambda a: 0.44 - 0.30 * smooth(0.4, 2.6, np.abs(_wrap(a)))
    seams = lambda a, u: -0.0014 * np.exp(-((((a / (np.pi / 3) + 0.5) % 1 - 0.5) / 0.03) ** 2)) * (1 - u)
    X, a, u = _cover(skull, rim, 0.013, lump=seams, top=0.006)
    cloth = fabrics.fabric(fabric, colour, seed=seed)
    parts = [("cap", X.reshape(-1, 3), grid_quads(len(u), len(a)), {"rest": X.reshape(-1, 3)}, cloth, 0.002)]
    th = np.linspace(-1.02, 1.02, 34)
    root = skull.c + _dir(th, rim(th)) * (skull.radius(_dir(th, rim(th))) + 0.0135)[:, None]
    out = np.stack([0.012 * np.sin(th), -0.074 * np.cos(1.45 * th).clip(0), -0.010 - 0.030 * np.sin(np.abs(th)) ** 2], 1)
    B = np.stack([root + out * k + [0, 0, 0.004 * np.sin(np.pi * k)] for k in np.linspace(0, 1, 10)]).reshape(-1, 3)
    parts.append(("peak", B, grid_quads(10, 34, wrap_b=False), {"rest": B}, fabrics.fabric(fabric, peak or colour, seed=seed), 0.003))
    knob = X[-1].mean(0) + _ball(0.0062, 0.0035)
    parts.append(("knob", knob, grid_quads(6, 12), {"rest": knob}, cloth, 0.0))
    return Wear(parts, _press(skull, rim, 0.009))


def _wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def _ball(r, h, rings=6, points=12):
    e, a = np.linspace(-1.5, 1.5, rings), np.arange(points) * 2 * np.pi / points
    return np.stack([np.outer(np.cos(e), np.cos(a)) * r, np.outer(np.cos(e), np.sin(a)) * r, np.repeat(np.sin(e)[:, None] * h, points, 1)], -1).reshape(-1, 3)  # fmt: skip


CHECK = dict(colour=(0.55, 0.53, 0.48), pattern=("check", dict(colour=(0.022, 0.022, 0.025))))  # the black and white khan ran
RED_CHECK = dict(colour=(0.55, 0.53, 0.48), pattern=("check", dict(colour=(0.36, 0.035, 0.030))))


def khan_ran(V, cloth=CHECK, full=True, seed=0):
    """The checked scarf wound round the head, knotted at the side with two short ends. full: it covers the crown as well, as women wear
    it; else it is a band and the hair shows above."""
    skull = Skull(V)
    m = fabrics.fabric("cotton", flat=True, seed=seed, **cloth)
    rim = lambda a: 0.50 - 0.52 * smooth(0.6, 2.8, np.abs(_wrap(a)))
    parts = []
    if full:
        fold = lambda a, u: 0.0035 * np.sin(9 * a + 5 * np.sin(2 * a + seed) + 4 * u) * np.sin(np.pi * u) ** 0.7
        X, a, u = _cover(skull, rim, 0.013, points=120, rings=24, lump=fold, top=0.004)
        q = X.reshape(-1, 3)
        # a flat sheet laid over the head: metres from the crown, in two directions
        lay = np.stack([(np.cos(a)[None] * (1 - u)).ravel() * 0.17, (np.sin(a)[None] * (1 - u)).ravel() * 0.17, 0 * q[:, 0]], 1)
        parts.append(("scarf", q, grid_quads(len(u), len(a)), {"print": lay}, m, 0.0012))
    n, k = 90, 18
    a = np.linspace(0, 2 * np.pi, n)
    d = _dir(a, rim(a) + 0.03)
    P = skull.c + d * (skull.radius(d) + 0.016)[:, None]
    f = np.arange(k) * 2 * np.pi / k
    prof = 1 + 0.20 * np.sin(4 * f + 5 * a[:, None] + seed) + 0.10 * np.sin(7 * f - 3 * a[:, None])
    T, _, Q = tube(P, np.column_stack([np.full(n, 0.009), np.full(n, 0.021)]), k, prof=prof, ref=(0, 0, 1), cap=False)
    lay = np.stack([np.repeat(a * 0.10, k), np.tile(f * 0.02, n) + np.repeat(a * 0.02, k), 0 * T[:, 0]], 1)
    parts.append(("band", T, Q, {"print": lay}, m, 0.0))
    side = np.array([2.2])  # azimuth of the knot, behind the left ear
    d = _dir(side, rim(side) + 0.03)
    at = (skull.c + d * (skull.radius(d) + 0.028)[:, None])[0]
    knot = _ball(0.017, 0.013, 9, 16)
    knot *= 1 + 0.12 * fbm(knot * 90 + seed, 2)[:, None]
    parts.append(("knot", at + knot, grid_quads(9, 16), {"print": knot[:, [0, 2, 1]] * 1.2}, m, 0.0))
    out = _dir(side, 0.0 * side)[0]
    along = np.array([-out[1], out[0], 0])
    for i, (turn, length) in enumerate(((0.55, 0.085), (-0.45, 0.065))):
        t = np.linspace(0, 1, 9)[:, None]
        C = at + out * (0.012 + 0.030 * np.sin(2.2 * t)) + (along * turn + [0, 0, -0.8]) * length * t
        v = np.linspace(-1, 1, 7)
        W = 0.007 + 0.021 * t**0.8
        E = C[:, None] + along * (v * W)[..., None] + out * (0.004 * np.cos(4 * v + i) * t)[..., None]
        E = E.reshape(-1, 3)
        lay = np.stack([np.tile(v * 0.03, 9), np.repeat(t[:, 0] * length, 7), 0 * E[:, 0]], 1)
        parts.append((f"end{i}", E, grid_quads(9, 7, wrap_b=False), {"print": lay}, m, 0.0012))
    low = lambda q: rim(q) if full else rim(q) - 0.02
    press = _press(skull, low, 0.006)
    if full:
        return Wear(parts, press)

    def band(X):
        """Only the hair under the band is pressed down."""
        v = X - skull.c
        a, e = _angles(norm(v))
        w = np.exp(-(((e - rim(a) - 0.03) / 0.22) ** 2))[:, None]
        return X * (1 - w) + press(X) * w

    return Wear(parts, band)


WEAR = {"non-la": non_la, "cap": cap, "khan-ran": khan_ran}
