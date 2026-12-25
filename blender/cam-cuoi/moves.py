"""The duet of the source clip on our own people: joints tracked in every picture (track.npz) turned into a Motion and a Face.

m = perform(person.sk, 0)      # 0 the dancer, 1 the one who laughs
f = face(m, 0, partner)        # partner: the Motion of the other one, to look at
Seconds are those of the clip, 0 to 23. holds(m, who, "l") says when the left hand holds the microphone."""

import os
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d as gauss, maximum_filter1d
from realkit.geo import norm, smooth
from realkit.people import motion, rig
from realkit.people.acting import Face
from realkit.people.rig import ARM, LEG, T, Z, arc, basis, blend, mv, nearest_rotation, turn

HERE = os.path.dirname(os.path.abspath(__file__))
FPS, SECONDS = 30, 23.0
CUTS = (0, 22, 208, 492, 692)  # pictures at which the camera changes
FULL = (6.93, 16.4)  # seconds in which the feet can be seen
LSH, RSH, LEL, REL, LWR, RWR, LHI, RHI, LKN, RKN, LAN, RAN = range(12)


def table(rows, t):
    """Keys (second, values...) as smooth curves."""
    k = np.array(rows, float)
    x = np.stack([np.interp(t, k[:, 0], k[:, c]) for c in range(1, k.shape[1])], -1)
    return gauss(x, 7, axis=0)


# ---------------------------------------------------------------- the microphone
# (second, hand, at the mouth or free); direction from the tail to the head of the microphone; distance from the lips
HOLD = {
    0: [(-1, 17.12, "l"), (17.12, 19.0, "r"), (19.0, 99, "l")],
    1: [(-1, 99, "r")],
}
MOUTH = {0: [(-1, 12.05)], 1: [(13.85, 15.45), (18.68, 99)]}  # seconds with the microphone at the mouth
GAP = {
    0: [(0, 0.022), (3.9, 0.022), (4.35, 0.045), (4.9, 0.05), (5.5, 0.035), (7, 0.035), (9, 0.022), (23, 0.022)],
    1: [(13, 0.022), (20.8, 0.022), (21.9, 0.03), (22.3, 0.055), (22.7, 0.06), (22.9, 0.05), (23, 0.05)],
}
AXIS = {
    0: [(0, 0.0, 0.65, 0.76), (2.6, -0.05, 0.65, 0.75), (3.05, -0.2, 0.65, 0.73), (3.3, -0.4, 0.62, 0.66), (3.75, -0.55, 0.55, 0.62), (4.4, -0.75, 0.35, 0.55),
        (5.15, -0.65, 0.3, 0.70), (5.6, -0.75, 0.2, 0.62), (6.3, -0.6, 0.35, 0.72), (6.9, -0.65, 0.35, 0.65), (8.6, -0.62, 0.42, 0.66), (8.9, -0.45, 0.6, 0.65),
        (9.3, -0.3, 0.75, 0.58), (10, -0.12, 0.85, 0.5), (11.9, 0.05, 0.85, 0.5), (12.3, 0.0, 0.0, 1), (12.8, -0.5, -0.5, 0.6), (13.1, 0.1, -0.2, 1),
        (14.6, 0.05, -0.2, 1), (15, -0.2, -0.25, 0.95), (16.4, -0.05, -0.25, 1), (16.9, -0.2, -0.2, 0.95), (17.5, 0.0, -0.2, 1), (18.9, 0.05, -0.2, 1),
        (19.15, 0.5, -0.2, 0.7), (19.5, 0.65, -0.1, 0.75), (20.2, 0.6, -0.1, 0.8), (20.6, 0.1, -0.1, 1), (20.95, -0.15, -0.3, 0.9), (21.5, 0.0, -0.2, 1), (21.9, 0.25, -0.2, 0.95), (23, 0.15, -0.2, 0.97)],
    1: [(0, 0.0, -0.2, 1), (2.6, -0.2, -0.2, 0.95), (4.8, -0.3, -0.15, 0.95), (6.8, -0.25, -0.2, 0.95), (9, -0.12, -0.25, 0.97), (10.9, 0, -0.2, 1),
        (13.5, 0, -0.2, 1), (13.8, -0.05, 0.4, 0.9), (14.4, -0.08, 0.8, 0.55), (15.4, 0.1, 0.7, 0.65), (15.65, 0.6, -0.1, 0.7), (16.6, 0.6, -0.2, 0.75), (16.95, 0.5, -0.4, 0.75),
        (17.2, 0.1, -0.9, 0.0), (17.9, 0.1, -0.95, -0.25), (18.15, 0.1, -0.7, 0.5), (18.4, 0.3, -0.1, 0.9), (18.7, 0.5, 0.75, 0.36), (19.3, 0.48, 0.8, 0.27), (20.3, 0.48, 0.8, 0.27),
        (20.6, 0.4, 0.83, 0.3), (21.4, 0.2, 0.92, 0.25), (22, 0.35, 0.88, 0.22), (22.3, 0.6, 0.78, 0.0), (22.65, 0.62, 0.77, -0.05), (22.9, 0.5, 0.82, 0.12), (23, 0.5, 0.82, 0.12)],
}
GRASP = 0.105  # from the head of the microphone to the middle of the hand

