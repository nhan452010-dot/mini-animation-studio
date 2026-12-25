"""Fits one head shape onto another, so that skin photographs and skin weights of the MakeHuman body can be used on the scanned head."""

import functools
import os
import numpy as np
from numba import njit
from scipy.interpolate import RBFInterpolator
from .. import store
from ..geo import norm
from . import body, data, face


def _tree(V, F):
    from mathutils.bvhtree import BVHTree

    T = np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]])
    return BVHTree.FromPolygons(V.tolist(), T.tolist()), T


def closest(P, V, F):
    """Closest points on the quad mesh (V, F): (points, triangle corners (n, 3), barycentric weights (n, 3), distances)."""
    tree, T = _tree(V, F)
    hit = [tree.find_nearest(p) for p in P.tolist()]
    q = np.array([h[0] for h in hit])
    t = T[[h[2] for h in hit]]
    return q, t, _bary(q, V[t]), np.linalg.norm(q - P, axis=1)


def _bary(q, tri):
    a, b, c = tri[:, 0], tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    d = q - a
    bb, bc, cc, db, dc = [(x * y).sum(1) for x, y in ((b, b), (b, c), (c, c), (d, b), (d, c))]
    k = np.maximum(bb * cc - bc * bc, 1e-20)
    v, w = (cc * db - bc * dc) / k, (bb * dc - bc * db) / k
    return np.stack([1 - v - w, v, w], 1)


def _landmarks_scan(V):
    """14 points of the ICT head that also exist in _landmarks_body, in the same order."""
    skin = V[:11248]
    mid = np.flatnonzero(np.abs(skin[:, 0]) < 0.004)
    head = skin[:, 2] > V[face.LM[8], 2] + 0.02
    tip = lambda pick, axis, sign: skin[pick][np.argmax(sign * skin[pick][:, axis])]
    ears = [tip(head & (np.sign(skin[:, 0]) == s), 0, s) for s in (-1, 1)]
    return np.array([*V[face.LM[[36, 39, 42, 45, 48, 54, 51, 57, 30, 8]]], *ears, tip(mid, 2, 1), tip(head, 1, 1)])


def _landmarks_body(V):
    S = V[: body.SKIN]
    lids, lips = body.mask("eyelids") > 0.5, body.mask("lips") > 0.5
    head = S[:, 2] > body.joint(V, "mouth")[2] - 0.02
    mid = np.abs(S[:, 0]) < 0.004
    ends = lambda m, s: S[m][np.argmax(S[m][:, 0] * s)]
    left, right = lids & (S[:, 0] > 0), lids & (S[:, 0] < 0)
    lip_mid = lips & mid & (S[:, 1] < S[lips, 1].min() + 0.012)
    front = mid & (S[:, 1] < body.joint(V, "mouth")[1] - 0.03)
    nose = S[front & head][np.argmin(S[front & head][:, 1])]
    chin = S[front & ~head & (S[:, 2] > body.joint(V, "mouth")[2] - 0.08)]
    chin = chin[np.argmax(-chin[:, 1] - 0.7 * chin[:, 2])]
    points = [ends(right, -1), ends(right, 1), ends(left, -1), ends(left, 1), ends(lips, -1), ends(lips, 1)]
    points += [S[lip_mid][np.argmax(S[lip_mid][:, 2])], S[lip_mid][np.argmin(S[lip_mid][:, 2])], nose, chin]
    return np.array([*points, ends(head, -1), ends(head, 1), S[mid][np.argmax(S[mid][:, 2])], S[head][np.argmax(S[head][:, 1])]])


def onto_body(V, B, rounds=30):
    """The ICT head V (skin vertices only) laid onto the surface of the MakeHuman body B."""
    F = scan_skin()
    warp = RBFInterpolator(_landmarks_scan(V), _landmarks_body(B), kernel="thin_plate_spline", smoothing=1e-9, degree=1)
    n = F.max() + 1
    X = warp(V[:n])
    skin = body.base()["F"]["body"]
    skin = skin[B[skin].mean(1)[:, 2] > X[:, 2].min() - 0.05]
    NB = body.normals(B, skin)
    A = body.averaging(F, n)
    for k in range(rounds):
        q, t, w, dist = closest(X, B, skin)
        agree = (body.normals(X, F) * norm((NB[t] * w[..., None]).sum(1))).sum(1) > 0.3
        good = (agree & (dist < 0.03)).astype(float)
        d = (q - X) * good[:, None]
        for _ in range(int(np.interp(k, [0, rounds - 1], [60, 2]))):  # stiff at first, then closer and closer
            d = A @ d
            good = A @ good
        X = X + d / np.maximum(good, 0.05)[:, None]
    return X


