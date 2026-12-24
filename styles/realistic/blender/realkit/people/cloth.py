"""Garment solver: position-based dynamics over quad meshes that collide with points of the moving body and feel the wind.

The clock runs at HZ steps a second. A garment vertex may leave the place where the bones would put it by at most `free` metres
(0 = sewn on), so a performance can neither tear a garment off nor leave it hanging in the air."""

import numpy as np
from numba import njit
from scipy.spatial import cKDTree
from ..geo import smooth
from . import rig

J = dict(cache=True, fastmath=True, nogil=True)
HZ = 120


@njit(**J)
def vnormals(X, F, N):
    N[:] = 0
    for f in range(len(F)):
        a, b, c, d = F[f]
        u0, u1, u2 = X[c, 0] - X[a, 0], X[c, 1] - X[a, 1], X[c, 2] - X[a, 2]
        v0, v1, v2 = X[d, 0] - X[b, 0], X[d, 1] - X[b, 1], X[d, 2] - X[b, 2]
        n0, n1, n2 = u1 * v2 - u2 * v1, u2 * v0 - u0 * v2, u0 * v1 - u1 * v0
        for k in (a, b, c, d):
            N[k, 0] += n0
            N[k, 1] += n1
            N[k, 2] += n2
    for i in range(len(N)):
        l = 1 / (np.sqrt(N[i, 0] ** 2 + N[i, 1] ** 2 + N[i, 2] ** 2) + 1e-12)
        N[i, 0] *= l
        N[i, 1] *= l
        N[i, 2] *= l


@njit(**J)
def nearest(X, C, ok, near, full, nbr):
    """Nearest collider point per vertex: brute force when full, else a walk over the collider's neighbour table."""
    for i in range(len(X)):
        x, y, z = X[i]
        if full or near[i] < 0:
            b, m = -1, 1e9
            for j in range(len(C)):
                if ok[j]:
                    d = (C[j, 0] - x) ** 2 + (C[j, 1] - y) ** 2 + (C[j, 2] - z) ** 2
                    if d < m:
                        m = d
                        b = j
            near[i] = b
        else:
            b = near[i]
            m = (C[b, 0] - x) ** 2 + (C[b, 1] - y) ** 2 + (C[b, 2] - z) ** 2
            for _ in range(6):
                c = b
                for j in nbr[b]:
                    if ok[j]:
                        d = (C[j, 0] - x) ** 2 + (C[j, 1] - y) ** 2 + (C[j, 2] - z) ** 2
                        if d < m:
                            m = d
                            c = j
                if c == b:
                    break
                b = c
            near[i] = b