# ---------------------------------------------------------------- hands that touch: (first, last second, what)
TOUCH = {
    0: [("l", 17.33, 17.44, "wipe"), ("r", -1, 0.22, "second")],
    1: [("l", -1, 10.75, "second"), ("l", 11.25, 15.05, "belly"), ("l", 15.6, 18.45, "cover"), ("l", 18.8, 20.35, "chest"), ("l", 21.0, 99, "belly")],
}
# steady hands where the tracked frame is missing: (second, side, shape)
SHAPES = {
    0: [("r", 1.0, 3.75, "open"), ("r", 5.45, 6.1, "explain"), ("r", 8.95, 11.85, "open"), ("r", 20.35, 20.8, "open"), ("r", 12.1, 16.6, "fist"), ("l", 17.5, 18.75, "explain"), ("r", 19.1, 20.0, "explain"), ("r", 20.9, 21.7, "rest"), ("r", 21.8, 99, "explain")],
    1: [],
}

MISREAD = {0: [("r", 21.55, 22.1)], 1: []}  # (hand, first, last second) the tracker took the back of a small hand for its palm
# which leg of the dancer is in front while they are crossed (-1 the left one), as the shoes show it: (first, last second, sign)
CROSSED = [(6.6, 7.55, -1), (8.85, 12.75, 1)]
PRESSED = {0: [("l", 6.93, 7.62)], 1: []}  # foot, first and last second
NOD = {0: [], 1: [(8.9, 13.6, 17), (14.0, 15.3, 14)]}  # (first, last second, degrees) the head hangs lower than tracked


def track():
    return np.load(f"{HERE}/track.npz")


def _clean(D, ok):
    """Rotations that are only known at some steps, as a smooth curve."""
    n = len(D)
    w = np.where(ok, 1.0, 0.0)
    known = np.flatnonzero(ok)
    near = known[np.argmin(np.abs(np.arange(n)[:, None] - known[None]), 1)]
    x = D[near] * np.where(ok, 1.0, 0.02)[:, None, None]
    k = np.where(ok, 1.0, 0.02)
    return nearest_rotation(gauss(x, 1.6, axis=0) / gauss(k, 1.6)[:, None, None]), gauss(w, 2.5)


