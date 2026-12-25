"""How a person moves: recorded human motion (CMU motion capture) put on any body, gaits along a path, sitting and standing, and the
layers on top of it: planted feet, hands that reach and hold, looking, breathing, hand shapes.

    m = play(sk, "talk-point", seconds=6)          # a recorded performance in place
    m = gait(sk, "walk", line((0, 0), (0, -4)), 5)  # walking
    m = sit(sk, 6, seat=.42)                       # a still pose to act on
    m.breathe().look((1, -3, 1.5), 1, 4).plant()

Everything runs on a clock of HZ steps a second that starts a little before 0. World: metres, z up; at yaw 0 a person faces -y."""

import functools
import os
import urllib.request
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter1d as gauss, label, maximum_filter1d, minimum_filter1d
from ..geo import norm, smooth
from . import body, data, rig
from .cloth import HZ
from .rig import ARM, LEG, SIDES, Z, T, arc, blend, mv, turn, twist_angle, yaw_of

LEAD = 0.25  # seconds before 0 and after the end, so that filters and motion blur have something to work with
UNIT = 0.056444
SOURCE = "https://raw.githubusercontent.com/una-dinosauria/cmu-mocap/09a07f54f3bbb58797325f009282d0b2048a2871/data"

# bone of the skeleton -> bone of the recording
_LIMBS = {"clavicle": "Shoulder", "upperarm": "Arm", "lowerarm": "ForeArm", "hand": "Hand", "thigh": "UpLeg", "calf": "Leg", "foot": "Foot"}
RECORDED = {
    "pelvis": "Hips",
    "spine_01": "LowerBack",
    "spine_02": "Spine",
    "spine_03": "Spine1",
    "neck_01": "Neck1",
    "head": "Head",
    **{f"{a}_{s}": side + b for a, b in _LIMBS.items() for s, side in (("l", "Left"), ("r", "Right"))},
    "ball_l": "LeftToeBase",
    "ball_r": "RightToeBase",
}


# ---------------------------------------------------------------- recordings
def recording(name):
    """File of a CMU clip such as "18_08", downloaded once."""
    path = f"{data.ROOT}/mocap/{name}.bvh"
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        part = f"{path}.{os.getpid()}"
        urllib.request.urlretrieve(f"{SOURCE}/{int(name.split('_')[0]):03d}/{name}.bvh", part)
        os.replace(part, path)
    return path


@functools.lru_cache(16)
def bvh(name):
    """Clip as hip positions (T, 3) in metres and world rotations {bone: (T, 3, 3)} (z up, zero pose faces -y), plus zero-pose offsets."""
    parent, offset, names, stack = [], [], [], []
    head, body = Path(recording(name)).read_text().split("MOTION")
    for line in head.split("\n"):
        s = line.split()
        if not s:
            continue
        if s[0] in ("ROOT", "JOINT"):
            parent.append(stack[-1] if stack else -1)
            names.append(s[1])
            stack.append(len(names) - 1)
        elif s[0] == "End":
            stack.append(None)
        elif s[0] == "OFFSET" and stack[-1] is not None:
            offset.append([float(x) for x in s[1:]])
        elif s[0] == "}":
            stack.pop()
    D = np.array([line.split() for line in body.strip().split("\n")[3:]], float)[1:]  # the first frame is a T pose
    a = np.radians(D[:, 3:].reshape(len(D), -1, 3))
    eye = np.eye(3)
    R = turn(eye[2], a[..., 0]) @ turn(eye[1], a[..., 1]) @ turn(eye[0], a[..., 2])
    C = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0.0]])
    for j, p in enumerate(parent):
        if p >= 0:
            R[:, j] = R[:, p] @ R[:, j]
    R = C @ R @ C.T
    return D[:, :3] @ C.T * UNIT, {n: R[:, i] for i, n in enumerate(names)}, {n: C @ o * UNIT for n, o in zip(names, offset)}


@functools.lru_cache(32)
def _onto(sk, name):
    """A recording as pelvis positions and rotations (T, bones, 3, 3) of a skeleton."""
    P, G, off = bvh(name)
    n = len(P)
    R = np.tile(np.eye(3), (n, sk.n, 1, 1))
    side = lambda b: 1.0 if b.endswith("_l") else -1.0
    for b, source in RECORDED.items():
        A = np.eye(3)
        kind = b[:-2]
        if kind in ("thigh", "calf"):
            A = arc(sk.lines[b], off[source.replace("UpLeg", "Leg") if kind == "thigh" else source.replace("Leg", "Foot")])
        elif kind in ("upperarm", "lowerarm", "hand"):
            A = arc(sk.lines[b], np.array([side(b), 0, 0]))
        R[:, sk.index[b]] = G[source] @ A
    neck = sk.index["neck_01"]
    R[:, neck] = blend(G["Neck"], G["Neck1"], np.full(n, 0.5))
    k = sk.leg / (np.linalg.norm(off["LeftLeg"]) + np.linalg.norm(off["LeftFoot"]))
    hips = 0.5 * (off["LeftUpLeg"] + off["RightUpLeg"])
    mine = 0.5 * (sk["thigh_l"] + sk["thigh_r"]) - sk["pelvis"]
    root = (P + mv(G["Hips"], hips)) * k - mv(R[:, 0], mine)
    ankles = np.minimum(*(sk.fk(root, R)[:, sk.index[f"foot_{s}"], 2] for s in SIDES))
    root[:, 2] += sk["foot_l"][2] - np.quantile(ankles, 0.05)
    return root, R


