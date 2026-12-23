"""Fast garment solver: extended position-based dynamics over quad meshes, colliding with skinned body points, driven by wind. 120 Hz steps with substeps."""
import numpy as np
from numba import njit

J = dict(cache=True, fastmath=True, nogil=True)


@njit(**J)
def skin4(V, idx, wt, A, t, out):
    for i in range(len(V)):
        x = y = z = 0.
        for k in range(idx.shape[1]):
            w = wt[i, k]
            if w == 0: continue
            b = idx[i, k]; a = A[b]; x += w * (a[0, 0] * V[i, 0] + a[0, 1] * V[i, 1] + a[0, 2] * V[i, 2] + t[b, 0]); y += w * (a[1, 0] * V[i, 0] + a[1, 1] * V[i, 1] + a[1, 2] * V[i, 2] + t[b, 1]); z += w * (a[2, 0] * V[i, 0] + a[2, 1] * V[i, 1] + a[2, 2] * V[i, 2] + t[b, 2])
        out[i, 0] = x; out[i, 1] = y; out[i, 2] = z


@njit(**J)
def vnormals(X, F, N):
    N[:] = 0
    for f in range(len(F)):
        a, b, c, d = F[f]; u0, u1, u2 = X[c, 0] - X[a, 0], X[c, 1] - X[a, 1], X[c, 2] - X[a, 2]; v0, v1, v2 = X[d, 0] - X[b, 0], X[d, 1] - X[b, 1], X[d, 2] - X[b, 2]; n0, n1, n2 = u1 * v2 - u2 * v1, u2 * v0 - u0 * v2, u0 * v1 - u1 * v0
        for k in (a, b, c, d): N[k, 0] += n0; N[k, 1] += n1; N[k, 2] += n2
    for i in range(len(N)):
        l = 1 / (np.sqrt(N[i, 0] ** 2 + N[i, 1] ** 2 + N[i, 2] ** 2) + 1e-12); N[i, 0] *= l; N[i, 1] *= l; N[i, 2] *= l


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
                    if d < m: m = d; b = j
            near[i] = b
        else:
            b = near[i]; m = (C[b, 0] - x) ** 2 + (C[b, 1] - y) ** 2 + (C[b, 2] - z) ** 2
            for _ in range(6):
                c = b
                for j in nbr[b]:
                    if ok[j]:
                        d = (C[j, 0] - x) ** 2 + (C[j, 1] - y) ** 2 + (C[j, 2] - z) ** 2
                        if d < m: m = d; c = j
                if c == b: break
                b = c
            near[i] = b


@njit(**J)
def guard(X, D, R, A, B_, r):
    """Keep a skirt around the legs: a point closer than r[s] to leg segment s may not slip past the bone against its own outward direction D (rotated by R)."""
    for i in range(len(X)):
        d0 = R[0, 0] * D[i, 0] + R[0, 1] * D[i, 1]; d1 = R[1, 0] * D[i, 0] + R[1, 1] * D[i, 1]; d2 = R[2, 0] * D[i, 0] + R[2, 1] * D[i, 1]
        for s in range(len(A)):
            a0, a1, a2 = B_[s, 0] - A[s, 0], B_[s, 1] - A[s, 1], B_[s, 2] - A[s, 2]; l = np.sqrt(a0 * a0 + a1 * a1 + a2 * a2); a0 /= l; a1 /= l; a2 /= l; e0, e1, e2 = X[i, 0] - A[s, 0], X[i, 1] - A[s, 1], X[i, 2] - A[s, 2]; t = e0 * a0 + e1 * a1 + e2 * a2
            if t < 0 or t > l * 1.04: continue
            e0 -= t * a0; e1 -= t * a1; e2 -= t * a2
            if e0 * e0 + e1 * e1 + e2 * e2 > r[s] * r[s]: continue
            q = d0 * a0 + d1 * a1 + d2 * a2; p0, p1, p2 = d0 - q * a0, d1 - q * a1, d2 - q * a2; n = np.sqrt(p0 * p0 + p1 * p1 + p2 * p2)
            if n < .3: continue
            p0 /= n; p1 /= n; p2 /= n; c = e0 * p0 + e1 * p1 + e2 * p2
            if c < .03: c = .034 - c; X[i, 0] += c * p0; X[i, 1] += c * p1; X[i, 2] += c * p2