@njit(**J)
def step(
    X, V, N, G0, G1, md, E, L, al, th, tl, near, C0, C1, CN, thick, near2, D, DN, thick2, wind, tm, gain, damp, fr, floor, dt, sub, iters
):
    """Advance one garment by dt. md: allowed distance from the skinned target (0 = pinned). th/tl: anchor vertex and length of long-range tethers. C: body, D: garment underneath."""
    n = len(X)
    h = dt / sub
    wn = np.sqrt(wind[0] ** 2 + wind[1] ** 2) + 1e-6
    P = X.copy()
    for s in range(sub):
        f = (s + 1.0) / sub
        for i in range(n):
            if md[i] == 0:
                for k in range(3):
                    P[i, k] = G0[i, k] + (G1[i, k] - G0[i, k]) * f
                continue
            g = (
                1
                + 0.45 * np.sin(5.1 * X[i, 0] + 3.7 * X[i, 1] + 4.3 * X[i, 2] - 9.0 * tm)
                + 0.25 * np.sin(13.0 * X[i, 0] - 11.0 * X[i, 2] + 17.0 * tm + 1.7)
            )
            r0, r1, r2 = wind[0] * g - V[i, 0], wind[1] * g - V[i, 1], wind[2] * g - V[i, 2]
            un = r0 * N[i, 0] + r1 * N[i, 1] + r2 * N[i, 2]
            q = gain * abs(un) * un
            b = near[i]
            lee = 0.0 if b < 0 else (CN[b, 0] * wind[0] + CN[b, 1] * wind[1]) / wn
            q *= 1.0 if lee < 0 else 1.0 - 0.65 * min(1.0, lee * 1.6)
            q = min(max(q, -200.0), 200.0)
            V[i, 0] += h * q * N[i, 0]
            V[i, 1] += h * q * N[i, 1]
            V[i, 2] += h * (q * N[i, 2] - 9.81)
            k_ = max(0.0, 1 - damp * h)
            for k in range(3):
                V[i, k] *= k_
                P[i, k] = X[i, k] + V[i, k] * h
        for it in range(iters):
            for e in range(len(E)):
                i, j = E[e]
                wi, wj = 1.0 if md[i] > 0 else 0.0, 1.0 if md[j] > 0 else 0.0
                w = wi + wj
                if w == 0:
                    continue
                d0, d1, d2 = P[j, 0] - P[i, 0], P[j, 1] - P[i, 1], P[j, 2] - P[i, 2]
                l = np.sqrt(d0 * d0 + d1 * d1 + d2 * d2) + 1e-9
                c = l - L[e]
                a = al[e]
                if a < 0:  # bending / shear link: soft, resists compression less
                    c *= -a * (1.0 if c < 0 else 0.35)
                c = c / (l * w)
                P[i, 0] += wi * c * d0
                P[i, 1] += wi * c * d1
                P[i, 2] += wi * c * d2
                P[j, 0] -= wj * c * d0
                P[j, 1] -= wj * c * d1
                P[j, 2] -= wj * c * d2
            for i in range(n):
                if md[i] == 0:
                    continue
                a = th[i]
                if a >= 0:
                    d0, d1, d2 = P[i, 0] - P[a, 0], P[i, 1] - P[a, 1], P[i, 2] - P[a, 2]
                    l = np.sqrt(d0 * d0 + d1 * d1 + d2 * d2)
                    if l > tl[i]:
                        c = tl[i] / l
                        P[i, 0] = P[a, 0] + d0 * c
                        P[i, 1] = P[a, 1] + d1 * c
                        P[i, 2] = P[a, 2] + d2 * c
                if md[i] < 5:
                    g0, g1, g2 = (
                        G0[i, 0] + (G1[i, 0] - G0[i, 0]) * f,
                        G0[i, 1] + (G1[i, 1] - G0[i, 1]) * f,
                        G0[i, 2] + (G1[i, 2] - G0[i, 2]) * f,
                    )
                    d0, d1, d2 = P[i, 0] - g0, P[i, 1] - g1, P[i, 2] - g2
                    l = np.sqrt(d0 * d0 + d1 * d1 + d2 * d2)
                    if l > md[i]:
                        c = md[i] / l
                        P[i, 0] = g0 + d0 * c
                        P[i, 1] = g1 + d1 * c
                        P[i, 2] = g2 + d2 * c
        for i in range(n):
            if md[i] == 0:
                for k in range(3):
                    V[i, k] = (P[i, k] - X[i, k]) / h
                    X[i, k] = P[i, k]
                continue
            for lay in range(2):
                b = near[i] if lay == 0 else near2[i]
                if b < 0:
                    continue
                if lay == 0:
                    m0, m1, m2, t = CN[b, 0], CN[b, 1], CN[b, 2], thick[i]
                    c0, c1, c2 = (
                        C0[b, 0] + (C1[b, 0] - C0[b, 0]) * f,
                        C0[b, 1] + (C1[b, 1] - C0[b, 1]) * f,
                        C0[b, 2] + (C1[b, 2] - C0[b, 2]) * f,
                    )
                else:
                    m0, m1, m2, t = DN[b, 0], DN[b, 1], DN[b, 2], thick2
                    c0, c1, c2 = D[b, 0], D[b, 1], D[b, 2]
                e0, e1, e2 = P[i, 0] - c0, P[i, 1] - c1, P[i, 2] - c2
                d = e0 * m0 + e1 * m1 + e2 * m2
                if d < t and e0 * e0 + e1 * e1 + e2 * e2 < 0.0225:
                    p = min(t - d, 0.03)
                    P[i, 0] += p * m0
                    P[i, 1] += p * m1
                    P[i, 2] += p * m2
                    if lay == 0:  # friction: follow the moving body tangentially
                        b0, b1, b2 = (C1[b, 0] - C0[b, 0]) / sub, (C1[b, 1] - C0[b, 1]) / sub, (C1[b, 2] - C0[b, 2]) / sub
                        s0, s1, s2 = P[i, 0] - X[i, 0] - b0, P[i, 1] - X[i, 1] - b1, P[i, 2] - X[i, 2] - b2
                        sn = s0 * m0 + s1 * m1 + s2 * m2
                        P[i, 0] -= fr * (s0 - sn * m0)
                        P[i, 1] -= fr * (s1 - sn * m1)
                        P[i, 2] -= fr * (s2 - sn * m2)
            if P[i, 2] < floor[i]:
                P[i, 2] = floor[i]
            for k in range(3):
                V[i, k] = min(max((P[i, k] - X[i, k]) / h, -18.0), 18.0)
                X[i, k] = P[i, k]


