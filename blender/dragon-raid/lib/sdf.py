"""Implicit-surface modelling: smooth unions of round cones and ellipsoids, polygonised with marching cubes."""
import numpy as np
import numba as nb
from skimage import measure


class SDF:
    """Primitives are evaluated in order; mirror=True folds space at y=0."""

    def __init__(self, mirror=True):
        self.p = []; self.mirror = mirror

    def cone(self, a, b, r1, r2, k=0.2, op=1, s=(1, 1, 1), R=None):
        a, b = np.asarray(a, float), np.asarray(b, float); c = (a + b) / 2; s = np.asarray(s, float); R = np.eye(3) if R is None else np.asarray(R, float)
        self.p.append(np.concatenate([[op, k], c, s, R.ravel(), (R.T @ (a - c)) / s, (R.T @ (b - c)) / s, [r1, r2]])); return self

    def ell(self, c, r, k=0.2, op=1, R=None):
        return self.cone(c, c, 1.0, 1.0, k, op, r, R)

    def chain(self, P, R, k=0.2, op=1, s=(1, 1, 1)):
        for i in range(len(P) - 1): self.cone(P[i], P[i + 1], R[i], R[i + 1], k, op, s)
        return self

    def eval(self, pts):
        pts = np.asarray(pts, np.float64); sh = pts.shape[:-1]; return _eval(pts.reshape(-1, 3), np.array(self.p), self.mirror).reshape(sh)

    def mesh(self, lo, hi, h, disp=None, level=0.0):
        """Polygonise. disp(points)->offset is only evaluated near the surface."""
        lo, hi = np.asarray(lo, float), np.asarray(hi, float); n = np.ceil((hi - lo) / h).astype(int) + 1
        F = _grid(lo, h, n[0], n[1], n[2], np.array(self.p), self.mirror)
        if disp is not None:
            i = np.argwhere(np.abs(F) < 4 * h); F[tuple(i.T)] += disp(lo + i * h).astype(np.float32)
        V, T, _, _ = measure.marching_cubes(F, level); V = V * h + lo
        return V, T.copy()          # wound so that vertex_normals points outwards


@nb.njit(fastmath=True, cache=True)
def _one(x, y, z, P, best):
    op, k = P[0], P[1]; px, py, pz = x - P[2], y - P[3], z - P[4]; sx, sy, sz = P[5], P[6], P[7]
    qx = (P[8] * px + P[11] * py + P[14] * pz) / sx; qy = (P[9] * px + P[12] * py + P[15] * pz) / sy; qz = (P[10] * px + P[13] * py + P[16] * pz) / sz
    ax, ay, az = P[17], P[18], P[19]; bx, by, bz = P[20] - ax, P[21] - ay, P[22] - az; r1, r2 = P[23], P[24]
    dx, dy, dz = qx - ax, qy - ay, qz - az; L2 = bx * bx + by * by + bz * bz
    t = 0.0
    if L2 > 1e-12:
        t = (dx * bx + dy * by + dz * bz) / L2; L = np.sqrt(L2)
        # slide along the axis by the cone slope so that the closest point is on the slanted side
        rx, ry, rz = dx - bx * t, dy - by * t, dz - bz * t; rad = np.sqrt(rx * rx + ry * ry + rz * rz)
        sl = max(-0.9, min(0.9, (r1 - r2) / L)); t = t - rad * sl / np.sqrt(1 - sl * sl) / L
        t = 0.0 if t < 0 else (1.0 if t > 1 else t)
    nx, ny, nz = dx - bx * t, dy - by * t, dz - bz * t; l = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-9; d = l - (r1 + (r2 - r1) * t)
    gx, gy, gz = nx / l / sx, ny / l / sy, nz / l / sz; d = d / np.sqrt(gx * gx + gy * gy + gz * gz + 1e-12)
    if op > 0:
        h = max(k - abs(best - d), 0.0) / k; return min(best, d) - h * h * k * 0.25
    a = -best; h = max(k - abs(a - d), 0.0) / k; return -(min(a, d) - h * h * k * 0.25)


@nb.njit(parallel=True, fastmath=True, cache=True)
def _eval(Q, P, mirror):
    out = np.empty(len(Q)); m = len(P)
    for i in nb.prange(len(Q)):
        x, y, z = Q[i, 0], Q[i, 1], Q[i, 2]
        if mirror: y = abs(y)
        b = 1e3
        for j in range(m): b = _one(x, y, z, P[j], b)
        out[i] = b
    return out


@nb.njit(parallel=True, fastmath=True, cache=True)
def _grid(lo, h, nx, ny, nz, P, mirror):
    F = np.empty((nx, ny, nz), np.float32); m = len(P)
    for i in nb.prange(nx):
        x = lo[0] + i * h
        for j in range(ny):
            y = lo[1] + j * h
            if mirror: y = abs(y)
            for k in range(nz):
                z = lo[2] + k * h; b = 1e3
                for q in range(m): b = _one(x, y, z, P[q], b)
                F[i, j, k] = b
    return F


def vertex_normals(V, T):
    n = np.zeros_like(V); f = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    for c in range(3):
        for k in range(3): n[:, k] += np.bincount(T[:, c], f[:, k], len(V))
    return n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)


def smooth_mesh(V, T, it=2, lam=0.5):
    """Laplacian smoothing (Taubin pair) to remove marching-cubes terraces."""
    e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]); a = np.concatenate([e[:, 0], e[:, 1]]); b = np.concatenate([e[:, 1], e[:, 0]]); cnt = np.bincount(a, minlength=len(V))[:, None] + 1e-9
    for i in range(it):
        for l in (lam, -lam * 1.04):
            s = np.stack([np.bincount(a, V[b, k], len(V)) for k in range(3)], 1) / cnt; V = V + l * (s - V)
    return V


def poisson_on_mesh(V, T, N, size, rng, over=8.0, mask=None):
    """Variable-radius Poisson-disk samples on a mesh. size: per-vertex spacing. Returns points, normals, spacing, triangle, bary."""
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]; A = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1); st = size[T].mean(1)
    w = A / (st ** 2 * 0.8)
    if mask is not None: w = w * (mask[T].min(1) > 0.5)
    n = int(w.sum() * over); t = rng.choice(len(T), n, p=w / w.sum()); r1, r2 = np.sqrt(rng.random(n)), rng.random(n); B = np.stack([1 - r1, r1 * (1 - r2), r1 * r2], 1)
    P = (V[T[t]] * B[..., None]).sum(1); S = (size[T[t]] * B).sum(1); M = (N[T[t]] * B[..., None]).sum(1); M /= np.linalg.norm(M, axis=1, keepdims=True) + 1e-9
    o = np.argsort(-S * rng.uniform(.9, 1.1, n)); keep = _dart(P[o], S[o], M[o]); k = o[keep]
    return P[k], M[k], S[k], t[k], B[k]


def _dart(P, S, M):
    from scipy.spatial import cKDTree
    n = len(P); alive = np.ones(n, bool); out = []; tr = cKDTree(P)
    for i in range(n):
        if not alive[i]: continue
        out.append(i); j = np.array(tr.query_ball_point(P[i], S[i])); j = j[(j > i)]; j = j[(M[j] @ M[i]) > .2] if len(j) else j; alive[j] = False
    return np.array(out)