# named passages of the recordings: file, first and last second, what happens
CLIPS = {
    "listen": ("18_08", 1.8, 9.2, "Stands and listens, small shifts of weight"),
    "shrug": ("18_08", 9.0, 12.4, "Shrugs and throws up both hands"),
    "talk": ("19_08", 0.6, 12.4, "Lively talk with both hands"),
    "talk-wave": ("19_08", 12.0, 17.0, "Talks with one arm up and a hand on the hip"),
    "quarrel": ("19_10", 0.6, 14.4, "Quarrels: arms wide, leans in, walks round the other"),
    "quarrel-2": ("18_10", 0.6, 14.4, "The other side of that quarrel"),
    "quarrel-3": ("19_11", 0.6, 15.0, "Scolds, hands in front of the chest"),
    "laugh": ("14_17", 0.6, 20.0, "Belly laugh: doubles over, straightens up"),
    "laugh-soft": ("13_14", 0.4, 8.0, "Laughs, a hand on the belly"),
    "sit-talk": ("19_12", 4.6, 9.6, "Sits with the elbows on the knees and talks"),
    "sit-listen": ("18_12", 2.4, 9.4, "Sits with the hands together and listens"),
    "sit-down": ("13_01", 2.2, 8.4, "Sits down on a high stool and gets up"),
    "drink": ("13_07", 0.6, 11.8, "Opens a bottle and drinks"),
    "wave": ("14_24", 0.6, 30.0, "Points and waves like someone directing traffic"),
    "walk": ("104_02", 0.15, 1e9, "Calm walk; Person.walk repeats it along a path"),
}


