"""The skeleton of a person: rest pose, forward kinematics, skinning with twisting forearms, hand shapes.

A pose is the position of the pelvis plus one world rotation per bone that turns the REST body (not a parent space). So the
identity on every bone is the rest pose, and a point x that belongs to bone b lands on R[b] (x - H[b]) + P[b]."""

import functools
import numpy as np
from numba import njit, prange
from ..geo import norm
from . import body

Z = np.array([0, 0, 1.0])
SIDES = "lr"
LEG = {s: tuple(f"{b}_{s}" for b in ("thigh", "calf", "foot", "ball")) for s in SIDES}
ARM = {s: tuple(f"{b}_{s}" for b in ("upperarm", "lowerarm", "hand")) for s in SIDES}
TWIST = 4  # rotations between the elbow and the wrist, so that a turned hand does not pinch the forearm


# ---------------------------------------------------------------- rotations, all broadcast over leading axes
def mv(R, v):
    return np.einsum("...ij,...j->...i", R, v)


def T(R):
    return np.swapaxes(R, -1, -2)


def turn(axis, angle):
    """Rotation about axis (..., 3) by angle (...) in radians."""
    axis, angle = norm(np.asarray(axis, float)), np.asarray(angle, float)
    shape = np.broadcast_shapes(axis.shape[:-1], angle.shape)
    axis, angle = np.broadcast_to(axis, shape + (3,)), np.broadcast_to(angle, shape)
    K = np.zeros(shape + (3, 3))
    K[..., 0, 1], K[..., 0, 2], K[..., 1, 2] = -axis[..., 2], axis[..., 1], -axis[..., 0]
    K = K - T(K)
    s, c = np.sin(angle)[..., None, None], np.cos(angle)[..., None, None]
    return np.eye(3) + s * K + (1 - c) * K @ K


def arc(a, b):
    """Shortest rotation that takes direction a to b."""
    a, b = np.broadcast_arrays(norm(np.asarray(a, float)), norm(np.asarray(b, float)))
    v = np.cross(a, b)
    c = (a * b).sum(-1)[..., None, None]
    K = np.zeros(a.shape + (3,))
    K[..., 0, 1], K[..., 0, 2], K[..., 1, 2] = -v[..., 2], v[..., 1], -v[..., 0]
    K = K - T(K)
    return np.eye(3) + K + K @ K / np.maximum(1 + c, 1e-6)


def nearest_rotation(M):
    u, _, v = np.linalg.svd(M)
    u = u.copy()
    u[..., 2] *= np.sign(np.linalg.det(u @ v))[..., None]
    return u @ v


def blend(a, b, w):
    """From rotation a (w = 0) to b (w = 1)."""
    w = np.asarray(w, float)[..., None, None]
    return nearest_rotation(a * (1 - w) + b * w)


def basis(x, y):
    """Frames with the first axis along x and the second close to y, as columns."""
    x = norm(np.asarray(x, float))
    y = norm(y - (y * x).sum(-1, keepdims=True) * x)
    return np.stack([x, y, np.cross(x, y)], -1)


def twist_angle(R, axis):
    """How far R turns about axis, -pi to pi."""
    v = np.stack([R[..., 2, 1] - R[..., 1, 2], R[..., 0, 2] - R[..., 2, 0], R[..., 1, 0] - R[..., 0, 1]], -1)
    return 2 * np.arctan2((v * axis).sum(-1), 1 + np.trace(R, axis1=-2, axis2=-1))


def yaw_of(R):
    """Heading of a rotation of something that faces -y at rest: 0 = -y, positive turns towards +x (the person's left)."""
    f = -R[..., 1]
    return np.arctan2(f[..., 0], -f[..., 1])