def perform(sk, who, at=(0.0, 0.0), yaw=0.0, floor=0.0, seconds=SECONDS):
    """Motion of this skeleton for the whole clip. at: where the stage point between the two people is; yaw: turn of the stage in degrees.
    seconds: after the end of the source the last pose stays."""
    d = track()
    get = lambda k: np.asarray(d[f"{k}{who}"], float)
    t = motion.clock(seconds)
    n = len(t)
    src = np.arange(692) / FPS
    q = np.clip(t, 0, src[-1])
    up = lambda x: CubicSpline(src, x, axis=0)(q)
    turnup = lambda R: nearest_rotation(CubicSpline(src, R, axis=0)(q))
    X = get("X")
    # both people keep their place on the stage over a cut
    both = [np.asarray(d[f"X{k}"], float) for k in (0, 1)]
    k = sk.leg / (0.39 + 0.38)
    for c in CUTS[1:-1]:
        for b in both:
            b[c:, :, 0] -= (b[c, 6:8] - b[c - 1, 6:8]).mean(0)[0]
            b[c:, :, 2] -= (b[c, 6:8] - b[c - 1, 6:8]).mean(0)[2]
    # the lift puts the two a little too far apart: bring them to the distance in the picture, while their feet are not in it
    i = np.arange(692)
    gap = both[1][CUTS[3], 6:8, 0].mean() - both[0][CUTS[3], 6:8, 0].mean()
    closer = np.interp(i, (0, 190, 207, 493, 510), (0.23, 0.23, 0.365, 0.365, gap - 0.93))
    for b, x in zip(both, (0.5, -0.5)):
        b[:, :, 0] += x * gauss(closer, 2)[:, None]
    middle = np.mean([b[:, 6:8, 0].mean() for b in both])
    X = up(both[who])
    face_way = get("head").copy()
    if who == 0:  # seen from the side the tracker turns this head too far
        over = np.maximum(np.abs(face_way[:, 0]) - 45, 0)
        face_way[:, 0] -= np.sign(face_way[:, 0]) * 0.4 * over
    for a, b, down in NOD[who]:
        face_way[:, 1] -= down * smooth(a - 0.3, a, src) * (1 - smooth(b, b + 0.3, src))
    if who == 0:  # the lift cannot tell which shin is in front, and would push one through the other
        for a, b, sign in CROSSED:
            _apart(X, sign, smooth(a - 0.25, a, t) * (1 - smooth(b, b + 0.25, t)))
    head, ears, foot = up(face_way), up(get("ears")), norm(up(get("foot")))
    hands, trust = {}, {}
    for i, s in enumerate("lr"):
        ok = get("hand_ok")[:, i] > 0.6
        for side, a, b in MISREAD[who]:
            ok &= ~((side == s) & (src >= a) & (src <= b))
        R, w = _clean(get("hand")[:, i] @ sk.palm[s].T, ok) if ok.sum() > 5 else (np.tile(np.eye(3), (692, 1, 1)), np.zeros(692))
        hands[s], trust[s] = turnup(R), np.clip(np.interp(q, src, w) * 1.6 - 0.3, 0, 1)

    R = np.tile(np.eye(3), (n, sk.n, 1, 1))
    I = sk.index
    # trunk
    rx = norm(sk["upperarm_l"] - sk["upperarm_r"])
    ru = norm((sk["upperarm_l"] + sk["upperarm_r"] - sk["thigh_l"] - sk["thigh_r"]) / 2)
    trunk = norm(X[:, [LSH, RSH]].mean(1) - X[:, [LHI, RHI]].mean(1))
    low = norm(0.6 * Z + 0.4 * trunk)
    high = norm(trunk + 0.3 * (trunk - low))
    frame = lambda x, u: basis(u, x)
    pelvis = frame(X[:, LHI] - X[:, RHI], low) @ frame(np.array([1.0, 0, 0]), ru).T
    chest = frame(X[:, LSH] - X[:, RSH], high) @ frame(rx, ru).T
    y, p, r = np.radians(head).T
    skull = turn(Z, y) @ turn(np.array([1.0, 0, 0]), -p) @ turn(np.array([0, 1.0, 0]), -r)
    full = np.ones(n)
    for b, a in (("pelvis", 0.0), ("spine_01", 0.33), ("spine_02", 0.66), ("spine_03", 1.0)):
        R[:, I[b]] = blend(pelvis, chest, full * a)
    for s in "lr":
        R[:, I[f"clavicle_{s}"]] = chest
    # the head sits where it sits in the picture: the neck leans
    stem = norm(sk["head"] - sk["neck_01"])
    lean = norm(ears * [1, 0, 1] + mv(chest, np.array([0, -0.035, 0])) * [0, 1, 0])
    R[:, I["neck_01"]] = blend(arc(mv(blend(chest, skull, full * 0.4), stem), norm(lean + 0.6 * mv(chest, stem))) @ blend(chest, skull, full * 0.4), chest, full * 0.25)
    R[:, I["head"]] = skull
    # arms
    for s, x, (a, b, c) in (("l", 1, (LSH, LEL, LWR)), ("r", -1, (RSH, REL, RWR))):
        upper, fore, hand = ARM[s]
        lu, lf = sk.lines[upper], sk.lines[fore]
        hinge = norm(np.cross(lu, lf))
        du, df = norm(X[:, b] - X[:, a]), norm(X[:, c] - X[:, b])
        # raised arms lift the shoulder
        rise = np.clip(du[:, 2] + 0.15, 0, 1) * 0.30
        R[:, I[f"clavicle_{s}"]] = turn(mv(chest, np.array([0, -1.0, 0])), -x * rise) @ chest
        soft = mv(arc(mv(chest, lu), du) @ chest, hinge)
        h = np.cross(du, df) + 0.22 * soft
        h = norm(gauss(h, 5, axis=0))
        R[:, I[upper]] = basis(du, h) @ basis(lu, hinge).T
        R[:, I[fore]] = basis(df, h) @ basis(lf, hinge).T
        align = arc(sk.lines[hand], lf)
        R[:, I[hand]] = blend(R[:, I[fore]] @ align, hands[s], trust[s])
    # legs
    seen = smooth(FULL[0] - 0.03, FULL[0] + 0.005, t) * (1 - smooth(FULL[1] + 0.05, FULL[1] + 0.6, t))
    for s, (a, b, c) in (("l", (LHI, LKN, LAN)), ("r", (RHI, RKN, RAN))):
        thigh, calf, ft, ball = LEG[s]
        dt, dc = norm(X[:, b] - X[:, a]), norm(X[:, c] - X[:, b])
        side = norm(gauss(np.cross(dt, dc) + 0.25 * mv(pelvis, np.array([1.0, 0, 0])), 5, axis=0))
        R[:, I[thigh]] = basis(dt, side) @ basis(sk.lines[thigh], np.array([1.0, 0, 0])).T
        R[:, I[calf]] = basis(dc, side) @ basis(sk.lines[calf], np.array([1.0, 0, 0])).T
        f = norm(gauss(foot[:, 0 if s == "l" else 1], 4, axis=0))
        z = norm(Z - (f @ Z)[:, None] * f)
        R[:, I[ft]] = R[:, I[ball]] = np.stack([np.cross(-f, z), -f, z], -1)
    Y = turn(Z, np.radians(yaw))
    hip = (X[:, [LHI, RHI]].mean(1) - [middle, 0, 0]) * [k, 0, 0]
    root = hip - mv(R[:, 0], 0.5 * (sk["thigh_l"] + sk["thigh_r"]) - sk["pelvis"])
    low = np.min([sk.fk(root, R)[:, I[f"foot_{s}"], 2] - sk["foot_l"][2] for s in "lr"], 0)
    drop = X[:, [LHI, RHI]].mean(1)[:, 2]
    stand = sk["pelvis"][2] - 0.018
    height = root[:, 2] - gauss(low, 6)
    first = int(np.searchsorted(t, FULL[0] + 0.03))
    ready = smooth(FULL[0] - 1.0, FULL[0] - 0.1, t) * (t < 12)  # out of sight they get into the pose of the next shot
    root[:, 2] = (stand + (height[first] - stand) * ready) * (1 - seen) + height * seen
    m = motion.Motion(sk, t, root, R, 0.0)
    _stance(m, seen, who, X, pelvis)
    m.plant(speed=0.25)
    _settle(m, who, seen)
    m.seen, m.trust, m.seen_hands = seen, trust, {s: Y @ hands[s] for s in "lr"}
    for b in ("root",):
        m.root = mv(Y, m.root) + [at[0], at[1], 0]
    m.R = Y @ m.R
    m.floor = motion.surface(floor)
    m.root[:, 2] += float(m.floor(np.array(at[0]), np.array(at[1])))
    _touch(m, who, Y)
    _calm(m)
    _fingers(m, who, get, q, src, trust)
    return m


