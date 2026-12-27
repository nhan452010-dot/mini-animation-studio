"""Grandmother's engine: a tuned four-cylinder car engine on a long shaft, as the long-tail racing boats of the picture that was asked for.
Frame: x the side of the four intakes, y to the stern (the axis of the crank), z up; the origin is the foot on the stern."""

import math
import numpy as np
from realkit import bl
from realkit.delta import boats, craft, timber
from realkit.geo import Geo, box, catmull, rot, tube, xform

SLOTS = ("steel", "silver", "purple", "carb", "black", "temper", "teal", "redhose", "brass", "chrome", "wire")
STEEL, SILVER, PURPLE, CARB, BLACK, TEMPER, TEAL, REDHOSE, BRASS, CHROME, WIRE = range(len(SLOTS))
MIDDLE = np.array([0.0, 0.0, 0.32])  # where the weight hangs
GRIP = np.array([-0.225, -0.985, 0.265])  # the end of the tiller, in the unscaled frame
PROPELLER = np.array([0.0, 1.62, -0.40])
MOUTH = np.array([0.40, 2.02, 1.32])  # between the two ends of the exhaust
HEAT = np.array([(0.62, 0.45, 0.20), (0.72, 0.36, 0.10), (0.50, 0.10, 0.30), (0.22, 0.10, 0.60), (0.05, 0.22, 0.72), (0.05, 0.50, 0.58), (0.35, 0.60, 0.30), (0.85, 0.58, 0.12)])  # fmt: skip


def _paint():
    solid = dict(
        steel=((0.10, 0.10, 0.11), 0.38, 1.0), silver=((0.55, 0.56, 0.58), 0.32, 1.0), purple=((0.16, 0.012, 0.36), 0.16, 0.75),
        carb=((0.42, 0.42, 0.41), 0.42, 0.9), black=((0.010, 0.010, 0.011), 0.5, 0.0), teal=((0.01, 0.38, 0.38), 0.25, 0.0),
        redhose=((0.55, 0.015, 0.02), 0.28, 0.0), brass=((0.75, 0.48, 0.14), 0.25, 1.0), chrome=((0.82, 0.82, 0.84), 0.07, 1.0),
        wire=((0.018, 0.018, 0.020), 0.35, 0.0),
    )  # fmt: skip
    out = []
    for name in SLOTS:
        if name == "temper":
            f = lambda n: n.out(n.principled(Base_Color=n.attr("tint", out="Color"), Roughness=0.11, Metallic=1.0))
        else:
            c, r, m = solid[name]
            coat = 0.8 if name == "purple" else 0.0
            f = lambda n, c=c, r=r, m=m, coat=coat: n.out(n.principled(Base_Color=(*c, 1), Roughness=r, Metallic=m, Coat_Weight=coat))
        out.append(bl.material("engine-" + name, f))
    return out


def _heat(u):
    u = np.clip(u, 0, 1) * (len(HEAT) - 1)
    i = np.clip(u.astype(int), 0, len(HEAT) - 2)
    w = (u - i)[..., None]
    return HEAT[i] * (1 - w) + HEAT[i + 1] * w