@njit(**J)
def step(X, V, N, G0, G1, md, E, L, al, th, tl, near, nearb, C0, C1, CN, thick, near2, D, DN, thick2, wind, tm, gain, damp, fr, floor, dt, sub, iters):
    """Advance one garment by dt. md: allowed distance from the skinned target (0 = pinned). th/tl: anchor vertex and length of long-range tethers. C: body (near, nearb: closest points on its left and right half, so that a swinging leg is never missed), D: garment underneath."""
    n = len(X); h = dt / sub; wn = np.sqrt(wind[0] ** 2 + wind[1] ** 2) + 1e-6; P = X.copy(); X0 = X.copy()
    for s in range(sub):
        f = (s + 1.) / sub
        for i in range(n):
            if md[i] == 0: 
                for k in range(3): P[i, k] = G0[i, k] + (G1[i, k] - G0[i, k]) * f
                continue
            g = 1 + .45 * np.sin(5.1 * X[i, 0] + 3.7 * X[i, 1] + 4.3 * X[i, 2] - 9. * tm) + .25 * np.sin(13. * X[i, 0] - 11. * X[i, 2] + 17. * tm + 1.7); r0, r1, r2 = wind[0] * g - V[i, 0], wind[1] * g - V[i, 1], wind[2] * g - V[i, 2]; un = r0 * N[i, 0] + r1 * N[i, 1] + r2 * N[i, 2]; q = gain * abs(un) * un; b = near[i]; lee = 0. if b < 0 else (CN[b, 0] * wind[0] + CN[b, 1] * wind[1]) / wn; q *= 1. if lee < 0 else 1. - .65 * min(1., lee * 1.6); q = min(max(q, -200.), 200.)
            V[i, 0] += h * q * N[i, 0]; V[i, 1] += h * q * N[i, 1]; V[i, 2] += h * (q * N[i, 2] - 9.81); k_ = max(0., 1 - damp * h)
            for k in range(3): V[i, k] *= k_; P[i, k] = X[i, k] + V[i, k] * h
        for it in range(iters):
            for e in range(len(E)):
                i, j = E[e]; wi, wj = 1. if md[i] > 0 else 0., 1. if md[j] > 0 else 0.; w = wi + wj
                if w == 0: continue
                d0, d1, d2 = P[j, 0] - P[i, 0], P[j, 1] - P[i, 1], P[j, 2] - P[i, 2]; l = np.sqrt(d0 * d0 + d1 * d1 + d2 * d2) + 1e-9; c = l - L[e]; a = al[e]
                if a < 0:                                                                            # bending / shear link: soft, resists compression less
                    c *= -a * (1. if c < 0 else .35)
                c = c / (l * w); P[i, 0] += wi * c * d0; P[i, 1] += wi * c * d1; P[i, 2] += wi * c * d2; P[j, 0] -= wj * c * d0; P[j, 1] -= wj * c * d1; P[j, 2] -= wj * c * d2
            for i in range(n):
                if md[i] == 0: continue
                a = th[i]
                if a >= 0:
                    d0, d1, d2 = P[i, 0] - P[a, 0], P[i, 1] - P[a, 1], P[i, 2] - P[a, 2]; l = np.sqrt(d0 * d0 + d1 * d1 + d2 * d2)
                    if l > tl[i]: c = tl[i] / l; P[i, 0] = P[a, 0] + d0 * c; P[i, 1] = P[a, 1] + d1 * c; P[i, 2] = P[a, 2] + d2 * c
                if md[i] < 5:
                    g0, g1, g2 = G0[i, 0] + (G1[i, 0] - G0[i, 0]) * f, G0[i, 1] + (G1[i, 1] - G0[i, 1]) * f, G0[i, 2] + (G1[i, 2] - G0[i, 2]) * f; d0, d1, d2 = P[i, 0] - g0, P[i, 1] - g1, P[i, 2] - g2; l = np.sqrt(d0 * d0 + d1 * d1 + d2 * d2)
                    if l > md[i]: c = md[i] / l; P[i, 0] = g0 + d0 * c; P[i, 1] = g1 + d1 * c; P[i, 2] = g2 + d2 * c
        for i in range(n):
            if md[i] == 0:
                for k in range(3): V[i, k] = (P[i, k] - X[i, k]) / h; X[i, k] = P[i, k]
                continue
            u0 = u1 = u2 = w0 = w1 = w2 = 0.
            for lay in range(3):
                b = near[i] if lay == 0 else nearb[i] if lay == 1 else near2[i]
                if b < 0: continue
                if lay < 2: m0, m1, m2, t = CN[b, 0], CN[b, 1], CN[b, 2], thick[i]; c0, c1, c2 = C0[b, 0] + (C1[b, 0] - C0[b, 0]) * f, C0[b, 1] + (C1[b, 1] - C0[b, 1]) * f, C0[b, 2] + (C1[b, 2] - C0[b, 2]) * f
                else: m0, m1, m2, t = DN[b, 0], DN[b, 1], DN[b, 2], thick2; c0, c1, c2 = D[b, 0], D[b, 1], D[b, 2]
                e0, e1, e2 = P[i, 0] - c0, P[i, 1] - c1, P[i, 2] - c2; d = e0 * m0 + e1 * m1 + e2 * m2
                if d < t and e0 * e0 + e1 * e1 + e2 * e2 < .0225:
                    p = min(t - d, .03); P[i, 0] += p * m0; P[i, 1] += p * m1; P[i, 2] += p * m2
                    if lay == 2: u0, u1, u2, w0, w1, w2 = u0 + p * m0, u1 + p * m1, u2 + p * m2, m0, m1, m2      # cloth on cloth: moved apart without gaining speed (a headscarf that starts inside the bodice was thrown over the face)
                    if lay < 2:                                                                      # friction: follow the moving body tangentially
                        b0, b1, b2 = (C1[b, 0] - C0[b, 0]) / sub, (C1[b, 1] - C0[b, 1]) / sub, (C1[b, 2] - C0[b, 2]) / sub; s0, s1, s2 = P[i, 0] - X[i, 0] - b0, P[i, 1] - X[i, 1] - b1, P[i, 2] - X[i, 2] - b2; sn = s0 * m0 + s1 * m1 + s2 * m2; P[i, 0] -= fr * (s0 - sn * m0); P[i, 1] -= fr * (s1 - sn * m1); P[i, 2] -= fr * (s2 - sn * m2)
            if P[i, 2] < floor[i]: P[i, 2] = floor[i]
            v0, v1, v2 = (P[i, 0] - X[i, 0] - u0) / h, (P[i, 1] - X[i, 1] - u1) / h, (P[i, 2] - X[i, 2] - u2) / h; vn = min(v0 * w0 + v1 * w1 + v2 * w2, 0.); V[i, 0], V[i, 1], V[i, 2] = min(max(v0 - vn * w0, -18.), 18.), min(max(v1 - vn * w1, -18.), 18.), min(max(v2 - vn * w2, -18.), 18.)
            for k in range(3): X[i, k] = P[i, k]