@functools.lru_cache(None)
def scan_skin():
    """Faces of the outer skin of the ICT head: face, back of the head, neck, without the mouth and eye pockets."""
    H = data.head()
    F = H["F"][np.isin(H["part"], ("Face", "BackHead"))]
    return F[F.max(1) < 11248]


@functools.lru_cache(None)
def scan_rim():
    """Vertices along the lower edge of scan_skin(), where the bust ends."""
    F = scan_skin()
    e = np.sort(np.stack([F, np.roll(F, -1, 1)], -1).reshape(-1, 2), 1)
    u, c = np.unique(e[e[:, 0] != e[:, 1]], axis=0, return_counts=True)
    rim = np.unique(u[c == 1])
    return rim[data.head()["V"][rim, 2] < -0.1]


@njit(cache=True)
def _raster(uv, tri, size, who, bary):
    for f in range(len(uv)):
        a, b, c = uv[f, 0], uv[f, 1], uv[f, 2]
        x0, x1 = min(a[0], b[0], c[0]), max(a[0], b[0], c[0])
        y0, y1 = min(a[1], b[1], c[1]), max(a[1], b[1], c[1])
        d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(d) < 1e-14:
            continue
        for j in range(max(0, int(y0 * size) - 1), min(size, int(y1 * size) + 2)):
            for i in range(max(0, int(x0 * size) - 1), min(size, int(x1 * size) + 2)):
                px, py = (i + 0.5) / size, (j + 0.5) / size
                v = ((px - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (py - a[1])) / d
                w = ((b[0] - a[0]) * (py - a[1]) - (px - a[0]) * (b[1] - a[1])) / d
                if v >= -0.01 and w >= -0.01 and v + w <= 1.01:
                    who[j, i] = f
                    bary[j, i, 0], bary[j, i, 1], bary[j, i, 2] = 1 - v - w, v, w


def raster(part, size):
    """Which triangle of an ICT part covers every texel of its texture: (corners (size, size, 3), -1 outside; barycentric weights)."""
    H = data.head()
    m = H["part"] == part
    F, FT = H["F"][m], H["FT"][m]
    T, TT = [np.concatenate([a[:, [0, 1, 2]], a[:, [0, 2, 3]]]) for a in (F, FT)]
    uv = H["uv"][TT]
    who = np.full((size, size), -1)
    bary = np.zeros((size, size, 3))
    _raster(uv - np.floor(uv.mean((0, 1))), T, size, who, bary)
    return np.where(who[..., None] < 0, -1, T[who]), bary


def photo_coordinates(size=1024):
    """For the textures of the ICT parts Face and BackHead: where every texel lies in a MakeHuman skin photograph (NaN outside)."""
    path = f"{data.ROOT}/photo-coordinates-{size}.npz"
    if not os.path.exists(path):
        b = body.base()
        B = body.shape(sex=0.5, age=0.5, race=(("asian", 0.6), ("caucasian", 0.4)))
        X = onto_body(data.head()["V"], B)
        skin, corners = b["F"]["body"], b["FT"]["body"]
        keep = B[skin].mean(1)[:, 2] > X[:, 2].min() - 0.05
        tree, _ = _tree(B, skin[keep])
        T = np.concatenate([skin[keep][:, [0, 1, 2]], skin[keep][:, [0, 2, 3]]])
        TT = np.concatenate([corners[keep][:, [0, 1, 2]], corners[keep][:, [0, 2, 3]]])
        out = {}
        for part in ("Face", "BackHead"):
            tri, w = raster(part, size)
            on = tri[..., 0] >= 0
            P = (X[np.minimum(tri[on], len(X) - 1)] * w[on][..., None]).sum(1)
            hit = [tree.find_nearest(p) for p in P.tolist()]
            f = np.array([h[2] for h in hit])
            k = _bary(np.array([h[0] for h in hit]), B[T[f]])
            uv = np.full((size, size, 2), np.nan, np.float32)
            uv[on] = (b["uv"][TT[f]] * k[..., None]).sum(1)
            out[part] = uv
        store.savez(path, **out)
    return dict(np.load(path))