def build():
    g = Geo()
    grey = np.array([0.5, 0.5, 0.5])

    def cube(size, at, mat, bevel=0.008, turn=None):
        V, T, Q = box(*size, bevel=bevel)
        V = V if turn is None else V @ np.asarray(turn).T
        g.add(V + at, T, Q, mat=mat, tint=np.tile(grey, (len(V), 1)))

    def pipe(P, r, mat, n=14, smooth=40, heat=None):
        P = catmull(np.array(P, float), smooth) if smooth else np.array(P, float)
        r = np.interp(np.linspace(0, 1, len(P)), np.linspace(0, 1, np.size(r)), np.atleast_1d(r))
        V, T, Q = tube(P, r, n)
        u = np.linspace(0, 1, len(P))
        c = _heat(heat[0] + (heat[1] - heat[0]) * u) if heat else np.tile(grey, (len(P), 1))
        g.add(V, T, Q, mat=mat, tint=np.concatenate([np.repeat(c, n, 0), np.tile(c[:1], (len(V) - n * len(P), 1))])[: len(V)])

    def turned(prof, at, axis, mat, n=32):
        """Surface of revolution of (radius, height) round an axis: "x", "y" or "z"."""
        h = Geo()
        timber.lathe(h, prof, 0, n)
        V, T, Q = h.arrays()[:3]
        R = dict(x=rot((0, 1, 0), math.pi / 2), y=rot((1, 0, 0), -math.pi / 2), z=np.eye(3))[axis]
        g.add(V @ R.T + at, quads=Q, mat=mat, tint=np.tile(grey, (len(V), 1)))

    disc = lambda r, w: [(0, 0), (r * 0.9, 0), (r, w * 0.2), (r, w * 0.8), (r * 0.9, w), (0, w)]
    bolt = lambda at, axis="z", r=0.010: turned(disc(r, 0.012), at, axis, CHROME, 6)

    # block, pan, head, the purple cover with its ribs, cap and bolts
    cube((0.17, 0.44, 0.10), (0, 0.0, 0.10), STEEL, 0.02)
    cube((0.23, 0.50, 0.25), (0, 0.0, 0.27), STEEL, 0.015)
    for y in np.linspace(-0.19, 0.19, 4):
        cube((0.250, 0.07, 0.17), (0, y, 0.27), STEEL, 0.02)
    cube((0.25, 0.53, 0.10), (0, 0.0, 0.445), SILVER, 0.012)
    cube((0.20, 0.54, 0.09), (-0.01, 0.0, 0.54), PURPLE, 0.026)
    for x in (-0.06, -0.01, 0.04):
        cube((0.018, 0.46, 0.012), (x, 0.0, 0.588), PURPLE, 0.005)
    turned(
        [(0.0, 0), (0.034, 0), (0.034, 0.05), (0.040, 0.055), (0.040, 0.085), (0.034, 0.09), (0.034, 0.15), (0.026, 0.155), (0, 0.155)],
        (-0.02, 0.17, 0.58),
        "z",
        PURPLE,
    )
    for y in (-0.22, 0.0, 0.24):
        for x in (-0.085, 0.065):
            bolt((x, y, 0.583))
    # front: timing cover, pulleys and belts, the finned alternator
    cube((0.26, 0.045, 0.42), (0, -0.27, 0.36), PURPLE, 0.02)
    wheels = dict(crank=((0.0, 0.17), 0.075), cam=((-0.02, 0.50), 0.058), pump=((-0.10, 0.33), 0.045), alternator=((0.235, 0.20), 0.043))
    for (x, z), r in wheels.values():
        for k in (0.0, 0.022):
            turned(
                [(0, 0), (r * 0.55, 0), (r * 0.6, 0.004), (r * 0.9, 0.004), (r, 0), (r * 0.93, 0.008), (r, 0.016), (0, 0.016)], (x, -0.345 + k, z), "y", PURPLE
            )
        turned(disc(0.018, 0.02), (x, -0.36, z), "y", CHROME, 6)
    for names in (("crank", "alternator", "cam"), ("crank", "pump", "cam")):
        ring = []
        c = [np.array(wheels[k][0]) for k in names]
        mid = sum(c) / 3
        for k, p in zip(names, c):
            d = (p - mid) / np.linalg.norm(p - mid)
            for a in (-0.7, 0.0, 0.7):
                q = np.array([d[0] * math.cos(a) - d[1] * math.sin(a), d[0] * math.sin(a) + d[1] * math.cos(a)])
                ring.append(p + q * wheels[k][1])
        ring = sorted(ring, key=lambda q: math.atan2(*(q - mid)))
        ring.append(ring[0])
        P = np.array([(x, -0.325 if "pump" in names else -0.340, z) for x, z in ring])
        V, T, Q = tube(P, np.array([[0.004, 0.009]]), 8, ref=(0, 1, 0))
        g.add(V, T, Q, mat=BLACK, tint=np.tile(grey, (len(V), 1)))
    turned([(0, 0), (0.060, 0), (0.078, 0.02), (0.078, 0.12), (0.060, 0.145), (0, 0.145)], (0.235, -0.315, 0.20), "y", CHROME)
    for k in range(9):
        turned([(0.075, 0), (0.090, 0.002), (0.090, 0.005), (0.075, 0.007)], (0.235, -0.292 + 0.0125 * k, 0.20), "y", CHROME)
    cube((0.12, 0.05, 0.03), (0.17, -0.25, 0.27), SILVER)

    # two double carburettors and the four purple trumpets
    where = (-0.205, -0.075, 0.065, 0.195)
    for y in (-0.14, 0.13):
        cube((0.115, 0.215, 0.13), (0.215, y, 0.475), CARB, 0.014)
        cube((0.095, 0.17, 0.045), (0.215, y, 0.560), CARB, 0.016)
        turned([(0, 0), (0.020, 0), (0.020, 0.014), (0.008, 0.018), (0.008, 0.03), (0, 0.03)], (0.215, y + 0.03, 0.582), "z", BRASS, 16)
        turned(disc(0.017, 0.03), (0.215, y - 0.055, 0.575), "z", CARB, 6)
        cube((0.012, 0.045, 0.012), (0.215, y + 0.03, 0.614), BRASS, 0.004)
        for dy in (-0.085, 0.085):
            bolt((0.215, y + dy, 0.582), r=0.007)
    for y in where:
        turned([(0.040, 0.0), (0.040, 0.05), (0.047, 0.09), (0.056, 0.125), (0.066, 0.145), (0.071, 0.152), (0.071, 0.160), (0.064, 0.163), (0.056, 0.155),
                (0.047, 0.130), (0.041, 0.10)], (0.268, y, 0.475), "x", PURPLE, 44)  # fmt: skip
        turned([(0.0415, 0.105), (0.036, 0.06), (0.0, 0.058)], (0.268, y, 0.475), "x", BLACK, 32)
        turned(disc(0.050, 0.014), (0.268, y, 0.475), "x", PURPLE, 32)

    # exhaust: four bent pipes, two long ones that rise to the back, burnt to all colours
    for i, y in enumerate(where):
        k = i // 2
        end = np.array([0.315 + 0.012 * (i % 2), 0.46, 0.20 + 0.135 * k])
        out = 0.40 - 0.035 * i
        pipe([(0.115, y, 0.36), (out - 0.07, y, 0.345), (out, y + 0.05, 0.27 - 0.02 * i), (out, y + 0.17, 0.20 + 0.02 * k), (0.335, 0.36 + 0.02 * i, 0.19 + 0.12 * k), end],
             (0.027, 0.029, 0.029), TEMPER, 18, 46, (0.35 + 0.05 * i, 0.72))  # fmt: skip
    for k in range(2):
        a = np.array([0.321, 0.42, 0.20 + 0.135 * k])
        b = a + [0.05 + 0.03 * k, 1.60 - 0.12 * k, 1.02]
        pipe([a, a + [0.0, 0.10, 0.01], a * 0.78 + b * 0.22, a * 0.5 + b * 0.5, b], (0.040, 0.046, 0.050, 0.060, 0.070), TEMPER, 26, 60, (0.10 + 0.1 * k, 1.0))
        d = (b - a * 0.5 - b * 0.5) / np.linalg.norm(b - a * 0.5 - b * 0.5)
        pipe([b - d * 0.05, b + d * 0.012], 0.074, CHROME, 26, 0)
        pipe([b + d * 0.011, b + d * 0.014], 0.062, BLACK, 26, 0)
    cube((0.05, 0.035, 0.27), (0.338, 0.72, 0.445), CHROME, 0.006, rot((1, 0, 0), 0.0))
    pipe([(0.05, 0.27, 0.25), (0.20, 0.50, 0.33), (0.33, 0.72, 0.43)], 0.013, STEEL, 10)

    # hoses and leads
    pipe([(0.12, -0.27, 0.50), (0.135, -0.20, 0.612), (0.14, 0.0, 0.632), (0.14, 0.20, 0.622), (0.10, 0.31, 0.52), (0.02, 0.33, 0.36)], 0.012, TEAL)
    pipe([(-0.09, -0.30, 0.42), (-0.17, -0.22, 0.45), (-0.18, 0.0, 0.40), (-0.17, 0.2, 0.34), (-0.12, 0.27, 0.22)], 0.018, TEAL)
    pipe([(0.12, 0.05, 0.40), (0.17, 0.02, 0.27), (0.18, -0.05, 0.10), (0.12, 0.10, 0.02), (0.05, 0.24, 0.10)], 0.011, REDHOSE)
    for i, y in enumerate((-0.18, -0.06, 0.06, 0.18)):
        pipe([(-0.10, y, 0.50), (-0.17, y, 0.53), (-0.18, y * 0.5 + 0.10, 0.45), (-0.14, 0.15, 0.36)], 0.0065, WIRE, 8, 24)
    turned([(0, 0), (0.045, 0), (0.045, 0.09), (0.030, 0.10), (0, 0.10)], (-0.15, 0.15, 0.28), "z", PURPLE, 24)
    pipe([(0.29, -0.31, 0.24), (0.34, -0.2, 0.33), (0.30, 0.02, 0.33), (0.14, 0.06, 0.30)], 0.010, CHROME, 10)

    # foot, shaft with the screw and its fin, tiller
    turned([(0, -0.16), (0.045, -0.16), (0.045, 0.02), (0.11, 0.03), (0.11, 0.055), (0, 0.055)], (0, 0.02, 0), "z", STEEL)
    turned(disc(0.095, 0.10), (0, 0.25, 0.17), "y", SILVER)
    pipe([(0, 0.33, 0.165), PROPELLER], 0.026, CHROME, 14, 0)
    pipe([(0, 0.36, 0.10), PROPELLER + [0, -0.45, 0.0]], 0.014, STEEL, 10, 0)
    cube((0.012, 0.30, 0.16), PROPELLER + [0, -0.22, -0.10], CHROME, 0.004)
    turned(disc(0.030, 0.10), PROPELLER, "y", BRASS, 18)
    for a in (0.4, 0.4 + 2.094, 0.4 + 4.189):
        R = rot((0, 1, 0), a) @ rot((0, 0, 1), 0.6)
        cube((0.075, 0.010, 0.15), PROPELLER + [0, 0.05, 0] + rot((0, 1, 0), a) @ [0, 0, 0.09], BRASS, 0.004, R)
    pipe([(-0.08, -0.22, 0.42), (-0.16, -0.42, 0.44), (-0.26, -0.70, 0.36), GRIP], 0.016, CHROME, 12)
    pipe([GRIP * 0.86 + np.array([-0.26, -0.70, 0.36]) * 0.14, GRIP + [-0.004, -0.03, -0.006]], 0.022, BLACK, 14, 0)
    return g