class Motion:
    """A performance of one skeleton: seconds t, pelvis path root (n, 3), world rotations R (n, bones, 3, 3), hand shapes."""

    def __init__(self, sk, t, root, R, floor=0.0):
        self.floor = surface(floor)
        self.sk, self.t, self.root, self.R = sk, np.asarray(t, float), np.asarray(root, float), np.asarray(R, float)
        self.hands = {s: [("rest", np.ones(len(t)))] for s in SIDES}
        self.gaze = np.zeros((len(t), 2))  # degrees to the person's left and up, relative to the head
        self.late = []  # functions of this motion that Person.act calls last, for hands that hold on to something
        self.place = None  # (x, y, height of the floor, yaw in radians) at second 0: the frame of moves.py
        self.goals = []  # where reach() was told to bring the hands
        self.slide = None
        self.shaped = False  # hand shapes written into the bones

    # -------------------------------------------------------- basics
    @property
    def P(self):
        return self.sk.fk(self.root, self.R)

    def bone(self, name):
        return self.R[:, self.sk.index[name]]

    def span(self, a, b, ease=0.35, ease_out=None):
        """Weight curve: 0, then 1 from second a to b, with soft ends outside of it."""
        return smooth(a - ease, a, self.t) * (1 - smooth(b, b + (ease if ease_out is None else ease_out), self.t))

    def rot(self, bone, M):
        """Turn a bone and all that hangs on it by the world rotations M."""
        todo = [self.sk.index[bone]]
        while todo:
            i = todo.pop()
            self.R[:, i] = M @ self.R[:, i]
            todo += self.sk.child[i]
        return self

    def mix(self, other, w):
        """Cross-fade to another motion where the curve w is 1."""
        self.root = self.root * (1 - w[:, None]) + other.root * w[:, None]
        self.R = blend(self.R, other.R, np.broadcast_to(w[:, None], self.R.shape[:2]))
        return self

    def arms_from(self, other, w, sides=SIDES):
        """Take over the arms of another motion, as they stand relative to its chest."""
        c = self.sk.index["spine_03"]
        move = self.R[:, c] @ T(other.R[:, c])
        for s in sides:
            for b in (f"clavicle_{s}", *ARM[s]):
                i = self.sk.index[b]
                self.R[:, i] = blend(self.R[:, i], move @ other.R[:, i], w)
        return self

    def upper_from(self, other, w):
        """Take over everything above the hips from another motion, for example gestures of a standing person on a seated one."""
        Y = turn(Z, yaw_of(self.R[:, 0])) @ T(turn(Z, yaw_of(other.R[:, 0])))
        todo = [self.sk.index["spine_01"]]
        while todo:
            i = todo.pop()
            self.R[:, i] = blend(self.R[:, i], Y @ other.R[:, i], w)
            todo += self.sk.child[i]
        return self

    def calm_wrists(self, k=0.5):
        """Recorded wrists are noisy: let the hands partly follow the forearms."""
        for s in SIDES:
            h, f = (self.sk.index[b] for b in (f"hand_{s}", f"lowerarm_{s}"))
            align = arc(self.sk.lines[f"hand_{s}"], self.sk.lines[f"lowerarm_{s}"])
            self.R[:, h] = blend(self.R[:, h], self.R[:, f] @ align, np.full(len(self.t), k))
        return self

    def level_head(self, pitch=0.0):
        """Shift the whole recording of the head so that it looks level on average. pitch: degrees up."""
        f = -self.bone("head")[..., 1]
        wrong = np.radians(pitch) - np.arcsin(np.clip(np.median(f[:, 2]), -1, 1))
        for b, k in (("neck_01", 0.5), ("head", 0.5)):
            f = -self.bone(b)[..., 1]
            self.rot(b, turn(np.cross(f, Z), np.full(len(self.t), wrong * k)))
        return self

    # -------------------------------------------------------- layers
    def breathe(self, rate=0.27, depth=1.0, phase=0.0):
        """Breathing lifts the chest and the shoulders. rate: breaths a second, or a curve."""
        ph = phase + np.cumsum(np.broadcast_to(rate, self.t.shape)) / HZ
        a = (0.5 - 0.5 * np.cos(2 * np.pi * ph)) ** 1.3 * depth
        side = norm(np.cross(-self.bone("spine_03")[..., 1], Z))
        self.rot("spine_03", turn(side, 0.018 * a))
        self.rot("neck_01", turn(side, -0.016 * a))
        for s, x in (("l", -1), ("r", 1)):
            self.rot(f"clavicle_{s}", turn(self.bone("spine_03")[..., 1], x * 0.030 * a))
            self.rot(f"upperarm_{s}", turn(self.bone("spine_03")[..., 1], -x * 0.026 * a))
        return self

    def sway(self, size=1.0, seed=0):
        """Nobody stands still: slow shifts of weight, small turns of the trunk and the head. Call plant() afterwards."""
        rng = np.random.default_rng(seed + 71)
        wave = lambda lo, hi: sum(np.sin(2 * np.pi * rng.uniform(lo, hi) * self.t + rng.uniform(0, 6.28)) for _ in range(3)) / 2
        self.root = self.root + np.stack([0.010 * wave(0.05, 0.16), 0.006 * wave(0.07, 0.2), 0 * self.t], 1) * size
        for b, a in (("pelvis", 0.012), ("spine_01", 0.010), ("spine_03", 0.012), ("neck_01", 0.018), ("head", 0.022)):
            self.rot(b, turn(Z, a * size * wave(0.06, 0.25)) @ turn([1, 0, 0], 0.6 * a * size * wave(0.06, 0.25)))
        return self

    def nod(self, times, size=1.0, length=0.32):
        """Small nods at the given seconds. size: one number or one per nod; negative tosses the head up."""
        times = np.atleast_1d(times)
        a = np.zeros(len(self.t))
        for q, k in zip(times, np.broadcast_to(size, times.shape)):
            u = (self.t - q) / length
            a += k * np.where((u > -0.5) & (u < 1.2), np.exp(-((u / 0.33) ** 2)) - 0.35 * np.exp(-(((u - 0.62) / 0.30) ** 2)), 0)
        side = norm(np.cross(-self.bone("head")[..., 1], Z))
        self.rot("neck_01", turn(side, -0.045 * a))
        return self.rot("head", turn(side, -0.060 * a))

    def lean(self, w, pitch=0.0, twist=0.0, side=0.0):
        """Bend the back: radians forward, twist to the left, lean to the left, times the curve w."""
        for b in ("spine_01", "spine_02", "spine_03"):
            Y = turn(Z, yaw_of(self.bone(b)))
            M = turn(Z, twist * w / 3) @ turn([1, 0, 0], pitch * w / 3) @ turn([0, 1, 0], side * w / 3)
            self.rot(b, Y @ M @ T(Y))
        return self

    def eyes(self):
        """Where the eyes are, a point per step: for a camera, or for somebody else's look()."""
        head = self.sk.index["head"]
        return self.P[:, head] + mv(self.R[:, head], np.array([0, -0.08, 0.075]) * self.sk.leg / 0.8)

    def look(self, target, a=None, b=None, body=0.15, eyes=0.35, ease=0.30):
        """Look at a point (or one point per step) from second a to b. body: share of the turn taken by the chest, eyes: by the eyes."""
        w = np.ones(len(self.t)) if a is None else self.span(a, b, ease)
        head = self.sk.index["head"]
        d = norm(np.asarray(target, float) - self.eyes())
        f = -self.R[:, head, :, 1]
        ya = lambda q: np.arctan2(q[..., 0], -q[..., 1])
        chest = yaw_of(self.bone("spine_03"))
        wrap = lambda x: (x + np.pi) % (2 * np.pi) - np.pi
        now = wrap(ya(f) - chest)
        yaw = wrap(ya(d) - ya(f))
        pitch = np.arcsin(np.clip(d[:, 2], -1, 1)) - np.arcsin(np.clip(f[:, 2], -1, 1))
        turnable = np.clip(yaw * (1 - eyes), -1.25 - now, 1.25 - now)
        tilt = np.clip(pitch * (1 - eyes), -0.6, 0.6)
        dy, dp = gauss(turnable * w, 9), gauss(tilt * w, 9)
        for bone, k in (("spine_02", body / 2), ("spine_03", body / 2), ("neck_01", (1 - body) * 0.45), ("head", (1 - body) * 0.55)):
            side = norm(np.cross(-self.bone(bone)[..., 1], Z))
            self.rot(bone, turn(Z, dy * k) @ turn(side, dp * k))
        d = mv(T(self.R[:, head]), norm(np.asarray(target, float) - self.eyes()))
        g = np.degrees(np.stack([np.arctan2(d[:, 0], -d[:, 1]), np.arcsin(np.clip(d[:, 2], -1, 1))], 1)).clip([-32, -28], [32, 22])
        early = np.interp(self.t + 0.07, self.t, w)[:, None]  # the eyes go first
        self.gaze = self.gaze * (1 - early) + g * early
        return self

    def hand(self, side, shape, a=None, b=None, ease=0.22):
        """Shape of the fingers (see rig.HANDS), from second a to b."""
        self.hands[side].append((shape, np.ones(len(self.t)) if a is None else self.span(a, b, ease)))
        return self

    def fingers(self, life=1.0, seed=0):
        """Write the hand shapes into the finger bones; relaxed fingers move a little. Call last; Person.act does it otherwise."""
        rng = np.random.default_rng(seed + 5)
        for s in SIDES:
            h = self.sk.index[f"hand_{s}"]
            bends = np.zeros((len(self.t), 16))
            flat = lambda q: np.r_[np.ravel(q[:5]), q[5]].astype(float)
            for shape, w in self.hands[s]:
                bends = bends * (1 - w[:, None]) + flat(rig.HANDS[shape] if isinstance(shape, str) else shape) * w[:, None]
            for f in range(5):
                wave = sum(np.sin(2 * np.pi * rng.uniform(0.1, 0.5) * self.t + rng.uniform(0, 6.28)) for _ in range(3))
                bends[:, 3 * f : 3 * f + 3] += (1.6 * life * wave)[:, None] * [1, 1.2, 0.6]
            for name, Q in rig.hand_curves(self.sk, s, bends).items():
                self.R[:, self.sk.index[name]] = self.R[:, h] @ Q
        self.shaped = True
        return self

    # -------------------------------------------------------- reaching
    def ik(self, chain, target, pole=None, w=None, soft=0.999):
        """Two-bone IK: bring the end of a limb (its third bone) to target. The middle joint keeps its side or bends towards pole."""
        a, b, c = (self.sk.index[k] for k in chain[:3])
        P = self.P
        l1, l2 = np.linalg.norm(self.sk.offset[b]), np.linalg.norm(self.sk.offset[c])
        target = np.broadcast_to(np.asarray(target, float), P[:, c].shape)
        if w is not None:
            target = P[:, c] * (1 - w[:, None]) + target * w[:, None]
        v = target - P[:, a]
        D = np.linalg.norm(v, axis=1)
        reach = np.clip(D, abs(l1 - l2) + 0.01, (l1 + l2) * soft)
        n = v / np.maximum(D, 1e-9)[:, None]
        knee = P[:, b] - P[:, a]
        if pole is not None:
            knee = norm(knee) * (0 if w is None else 1 - w[:, None]) + norm(np.asarray(pole, float)) * (1 if w is None else w[:, None])
        knee = norm(knee - (knee * n).sum(1, keepdims=True) * n)
        x = (l1**2 + reach**2 - l2**2) / (2 * reach)
        K = P[:, a] + n * x[:, None] + knee * np.sqrt(np.maximum(l1**2 - x**2, 0))[:, None]
        end = P[:, a] + n * reach[:, None]
        keep = self.R[:, c].copy()
        self.rot(chain[0], arc(P[:, b] - P[:, a], K - P[:, a]))
        P = self.P
        self.rot(chain[1], arc(P[:, c] - P[:, b], end - P[:, b]))
        return self.rot(chain[2], keep @ T(self.R[:, c]))

    def reach(self, side, point, a=None, b=None, palm=None, fingers=None, pole=None, shape=None, ease=0.45, along=0.075):
        """Bring the palm of a hand to a point. palm: direction it faces, fingers: direction they point; without them the hand
        continues the forearm. along: distance from the wrist to the point that arrives there."""
        w = np.ones(len(self.t)) if a is None else self.span(a, b, ease)
        point = np.broadcast_to(np.asarray(point, float), self.root.shape)
        h, f = self.sk.index[f"hand_{side}"], self.sk.index[f"lowerarm_{side}"]
        x = 1 if side == "l" else -1
        if pole is None:
            Y = turn(Z, yaw_of(self.bone("spine_03")))
            pole = mv(Y, np.array([x * 0.55, 0.35, -0.8]))
        rest = self.sk.palm[side]  # columns: thumb side, fingers, out of the palm
        for _ in range(3):
            P = self.P
            ahead = norm(point - P[:, f]) if fingers is None else norm(np.broadcast_to(np.asarray(fingers, float), point.shape))
            if palm is None:
                R = arc(mv(self.R[:, h], rest[:, 1]), ahead) @ self.R[:, h]
            else:
                out = np.broadcast_to(np.asarray(palm, float), point.shape)
                out = norm(out - (out * ahead).sum(1, keepdims=True) * ahead)
                R = np.stack([np.cross(out, ahead) * x, ahead, out], -1) @ rest.T
            R = blend(self.R[:, h], R, w)
            self.ik(ARM[side], point - mv(R, rest[:, 1]) * along, pole=pole, w=w)
            self._supinate(side, R)
            self.rot(f"hand_{side}", R @ T(self.R[:, h]))
        if shape is not None:
            self.hand(side, shape, a, b)
        self.goals.append((side, point.copy(), w, along))
        return self

    def misses(self, limit=0.03):
        """Hands that are not where reach() was told to bring them, because the place is too far or the body moved afterwards:
        [(side, second, metres)], the worst moment of each hand and goal that is off by more than `limit`."""
        out = []
        for i, (side, point, w, along) in enumerate(self.goals):
            there = (w > 0.995) & (self.t >= 0) & (self.t <= self.t[-1] - LEAD)
            for other, _, v, _ in self.goals[i + 1 :]:  # a later goal takes the hand away
                there &= (other != side) | (v < 0.005)
            if there.any():
                h = self.sk.index[f"hand_{side}"]
                palm = self.P[:, h] + mv(self.R[:, h], self.sk.palm[side][:, 1]) * along
                off = np.where(there, np.linalg.norm(palm - point, axis=1), 0)
                if off.max() > limit:
                    out.append((side, round(float(self.t[off.argmax()]), 2), round(float(off.max()), 3)))
        return out

    def _supinate(self, side, R):
        """Turn the forearm about its own axis with a hand that is to stand like R, as far as a forearm can."""
        f = self.sk.index[f"lowerarm_{side}"]
        axis = self.sk.lines[f"lowerarm_{side}"]
        a = np.clip(twist_angle(T(self.R[:, f]) @ R, axis), -1.5, 1.5) * 0.5
        self.R[:, f] = self.R[:, f] @ turn(axis, a)

    def ease_elbows(self, most=88):
        """Turn the upper arm along where the forearm is twisted against it by more than `most` degrees, as the shoulder does: the skin of
        an elbow that takes it all alone shrinks to a thin neck. Person.act does this for every motion."""
        most = np.radians(most)
        for s in SIDES:
            up, fore = (self.sk.index[b] for b in ARM[s][:2])
            own = self.sk.lines[self.sk.names[up]]
            twist = lambda i: twist_angle(T(self.R[i, up]) @ self.R[i, fore], self.sk.lines[self.sk.names[fore]])
            i = np.flatnonzero(np.abs(twist(slice(None))) > most)
            if len(i):
                a = twist(i)
                goal = np.sign(a) * most * (np.pi - np.abs(a)) / (np.pi - most)  # no jump where a forearm goes all the way round
                for _ in range(2):
                    left = (twist(i) - goal + np.pi) % (2 * np.pi) - np.pi
                    self.R[i, up] = self.R[i, up] @ turn(own, left)
        return self

    def clear_hips(self, room=0.045):
        """Swing arms outwards where a hand would go through the hips or the clothes on them. Person.act does this for every motion."""
        z, wide, mid, deep = self.sk.girth
        P, H = self.P, self.sk.H
        pelvis = self.R[:, 0]
        for s, x in (("l", 1), ("r", -1)):
            need = np.zeros(len(self.t))
            for b in (f"hand_{s}", f"middle_01_{s}", f"middle_03_{s}", f"thumb_02_{s}"):
                p = P[:, self.sk.index[b]]
                q = mv(T(pelvis), p - P[:, 0]) + H[0]
                w, m, d = (np.interp(q[:, 2], z, v, left=0, right=0) for v in (wide, mid, deep))
                side = np.sqrt(np.clip(1 - ((q[:, 1] - m) / (d + room)) ** 2, 0, 1)) * (w + room)
                lack = np.where((w > 0) & (x * q[:, 0] > 0.3 * w), side - x * q[:, 0], 0)
                need = np.maximum(need, lack / np.linalg.norm(p - P[:, self.sk.index[ARM[s][0]]], axis=1))
            need = gauss(maximum_filter1d(np.clip(need, 0, 0.5), 25), 9)
            self.rot(ARM[s][0], turn(pelvis[..., 1], -x * need))
        return self

    # -------------------------------------------------------- feet
    def plant(self, floor=None, lock=True, speed=0.6, height=0.05):
        """Fix the soles on the floor while they carry weight, bend the knees to reach it, lower the hips where a leg is too short.
        floor: height or function (x, y) -> height; default the one the motion was made for."""
        sk, n, floor = self.sk, len(self.t), self.floor if floor is None else surface(floor)
        for s in SIDES:  # the mean standing foot is flat
            foot, ball = (sk.index[b] for b in LEG[s][2:])
            P = self.P
            v = np.linalg.norm(gauss(np.gradient(P[:, ball], axis=0) * HZ, 3, axis=0), axis=1)
            up = P[:, foot, 2] - floor(P[:, foot, 0], P[:, foot, 1])
            still = (v < speed) & (up < np.quantile(up, 0.35) + 0.012)
            u = norm(T(self.R[still, foot])[..., 2].mean(0)) if still.sum() > 6 else Z
            self.R[:, foot] = self.R[:, foot] @ arc(Z, u)
            self.R[:, ball] = self.R[:, foot]
        P = self.P
        goal, self.contact = {}, {}
        for s in SIDES:
            foot, ball = (sk.index[b] for b in LEG[s][2:])
            b, r0 = P[:, ball], sk[f"ball_{s}"][2]
            high = b[:, 2] - floor(b[:, 0], b[:, 1])
            low = np.quantile(high, 0.12)
            v = np.linalg.norm(gauss(np.gradient(b[:, :2], axis=0) * HZ, 2, axis=0), axis=1)
            on = (v < speed) & (high < low + height) if lock else np.zeros(n, bool)
            groups, m = label(on)
            shift = np.full((n, 3), np.nan)
            lift = np.maximum(high - low, 0)
            for k in range(1, m + 1):
                q = np.flatnonzero(groups == k)
                if len(q) < 7:
                    on[q] = False
                    continue
                w = np.hanning(len(q) + 2)[1:-1] + 1e-3
                p = (b[q, :2] * w[:, None]).sum(0) / w.sum()
                shift[q, :2] = p - b[q, :2]
                shift[q, 2] = float(floor(*p)) + r0 - b[q, 2]
            free = np.isnan(shift[:, 0])
            g = floor(b[:, 0], b[:, 1]) + r0 + lift
            if free.all():
                shift[:] = 0
                shift[:, 2] = g - b[:, 2]
            else:
                x = np.arange(n)
                for k in range(3):
                    shift[free, k] = np.interp(x[free], x[~free], shift[~free, k])
                e = np.minimum(np.abs(x[:, None] - x[~free][None, ::4]).min(1) / 14.0, 1)
                shift[:, 2] = np.where(free, shift[:, 2] * (1 - e) + (g - b[:, 2]) * e, shift[:, 2])
                shift = np.where(on[:, None], shift, gauss(shift, 2.5, axis=0))
                shift[:, 2] = np.maximum(shift[:, 2], floor(*(b[:, :2] + shift[:, :2]).T) + r0 - b[:, 2])
            self.contact[s] = on
            ahead = -self.R[:, foot, :, 1]
            pitch = np.arcsin(np.clip(ahead[:, 2], -1, 1))
            hx, e = b[:, :2] + shift[:, :2], 0.12
            slope = floor(hx[:, 0] + ahead[:, 0] * e, hx[:, 1] + ahead[:, 1] * e) - floor(
                hx[:, 0] - ahead[:, 0] * e, hx[:, 1] - ahead[:, 1] * e
            )
            slope = slope / (2 * e)
            up = np.where(on, np.maximum(pitch - np.arctan(slope), 0), np.maximum(pitch - 0.45, 0))
            self.rot(LEG[s][2], turn(np.cross(ahead, Z), -gauss(up, 2.0)))
            R = self.R[:, foot]
            ahead = -R[:, :, 1]
            flat = norm(np.stack([ahead[:, 0], ahead[:, 1], np.hypot(ahead[:, 0], ahead[:, 1]) * slope], 1))
            bend = np.minimum(gauss(on.astype(float), 2.5), np.clip((-pitch + np.arctan(slope)) / 0.15, 0, 1))
            self.R[:, ball] = blend(R, arc(ahead, flat) @ R, bend)
            goal[s] = b + shift - mv(self.R[:, foot], sk.offset[ball])
        need = np.zeros(n)
        longest = sk.leg * 0.992
        for s in SIDES:
            hip = P[:, sk.index[LEG[s][0]]]
            d = goal[s] - hip
            need = np.minimum(need, goal[s][:, 2] + np.sqrt(np.maximum(longest**2 - (d[:, :2] ** 2).sum(1), 0.04)) - hip[:, 2])
        need = gauss(minimum_filter1d(need, 25), 6)
        self.root = self.root + need[:, None] * Z
        keep = {b: self.bone(b).copy() for s in SIDES for b in LEG[s][2:]}
        for s in SIDES:
            self.ik(LEG[s], goal[s], soft=0.9985)
            for b in LEG[s][2:]:
                self.R[:, sk.index[b]] = keep[b]
        P = self.P
        slip = [0.0]
        for s in SIDES:
            groups, m = label(self.contact[s])
            b = P[:, sk.index[LEG[s][3]]]
            slip += [np.linalg.norm(b[groups == i] - b[groups == i].mean(0), axis=1).max() for i in range(1, m + 1)]
        self.slide = max(slip)  # metres; how far a planted foot still slides
        return self