def _settle(m, who, seen):
    """A shoe a few centimetres above the stage stands on it. PRESSED: the lift has the leg in front too high, the picture shows its sole down."""
    sk, t = m.sk, m.t
    for s in "lr":
        foot, ball = (sk.index[b] for b in LEG[s][2:])
        P = m.P
        up = np.minimum(P[:, foot, 2] - sk[f"foot_{s}"][2], P[:, ball, 2] - sk[f"ball_{s}"][2])
        down = np.maximum(up, 0) * (1 - smooth(0.03, 0.10, up))
        down = down * seen
        for side, a, b in PRESSED[who]:
            if side == s:
                w = smooth(a - 0.45, a - 0.10, t) * (1 - smooth(b, b + 0.15, t))
                down = down * (1 - w) + up * w
        keep = m.R[:, ball].copy()
        m.ik(LEG[s], P[:, foot] - np.minimum(gauss(down, 5), np.maximum(up, 0))[:, None] * Z)
        m.R[:, ball] = keep


def _apart(X, sign, w, least=0.155):
    """Move knees and ankles to the front and to the back (y) until the shins and knees of two crossed legs are `least` metres apart."""
    u = np.linspace(0, 1, 9)[:, None]
    long = [np.linalg.norm(X[:, b] - X[:, a], axis=-1, keepdims=True) for a, b in ((LHI, LKN), (LKN, LAN), (RHI, RKN), (RKN, RAN))]
    busy = np.flatnonzero(w > 0)
    if not len(busy):
        return
    n = slice(busy[0], busy[-1] + 1)
    for _ in range(6):
        leg = []
        for hip, knee, ankle in ((LHI, LKN, LAN), (RHI, RKN, RAN)):
            h, k, a = (X[n, j][:, None] for j in (hip, knee, ankle))
            leg.append(np.concatenate([k + (h - k) * 0.4 * u[1:], k + (a - k) * u], 1))
        d = leg[0][:, :, None] - leg[1][:, None]
        need = np.sqrt(np.maximum(least**2 - d[..., 0] ** 2 - d[..., 2] ** 2, 0))
        more = np.where(need > 0, need - sign * d[..., 1], 0).max((1, 2)).clip(0) * w[n]
        more = np.maximum(more, gauss(more, 6)) if _ < 3 else gauss(more, 6)
        for side, hip, knee, ankle, lt, lc in ((0.5, LHI, LKN, LAN, *long[:2]), (-0.5, RHI, RKN, RAN, *long[2:])):
            X[n, knee, 1] += side * sign * more
            X[n, ankle, 1] += side * sign * more
            k = X[n, hip] + norm(X[n, knee] - X[n, hip]) * lt[n]
            X[n, ankle] = k + norm(X[n, ankle] - X[n, knee]) * lc[n]
            X[n, knee] = k