def mesh():
    return bl.mesh("big-engine", build(), _paint())


def small():
    """The little engine that was there before: red box, short exhaust. Its foot is the origin."""
    g = Geo()
    for size, c, bevel, mat in (((0.30, 0.42, 0.30), (0, 0, 0.17), 0.03, 0), ((0.36, 0.22, 0.10), (0, 0, 0.37), 0.02, 1)):
        V, T, Q = box(*size, c, bevel)
        g.add(V, T, Q, mat=mat)
    for P, r in (([(0.1, -0.1, 0.27), (0.2, -0.2, 0.45), (0.24, -0.02, 0.47)], 0.025), ([(0, 0.15, 0.15), (0, 1.4, -0.25), (0, 2.5, -0.30)], 0.022), ([(0, -0.15, 0.22), (-0.05, -0.7, 0.39), (-0.06, -1.0, 0.41)], 0.014)):  # fmt: skip
        V, T, Q = tube(np.array(P), r, 8)
        g.add(V, T, Q, mat=2)
    look = (((0.55, 0.02, 0.015), 0.35, 0), ((0.015, 0.015, 0.016), 0.5, 0), ((0.35, 0.35, 0.36), 0.35, 1))
    mats = [
        bl.material(f"small-engine{i}", lambda n, c=c, r=r, m=m: n.out(n.principled(Base_Color=(*c, 1), Roughness=r, Metallic=m)))
        for i, (c, r, m) in enumerate(look)
    ]
    return bl.mesh("small-engine", g, mats)


