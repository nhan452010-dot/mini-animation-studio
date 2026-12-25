"""Shut eyes and brows of Tâm, drawn over the finished pictures.

    python lids.py lids.npz [first last]        where they are in every picture of short.py, 30 a second (2 s a picture, no rendering)

A shut eye of the realistic head leaves no line: its lashes sink 1.5 mm into the skin, and at this distance they are thinner than a
pixel anyway. In full sun a face that laughs with shut eyes then looks blank. measure() finds the edge of the upper lid and the hairs of
the brows in the picture, hidden parts left out; paint() darkens the skin there, with the blur of the movement."""

import sys

import numpy as np

EYE = 171  # strands of one eye in hair.Lashes: 3 rows of 14 on the lower lid, then 3 rows of 43 on the upper lid
LOWER, UPPER = slice(0, 14), slice(42, 85)
INK = np.float32([0.29, 0.19, 0.155])  # what is left of the light on a lash line
HAIR = np.float32([0.42, 0.25, 0.16])  # and between the hairs of a brow
LINE, LID, BROW = 1.5, 0.80, 0.24  # width in pixels of a picture 1920 high, how dark the line is, how dark the brows


def smooth(a, b, x):
    u = np.clip((x - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


# ---------------------------------------------------------------- where they are
def _strands(o, k):
    """World places and speeds (metres a second) of point k of every strand."""
    n = len(o.data.curves)
    m = len(o.data.position_data) // n
    X, U = np.empty(n * m * 3, np.float32), np.zeros(n * m * 3, np.float32)
    o.data.position_data.foreach_get("vector", X)
    if "velocity" in o.data.attributes:
        o.data.attributes["velocity"].data.foreach_get("vector", U)
    M = np.array(o.matrix_world)
    return X.reshape(n, m, 3)[:, k] @ M[:3, :3].T + M[:3, 3], U.reshape(n, m, 3)[:, k] @ M[:3, :3].T


def measure(first, last):
    """{picture: rows of x, y, movement of x and y in a picture, metres behind the nearest surface} for lids and brows."""
    import bpy
    import short
    from mathutils import Vector

    W, H = 1080, 1920
    s = short.make((W, H))
    short.aim(s, first / short.FPS)
    s._finish()
    name = s.duet[1].name
    find = lambda part: next(o for o in bpy.data.objects if o.type == "CURVES" and o.name.startswith(name) and part in o.name)
    lashes, brows = find("_lashes"), find("_brow")
    out = {}
    for i in range(first, last + 1):
        t = i / short.FPS
        short.aim(s, t)
        view = s._view(t, W, H)
        p, R, f = view[0], view[4], view[5]
        s._show(t, view, H)
        for q in s.movers:
            q.visible(True)
        bpy.context.view_layer.update()
        graph = bpy.context.evaluated_depsgraph_get()

        def seen(x):
            d = x - p
            n = float(np.linalg.norm(d))
            hit, at, *_ = bpy.context.scene.ray_cast(graph, Vector(p), Vector(d / n), distance=1.2 * n)
            return n - float(np.linalg.norm(np.array(at) - p)) if hit else 0.0

        def flat(X):
            c = (X - p) @ R.T
            return np.stack([W / 2 + f * c[:, 0] / c[:, 2], H / 2 - f * c[:, 1] / c[:, 2]], 1)

        for part, (o, k, pick) in dict(
            lash=(lashes, 0, np.concatenate([np.r_[LOWER, UPPER] + EYE * e for e in (0, 1)])), brow=(brows, 2, slice(None, None, 4))
        ).items():
            X, U = (v[pick] for v in _strands(o, k))
            step = 0.25 / short.FPS
            row = [flat(X), (flat(X + U * step) - flat(X - U * step)) * 2, np.array([seen(x) for x in X])[:, None]]
            out[f"{i}_{part}"] = np.concatenate(row, 1).astype(np.float32)
    return out


# ---------------------------------------------------------------- how they are drawn
def _lines(L):
    """The shut upper lids: places, movement, darkness and width along the line."""
    for A in np.split(L, 2):
        low, up = A[:14], A[14:]
        u = np.linspace(0.2, 0.8, 9)
        gap = np.interp(u, np.linspace(0, 1, 14), low[:, 1]) - np.interp(u, np.linspace(0, 1, 43), up[:, 1])
        shut = float(smooth(2.6, 1.2, gap.mean()))
        if shut < 0.02:
            continue
        even = lambda v: np.convolve(np.pad(v, 3, "edge"), np.ones(7) / 7, "valid")
        P = np.stack([even(up[:, 0]), even(up[:, 1])], 1)
        w = LINE * (0.45 + 0.55 * np.sin(np.pi * np.linspace(0, 1, 43).clip(0.05, 0.95)) ** 0.6)
        yield tuple(v[::3] for v in (P, up[:, 2:4], smooth(0.006, 0.0035, up[:, 4]) * shut * LID, w))


def paint(I, marks, k):
    """The picture (H, W, 3) uint8 with the marks of picture k."""
    import cv2

    if f"{k}_lash" not in marks:
        return I
    L, B = marks[f"{k}_lash"], marks[f"{k}_brow"]
    x0, y0 = (np.maximum(np.concatenate([L, B])[:, :2].min(0) - 14, 0)).astype(int)
    x1, y1 = (np.minimum(np.concatenate([L, B])[:, :2].max(0) + 14, I.shape[1::-1])).astype(int)
    if x1 - x0 < 4 or y1 - y0 < 4:
        return I
    w, h, q, turns = x1 - x0, y1 - y0, 6, np.linspace(-0.25, 0.25, 13)  # the shutter is open for half a picture
    y, x = np.mgrid[0 : h * q, 0 : w * q].astype(np.float32)
    # half of the blur while the head moves slowly, because a line of one pixel would dissolve in all of it; all of it in a jerk
    sharp = 0.5 + 0.5 * float(smooth(3, 8, np.linalg.norm(L[:, 2:4], axis=1).mean() / 2))
    lids = np.zeros((h * q, w * q), np.float32)
    for P, M, dark, wide in _lines(L):
        for u in turns:
            K = np.zeros_like(lids)
            Q = (P + M * u * sharp - (x0, y0)) * q
            for a, b, d, r in zip(Q[:-1], Q[1:], np.minimum(dark[:-1], dark[1:]), (wide[:-1] + wide[1:]) * q / 4):
                if d < 0.02:
                    continue
                v = b - a
                s = np.clip(((x - a[0]) * v[0] + (y - a[1]) * v[1]) / max(float(v @ v), 1e-6), 0, 1)
                K = np.maximum(K, d * np.clip(r - np.hypot(x - a[0] - s * v[0], y - a[1] - s * v[1]) + 0.5, 0, 1))
            lids += K / len(turns)
    lids = cv2.GaussianBlur(cv2.resize(lids, (w, h), interpolation=cv2.INTER_AREA), (0, 0), 0.45)
    hairs = np.zeros((h * 3, w * 3), np.float32)
    see = smooth(0.006, 0.0035, B[:, 4])
    for u in turns:
        c, r = ((B[:, :2] + B[:, 2:4] * u * max(sharp, 0.7) - (x0, y0)) * 3).astype(int).T
        ok = (c >= 0) & (r >= 0) & (c < w * 3) & (r < h * 3)
        np.add.at(hairs, (r[ok], c[ok]), see[ok] / len(turns))
    hairs = cv2.resize(cv2.GaussianBlur(hairs, (0, 0), 3.8), (w, h), interpolation=cv2.INTER_AREA)
    lids, hairs = lids[..., None], BROW * (1 - np.exp(-22 * hairs))[..., None]
    out = I.copy()
    cut = I[y0:y1, x0:x1].astype(np.float32)
    cut *= (1 - lids + INK * lids) * (1 - hairs + HAIR * hairs)
    out[y0:y1, x0:x1] = (cut + 0.5).astype(np.uint8)
    return out


if __name__ == "__main__":
    first, last = map(int, sys.argv[2:4]) if len(sys.argv) > 3 else (0, 791)
    np.savez_compressed(sys.argv[1], **measure(first, last))