def _calm(m, limit=1300.0):
    """Forearms, hands and feet that flip over within a few hundredths of a second, where a joint is nearly straight or a frame was
    guessed, turn in a quarter of a second instead. The cuts of the source stay cuts."""
    cut = np.min([np.abs(m.t - c / FPS) for c in CUTS[1:-1]], 0) < 0.06
    for bone in (ARM["l"][1], ARM["r"][1], ARM["l"][2], ARM["r"][2], LEG["l"][2], LEG["r"][2]):
        i = m.sk.index[bone]
        for _ in range(3):
            R = m.R[:, i]
            turn_ = np.degrees(np.arccos(np.clip((np.einsum("nij,nij->n", R[1:], R[:-1]) - 1) / 2, -1, 1))) * motion.HZ
            fast = np.r_[0, turn_] > limit
            fast &= ~cut
            if not fast.any():
                break
            w = np.clip(gauss(maximum_filter1d(fast.astype(float), 33), 5), 0, 1)
            m.R[:, i] = blend(R, nearest_rotation(gauss(R, 9, axis=0)), w)
        if bone.startswith("foot"):
            m.R[:, m.sk.index[bone.replace("foot", "ball")]] = m.R[:, i]


def camera(t):
    """What the source shows at second t: middle of the picture from the hips (x) and shoulders (z) of both, width in metres."""
    c = np.asarray(track()["camera"], float)
    i = min(int(t * FPS + 0.5), len(c) - 1)
    return c[i]


def _stance(m, seen, who, X, pelvis):
    """Where the camera shows only the upper body the feet stand still below it. Before the full shot they step into its first pose, the
    right foot behind and then the left one, so that legs that are crossed there have not gone through each other."""
    sk, t = m.sk, m.t
    way = rig.yaw_of(gauss(pelvis, 40, axis=0)) * 0.7
    x = gauss(m.root[:, 0], 90)
    first = int(np.searchsorted(t, FULL[0] + 0.03))
    P = m.P[first]
    turns = m.R[first].copy()
    for s, side in (("r", -1), ("l", 1)):
        step = smooth(*((5.55, 6.05) if s == "r" else (6.05, 6.75)), t) * (t < 12)
        f = turn(Z, way + side * 0.17)
        spot = np.stack([x, 0 * x, 0 * x], -1) + mv(turn(Z, way), np.array([side * 0.115, side * -0.02, sk[f"foot_{s}"][2]]))
        lift = np.sin(np.pi * step)[:, None] * np.array([0, 0.05 if s == "r" else -0.10, 0.07])
        spot = spot + (P[sk.index[f"foot_{s}"]] - spot) * step[:, None] + lift
        keep = {}
        for b in LEG[s][2:]:
            i = sk.index[b]
            keep[b] = blend(blend(f, np.tile(turns[i], (len(t), 1, 1)), step), m.R[:, i], seen)
        m.ik(LEG[s], spot, pole=mv(f, np.array([0, -1.0, 0.0])), w=1 - seen)
        for b, R in keep.items():
            m.R[:, sk.index[b]] = R