def links(F, V, stretch=1.0, bend=.12, shear=.25, order=None):
    """Edge, diagonal and two-ring links of a quad mesh with rest lengths from V. Returns (E, L, stiffness code)."""
    F = np.asarray(F); e = np.unique(np.sort(np.stack([F, np.roll(F, -1, 1)], -1).reshape(-1, 2), 1), axis=0); dg = np.concatenate([F[:, [0, 2]], F[:, [1, 3]]]); ln = lambda q: np.linalg.norm(V[q[:, 0]] - V[q[:, 1]], axis=1)
    opp = {}                                                                                         # straight-on neighbours across each vertex
    for q in F.tolist():
        for k in range(4): opp.setdefault((q[k], q[(k + 1) % 4]), []).append(q[k - 1]); opp.setdefault((q[k], q[k - 1]), []).append(q[(k + 1) % 4])
    nb = [[] for _ in range(len(V))]
    for a, b in e.tolist(): nb[a].append(b); nb[b].append(a)
    two = set()
    for c in range(len(V)):
        for a in nb[c]:
            for b in nb[c]:
                if a < b and b not in opp.get((c, a), ()): two.add((a, b))
    two = np.array(sorted(two)) if two else np.zeros((0, 2), int); E = np.concatenate([e, dg, two]); L = np.concatenate([ln(e) * stretch, ln(dg) * stretch, ln(two)]); a = np.concatenate([np.ones(len(e)), np.full(len(dg), -shear), np.full(len(two), -bend)])
    if order is not None: k = np.argsort(np.minimum(order[E[:, 0]], order[E[:, 1]]), kind="stable"); E, L, a = E[k], L[k], a[k]
    return E.astype(np.int64), L, a


def neighbours(P, k=14):
    from scipy.spatial import cKDTree
    return cKDTree(P).query(P, k + 1)[1][:, 1:].astype(np.int64)