# ---------------------------------------------------------------- where motions come from
def clock(seconds):
    n = int(round((seconds + 2 * LEAD) * HZ)) + 1
    return np.arange(n) / HZ - LEAD


def surface(floor):
    """A floor given as a height or as a function (x, y) -> height, as a function."""
    return floor if callable(floor) else lambda x, y: np.zeros(np.shape(x)) + floor


def _passage(clip):
    return CLIPS[clip][:3] if clip in CLIPS else (clip, 0.0, 1e9)


def play(sk, clip, seconds, at=(0, 0), yaw=0.0, start=0.0, rate=1.0, keep_place=False, floor=0.0):
    """Perform a passage of CLIPS (or a CMU clip such as "18_08") in place. At second 0 the person stands at `at` and faces yaw
    (degrees, 0 = -y, towards the camera of most scenes). start: seconds into the passage. keep_place: stay near `at` even if the recorded person walks about."""
    name, first, last = _passage(clip)
    root, R = _onto(sk, name)
    t, floor = clock(seconds), surface(floor)
    c = np.clip((first + start + t * rate) * HZ, 0, min(len(root) - 1, last * HZ) - 1e-3)
    i = c.astype(int)
    f = c - i
    j = np.minimum(i + 1, len(root) - 1)
    p = root[i] * (1 - f[:, None]) + root[j] * f[:, None]
    G = blend(R[i], R[j], np.broadcast_to(f[:, None], (len(t), sk.n)))
    a = int(np.clip((first + start) * HZ, 0, len(root) - 1))
    Y = turn(Z, np.radians(yaw) - np.median(yaw_of(R[max(0, a - 12) : a + 13, 0])))
    q = p - root[a] * [1, 1, 0]
    if keep_place:
        q[:, :2] -= gauss(q[:, :2], 1.2 * HZ, axis=0)
    q = mv(Y, q) + [at[0], at[1], 0]
    q[:, 2] += gauss(floor(q[:, 0], q[:, 1]), 14)
    m = Motion(sk, t, q, Y @ G, floor).calm_wrists().level_head()
    m.place = (at[0], at[1], float(floor(*at)), np.radians(yaw))
    return m


