"""Faces that act: moods that come and go, blinks, restless eyes, brows that follow the voice. Everything is seeded.

face = Face(motion.t, seed=3)
face.feel("happy", 0, 2.5).feel("surprised", 2.5, 4).say(speech)
face.at(i)       # expression weights and gaze at step i, for Figure.pose()"""

import numpy as np
from scipy.ndimage import gaussian_filter1d as gauss
from ..geo import smooth
from . import head

MOODS = {
    "neutral": {},
    "friendly": dict(mouthSmile=0.30, mouthDimple=0.10, cheekSquint=0.18, eyeSquint=0.06, browInnerUp=0.06),
    "happy": dict(mouthSmile=0.62, mouthDimple=0.22, cheekSquint=0.50, eyeSquint=0.20, browInnerUp=0.12, mouthUpperUp=0.10, jawOpen=0.05),
    "laughing": dict(
        mouthSmile=0.92,
        cheekSquint=0.90,
        jawOpen=0.40,
        eyeSquint=0.55,
        browInnerUp=0.25,
        mouthUpperUp=0.32,
        browOuterUp=0.18,
        noseSneer=0.12,
    ),
    "surprised": dict(jawOpen=0.42, browInnerUp=0.85, browOuterUp=0.80, eyeWide=0.75, mouthFunnel=0.18),
    "worried": dict(browInnerUp=0.75, browDown=0.18, mouthFrown=0.30, mouthPress=0.18, eyeSquint=0.10, mouthShrugLower=0.18),
    "sad": dict(browInnerUp=0.80, mouthFrown=0.55, mouthShrugLower=0.35, eyeBlink=0.18, cheekSquint=0.10),
    "angry": dict(browDown=0.90, eyeSquint=0.35, noseSneer=0.45, mouthPress=0.35, mouthFrown=0.35, jawForward=0.15),
    "shouting": dict(browDown=0.75, eyeWide=0.20, noseSneer=0.45, jawOpen=0.55, mouthStretch=0.35, mouthLowerDown=0.45, mouthUpperUp=0.30),
    "disgusted": dict(noseSneer=0.80, browDown=0.45, mouthUpperUp=0.35, mouthFrown=0.35, eyeSquint=0.40, cheekSquint=0.30),
    "doubtful": dict(
        browOuterUp_L=0.75, browInnerUp_L=0.30, browDown_R=0.55, eyeSquint_R=0.35, mouthPress=0.20, mouthLeft=0.25, mouthFrown_R=0.2
    ),
    "thinking": dict(browDown=0.25, eyeSquint=0.22, mouthPucker=0.30, mouthLeft=0.30, browOuterUp_R=0.25),
    "sly": dict(
        mouthSmile_L=0.55, mouthSmile_R=0.18, cheekSquint_L=0.40, eyeSquint=0.35, browOuterUp_L=0.35, browDown_R=0.20, mouthDimple_L=0.3
    ),
    "embarrassed": dict(mouthSmile=0.35, mouthPress=0.45, browInnerUp=0.60, eyeSquint=0.20, cheekSquint=0.25, mouthStretch=0.20),
    # for comedy: broader than life, from the clip "Treo gi ban nay"
    "deadpan": dict(eyeSquint=0.30, mouthPress=0.35, browInnerUp=0.10, mouthFrown=0.15, eyeBlink=0.22),
    "blissful": dict(eyeBlink=1.0, mouthSmile=0.75, cheekSquint=0.5, browInnerUp=0.55, browOuterUp=0.3),
    "panicked": dict(eyeWide=1.0, browInnerUp=0.9, browOuterUp=0.9, jawOpen=0.55, mouthStretch=0.5),
    "caught": dict(eyeWide=0.9, browInnerUp=1.0, browOuterUp=0.6, mouthPress=0.5, mouthFrown=0.3),
    "enchanted": dict(browInnerUp=0.9, browOuterUp=0.6, eyeWide=0.45, mouthSmile=0.65),
    "pleading": dict(browInnerUp=1.0, mouthSmile=0.45, mouthPress=0.2, cheekSquint=0.3),
    "glaring": dict(browDown_L=1.0, browOuterUp_R=0.9, mouthFrown=0.6, mouthPress=0.4, eyeSquint_L=0.4, eyeWide_R=0.5),
    "bored": dict(browOuterUp_L=0.8, browDown_R=0.3, mouthFrown=0.4, eyeSquint=0.2),
    "sour": dict(mouthFrown=0.7, browDown=0.5, mouthPress=0.4, eyeSquint=0.3, noseSneer=0.2),
    "crushed": dict(mouthFrown=0.9, browInnerUp=1.0, mouthShrugLower=0.6, eyeBlink=0.25, jawOpen=0.05),
    "salesman": dict(mouthSmile=1.0, mouthStretch=0.4, mouthUpperUp=0.5, browInnerUp=0.9, cheekSquint=0.5, jawOpen=0.06),
    "brave": dict(
        browInnerUp=1.0, mouthSmile=0.42, mouthPress=0.35, mouthShrugLower=0.45, eyeWide=0.25, mouthFrown=0.25
    ),  # smiles through tears
}
MOUTH = ("jaw", "mouth")


