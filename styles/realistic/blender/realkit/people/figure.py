"""A whole person: the scanned head joined to a MakeHuman body, both moved by one skeleton."""

import hashlib
import os
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from .. import bl, store
from ..geo import norm, smooth
from . import body, data, materials, register, rig, skin
from .head import Head

NECK = (-0.085, -0.135)  # height on the average head where the scan starts to follow the neck of the body, and where it lies on it


def _similarity(X, Y):
    """Scale, rotation and shift that take the points X closest to Y."""
    a, b = X.mean(0), Y.mean(0)
    u, s, v = np.linalg.svd((Y - b).T @ (X - a))
    d = np.array([1, 1, np.sign(np.linalg.det(u @ v))])
    R = u @ np.diag(d) @ v
    k = (s * d).sum() / ((X - a) ** 2).sum()
    return k, R, b - k * R @ a


def _join(V, B):
    """Fit of the head V on the body B, kept on disk: (scale, rotation, shift) and where the skin of the head lies on the body."""
    source = Path(register.__file__).read_bytes()
    key = hashlib.sha1(np.round(V, 6).tobytes() + np.round(B, 6).tobytes() + source).hexdigest()[:16]
    path = f"{data.ROOT}/joined/{key}.npz"
    if not os.path.exists(path):
        X = register.onto_body(V, B)
        top = V[: len(X), 2] > NECK[0]
        k, R, t = _similarity(V[: len(X)][top], X[top])
        os.makedirs(os.path.dirname(path), exist_ok=True)
        store.savez(path, X=X, k=k, R=R, t=t)
    q = np.load(path)
    return float(q["k"]), q["R"], q["t"], q["X"]