# ---------------------------------------------------------------- the microphone and hands that touch
def lips(m):
    """Where the mouth is and the way the face looks, per step."""
    h = m.sk.index["head"]
    R = m.R[:, h]
    k = m.sk.leg / 0.81
    return m.P[:, h] + mv(R, np.array([0, -0.112, -0.030]) * k), -R[..., 1]


def holds(m, who, s):
    """1 while hand s holds the microphone."""
    w = np.zeros(len(m.t))
    for a, b, side in HOLD[who]:
        if side == s:
            w += (m.t >= a) & (m.t < b)
    return w


def _hand_on_mic(m, s, axis):
    """Frame of a hand round a stick: thumb towards the head of the microphone, fingers as they were seen, else as the forearm brings them."""
    f = mv(m.bone(ARM[s][1]), m.sk.lines[ARM[s][1]]) * (1.05 - m.trust[s][:, None]) + mv(m.seen_hands[s], m.sk.palm[s][:, 1]) * m.trust[s][:, None]
    f = norm(f - (f * axis).sum(-1, keepdims=True) * axis)
    x = 1 if s == "l" else -1
    return axis, f, np.cross(f, axis) * x


def _touch(m, who, Y):
    t, sk = m.t, m.sk
    axis = norm(mv(Y, table(AXIS[who], t)))
    gap = table(GAP[who], t)[:, 0]
    mouth, ahead = lips(m)
    m.axis = axis
    for s in "lr":
        w = gauss(holds(m, who, s), 6)
        if w.max() < 0.01:
            continue
        near = np.zeros(len(t))
        for a, b in MOUTH[who]:
            near = np.maximum(near, smooth(a - 0.28, a, t) * (1 - smooth(b, b + 0.3, t)))
        near = near * (holds(m, who, s) > 0.5)
        for _ in range(3):
            palm_at = m.P[:, sk.index[f"hand_{s}"]] + mv(m.bone(f"hand_{s}") @ sk.palm[s], np.array([0, 0.075, 0.0]))
            top = mouth + ahead * (gap + 0.026)[:, None]
            goal = top - axis * GRASP
            point = palm_at * (1 - near[:, None]) + goal * near[:, None]
            x, f, out = _hand_on_mic(m, s, axis)
            grip = np.stack([x, f, out], -1)
            _place(m, s, point - out * 0.028 * near[:, None], grip, w)
    for s, a, b, what in TOUCH[who]:
        w = m.span(a, b, 0.26, 0.26)
        chest = m.bone("spine_03")
        belly = m.bone("spine_01")
        P = m.P
        x = 1 if s == "l" else -1
        if what == "second":  # the other hand on the same microphone
            o = "r" if s == "l" else "l"
            R = m.bone(f"hand_{o}") @ sk.palm[o]
            c = P[:, sk.index[f"hand_{o}"]] + mv(R, np.array([0, 0.075, 0.028]))
            for _ in range(3):
                ax, f, out = _hand_on_mic(m, s, axis)
                _place(m, s, c - axis * 0.082 - out * 0.028, np.stack([ax, f, out], -1), w)
        elif what in ("cover", "wipe"):
            head = m.bone("head")
            f = norm(mv(head, np.array([-x * 0.95, -0.10, 0.15 if what == "cover" else 0.7])))
            out = norm(mv(head, np.array([-x * 0.22, 1.0, 0.0])))
            out = norm(out - (out * f).sum(-1, keepdims=True) * f)
            c = mouth + mv(head, np.array([x * 0.004, -0.024, -0.010 if what == "cover" else 0.02]))
            _place(m, s, c, np.stack([np.cross(out, f) * x, f, out], -1), w, along=0.092)
        elif what in ("belly", "chest"):
            up = 0.165 if what == "chest" else -0.075
            base = "spine_03"
            c = P[:, sk.index[base]] + mv(blend(belly, chest, np.full(len(t), 0.5)), np.array([0.0 if what == "belly" else -0.01, -0.205 if what == "chest" else -0.215, up]))
            f = norm(mv(chest, np.array([-x * 0.93, -0.12, 0.12 if what == "belly" else 0.35])))
            out = norm(mv(chest, np.array([0.05 * x, 1.0, 0.0])))
            out = norm(out - (out * f).sum(-1, keepdims=True) * f)
            _place(m, s, c, np.stack([np.cross(out, f) * x, f, out], -1), w, along=0.075)
    return m