class Bare(boats.Canoe):
    """The canoe without an engine."""

    @property
    def key(self):
        return f"bare canoe {self.L} {self.seed}"

    def build(self):
        L, h = self.L, self.h
        g = Geo()
        h.shell(g, 90, 12)
        h.rail(g, 0.045, 0.03, mat=timber.WHITE, lift=0.004)
        h.ribs(g, np.arange(-L * 0.42, L * 0.34, 0.8), w=0.03)
        h.floor(g, -0.05, -L * 0.42, L * 0.28, bw=0.14, seed=self.seed)
        for x in self.thwarts:
            z = self.seat(x) - 0.012
            timber.board(g, np.array([x, 0, z]), 0.20, 2 * float(h.width(x, z)), 0.024, timber.DECK)
        return g


craft.BOATS["bare-canoe"] = (Bare, 8.4, "Vo lai without an engine")
SIZE = 1.45  # larger than life
FOOT = np.array([0.0, 3.55, 0.36])  # on the stern of the canoe
_mesh = {}


def fit(b, at=FOOT, turn=None, size=SIZE):
    """Put the big engine on boat b. Returns a function: place in the frame of the engine -> place on the boat."""
    data = _mesh.setdefault(id(b.scene), None) or mesh()
    _mesh[id(b.scene)] = data
    R = np.eye(3) if turn is None else np.asarray(turn)
    b._own("engine", data, xform(R, at, size))
    return lambda p: R @ (np.asarray(p, float) * size) + at