# ---------------------------------------------------------------- skeleton
class Skeleton:
    """Bones of one body (vertices of people.body.shape)."""

    def __init__(self, V):
        b = body.base()
        self.V, self.names, self.parent = V, b["names"], b["parent"]
        self.index = {n: i for i, n in enumerate(self.names)}
        self.child = [[j for j, p in enumerate(self.parent) if p == i] for i in range(len(self.names))]
        self.H, self.E = body.joints(V)
        self.offset = np.where((self.parent >= 0)[:, None], self.H - self.H[self.parent], 0)
        self.n = len(self.names)
        self.lines = {}  # direction of the limbs at rest
        for s in SIDES:
            up, fore, hand = ARM[s]
            self.lines[up] = norm(self[fore] - self[up])
            self.lines[fore] = norm(self[hand] - self[fore])
            self.lines[hand] = norm(self[f"middle_01_{s}"] - self[hand])
            thigh, calf, foot, ball = LEG[s]
            self.lines[thigh], self.lines[calf] = norm(self[calf] - self[thigh]), norm(self[foot] - self[calf])
        self.leg = np.linalg.norm(self["calf_l"] - self["thigh_l"]) + np.linalg.norm(self["foot_l"] - self["calf_l"])
        self.arm = np.linalg.norm(self["lowerarm_l"] - self["upperarm_l"]) + np.linalg.norm(self["hand_l"] - self["lowerarm_l"])
        self.palm = {s: self._palm(s) for s in SIDES}
        self.weights, self.twisted = self._twisting(b["W"])

    def __getitem__(self, name):
        return self.H[self.index[name]]

    def _palm(self, s):
        """Frame of a hand at rest: columns = towards the thumb side, towards the fingers, out of the palm."""
        thumb = norm(self[f"index_01_{s}"] - self[f"pinky_01_{s}"])
        fingers = norm(self[f"middle_01_{s}"] - self[f"hand_{s}"])
        x = norm(thumb - (thumb @ fingers) * fingers)
        out = np.cross(fingers, x) * (1 if s == "l" else -1)
        return np.stack([x, fingers, out], -1)

    @functools.cached_property
    def girth(self):
        """The trunk and the legs from the knees up at rest: (heights, half widths, middle in y, half depths)."""
        arms = [i for i, n in enumerate(self.names) if n.startswith(("clavicle", "upperarm", "lowerarm", "hand", *body.FINGERS))]
        own = body.base()["W"][: body.SKIN]
        q = self.V[: body.SKIN][own[:, arms].sum(1) < 0.2]
        z = np.arange(self["calf_l"][2], self["spine_03"][2], 0.02)
        rows = [q[np.abs(q[:, 2] - h) < 0.02] for h in z]
        lo, hi = (np.array([f(r[:, 1]) for r in rows]) for f in (np.min, np.max))
        return z, np.array([np.abs(r[:, 0]).max() for r in rows]), (lo + hi) / 2, (hi - lo) / 2

    def _twisting(self, W):
        """Weights with the forearms spread over TWIST bones more, and the upper arms and thighs over one more."""
        W = np.concatenate([W, np.zeros((len(W), 2 * TWIST + 4))], 1)
        extra = []
        at = self.n
        for s in SIDES:
            up, fore, hand = (self.index[b] for b in ARM[s])
            u = np.clip((self.V - self.H[fore]) @ (self.H[hand] - self.H[fore]) / ((self.H[hand] - self.H[fore]) ** 2).sum(), 0, 1)
            w = W[:, fore].copy()
            W[:, fore] = 0
            for k in range(TWIST):
                q = np.maximum(0, 1 - np.abs(u * TWIST - (k + 1)))
                W[:, at + k] += w * q
                w0 = np.maximum(0, 1 - u * TWIST) if k == 0 else 0
                W[:, fore] += w * w0
                extra.append((fore, hand, (k + 1) / TWIST))
            at += TWIST
            for limb, trunk, end in ((up, self.index[f"clavicle_{s}"], fore), (self.index[f"thigh_{s}"], 0, self.index[f"calf_{s}"])):
                d = self.H[end] - self.H[limb]
                u = np.clip((self.V - self.H[limb]) @ d / (d @ d) / 0.55, 0, 1)
                W[:, at] = W[:, limb] * (1 - u)
                W[:, limb] *= u
                extra.append((limb, trunk, None))
                at += 1
        return W, extra

    def fk(self, root, R):
        """Positions (..., bones, 3) from the pelvis position (..., 3) and the rotations (..., bones, 3, 3)."""
        P = np.zeros(R.shape[:-2] + (3,))
        P[..., 0, :] = root
        for i, p in enumerate(self.parent):
            if p >= 0:
                P[..., i, :] = P[..., p, :] + mv(R[..., p, :, :], self.offset[i])
        return P

    def transforms(self, P, R):
        """Affine maps (A, t) of all bones and twist bones for a pose with positions P: point x goes to A x + t."""
        A = [R]
        t = [P - mv(R, self.H)]
        for bone, other, part in self.twisted:
            axis = self.lines[self.names[bone]]
            if part is not None:  # forearm: takes a share of the turn of the hand
                a = twist_angle(T(R[..., bone, :, :]) @ R[..., other, :, :], axis) * part
            else:  # upper arm and thigh: the skin at the joint stays with the trunk
                a = -np.clip(twist_angle(T(R[..., other, :, :]) @ R[..., bone, :, :], axis), -1.9, 1.9) * 0.85
            M = R[..., bone, :, :] @ turn(axis, a)
            A.append(M[..., None, :, :])
            t.append((P[..., bone, :] - mv(M, self.H[bone]))[..., None, :])
        return np.concatenate(A, -3), np.concatenate(t, -2)


