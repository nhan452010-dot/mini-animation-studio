"""A white egret (cò trắng) that stands on something, turns its head and draws up one leg.

e = Egret(scene, at, yaw, floor)       at: (x, y) of the feet; yaw 0 looks to -y, 90 to +x
e.act(curves)                          curves: function second -> dict of the values in REST that differ"""

import numpy as np
from realkit import bl
from realkit.geo import Geo, catmull, multi_ribbons, rot, smooth, tube, xform

# leg: 0 stands on both feet, 1 the right one is drawn up; yaw, pitch, roll of the head in degrees; tall: 0 neck folded, 1 stretched;
# bob: metres; ruffle: 0..1 feathers raised
REST = dict(leg=0.0, yaw=0.0, pitch=0.0, roll=0.0, tall=0.35, bob=0.0, ruffle=0.0)


def _cone(P, R, n=10):
    V, T, Q = tube(P, R, n, ref=(1, 0, 0))
    return dict(V=V, tris=T, quads=Q)


def _feather(C, W):
    V, Q = multi_ribbons(np.asarray(C), np.asarray(W))
    return dict(V=V, quads=Q)


def shape(leg=0.0, yaw=0.0, pitch=0.0, roll=0.0, tall=0.35, bob=0.0, ruffle=0.0):
    """The whole bird as a Geo; forward is -y. The same vertices whatever the pose. Slots: feathers, bill, legs, eye, pupil."""
    g = Geo()
    f = lambda q: np.array([[x, -y, z + bob] for x, y, z in q], float)  # keys are given as (side, forward, up)
    # trunk
    B = catmull(f([(0, -0.225, 0.315), (0, -0.16, 0.345), (0, -0.07, 0.385), (0, 0.02, 0.43), (0, 0.075, 0.475), (0, 0.095, 0.515)]), 26)
    u = np.linspace(0, 1, 26)
    side = np.interp(u, [0, 0.2, 0.45, 0.68, 0.86, 1], [0.012, 0.044, 0.066, 0.062, 0.042, 0.028])
    g.add(**_cone(B, np.column_stack([side, side * np.interp(u, [0, 0.5, 1], [0.7, 1.16, 1.05])]), 26), mat=0)
    # neck: an S that folds and stretches; the head keeps its place in front of the breast
    H = np.array([0.0, 0.125 - 0.02 * tall, 0.655 + 0.12 * tall])
    N = f([
        (0, 0.070, 0.470), (0, 0.108, 0.520), (0, 0.128 - 0.02 * tall, 0.560 + 0.02 * tall), (0, 0.088, 0.602 + 0.045 * tall),
        (0, 0.052 + 0.01 * tall, 0.640 + 0.075 * tall), (0, 0.066, 0.672 + 0.105 * tall), H + [0, -0.012, 0.012],
    ])  # fmt: skip
    Y, P, Q_ = np.radians([yaw, pitch, roll])
    turn = rot((0, 0, 1), Y) @ rot((1, 0, 0), -P) @ rot((0, 1, 0), Q_)
    h = f([H])[0]
    N[-1] = h + turn @ [0, 0.012, 0.012]
    N[-2] += turn @ [0, 0.018, 0] - [0, 0.018, 0]
    C = catmull(N, 40)
    v = np.linspace(0, 1, 40)
    g.add(**_cone(C, np.interp(v, [0, 0.15, 0.4, 0.75, 1], [0.040, 0.032, 0.0215, 0.0165, 0.0175]), 18), mat=0)
    # head and bill
    a = np.linspace(0, np.pi, 14)
    X = np.stack([0 * a, 0.026 - 0.050 * (1 - np.cos(a)) / 2 * 1.45, 0.006 * np.sin(a)], 1)
    V = _cone(X, np.column_stack([np.sin(a) * 0.0195 + 1e-4, np.sin(a) * 0.0215 + 1e-4]), 18)
    V["V"] = V["V"] @ turn.T + h
    g.add(**V, mat=0)
    b = np.linspace(0, 1, 12)
    X = np.stack([0 * b, -0.036 - 0.108 * b, 0.0005 - 0.006 * b**2], 1)
    V = _cone(X, np.column_stack([0.0085 * (1 - b) ** 0.8 + 0.0006, 0.0098 * (1 - b) ** 0.75 + 0.0007]), 12)
    V["V"] = V["V"] @ turn.T + h
    g.add(**V, mat=1)
    for s in (-1, 1):
        for r, mat, out in ((0.0062, 3, 0.0140), (0.0036, 4, 0.0178)):
            c = np.linspace(0, np.pi, 8)
            X = np.stack([s * (out + r * 0.7 * -np.cos(c)), 0 * c - 0.0205, 0 * c + 0.0058], 1)
            V = _cone(X, r * np.sin(c) + 1e-5, 10)
            V["V"] = V["V"] @ turn.T + h
            g.add(**V, mat=mat)
    # wings: rows of feathers over the flanks, longest behind
    rng = np.random.default_rng(3)
    k = np.linspace(0, 1, 7)
    for s in (-1, 1):
        C, W = [], []
        for row, (n, length, lift) in enumerate(((15, 0.170, 0.0), (13, 0.115, 0.004), (11, 0.075, 0.008))):
            for i in range(n):
                q = (i + 0.5) / n
                start = B[int(23 - 11 * q - 2 * row)] + [s * (0.046 + lift + 0.012 * np.sin(np.pi * q)), 0.0, 0.040 - 0.062 * q]
                way = np.array([-s * (0.20 + 0.06 * q), 1.0, -0.42 - 0.10 * q + rng.normal(0, 0.02)])
                size = length * (0.75 + 0.5 * q) * rng.uniform(0.94, 1.05)
                line = (
                    start + np.outer(k, way / np.linalg.norm(way)) * size + np.outer(k**2, [s * 0.014 * ruffle, 0, 0.02 * ruffle - 0.006])
                )
                wide = np.array([0, 0.30, 0.95]) * (0.0135 + 0.003 * q)
                C.append(line)
                W.append(np.outer(np.sin(np.pi * np.clip(0.18 + 0.80 * k, 0, 1)) ** 0.6, wide))
        g.add(**_feather(C, W), mat=0)
    # plumes on the back and the breast
    C, W = [], []
    k = np.linspace(0, 1, 9)
    for i in range(26):
        s = rng.uniform(-1, 1)
        start = B[rng.integers(9, 17)] + [0.040 * s, 0, 0.052]
        line = (
            start + np.outer(k, [0.02 * s, 0.19 + 0.05 * rng.uniform(), -0.085]) + np.outer(k**2, [0.012 * s, 0.0, -0.045 + 0.05 * ruffle])
        )
        C.append(line)
        W.append(np.outer((1 - k) ** 0.5, [0.0026, 0, 0.0012]))
    for i in range(22):
        s = rng.uniform(-1, 1)
        start = N[1] * (1 - i / 60) + N[2] * i / 60 + [0.022 * s, -0.018, -0.01]
        line = start + np.outer(k, [0.012 * s, -0.012, -0.085 - 0.03 * rng.uniform()]) + np.outer(k**2, [0, 0.018, 0])
        C.append(line)
        W.append(np.outer((1 - k) ** 0.5, [0.0030, 0, 0]))
    g.add(**_feather(C, W), mat=0)
    # legs
    for s, up in ((1, 0.0), (-1, leg)):
        hip = np.array([s * 0.026, -0.030, 0.365])
        joint = np.array([s * 0.028, -0.052, 0.180]) * (1 - up) + np.array([s * 0.024, 0.048, 0.262]) * up
        foot = np.array([s * 0.030 * (1 - 0.55 * leg if s > 0 else 1), 0.0, 0.006]) * (1 - up) + np.array([s * 0.020, -0.034, 0.140]) * up
        foot[2] -= bob * (1 - up)
        P = f([hip, hip * 0.35 + joint * 0.65, joint, joint * 0.5 + foot * 0.5, foot])
        L = np.concatenate(
            [P[0] + (P[2] - P[0]) * np.linspace(0, 1, 9)[:, None], (P[2] + (P[4] - P[2]) * np.linspace(0, 1, 11)[:, None])[1:]]
        )
        r = np.interp(np.arange(19), [0, 4, 6, 8, 9, 18], [0.024, 0.013, 0.0055, 0.0068, 0.0056, 0.0046])
        g.add(**_cone(L[:7], r[:7], 12), mat=0)
        g.add(**_cone(L[5:], r[5:] * 0.95, 10), mat=2)
        for turn_, long in ((-32, 0.062), (0, 0.072), (32, 0.060), (178, 0.038)):
            q = np.linspace(0, 1, 7)
            d = rot((0, 0, 1), np.radians(turn_)) @ [0, -1.0, 0]
            drop = np.outer(q, d * (1 - 0.62 * up)) * long + np.outer(q**1.3, [0, 0, -1.0]) * long * 0.78 * up
            T_ = P[4] + drop + np.outer(np.sin(np.pi * q), [0, 0, 0.004])
            g.add(**_cone(T_, np.interp(q, [0, 0.8, 1], [0.0044, 0.0030, 0.0008]), 7), mat=2)
    return g