class Figure:
    """Head, body and skeleton of one person as Blender objects. pose() places them for one picture.

    look: see skin.textures. build: see body.shape. head: options of head.Head."""

    def __init__(self, name, weights, look, build, detail=1, **head):
        self.name = name
        self.B = B = body.shape(**build)
        self.sk = rig.Skeleton(B)
        fit = {}

        def shape(V):
            """The head as it is, its neck bent onto the neck of the body."""
            k, R, t, X = _join(V, B)
            n = len(X)
            low = smooth(*NECK, data.head()["V"][:n, 2])[:, None]
            local = (X - t) @ R / k
            fit.update(k=k, R=R, t=t)
            out = V.copy()
            out[:n] += low * (local - V[:n])
            return out

        self.head = Head(name, weights, look, detail=detail, shape=shape, **head)
        self.k, self.R, self.t = fit["k"], fit["R"], fit["t"]
        V = self.head.mesh.V
        F = register.scan_skin()
        n = F.max() + 1
        skin_faces = body.base()["F"]["body"]
        near = skin_faces[B[skin_faces].mean(1)[:, 2] > self.sk["spine_03"][2]]
        X = self.on_body(V[:n])
        _, tri, w, _ = register.closest(X, B, near)
        own = (self.sk.weights[tri] * w[..., None]).sum(1)
        W = own
        A = body.averaging(F, n)
        for _ in range(6):
            W = 0.5 * W + 0.5 * (A @ W)
        rim = X[register.scan_rim()]
        W = own + smooth(0.0, 0.03, cKDTree(rim).query(X)[0])[:, None] * (W - own)
        h = self.sk.index["head"]
        up = smooth(NECK[1], NECK[0] + 0.02, data.head()["V"][:n, 2])[:, None] * smooth(0.35, 0.7, W[:, [h]])
        W = W * (1 - up)
        W[:, h] += up[:, 0]
        self.loose = np.flatnonzero(W[:, h] < 0.9995)  # neck and bust: not rigid with the skull
        self.neck = rig.Skin(X[self.loose], W[self.loose])
        self._tuck(X, F, W, rim)
        self.scan = X, F, rim  # neck and bust as they are, in the space of the body
        self.body = None
        self.detail = detail
        self.look = look
        self.haircolour = head.get("haircolour", (0.012, 0.009, 0.008))
        self.seed = head.get("seed", 0)

    def on_body(self, V):
        """From the space of the head to that of the resting body."""
        return self.k * V @ self.R.T + self.t

    def _tuck(self, X, F, W, rim):
        """The body goes on under the edge of the scan, which fades out there. Finds self.covered, the vertices that the scan replaces."""
        self.flesh, self.flesh_weights = self.B.copy(), self.sk.weights.copy()
        self.covered = np.zeros(len(self.B), bool)
        high = np.flatnonzero(self.B[: body.SKIN, 2] > rim[:, 2].min() - 0.03)
        q, tri, w, dist = register.closest(self.B[high], X, F)
        inside = cKDTree(rim).query(q)[0]  # how far below the scan, along the skin
        above = self.B[high, 2] > rim[:, 2].max() + 0.02
        self.covered[high] = ((inside > 0.034) & (dist < 0.03)) | above
        lap = (inside > 0.002) & (dist < 0.02) & ~above
        k = smooth(0.0, 0.012, inside[lap])[:, None]
        N = body.normals(X, F)
        under = q[lap] - 0.0009 * norm((N[tri[lap]] * w[lap][..., None]).sum(1))
        i = high[lap]
        self.flesh[i] += k * (under - self.flesh[i])
        self.flesh_weights[i] += k * ((W[tri[lap]] * w[lap][..., None]).sum(1) - self.flesh_weights[i])

    def clad(self, hidden=None):
        """Make the body. hidden: vertices that no camera sees because clothes lie over them."""
        b = body.base()
        F, FT = b["F"]["body"], b["FT"]["body"]
        gone = self.covered if hidden is None else self.covered | hidden
        keep = ~gone[F].all(1)
        ids, f = body.compact(F[keep])
        paint = skin.textures(small=not self.detail, hair=self.haircolour, seed=self.seed, **self.look)["Body"]
        me = bl.mesh_from_arrays(
            self.name + "_body",
            self.flesh[ids],
            np.zeros((0, 3), int),
            f,
            attrs={"rest": self.B[ids]},
            mats=[materials.skin(self.name + "_bodyskin", *paint)],
        )
        me.uv_layers.new(name="uv").data.foreach_set("uv", b["uv"][FT[keep]].astype(np.float32).ravel())
        o = bl.obj(me.name, me)
        md = o.modifiers.new("smooth", "SUBSURF")
        md.levels = md.render_levels = self.detail
        self.body, self.body_ids = o, ids
        self.body_skin = rig.Skin(self.flesh[ids], self.flesh_weights[ids])
        return o

    def _state(self, P, R, expression, gaze):
        """Vertices of the head in its own space, the matrix that places them, and the maps of the bones."""
        A, t = self.sk.transforms(P, R)
        h = self.sk.index["head"]
        V = self.head.mesh.at(expression, gaze)
        moved = self.k * (V[self.loose] - self.head.mesh.V[self.loose]) @ self.R.T  # by the expression, in body space
        Y = self.neck.at(A, t, self.neck.V + moved)
        V[self.loose] = (((Y - t[h]) @ A[h]) - self.t) @ self.R / self.k
        M = np.eye(4)
        M[:3, :3] = self.k * A[h] @ self.R
        M[:3, 3] = A[h] @ self.t + t[h]
        return V, M, A, t

    def pose(self, P, R, expression=None, gaze=(0.0, 0.0), before=None, after=None, seconds=0.0):
        """P, R: positions and rotations of the bones (see rig). before, after: the same four values shortly before and after this
        moment, `seconds` apart, for motion blur. Returns the maps (A, t) of the bones for whatever else hangs on them, three times."""
        V, M, A, t = self._state(P, R, expression, gaze)
        blur = before is not None
        if blur:
            (V0, M0, A0, t0), (V1, M1, A1, t1) = self._state(*before), self._state(*after)
            self.head.put(V, M, (V0, M0), (V1, M1), seconds)
        else:
            A0, t0, A1, t1 = A, t, A, t
            self.head.put(V, M)
        if self.body is not None:
            speed = (self.body_skin.at(A1, t1) - self.body_skin.at(A0, t0)) / seconds if blur else None
            bl.move(self.body.data, self.body_skin.at(A, t), speed)
        return (A, t), (A0, t0), (A1, t1)


__all__ = ["Figure"]