def _place(m, s, point, frame, w, along=0.075):
    """Bring a hand with this frame (thumb side, fingers, out of the palm) to a point; the elbow stays on its side."""
    sk = m.sk
    h = sk.index[f"hand_{s}"]
    R = blend(m.R[:, h], nearest_rotation(frame @ sk.palm[s].T), w)
    P = m.P
    wrist = point - mv(R, sk.palm[s][:, 1]) * along
    wrist = P[:, h] * (1 - w[:, None]) + wrist * w[:, None]
    m.ik(ARM[s], wrist, soft=0.995)
    m._supinate(s, R)
    m.rot(f"hand_{s}", R @ T(m.R[:, h]))


def _fingers(m, who, get, q, src, trust):
    """Finger bends as tracked where the hand was seen well, else a shape of rig.HANDS; a grip round the microphone."""
    sk, t = m.sk, m.t
    flat = lambda k: np.r_[np.ravel(rig.HANDS[k][:5]), rig.HANDS[k][5]].astype(float)
    for i, s in enumerate("lr"):
        seen, ok = get("bends")[:, i], get("hand_ok")[:, i] > 0.6
        b = np.tile(flat("rest"), (len(t), 1))
        if ok.sum() > 5:
            w0 = np.where(ok, 1.0, 1e-3)[:, None]
            x = gauss(seen * w0, 2.2, axis=0) / gauss(w0, 2.2, axis=0)
            x = np.stack([np.interp(q, src, x[:, c]) for c in range(16)], -1)
            b = b * (1 - trust[s][:, None]) + x * trust[s][:, None]
        for side, a, e, shape in SHAPES[who]:
            if side == s:
                w = m.span(a, e, 0.15)[:, None]
                b = b * (1 - w) + flat(shape) * w
        for side, a, e, what in TOUCH[who]:
            if side == s:
                w = m.span(a, e, 0.2)[:, None]
                shape = {"second": "grip", "belly": "rest", "chest": "fist", "cover": "flat", "wipe": "flat"}[what]
                b = b * (1 - w) + (flat(shape) * (0.7 if shape in ("rest", "fist") else 1.0)) * w
        w = gauss(holds(m, who, s), 6)[:, None]
        b = b * (1 - w) + flat("grip") * w
        for name, Q in rig.hand_curves(sk, s, b).items():
            m.R[:, sk.index[name]] = m.R[:, sk.index[f"hand_{s}"]] @ Q
    m.shaped = True


# ---------------------------------------------------------------- faces
class Song:
    """The mouth shapes of lips.py, for Face.say()."""

    def __init__(self, who):
        d = np.load(f"{HERE}/mouth.npz")
        self.x = {k[:-1]: d[k].astype(float) for k in d.files if k[-1] == str(who) and not k.startswith("accents")}
        self.hits = [tuple(q) for q in d[f"accents{who}"]]

    def curves(self, t):
        """After the source the mouth closes."""
        k = len(next(iter(self.x.values())))
        away = np.exp(-np.arange(1, max(len(t) - k, 0) + 1) / 12.0)
        return {q: np.concatenate([v[: len(t)], v[-1] * away]) for q, v in self.x.items()}

    def accents(self, share=0.3):
        return self.hits