@functools.lru_cache(32)
def _cycle(sk, name, first, last, lo=0.7, hi=1.45, slowest=0.3):
    """One seamless step cycle of a walk: rest of the pelvis path and rotations in a frame that glides at constant speed towards -y."""
    P, R = _onto(sk, name)
    n = len(P)
    a, b = int(max(first, 0.15) * HZ), int(min(last, 1e6) * HZ)
    b = min(b, n - int(0.08 * HZ))
    key = [sk.index[k] for s in SIDES for k in (f"thigh_{s}", f"calf_{s}", f"foot_{s}", f"upperarm_{s}")] + [0, sk.index["spine_03"]]
    X = R[:, key].reshape(n, -1)
    F = np.concatenate([X, np.gradient(X, axis=0) * 12, P[:, 2:] * 6], 1)
    best = (1e9, 0, 0)
    for i in range(a, b - int(lo * HZ), 3):
        j = np.arange(i + int(lo * HZ), min(b, i + int(hi * HZ)))
        v = np.linalg.norm(P[j, :2] - P[i, :2], axis=1) / (j - i) * HZ
        mid = P[(i + j) // 2, :2] - (P[i, :2] + P[j, :2]) / 2
        c = ((F[j] - F[i]) ** 2).sum(1) + 60 * (mid**2).sum(1) + 1e3 * (v < slowest)
        k = c.argmin()
        best = min(best, (c[k], i, int(j[k])))
    _, i, j = best
    m = j - i
    d = (P[j] - P[i]) * [1, 1, 0]
    Y = turn(Z, -np.arctan2(d[0], -d[1]))
    t = np.arange(m)
    r = P[i:j] - P[i] * [1, 1, 0] - d * (t / m)[:, None]
    g = R[i:j].copy()
    w = min(m // 5, i)
    k = smooth(0, 1, np.maximum(0, t - (m - w)) / max(w, 1))  # the end of the cycle turns into what came before its start
    s = k > 0
    q = i - m + t[s]
    g[s] = blend(g[s], R[q], np.broadcast_to(k[s][:, None], (s.sum(), sk.n)))
    r[s] = r[s] * (1 - k[s, None]) + (P[q] - P[i] * [1, 1, 0] - d * ((t[s] - m) / m)[:, None]) * k[s, None]
    r = r @ Y.T
    r[:, :2] -= r[:, :2].mean(0)
    return r, Y @ g, np.linalg.norm(d) / m * HZ


def gait(sk, clip, path, seconds, speed=None, phase=0.0, floor=0.0, begin=0.0):
    """Walk along path(s) -> (x, y), s = metres travelled since second 0. speed: metres a second, number or curve; default as recorded."""
    r, R, v = _cycle(sk, *_passage(clip))
    t, m, floor = clock(seconds), len(r), surface(floor)
    sp = np.broadcast_to(np.asarray(v if speed is None else speed, float), t.shape)
    s = np.cumsum(sp) / HZ
    s = s - s[np.argmin(np.abs(t))] + begin
    pace = np.sqrt(np.clip(sp / v, 0.4, 1.8))  # slower walking is made of slower and of shorter steps
    c = ((phase + np.cumsum(sp / (v * np.maximum(pace, 0.7))) / m) % 1) * m
    i = c.astype(int) % m
    j, f = (i + 1) % m, c - np.floor(c)
    q, e = path(s), 0.05
    d = path(s + e) - path(s - e)
    Y = turn(Z, gauss(np.unwrap(np.arctan2(d[:, 0], -d[:, 1])), 10))
    p = mv(Y, r[i] * (1 - f[:, None]) + r[j] * f[:, None])
    p[:, :2] += q
    p[:, 2] += gauss(np.asarray(floor(q[:, 0], q[:, 1]), float), 14)
    G = blend(R[i], R[j], np.broadcast_to(f[:, None], (len(t), sk.n)))
    m = Motion(sk, t, p, Y[:, None] @ G, floor).calm_wrists().level_head()
    i = np.argmin(np.abs(t))
    m.place = (*q[i], float(floor(*q[i])), float(yaw_of(Y[i])))
    return m


def line(p0, p1, bend=0.0):
    """Path from p0 through p1 and straight on, bowed sideways by bend metres in between."""
    p0, p1 = np.array(p0, float), np.array(p1, float)
    length = np.linalg.norm(p1 - p0)
    d = (p1 - p0) / length
    n = np.array([-d[1], d[0]])
    return lambda s: p0 + d * np.asarray(s)[:, None] + n * (bend * np.sin(np.pi * np.clip(np.asarray(s) / length, 0, 1)) ** 2)[:, None]


# ---------------------------------------------------------------- still poses to build on
def _still(sk, seconds, at, yaw, height, pitch, floor):
    t = clock(seconds)
    n = len(t)
    R = np.tile(turn(Z, yaw) @ turn([1, 0, 0], pitch), (n, sk.n, 1, 1))
    m = Motion(sk, t, np.tile([at[0], at[1], float(floor(*at)) + height], (n, 1)), R, floor)
    m.place = (at[0], at[1], float(floor(*at)), yaw)
    return m


def feet(m, at, yaw, spots, knees):
    """Soles on the floor: spots {side: (x, y, turn of the toes)} seen from the person."""
    Y = turn(Z, yaw)
    for s, (x, y, out) in spots.items():
        k = 1 if s == "l" else -1
        for b in LEG[s][2:]:
            m.R[:, m.sk.index[b]] = turn(Z, yaw + k * out)
        p = Y @ np.array([x, y, 0.0]) + [at[0], at[1], 0]
        p[2] = m.floor(p[0], p[1]) + m.sk[f"foot_{s}"][2]
        keep = {b: m.bone(b).copy() for b in LEG[s][2:]}
        m.ik(LEG[s], p, pole=Y @ np.array([k * knees[0], knees[1], knees[2]]))
        for b, R in keep.items():
            m.R[:, m.sk.index[b]] = R
    return m


def _hang(m, bend=0.28, out=0.13):
    """Arms that hang down by themselves."""
    for s, x in (("l", 1), ("r", -1)):
        up, fore, hand = ARM[s]
        Y = turn(Z, yaw_of(m.bone("spine_03")))
        m.rot(up, arc(mv(m.bone(up), m.sk.lines[up]), mv(Y, np.array([x * out, 0.05, -1.0]))))
        m.rot(fore, arc(mv(m.bone(fore), m.sk.lines[fore]), mv(Y, np.array([x * out * 0.4, -bend, -1.0]))))
        m.rot(hand, turn(mv(m.bone(fore), m.sk.lines[fore]), np.full(len(m.t), -x * 0.55)))
    return m


def stand(sk, seconds, at=(0, 0), yaw=0.0, floor=0.0, width=0.11, step=0.02, drop=0.012, weight=0.25):
    """Standing with the weight a little on one leg (weight: -1 right to 1 left)."""
    yaw = np.radians(yaw)
    m = _still(sk, seconds, at, yaw, sk.H[0, 2] - drop, 0.0, surface(floor))
    m.root += turn(Z, yaw) @ np.array([weight * width * 0.5, 0, 0])
    Y = turn(Z, yaw)
    m.rot("pelvis", Y @ turn([0, 1, 0], np.full(len(m.t), weight * 0.05)) @ Y.T)
    m.rot("spine_01", Y @ turn([0, 1, 0], np.full(len(m.t), -weight * 0.05)) @ Y.T)
    m.lean(np.ones(len(m.t)), pitch=0.03)
    _hang(m)
    return feet(m, at, yaw, {"l": (width, -step, 0.16), "r": (-width, step, 0.20)}, (0.1, -1, 0))


def squat(sk, seconds, at=(0, 0), yaw=0.0, floor=0.0, lean=0.45, spread=0.15):
    """Squatting low on flat feet, the way people work and rest close to the ground; `at` is between the feet."""
    yaw, k = np.radians(yaw), sk.leg / 0.80
    m = _still(sk, seconds, at, yaw, 0.235 * k, 0.10, surface(floor))
    m.root += turn(Z, yaw) @ np.array([0, 0.13 * k, 0])
    m.lean(np.ones(len(m.t)), pitch=lean)
    m.rot("neck_01", turn(turn(Z, yaw) @ np.array([1.0, 0, 0]), np.full(len(m.t), -0.7 * lean)))
    _hang(m, bend=0.9)
    return feet(m, at, yaw, {"l": (spread, -0.10 * k, 0.38), "r": (-spread, -0.10 * k, 0.38)}, (0.42, -0.9, 1))


def sit(sk, seconds, seat=0.42, at=(0, 0), yaw=0.0, floor=0.0, lean=0.10, spread=0.12, forward=0.40, hands="thighs"):
    """Sitting on something `seat` metres high; `at` is below the hips. hands: "thighs" or None (hanging)."""
    yaw, k = np.radians(yaw), sk.leg / 0.80
    pelvis = seat + (sk.H[0, 2] - sk["thigh_l"][2]) + 0.075 * k
    m = _still(sk, seconds, at, yaw, pelvis, -0.10, surface(floor))
    m.lean(np.ones(len(m.t)), pitch=lean + 0.10)
    m.rot("neck_01", turn(turn(Z, yaw) @ np.array([1.0, 0, 0]), np.full(len(m.t), -lean)))
    _hang(m)
    feet(m, at, yaw, {"l": (spread, -forward * k, 0.14), "r": (-spread, -forward * k * 0.93, 0.18)}, (0.25, -0.7, 1))
    if hands == "thighs":
        P = m.P
        for s, x in (("l", 1), ("r", -1)):
            hip, knee = P[:, sk.index[f"thigh_{s}"]], P[:, sk.index[f"calf_{s}"]]
            a, b = sk[f"thigh_{s}"], sk[f"calf_{s}"]
            q = sk.V[: body.SKIN]
            q = q[(np.abs(q[:, 2] - (a * 0.30 + b * 0.70)[2]) < 0.02) & (np.sign(q[:, 0]) == x)]
            p = hip * 0.30 + knee * 0.70 + [0, 0, (a * 0.30 + b * 0.70)[1] - q[:, 1].min() + 0.032 * k]  # on top of the thigh
            m.reach(s, p, palm=(0, 0, -1), fingers=norm(knee - hip + turn(Z, yaw) @ np.array([-x * 0.12, 0, 0])), along=0.05)
    return m