class Face:
    """Expression weights over the seconds t (the clock of a Motion)."""

    def __init__(self, t, seed=0, blinks=0.28, life=1.0):
        """blinks: how many a second besides those that come with a jump of the eyes; None for only those of blink(), where a joke needs
        open eyes at the moment they find something. life: size of the small movements that never stop."""
        self.t, self.seed, self.rate, self.life = np.asarray(t, float), seed, blinks, life
        self.rng = np.random.default_rng(seed + 311)
        self.moods, self.speeches, self.extra, self.forced = [], [], [], []
        self.gaze = np.zeros((len(self.t), 2))
        self._w = None

    # -------------------------------------------------------- what happens
    def feel(self, mood, a=None, b=None, amount=1.0, ease=0.30, ease_out=None):
        """A mood of MOODS (or a dictionary of weights) from second a to b."""
        self.moods.append((MOODS[mood] if isinstance(mood, str) else mood, self._span(a, b, ease, ease_out) * amount))
        self._w = None
        return self

    def say(self, speech, brows=1.0):
        """Speak. brows: how much they follow the voice."""
        self.speeches.append((speech, brows))
        self._w = None
        return self

    def blink(self, second, length=1.0):
        self.forced.append((second, length))
        self._w = None
        return self

    def look(self, gaze):
        """Gaze of a Motion after its look() calls: degrees (left, up) per step."""
        self.gaze = np.asarray(gaze, float)
        self._w = None
        return self

    def _span(self, a, b, ease, ease_out=None):
        if a is None:
            return np.ones(len(self.t))
        w = smooth(a - ease, a, self.t)
        return w if b is None else w * (1 - smooth(b, b + (ease if ease_out is None else ease_out), self.t))

    # -------------------------------------------------------- putting it together
    def _solve(self):
        names = {n: i for i, n in enumerate(head.expression_names())}
        t, n = self.t, len(self.t)
        rng = np.random.default_rng(self.seed + 311)
        X = np.zeros((n, len(names) + 1))

        def put(name, curve, how=np.add):
            for q in (name,) if name in names else (f"{name}_L", f"{name}_R"):
                X[:, names[q]] = how(X[:, names[q]], curve)

        spoken = [(s, k, s.curves(t)) for s, k in self.speeches]
        talk = np.max([c["talk"] for _, _, c in spoken], 0) if spoken else np.zeros(n)
        talk = gauss(talk, 6)
        wave = lambda lo, hi: sum(np.sin(2 * np.pi * rng.uniform(lo, hi) * t + rng.uniform(0, 6.28)) for _ in range(3)) / 2.2
        for mood, w in self.moods:
            for k, v in mood.items():
                keep = 1.0
                if k == "jawOpen":
                    keep = 1 - 0.9 * talk
                elif k.startswith(MOUTH):
                    keep = 1 - (0.35 if "Smile" in k or "Frown" in k else 0.6) * talk
                put(k, v * w * keep * (1 + 0.08 * self.life * wave(0.15, 0.5)))
        for s, brows, c in spoken:
            for k, v in c.items():
                if k == "tongueUp":
                    X[:, -1] = np.maximum(X[:, -1], v)
                elif k != "talk":
                    put(k, v)
            for q, size in s.accents(0.22):
                w = np.exp(-(((t - q + 0.05) / 0.16) ** 2)) * size * brows
                put("browInnerUp", 0.22 * w)
                put("browOuterUp", 0.20 * w)
        life = self.life
        for k, a in (("browInnerUp", 0.03), ("browDown", 0.02), ("eyeSquint", 0.025), ("mouthPress", 0.03), ("cheekSquint", 0.02)):
            for side in "LR":
                put(f"{k}_{side}", a * life * (0.5 + 0.5 * wave(0.08, 0.4)))
        gaze = self._eyes(rng)
        lids = self._lids(rng, gaze)
        closed = X[:, names["eyeBlink_L"]].copy()
        for side in "LR":
            i = names[f"eyeBlink_{side}"]
            X[:, i] = np.maximum(X[:, i], lids)
            wide = names[f"eyeWide_{side}"]
            X[:, wide] *= 1 - np.maximum(lids, closed)
            X[:, names[f"eyeSquint_{side}"]] *= 1 - 0.7 * lids
        self._names, self._w, self._g = list(names), np.clip(X, 0, 1.15), gaze

    def _eyes(self, rng):
        """The eyes jump in small steps instead of resting on one spot."""
        t, out = self.t, self.gaze.copy()
        jump = np.zeros((len(t), 2))
        at = t[0]
        while at < t[-1]:
            jump[t >= at] = rng.normal(0, 1, 2) * [1.3, 0.8] * self.life
            at += rng.uniform(0.35, 1.5)
        return out + gauss(jump, 1.2, axis=0)

    def _lids(self, rng, gaze):
        t = self.t
        times = list(self.forced)
        at = t[0] + rng.uniform(0.3, 1.5)
        while self.rate and at < t[-1]:
            times.append((at, 1.0))
            at += rng.gamma(4.0, 0.25 / self.rate) + 0.35
        turn = np.abs(np.gradient(gauss(gaze[:, 0], 4))) * 120
        turn *= self.rate is not None
        for i in np.flatnonzero((turn[1:-1] > 90) & (turn[1:-1] >= turn[:-2]) & (turn[1:-1] > turn[2:])) + 1:
            times.append((t[i] - 0.02, 1.0))  # a big turn of the eyes comes with a blink
        times.sort()
        w, last = np.zeros(len(t)), -9.0
        for q, length in times:
            if q - last < 0.35:
                continue
            last = q
            down, shut, up = 0.065, 0.035 * length, 0.16
            w = np.maximum(w, smooth(q, q + down, t) * (1 - smooth(q + down + shut, q + down + shut + up, t)))
        return w

    def curves(self):
        """(expression weights, gaze) for all steps."""
        if self._w is None:
            self._solve()
        return self._w, self._g

    def at(self, i):
        """(expression weights, gaze in degrees) at step i."""
        x = self.curves()[0][i]
        e = {self._names[k]: float(x[k]) for k in np.flatnonzero(x[:-1] > 1e-3)}
        if x[-1] > 1e-3:
            e["tongueUp"] = float(x[-1])
        return e, tuple(self._g[i])