def links(F, V, stretch=1.0, bend=0.12, shear=0.25, order=None):
    """Edge, diagonal and two-ring links of a quad mesh with rest lengths from V. Returns (E, L, stiffness code)."""
    F = np.asarray(F)
    e = np.unique(np.sort(np.stack([F, np.roll(F, -1, 1)], -1).reshape(-1, 2), 1), axis=0)
    dg = np.concatenate([F[:, [0, 2]], F[:, [1, 3]]])
    ln = lambda q: np.linalg.norm(V[q[:, 0]] - V[q[:, 1]], axis=1)
    opp = {}  # straight-on neighbours across each vertex
    for q in F.tolist():
        for k in range(4):
            opp.setdefault((q[k], q[(k + 1) % 4]), []).append(q[k - 1])
            opp.setdefault((q[k], q[k - 1]), []).append(q[(k + 1) % 4])
    nb = [[] for _ in range(len(V))]
    for a, b in e.tolist():
        nb[a].append(b)
        nb[b].append(a)
    two = set()
    for c in range(len(V)):
        for a in nb[c]:
            for b in nb[c]:
                if a < b and b not in opp.get((c, a), ()):
                    two.add((a, b))
    two = np.array(sorted(two)) if two else np.zeros((0, 2), int)
    E = np.concatenate([e, dg, two])
    L = np.concatenate([ln(e) * stretch, ln(dg) * stretch, ln(two)])
    a = np.concatenate([np.ones(len(e)), np.full(len(dg), -shear), np.full(len(two), -bend)])
    if order is not None:
        k = np.argsort(np.minimum(order[E[:, 0]], order[E[:, 1]]), kind="stable")
        E, L, a = E[k], L[k], a[k]
    return E.astype(np.int64), L, a


def neighbours(P, k=14):
    return cKDTree(P).query(P, k + 1)[1][:, 1:].astype(np.int64)


class Body:
    """The points of a body that cloth cannot pass."""

    def __init__(self, V, N, W, arm, hand):
        """V, N, W: rest positions, normals and bone weights. arm, hand: which points belong to them."""
        self.V, self.arm, self.hand = np.asarray(V, float), arm, hand
        self.N = N
        self.skin = rig.Skin(V, W)
        self.near = neighbours(self.V)

    def at(self, A, t):
        return self.skin.at(A, t)

    def normals(self, A):
        return self.skin.at(A, np.zeros((len(A), 3)), self.N)


def solve(garments, body, skeleton, P, R, times, keep, wind=lambda t, x: (0.0, 0.0, 0.0), floor=lambda x, y: 0.0, settle=0.8):
    """Drape garments over a performance.

    garments: list of clothes.Garment, inner ones first. P, R: bone positions and rotations at HZ steps a second, times: their
    seconds. keep: numbers of the steps to return. wind(t, x): metres per second at the place x. The first pose is reached from the
    rest pose during `settle` seconds before the start. Returns {name: (len(keep), vertices, 3)}."""
    ns = int(settle * HZ)
    w = smooth(0, 0.55 * settle / 0.8, np.arange(ns) / HZ)
    rest = rig.turn(rig.Z, rig.yaw_of(R[0, 0]))
    lead = rig.blend(np.broadcast_to(rest, (ns,) + R.shape[1:]), np.broadcast_to(R[0], (ns,) + R.shape[1:]), w[:, None])
    P = np.concatenate([skeleton.fk(np.repeat(P[:1, 0], ns, 0), lead), P])
    R = np.concatenate([lead, R])
    times = np.concatenate([times[0] - (ns - np.arange(ns)) / HZ, times])
    A, t = skeleton.transforms(P, R)
    where = {}
    for i, k in enumerate(keep):  # at 60 pictures a second two pictures share a step
        where.setdefault(int(k) + ns, []).append(i)
    out = {g.name: np.zeros((len(keep), len(g.V), 3), np.float32) for g in garments}
    C1 = body.at(A[0], t[0])
    state = {}
    for g in garments:
        X = g.skin.at(A[0], t[0])
        state[g.name] = dict(
            X=X.copy(), V=np.zeros_like(X), N=np.zeros_like(X), G0=X, G1=X.copy(), z=np.zeros(len(X)),
            near=np.full(len(X), -1, np.int64), near2=np.full(len(X), -1, np.int64),
            ok=~body.hand if g.arms else ~body.arm, nbr=neighbours(g.V, 10),
        )  # fmt: skip
    none = np.zeros((1, 3))
    for k in range(1, len(R)):
        C0, C1 = C1, body.at(A[k], t[k])
        CN = body.normals(A[k])
        blow = np.asarray(wind(times[k], P[k, 0]), float) * np.clip((k - ns) / 40, 0, 1)
        full = k % 16 == 1
        ground = float(floor(P[k, 0, 0], P[k, 0, 1])) + 0.006
        for g in garments:
            u, o = state[g.name], state.get(g.over)
            u["G0"], u["G1"] = u["G1"], g.skin.at(A[k], t[k])
            vnormals(u["X"], g.F, u["N"])
            if k % 2 or full:
                nearest(u["X"], C1, u["ok"], u["near"], full, body.near)
                if o is not None:
                    nearest(u["X"], o["X"], np.ones(len(o["X"]), bool), u["near2"], full, o["nbr"])
            u["z"][:] = ground
            step(
                u["X"], u["V"], u["N"], u["G0"], u["G1"], g.free, g.E, g.L, g.stiff, g.tether, g.reach, u["near"], C0, C1, CN,
                g.gap, u["near2"], o["X"] if o else none, o["N"] if o else none, 0.005, blow, times[k], g.gain, g.damp, g.friction,
                u["z"], 1 / HZ, 3, 2,
            )  # fmt: skip
            if k in where:
                out[g.name][where[k]] = u["X"]
    return out
