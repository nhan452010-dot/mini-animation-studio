"""Arms that would go through the trunk. The lift from one camera guesses how far in front of the body an elbow is, and in the source
framing nobody sees when it is wrong. This tool measures it against the skin and finds, for both people over the whole film, how far each
elbow has to swing round the line from shoulder to wrist, and how far the wrists have to come forward, so that both arms stay outside.

    python arms.py            writes arms.npz, which short.py applies (about 4 minutes)
    python arms.py --check    prints what is left

The place in the picture counts most: an elbow moves towards the camera rather than sideways."""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "../../styles/realistic/blender"), HERE]
import moves
import numpy as np
from realkit.people import body, cast, motion, rig
from realkit.people.rig import ARM, mv, turn
from scipy.ndimage import gaussian_filter1d as gauss
from scipy.spatial import cKDTree

FILE = f"{HERE}/arms.npz"
FPS = 30
ANGLES = np.radians(np.arange(-120, 121, 8.0))
AHEAD = np.array([0.0, 0.03, 0.06, 0.09, 0.12])  # metres
UPPER, FORE = np.linspace(0.6, 1.0, 5), np.linspace(0.12, 1.0, 9)  # where along the bones it is measured
NEED = np.r_[0.040, 0.043, 0.047, 0.052, 0.058, np.full(5, 0.062), 0.055, 0.045, 0.035, 0.030]  # from the axis of the arm to the skin
ENOUGH = 0.03  # an arm that keeps this distance through a whole shot stays as it is: every change lets the clothes fall another way
CLOSE = np.r_[np.ones(5), np.linspace(1.0, 0.4, 9)]  # a share of it, where the hand lies on the body


class Trunk:
    """The skin of a body without its arms, at one step of a motion."""

    def __init__(self, sk):
        F = body.base()["F"]["body"]
        F = F[(F < body.SKIN).all(1)]
        W = sk.weights[: body.SKIN]
        W = np.asarray(W.todense()) if hasattr(W, "todense") else np.asarray(W)
        mine = W[:, [i for n, i in sk.index.items() if n.startswith(("spine", "pelvis", "neck"))]].sum(1) > 0.75
        self.sk, self.skin = sk, rig.Skin(sk.V[: body.SKIN], sk.weights[: body.SKIN])
        self.F, self.on = F[mine[F].all(1)], np.flatnonzero(mine)

    def at(self, m, k):
        A, s = self.sk.transforms(m.P[k], m.R[k])
        V = self.skin.at(A, s)
        n, F = np.zeros_like(V), self.F
        c = np.cross(V[F[:, 2]] - V[F[:, 0]], V[F[:, 3]] - V[F[:, 1]])
        for j in range(4):
            np.add.at(n, F[:, j], c)
        self.V, self.n = V[self.on], n[self.on] / (np.linalg.norm(n[self.on], axis=1, keepdims=True) + 1e-9)
        self.tree = cKDTree(self.V)
        return self

    def outside(self, x):
        """Distance of points from the skin, negative inside."""
        d, i = self.tree.query(x, k=5)
        side = ((x[..., None, :] - self.V[i]) * self.n[i]).sum(-1).mean(-1)
        return np.sign(side) * d[..., 0]


def points(a, b, c):
    """Places along upper arm and forearm, from shoulder, elbow and wrist."""
    a, b, c = (q[..., None, :] for q in np.broadcast_arrays(a, b, c))
    return np.concatenate([a + (b - a) * UPPER[:, None], b + (c - b) * FORE[:, None]], -2)


def joints(m, s):
    P = m.P
    return [P[:, m.sk.index[b]] for b in ARM[s]]


def elbow(a, c, l1, l2, side):
    """Place of the elbow for a wrist at c that bends towards `side`."""
    v = c - a
    D = np.linalg.norm(v, axis=-1, keepdims=True)
    n = v / D
    reach = np.minimum(D, (l1 + l2) * 0.998)
    side = side - (side * n).sum(-1, keepdims=True) * n
    side = side / np.linalg.norm(side, axis=-1, keepdims=True)
    x = (l1**2 + reach**2 - l2**2) / (2 * reach)
    return a + n * x + side * np.sqrt(np.maximum(l1**2 - x**2, 0))


def both_hands(who, t):
    """Whether the hands hold each other or one microphone at second t, and so move together."""
    return any(a - 0.3 <= t <= b + 0.3 and what == "second" for _, a, b, what in moves.TOUCH[who])


def resting(who, s, t):
    """Whether hand s lies on his own belly or chest at second t: there the forearm ends at the shirt, and the hand stays where it is."""
    return any(q == s and a <= t <= b and what in ("belly", "chest") for q, a, b, what in moves.TOUCH[who])


