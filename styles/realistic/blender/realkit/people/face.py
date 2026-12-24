"""Face shapes. A face is described by measurements ("nose bridge 1.5 lower than average"), not by the anonymous shapes of the scans.

Every measurement is a linear function of the vertices, so the most ordinary head that has the wanted measurements can be computed
directly: the shortest vector of identity weights that reaches them. A seed adds the small differences between two people who have the
same measurements. The unit of a measurement is its standard deviation among the scanned people."""

import functools
import numpy as np
from . import data

# the usual 68 landmarks as vertex numbers of the ICT head: right jaw, chin, left jaw, brows, nose, eyes, mouth
LM = np.array(
    [1225, 1888, 1052, 367, 1719, 1722, 2199, 1447, 966, 3661, 4390, 3927, 3924, 2608, 3272, 4088, 3443, 268, 493, 1914, 2044, 1401]
    + [3615, 4240, 4114, 2734, 2509, 978, 4527, 4942, 4857, 1140, 2075, 1147, 4269, 3360, 1507, 1542, 1537, 1528, 1518, 1511, 3742]
    + [3751, 3756, 3721, 3725, 3732, 5708, 5695, 2081, 0, 4275, 6200, 6213, 6346, 6461, 5518, 5957, 5841, 5702, 5711, 5533, 6216]
    + [6207, 6470, 5517, 5966]
)
X, Y, Z = np.eye(3)


def _measures():
    """name -> list of (landmark, direction): the measurement is the sum of the landmark positions along these directions."""
    d = lambda a, b, axis: [(a, axis), (b, -axis)]
    both = lambda right, left, axis: [(right, axis / 2), (left, axis / 2)]
    level = lambda points, axis: [(p, axis / len(points)) for p in points]
    corners = level([36, 39, 42, 45], Y)
    return {
        "face_width": d(15, 1, X),
        "jaw_width": d(12, 4, X),
        "chin_width": d(10, 6, X),
        "face_length": d(27, 8, Z),
        "chin_length": d(57, 8, Z),
        "chin_forward": [(8, -Y), *level([33], Y)],
        "nose_bridge": [(27, -Y / 2), (28, -Y / 2), *corners],
        "nose_length": d(27, 33, Z),
        "nose_forward": [(30, -Y), *level([31, 35], Y)],
        "nose_tip_up": d(30, 33, Z),
        "nose_width": d(35, 31, X),
        "eye_width": both(39, 45, X) + both(36, 42, -X),
        "eye_open": [*level([37, 38, 43, 44], Z), *level([40, 41, 46, 47], -Z)],
        "eye_slant": [*both(36, 45, Z), *both(39, 42, -Z)],
        "eye_distance": d(42, 39, X),
        "eyes_forward": [*level([36, 39, 42, 45], -Y), (0, Y / 2), (16, Y / 2)],
        "brow_height": [*level([19, 24], Z), *level([37, 38, 43, 44], -Z)],
        "mouth_width": d(54, 48, X),
        "lip_upper": d(51, 62, Z),
        "lip_lower": d(66, 57, Z),
        "lips_forward": [(51, -Y / 2), (57, -Y / 2), (33, Y / 2), (8, Y / 2)],
        "mouth_corners": [*both(48, 54, Z), (62, -Z / 2), (66, -Z / 2)],
        "cheeks_forward": [*level([2, 14], -Y), (33, Y)],
    }


@functools.lru_cache(None)
def _rows():
    """Names of the measurements and their sensitivity to the 100 identity weights, one normalized row each."""
    I = data.head()["identity"][:, LM].astype(float)
    M = _measures()
    R = np.array([sum(I[:, p] @ np.asarray(axis, float) for p, axis in terms) for terms in M.values()])
    return list(M), R / np.linalg.norm(R, axis=1, keepdims=True)


def identity(seed=0, variety=0.5, **wanted):
    """Identity weights (100,) of a person with the wanted measurements, for example identity(3, nose_bridge=-1.5, face_width=1).
    variety: size of the personal differences that the measurements leave open; measurements that are not named may drift with it."""
    names, R = _rows()
    unknown = set(wanted) - set(names)
    if unknown:
        raise ValueError(f"unknown measurements {sorted(unknown)}; there are: {', '.join(names)}")
    C = R[[names.index(k) for k in wanted]].reshape(-1, R.shape[1])
    own = np.random.default_rng(seed).normal(0, variety, R.shape[1])
    if not len(C):
        return own
    inverse = np.linalg.pinv(C, rcond=0.05)
    return own + inverse @ (np.array(list(wanted.values()), float) - C @ own)


def shape(weights, symmetric=0.0):
    """Vertices (n, 3) of a neutral head from identity weights."""
    H = data.head()
    return H["V"] + np.tensordot(np.asarray(weights, np.float32), H["identity"], 1)


def caricature(V, amount=1.0):
    """The same person drawn a little larger than life: bigger eyes, broader mouth and nose, a rounder skull above a smaller chin."""
    rest = data.head()["V"]
    out = V.copy()

    def swell(centre, radius, scale, x=1.0, z=1.0):
        d = (rest - centre) / np.asarray(radius, float)
        w = np.exp(-((d**2).sum(1) ** 1.5))[:, None] * amount
        out[:] += (V - centre) * w * (np.array([scale * x, scale * 0.6, scale * z]))

    for side in (-1, 1):
        swell(np.array([0.031 * side, -0.090, 0.0345]), (0.024, 0.045, 0.020), 0.17)
    swell(np.array([0, -0.105, 0.002]), (0.024, 0.040, 0.020), 0.16)
    swell(np.array([0, -0.100, -0.034]), (0.036, 0.040, 0.020), 0.16, x=1.2)
    top = np.clip((rest[:, 2:3] + 0.03) / 0.12, -1, 1) * (rest[:, 2:3] > -0.11)
    out[:, :1] *= 1 + 0.05 * amount * top
    return out