GRIN = dict(mouthSmile=0.85, cheekSquint=0.75, eyeSquint=0.45, mouthUpperUp=0.30, mouthLowerDown=0.18, mouthDimple=0.2, browInnerUp=0.12)
TENDER = dict(eyeBlink=0.22, browInnerUp=0.45, browOuterUp=0.22, eyeSquint=0.16, mouthSmile=0.22, cheekSquint=0.15)
TEASING = dict(browInnerUp=0.40, browOuterUp=0.70, eyeWide=0.15, mouthSmile=0.45, cheekSquint=0.30)
INNOCENT = dict(eyeBlink=0.20, browInnerUp=0.10, browOuterUp=0.22, mouthPress=0.22, mouthShrugLower=0.12)
HOLDING = dict(mouthSmile=0.45, mouthPress=0.65, cheekSquint=0.55, eyeSquint=0.45, browInnerUp=0.55, mouthDimple=0.3)  # a laugh behind shut lips
BURST = dict(mouthSmile=1.0, cheekSquint=1.0, jawOpen=0.36, mouthUpperUp=0.65, mouthLowerDown=0.35, eyeBlink=0.55, eyeSquint=0.7, browInnerUp=0.2)
AH = dict(jawOpen=0.62, mouthFunnel=0.18, eyeWide=0.55, browOuterUp=0.5, browInnerUp=0.4)  # the long open note at the partner
FIT = dict(mouthSmile=1.0, cheekSquint=1.0, jawOpen=0.42, mouthUpperUp=0.40, noseSneer=0.30, browInnerUp=0.55, eyeBlink=1.0, eyeSquint=0.3)
MOODS = {  # (mood, first, last second, amount)
    0: [
        (TENDER, -1, 3.2, 0.9), (TEASING, 3.5, 4.9, 1.0), (AH, 4.3, 4.8, 1.0), (GRIN, 4.9, 6.95, 0.8), (GRIN, 7.0, 8.9, 0.55), (TENDER, 8.9, 9.8, 0.7),
        (GRIN, 9.9, 12.4, 0.9), ("happy", 12.5, 13.9, 0.8), (INNOCENT, 14.1, 23.2, 1.0),
    ],
    1: [
        ("friendly", -1, 3.2, 1.0), (GRIN, 3.5, 6.9, 0.8), (GRIN, 7.0, 8.7, 0.6), (HOLDING, 8.8, 9.45, 0.9), (BURST, 9.6, 12.0, 1.0),
        (HOLDING, 12.2, 13.7, 0.9), (dict(HOLDING, mouthPress=0.1, eyeBlink=0.5, mouthSmile=0.7), 13.8, 15.35, 0.95), (FIT, 15.5, 18.35, 1.0), (HOLDING, 18.45, 18.7, 0.7),
        (dict(browInnerUp=0.65, eyeBlink=0.45, mouthSmile=0.18, cheekSquint=0.2), 18.8, 21.0, 0.9), (TENDER, 21.1, 23.2, 1.1),
    ],
}  # fmt: skip
# seconds at which they look at each other
LOOKS = {0: [(3.6, 7.6), (8.5, 9.0), (12.6, 14.0)], 1: [(2.7, 8.4)]}


def face(m, who, partner):
    """The Face for this Motion. partner: the Motion of the other one."""
    t = m.t
    for a, b in LOOKS[who]:
        m.look(partner.eyes(), a, b, body=0.0, eyes=1.0)
    for a, b, _ in NOD[who]:  # eyes on the floor
        m.gaze = m.gaze - np.array([0, 13.0]) * m.span(a, b, 0.25)[:, None]
    f = Face(t, seed=5 + who, blinks=0.25).look(m.gaze).say(Song(who), brows=1.0)
    for mood, a, b, k in MOODS[who]:
        f.feel(mood, a, b, amount=k, ease=0.25)
    if who == 0:  # a few words to the partner, as if to say: go on
        f.moods.append((dict(jawOpen=0.30, mouthLowerDown=0.2, mouthUpperUp=0.1), (0.5 + 0.5 * np.sin(2 * np.pi * 4.1 * t)) * m.span(17.35, 18.15, 0.1)))
        with_him = Song(1).curves(t)  # and sings along without a sound while beating time
        w = m.span(19.2, 20.95, 0.15)
        f.moods += [({k: 1.0}, with_him[k] * w * 0.8) for k in ("jawOpen", "mouthLowerDown", "mouthUpperUp", "mouthStretch")]
    if who == 1:  # the fit shakes the jaw
        shake = 0.5 + 0.5 * np.sin(2 * np.pi * 4.7 * t + 0.6 * np.sin(1.7 * t))
        w = m.span(9.6, 12.0, 0.3) * 0.10 + m.span(15.6, 18.3, 0.3) * 0.22
        f.moods.append((dict(jawOpen=1.0, mouthUpperUp=0.3), shake * w))
    return f