def solve(m, who, cuts):
    """Swing and advance of both arms at 30 steps a second."""
    trunk = Trunk(m.sk)
    T = np.arange(0, m.t[-1] - motion.LEAD, 1 / FPS)
    K = np.round((T + motion.LEAD) * motion.HZ).astype(int)
    J = {s: joints(m, s) for s in "lr"}
    chest = m.bone("spine_03")
    A, H = np.meshgrid(ANGLES, AHEAD, indexing="ij")
    A, H = A.ravel(), H.ravel()
    cost, room = ({s: np.zeros((len(T), n)) for s in "lr"} for n in (len(A), 1))
    ahead = norm_(-chest[:, :, 1] * [1, 1, 0] + [0, -0.6, 0])  # out of the breast, and to the camera
    for i, k in enumerate(K):
        trunk.at(m, k)
        for s in "lr":
            a, b, c = (q[k] for q in J[s])
            l1, l2 = np.linalg.norm(b - a), np.linalg.norm(c - b)
            n = (c - a) / np.linalg.norm(c - a)
            wrist = c + ahead[k] * H[:, None]
            bend = mv(turn(n, A), b - a)
            e = elbow(a, wrist, l1, l2, bend)
            rests = resting(who, s, T[i])
            room[s][i] = trunk.outside(points(a, b, c)).min()
            lack = np.maximum(NEED * (CLOSE if rests else 1) - trunk.outside(points(a, e, wrist)), 0)
            move = (e - b) * [1.0, 0.45, 1.0]
            at_mouth = any(p - 0.3 <= T[i] <= q + 0.3 for p, q in moves.MOUTH[who]) and moves.holds(m, who, s)[k] > 0.5
            cost[s][i] = (lack**2).sum(1) * 260 + (move**2).sum(1) + H**2 * (400 if at_mouth else 25 if rests else 2.5)
    out = {s: np.zeros((len(T), 2)) for s in "lr"}
    turn_, step = (A[:, None] - A[None]) ** 2, (H[:, None] - H[None]) ** 2
    slow = turn_ * 0.10 + step * 25.0
    for a, b in zip(cuts, cuts[1:]):
        q = np.flatnonzero((T >= a - 1e-6) & (T < b - 1e-6))
        for s in "lr":
            best, back = cost[s][q[0]].copy(), []
            for i in q[1:]:
                x = best[:, None] + slow
                back.append(x.argmin(0))
                best = x.min(0) + cost[s][i]
            path = [int(best.argmin())]
            for y in back[::-1]:
                path.append(int(y[path[-1]]))
            path = np.array(path[::-1])
            if room[s][q].min() < ENOUGH:
                for c, v in enumerate((A[path], H[path])):
                    out[s][q, c] = gauss(v, 2.5, mode="nearest")
        hold = np.array([both_hands(who, t) for t in T[q]])
        if hold.any():  # one microphone: the same way forward for both
            w = np.maximum(out["l"][q, 1], out["r"][q, 1])
            on = gauss(hold.astype(float), 3, mode="nearest")
            for s in "lr":
                out[s][q, 1] += (w - out[s][q, 1]) * on
    return T, out


def norm_(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def clear(m, who, cuts):
    """Apply arms.npz to a motion."""
    d = np.load(FILE)
    T = d["t"]
    part = lambda t: np.searchsorted(np.asarray(cuts[1:-1]) - 1e-6, t, side="right")
    ahead = norm_(-m.bone("spine_03")[:, :, 1] * [1, 1, 0] + [0, -0.6, 0])
    for s in "lr":
        x = np.zeros((len(m.t), 2))
        for p in range(len(cuts) - 1):  # no smoothing over a cut
            q, i = part(m.t) == p, part(T) == p
            for c in (0, 1):
                x[q, c] = np.interp(m.t[q], T[i], d[f"{who}{s}"][i, c])
        a, _, c = joints(m, s)
        hand = m.bone(f"hand_{s}").copy()
        fingers = {b: m.R[:, b].copy() for b in below(m.sk, m.sk.index[f"hand_{s}"])}
        target = c + ahead * x[:, 1:]
        m.rot(ARM[s][0], turn(norm_(c - a), x[:, 0]))
        m.ik(ARM[s], target)
        m._supinate(s, hand)
        for b, R in fingers.items():
            m.R[:, b] = R
    return m


def below(sk, i):
    out, todo = [], [i]
    while todo:
        k = todo.pop()
        out.append(k)
        todo += sk.child[k]
    return out


def left(m, who, step=0.2):
    """Worst lack of room in centimetres of both arms, every `step` seconds."""
    trunk, J = Trunk(m.sk), {s: joints(m, s) for s in "lr"}
    T = np.arange(0, m.t[-1] - motion.LEAD, step)
    out = []
    for t in T:
        k = int(round((t + motion.LEAD) * motion.HZ))
        trunk.at(m, k)
        out.append([(trunk.outside(points(*(q[k] for q in J[s])))).min() * 100 for s in "lr"])
    return T, np.array(out)


def main():
    import short

    ms = [m for m in short.performances([rig.Skeleton(body.shape(**cast.CAST[n]["build"])) for n in ("chu-ba", "tam")], arms_=False)]
    cuts = [q[0] for q in short.SHOTS] + [short.SECONDS + 1]
    if "--check" not in sys.argv:
        d = {}
        for who, m in enumerate(ms):
            T, x = solve(m, who, cuts)
            d.update({"t": T, **{f"{who}{s}": v.astype(np.float32) for s, v in x.items()}})
        np.savez_compressed(FILE, **d)
    for who, m in enumerate(ms):
        T, a = left(m, who)
        clear(m, who, cuts)
        _, b = left(m, who)
        for i, s in enumerate("lr"):
            print(f"{('chu-ba', 'tam')[who]} {s}: smallest distance from axis to skin, cm, before | after")
            for k in range(0, len(T), 15):
                print(f"  {T[k]:5.1f} ", "  ".join(f"{x:3.0f}|{y:<3.0f}" for x, y in zip(a[k : k + 15, i], b[k : k + 15, i])))


if __name__ == "__main__":
    main()