def _white(n):
    p = n.coord("Object")
    streak = n.noise(n.v("MULTIPLY", p, (260.0, 40.0, 120.0)), 1.0, 3, 0.6)
    c = n.mix(streak, (0.50, 0.49, 0.46, 1), (0.66, 0.65, 0.62, 1))
    s = n.principled(Base_Color=c, Roughness=0.75, Specular_IOR_Level=0.2, Normal=n.bump(streak, 0.35, 0.002))
    n.out(n.mixs(0.15, s, n.bsdf("trans", c)))


def _plain(color, rough=0.45):
    return lambda n: n.out(n.principled(Base_Color=(*color, 1), Roughness=rough))


class Egret:
    """One of the things that move in a scene, like a boat: scene.rafts.append(egret)."""

    def __init__(self, scene, at, yaw=0.0, floor=0.0, size=1.12):
        mats = [
            bl.material("egret-white", _white),
            bl.material("egret-bill", _plain((0.62, 0.30, 0.035))),
            bl.material("egret-legs", _plain((0.028, 0.026, 0.024), 0.55)),
            bl.material("egret-eye", _plain((0.70, 0.55, 0.10), 0.12)),
            bl.material("egret-pupil", _plain((0.004, 0.004, 0.004), 0.05)),
        ]
        self.M = xform(rot((0, 0, 1), np.radians(yaw)), (at[0], at[1], floor), size)
        self.mesh = bl.mesh("egret", shape(**REST), mats)
        self.o = bl.obj("egret", self.mesh, self.M)
        self.o.pass_index = 1
        self.curves = lambda t: {}
        scene.rafts.append(self)

    def act(self, curves):
        self.curves = curves
        return self

    def drift(self, t, step=1 / 120):
        V, V0, V1 = (shape(**{**REST, **self.curves(q)}).arrays()[0] for q in (t, t - step, t + step))
        bl.move(self.mesh, V, (V1 - V0) / (2 * step))
        return self

    def outline(self):
        box = np.array([(x, y, z) for x in (-0.12, 0.12) for y in (-0.30, 0.42) for z in (0, 0.86)])
        return box @ self.M[:3, :3].T + self.M[:3, 3]

    def visible(self, yes):
        self.o.hide_render = not yes
        return self


def keys(rows):
    """rows: {name: [(second, value), ...]}; between the keys the values ease over. Returns the function for act()."""

    def at(t):
        out = {}
        for name, k in rows.items():
            v = k[0][1]
            for (a, x), (b, y) in zip(k, k[1:]):
                if t >= a:
                    v = x + (y - x) * float(smooth(a, b, np.array(t)))
            out[name] = v
        return out

    return at