@njit(parallel=True, fastmath=True, cache=True)
def _skin(V, idx, wt, A, t, out):
    for i in prange(len(V)):
        x = y = z = 0.0
        for k in range(idx.shape[1]):
            w = wt[i, k]
            if w == 0:
                continue
            b = idx[i, k]
            x += w * (A[b, 0, 0] * V[i, 0] + A[b, 0, 1] * V[i, 1] + A[b, 0, 2] * V[i, 2] + t[b, 0])
            y += w * (A[b, 1, 0] * V[i, 0] + A[b, 1, 1] * V[i, 1] + A[b, 1, 2] * V[i, 2] + t[b, 1])
            z += w * (A[b, 2, 0] * V[i, 0] + A[b, 2, 1] * V[i, 1] + A[b, 2, 2] * V[i, 2] + t[b, 2])
        out[i, 0], out[i, 1], out[i, 2] = x, y, z


class Skin:
    """Points that follow the bones: rest positions and weights (n, bones and twist bones)."""

    def __init__(self, V, W, k=6):
        self.V = np.asarray(V, float)
        self.idx, self.wt = body.strongest(W, k)

    def at(self, A, t, V=None):
        out = np.empty_like(self.V)
        _skin(self.V if V is None else np.asarray(V, float), self.idx, self.wt, np.ascontiguousarray(A), np.ascontiguousarray(t), out)
        return out


# ---------------------------------------------------------------- hands
# bend in degrees of the three joints of thumb, index, middle, ring, little finger; then how far the fingers spread
HANDS = {
    "rest": ((8, 10, 12), (18, 22, 12), (22, 26, 14), (26, 28, 16), (28, 28, 16), 0.0),
    "open": ((-8, 0, 0), (2, 4, 2), (0, 4, 2), (2, 5, 3), (4, 6, 4), 1.0),
    "flat": ((6, 4, 2), (3, 4, 2), (3, 4, 2), (3, 4, 2), (4, 5, 2), -0.2),
    "fist": ((30, 42, 45), (78, 96, 60), (82, 98, 62), (84, 98, 62), (84, 95, 60), -0.4),
    "point": ((26, 40, 40), (4, 5, 3), (74, 96, 58), (80, 96, 60), (80, 94, 60), -0.2),
    "grip": ((26, 26, 22), (52, 58, 34), (56, 62, 36), (58, 64, 38), (60, 62, 36), -0.1),
    "pinch": ((24, 24, 26), (46, 44, 24), (40, 40, 22), (28, 30, 18), (22, 26, 16), 0.2),
    "explain": ((2, 6, 6), (22, 24, 12), (16, 18, 10), (14, 18, 10), (12, 16, 10), 0.6),
    "claw": ((4, 24, 30), (12, 52, 36), (12, 54, 38), (14, 54, 38), (16, 50, 36), 0.9),
    "thumb-up": ((-18, -4, -10), (76, 94, 60), (80, 96, 60), (82, 96, 60), (82, 94, 60), -0.3),
    "count-two": ((28, 40, 40), (3, 5, 3), (3, 5, 3), (78, 96, 60), (78, 94, 60), 0.9),
}


def hand_curves(sk, side, bends):
    """Turns of the 15 finger bones relative to the hand, in rest space: {bone name: (n, 3, 3)}. bends (n, 16): as a row of HANDS, flat."""
    bends = np.asarray(bends, float)
    palm = sk.palm[side]
    s = 1 if side == "l" else -1
    out = {}
    for i, (finger, fan) in enumerate(zip(body.FINGERS, (0, 9, 2, -5, -12))):
        J = [sk[f"{finger}_0{k}_{side}"] for k in (1, 2, 3)]
        line = norm(J[2] - J[0])
        if finger == "thumb":
            axis = norm(np.cross(line, palm[:, 2] * 0.45 - palm[:, 0]))
            R = np.tile(np.eye(3), (len(bends), 1, 1))
        else:
            axis = norm(np.cross(line, palm[:, 2]))
            R = turn(palm[:, 2], s * np.radians(fan * bends[:, 15]))
        for k in range(3):
            R = R @ turn(axis, np.radians(bends[:, 3 * i + k]))
            out[f"{finger}_0{k + 1}_{side}"] = R
    return out


def hand_rotations(sk, side, shape):
    """The same for one shape of HANDS."""
    q = HANDS[shape] if isinstance(shape, str) else shape
    return {k: R[0] for k, R in hand_curves(sk, side, np.r_[np.ravel(q[:5]), q[5]][None]).items()}
