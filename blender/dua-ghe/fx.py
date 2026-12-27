"""Hand-drawn effects over finished pictures: brush strokes, speed lines, bursts, flames, graffiti, words, impact frames.

Every shape is drawn again for each value of `boil` with the same plan and another wobble, so at 12 drawings a second it lives like
animation made by hand. Places are in pixels of a picture 540 wide and 960 high; the size of the output does not matter."""

import math
import cv2
import numpy as np
from PIL import Image, ImageDraw
from realkit import signs

INK, WHITE = (18, 14, 20), (255, 252, 244)
RED, ORANGE, YELLOW, PURPLE, CYAN, PINK, LIME = (236, 38, 30), (255, 122, 20), (255, 221, 40), (150, 50, 240), (30, 214, 232), (255, 70, 150), (170, 240, 50)


def curve(P, n=60):
    P = np.asarray(P, float)
    m = len(P)
    if m == 2:
        return P[0] + (P[1] - P[0]) * np.linspace(0, 1, n)[:, None]
    t = np.linspace(0, m - 1, n)
    i = np.clip(t.astype(int), 0, m - 2)
    f = (t - i)[:, None]
    p = [P[np.clip(i + k, 0, m - 1)] for k in (-1, 0, 1, 2)]
    return 0.5 * (2 * p[1] + (p[2] - p[0]) * f + (2 * p[0] - 5 * p[1] + 4 * p[2] - p[3]) * f**2 + (3 * p[1] - p[0] - 3 * p[2] + p[3]) * f**3)


class Sheet:
    """A transparent sheet over the picture."""

    def __init__(self, picture, boil=0, over=2, t=None):
        """boil: number of the drawing. t: seconds since the shot began; None shows everything as it stands at the end."""
        self.t, self.g, self.age, self.calls = t, 1.0, 9.0, 0
        self.im = picture.convert("RGB")
        self.W, self.H = self.im.size
        self.k, self.boil = self.W / 540 * over, boil
        self.C = np.zeros((self.H * over, self.W * over, 3), np.float32)
        self.A = np.zeros(self.C.shape[:2], np.float32)
        self.count = 0

    # ---------------------------------------------------------------- when
    def at(self, t0, t1=99.0):
        """What follows appears at second t0 with a jump, too large for one drawing, too small for the next, and goes at t1."""
        if self.t is not None:
            self.age = a = self.t - t0
            self.g = 0.0 if a < -1e-3 or self.t >= t1 else 0.55 if a < 0.04 else 1.28 if a < 0.12 else 0.93 if a < 0.21 else 1.0
        return self

    def still(self):
        """What follows is there all the time."""
        self.g, self.age = 1.0, 9.0
        return self

    # ---------------------------------------------------------------- basics
    def rng(self, lively=True):
        """Chance: the plan of a shape (lively False) or its wobble in this drawing."""
        self.count += 1
        return np.random.default_rng([self.count, self.boil if lively else 999])

    def lay(self, mask, colour, alpha=1.0):
        rows, cols = np.flatnonzero(mask.any(1)), np.flatnonzero(mask.any(0))
        if len(rows):
            q = np.s_[rows[0] : rows[-1] + 1, cols[0] : cols[-1] + 1]
            m = mask[q].astype(np.float32) / 255 * alpha
            self.C[q] = self.C[q] * (1 - m[..., None]) + np.array(colour, np.float32) * m[..., None]
            self.A[q] = self.A[q] * (1 - m) + m
        return self

    def fills(self, shapes, colour, alpha=1.0):
        """Several closed shapes in one colour."""
        m = np.zeros(self.A.shape, np.uint8)
        for P in shapes:
            cv2.fillPoly(m, [np.round(np.asarray(P) * self.k * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
        return self.lay(m, colour, alpha)

    def fill(self, P, colour, alpha=1.0, wobble=1.2):
        """A closed shape."""
        return self.fills([np.asarray(P, float) + self.rng().normal(0, wobble, np.shape(P))], colour, alpha)

    def bristles(self, P, width, dry, taper, wobble, extra=0.0):
        """One pull of the brush as the ribbons that its hairs leave: they start and stop by themselves, so that both ends fray."""
        r, n = self.rng(), 80
        Q = curve(np.asarray(P, float) + r.normal(0, wobble, np.shape(P)), n)
        d = np.gradient(Q, axis=0)
        N = np.stack([-d[:, 1], d[:, 0]], 1) / np.maximum(np.linalg.norm(d, axis=1), 1e-6)[:, None]
        u = np.linspace(0, 1, n)
        w = np.clip(u / max(taper[0], 1e-3), 0, 1) ** 0.6 * np.clip((1 - u) / max(taper[1], 1e-3), 0, 1) ** 0.5 * width / 2
        m = int(np.clip(width * 0.75, 4, 22))
        out = []
        for i, o in enumerate(np.linspace(-1, 1, m)):
            a, b = int(n * r.uniform(0, 0.05 + 0.10 * dry)), int(n * (1 - r.uniform(0, 0.42) * dry * (0.4 + abs(o))))
            thick = 1.0 if r.uniform() > 0.30 * dry else 0.45
            side = o * (w + extra * np.clip(w / 3, 0, 1)) + np.interp(u, np.linspace(0, 1, 6), r.normal(0, width * 0.02, 6))
            h = (w / m * 1.35 + 0.35) * thick * np.clip((np.arange(n) - a) / 4, 0, 1) * np.clip((b - np.arange(n)) / 9, 0, 1) + extra * 0.55 * (w > 0.4)
            R = Q + N * side[:, None]
            out.append(np.concatenate([(R + N * h[:, None])[a:b], (R - N * h[:, None])[a:b][::-1]]))
        return out

    def stroke(self, P, width, colour=INK, dry=0.8, taper=(0.35, 0.9), wobble=1.5, alpha=1.0):
        """One pull of the brush. width: at its thickest; dry: how much its hairs part; taper: how long it comes and goes."""
        return self.fills(self.bristles(P, width, dry, taper, wobble), colour, alpha)

    def brush(self, P, width, colour, edge=5, dry=0.8, taper=(0.35, 0.9), wobble=1.5):
        """A coloured stroke with ink under it, with round, frayed ends."""
        c = self.count
        self.fills(self.bristles(P, width, dry, taper, wobble, edge), INK)
        self.count = c
        return self.stroke(P, width, colour, dry, taper, wobble)

    def spikes(self, S, colour, edge=5, under=RED, core=WHITE, hot=0.30):
        """Blades from their foot to a needle point: ink, a second colour that hangs under, the colour, a white-hot core.
        S: (way, width at the thickest, where along the way that is)."""

        def blade(way, w, top, grow=0.0, share=1.0, off=(0, 0)):
            Q = curve(np.asarray(way, float), 28)
            d = np.gradient(Q, axis=0)
            d /= np.maximum(np.linalg.norm(d, axis=1), 1e-6)[:, None]
            Q = Q + np.linspace(-0.6, 1.6, 28)[:, None] * d * grow + np.array(off)
            u = np.linspace(0, 1, 28)
            h = (np.where(u < top, (u / max(top, 1e-3)) ** 0.8, ((1 - u) / (1 - top)) ** 1.15) * w * share / 2 + grow * np.clip(8 * (1 - u), 0, 1) ** 0.7)[
                :, None
            ]
            N = np.stack([-d[:, 1], d[:, 0]], 1)
            return np.concatenate([Q + N * h, (Q - N * h)[::-1]])

        self.fills([blade(*q, grow=edge) for q in S], INK)
        if under is not None:
            self.fills([blade(*q, grow=edge * 0.45, off=(edge * 0.35, edge * 0.55)) for q in S], under)
        self.fills([blade(*q) for q in S], colour)
        return self.fills([blade(*q, share=hot) for q in S], core) if core is not None else self

    def inked(self, P, width, colour, edge=5, dry=0.8, taper=(0.35, 0.9), wobble=1.5):
        """A slash: one long blade along P with splinters that break off beside it."""
        P = curve(np.asarray(P, float), 40)
        if self.age < 0.3:
            P = P[: max(6, int(40 * (0.25 + self.age / 0.3 * 0.75)))]
        r, s = self.rng(False), self.rng()
        n, d = len(P), np.gradient(P, axis=0)
        N = np.stack([-d[:, 1], d[:, 0]], 1) / np.maximum(np.linalg.norm(d, axis=1), 1e-6)[:, None]
        top = float(np.clip(taper[0], 0.12, 0.6))
        S = [(P[::3] + s.normal(0, wobble * 0.6, P[::3].shape), width * 1.25, top)]
        for i in range(5 if width > 9 else 2):
            a = r.uniform(0.02, 0.62)
            b = min(a + r.uniform(0.22, 0.45), 1.0)
            i0, i1 = int(a * (n - 1)), max(int(b * (n - 1)), int(a * (n - 1)) + 3)
            Q = P[i0 : i1 + 1]
            side = r.choice([-1, 1]) * width * np.linspace(r.uniform(0.6, 1.1), r.uniform(1.2, 2.2), len(Q))
            S.append((Q + N[i0 : i1 + 1] * (side + s.normal(0, 1))[:, None], width * r.uniform(0.22, 0.45), 0.25))
        core = None if colour == WHITE else ORANGE if colour == RED else WHITE
        return self.spikes(S[::-1], colour, edge, under=RED if colour != RED else (150, 10, 20), core=core, hot=0.16)

    def shape(self, P, colour, edge=5, wobble=1.2):
        """A filled shape with an ink line round it whose thickness changes."""
        P = np.asarray(P, float) + self.rng().normal(0, wobble, np.shape(P))
        self.fills([P], colour)
        n, line = len(P), []
        for i in range(n):
            a, b = P[i], P[(i + 1) % n]
            w = edge * (0.75 + 0.45 * math.sin(i * 40 / n))
            d = (b - a) / max(np.linalg.norm(b - a), 1e-6)
            q = np.array([-d[1], d[0]]) * w / 2
            line.append([a - d * w * 0.3 + q, b + d * w * 0.3 + q, b + d * w * 0.3 - q, a - d * w * 0.3 - q])
        return self.fills(line, INK)

    # ---------------------------------------------------------------- the vocabulary
    def rush(self, at, n=26, inner=(250, 420), colours=(WHITE, WHITE, INK), width=(5, 20), sector=(0, 360), alpha=0.95):
        """Speed lines that shoot out of the vanishing point `at` to the edges."""
        r = self.rng(False)
        s = self.rng()
        for i in range(n):
            a = math.radians(sector[0] + (sector[1] - sector[0]) * (i + r.uniform(0, 0.8)) / n + s.uniform(-2.0, 2.0))
            d = np.array([math.cos(a), math.sin(a)])
            p, q = np.array(at) + d * (r.uniform(*inner) + s.uniform(-35, 35)), np.array(at) + d * 1250
            w = r.uniform(*width)
            side = np.array([-d[1], d[0]]) * w
            self.fill([p, q + side * 1.6, q - side * 1.6], colours[int(r.integers(len(colours)))], alpha, 0.6)
        return self

    def dashes(self, y, x=(-40, 580), n=14, slope=0.0, colours=(WHITE, CYAN, YELLOW), width=(4, 13), long=(120, 330)):
        """Lines of motion along the course. y: from, to."""
        r, s = self.rng(False), self.rng()
        for _ in range(n):
            p = np.array([r.uniform(*x), r.uniform(*y)]) + s.uniform(-14, 14, 2)
            L = r.uniform(*long)
            self.inked(
                [p, p + [L * 0.5, slope * L * 0.5 + s.uniform(-5, 5)], p + [L, slope * L]],
                r.uniform(*width),
                colours[int(r.integers(len(colours)))],
                3,
                dry=0.3,
                taper=(0.1, 0.9),
            )
        return self

    def burst(self, at, r1, r2, colour=YELLOW, back=RED, n=15, squash=0.8, dots=True):
        """The jagged star of the comics, two layers, with printed dots."""
        r, s = self.rng(False), self.rng()
        for k, c in ((1.22, back), (1.0, colour)):
            a = np.linspace(0, 2 * np.pi, 2 * n, endpoint=False) + r.uniform(-0.06, 0.06, 2 * n)
            R = np.where(np.arange(2 * n) % 2, r1, r2 * r.uniform(0.82, 1.2, 2 * n)) * k + s.uniform(-6, 6, 2 * n)
            self.shape(np.stack([at[0] + R * np.cos(a), at[1] + squash * R * np.sin(a)], 1), c, 6)
        if dots:
            for i in range(-9, 10):
                for j in range(-9, 10):
                    p = np.array([i * 13 + (j % 2) * 6.5, j * 11.0])
                    q = np.hypot(p[0], p[1] / squash) / r1
                    if q < 0.95:
                        self.dot(np.array(at) + p, 1.0 + 3.4 * q, ORANGE)
        return self

    def dot(self, at, r, colour, alpha=1.0):
        a = np.linspace(0, 2 * np.pi, 14, endpoint=False)
        return self.fill(np.array(at) + r * np.stack([np.cos(a), np.sin(a)], 1), colour, alpha, 0.15)

    def flame(self, at, angle, long, wide):
        """Fire out of a pipe: a bundle of whipping needle tongues, one colour inside the other, and sparks. angle: degrees, 0 to the right, 90 up."""
        a = math.radians(angle)
        r, s = self.rng(False), self.rng()
        n = 9
        plan = []
        for i, v in enumerate(np.linspace(-1, 1, n)):
            b = a - v * 0.62 + s.normal(0, 0.05)
            d, q = np.array([math.cos(b), -math.sin(b)]), np.array([math.sin(b), math.cos(b)])
            L = long * (1.55 - 0.85 * abs(v)) * (0.78 if i % 2 else 1.0) * (1 + 0.16 * s.normal())
            o = np.array(at) + np.array([math.sin(a), math.cos(a)]) * v * wide * 0.42
            plan.append((o, d, q * r.choice([-1, 1]) * L * 0.13 * (1 + 0.5 * s.normal()), L))
        order = sorted(range(n), key=lambda i: -plan[i][3])
        for k, c, w in ((1.0, INK, 1.0), (0.97, RED, 0.78), (0.74, ORANGE, 0.62), (0.52, YELLOW, 0.48), (0.30, WHITE, 0.32)):
            S = [([o - d * wide * 0.1, o + d * L * 0.33 * k + q * k, o + d * L * 0.68 * k - q * 0.8 * k, o + d * L * k * (1.06 if c == INK else 1.0) + q * 0.9 * k], wide * w, 0.26)
                 for o, d, q, L in (plan[i] for i in order)]  # fmt: skip
            self.spikes(S, c, 5.0 if c == INK else 0.0, None, None)
        d = np.array([math.cos(a), -math.sin(a)])
        return self.embers(np.array(at) + d * long * 1.0, long * 0.9, 12)

    def embers(self, at, far, n=14, size=(3, 9)):
        """Sparks and splinters of fire flung out round `at`; they fly on from drawing to drawing."""
        r = self.rng(False)
        for i in range(n):
            b, v = r.uniform(0, 2 * np.pi), (r.uniform() + self.boil / 7.0) % 1.0
            d = np.array([math.cos(b), math.sin(b) * 0.85 - 0.25])
            p, z = np.array(at) + d * far * (0.25 + 0.95 * v), r.uniform(*size) * (1.15 - 0.6 * v)
            self.spikes([([p, p + d * z * 2.0, p + d * z * 4.0], z, 0.3)], (YELLOW, ORANGE, RED)[i % 3], 2.0, None, None)
        return self

    def bolt(self, at, size, angle=0, colour=YELLOW):
        """Forked lightning that strikes down through `at`: it takes another way in every second drawing."""
        r = np.random.default_rng([self.count, self.boil // 2])
        self.count += 1
        a = math.radians(angle)
        turn = np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]])

        def zigzag(p, q, wide, m):
            u = np.linspace(0, 1, m)
            d = np.array(q, float) - p
            N = np.array([-d[1], d[0]]) / np.linalg.norm(d)
            j = np.where(np.arange(m) % 2, 1, -1) * r.uniform(0.6, 1.3, m) * wide
            j[0] = j[-1] = 0
            return p + d * u[:, None] + N * j[:, None]

        main = zigzag(np.array([0.25, -1.7]), np.array([-0.2, 1.8]), 0.24, 8)
        ways = [
            (main, 0.26),
            (zigzag(main[3], main[3] + np.array([0.95, 0.75]), 0.13, 5), 0.13),
            (zigzag(main[5], main[5] + np.array([-0.85, 0.55]), 0.11, 5), 0.11),
        for c, grow in ((INK, 5.5), (RED if colour != RED else ORANGE, 2.6), (colour, 0.0), (WHITE, None)):
            out = []
            for W, w in ways:
                Q = W * size
                d = np.gradient(Q, axis=0)
                N = np.stack([-d[:, 1], d[:, 0]], 1) / np.maximum(np.linalg.norm(d, axis=1), 1e-6)[:, None]
                h = np.linspace(1, 0.04, len(Q)) * w * size / 2
                h = (h * 0.35 if grow is None else h + grow * np.linspace(1, 0.5, len(Q)))[:, None]
                for i in range(len(Q) - 1):  # leg by leg: the corners stay sharp
                    e = (Q[i + 1] - Q[i]) / np.linalg.norm(Q[i + 1] - Q[i])
                    f = np.array([-e[1], e[0]])
                    x = 0.0 if grow is None else grow * 0.6
                    out.append(np.array([Q[i] - e * (h[i] * 0.5 + x) + f * h[i], Q[i + 1] + e * (h[i + 1] * 0.9 + x) + f * h[i + 1] * 0.6,
                                         Q[i + 1] + e * (h[i + 1] * 0.9 + x) - f * h[i + 1] * 0.6, Q[i] - e * (h[i] * 0.5 + x) - f * h[i]]) @ turn + at)  # fmt: skip
            self.fills(out, c)
        return self

    def star(self, at, size, colour=YELLOW, turn=0.0):
        a = np.arange(10) * np.pi / 5 - np.pi / 2 + turn
        R = np.where(np.arange(10) % 2, 0.45, 1.0) * size
        return self.shape(np.array(at) + np.stack([R * np.cos(a), R * np.sin(a)], 1), colour, 4)

    def crown(self, at, size, colour=YELLOW, tilt=-8):
        """The three-pointed crown of the graffiti walls, one line."""
        P = np.array([(-1, 0.5), (-1.12, -0.55), (-0.5, -0.05), (0, -0.85), (0.5, -0.05), (1.12, -0.55), (1, 0.5), (-1, 0.5)]) * size
        a = math.radians(tilt)
        P = P @ np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]]) + at
        for i in range(len(P) - 1):
            self.brush([P[i], P[i + 1]], size * 0.17, colour, 4, dry=0, taper=(0.02, 0.02))
        return self

    def shock(self, at, r1=60, r2=95, sector=(200, 340), n=7, colour=WHITE, width=9):
        """A crown of needles that burst away from `at`, long and short by turns: fright, a roar, a blow."""
        r, s = self.rng(False), self.rng()
        n = int(n * 1.7) + 1
        S = []
        for i, a in enumerate(np.radians(np.linspace(*sector, n))):
            a += r.uniform(-0.05, 0.05) + s.normal(0, 0.012)
            d, q = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
            L = (r2 - r1) * (r.uniform(1.7, 2.5) if i % 2 == 0 else r.uniform(0.8, 1.2)) * (1 + 0.10 * s.normal())
            o = np.array(at) + d * (r1 + r.uniform(-4, 8) + s.uniform(-3, 3))
            S.append(([o, o + d * L * 0.5 + q * L * 0.03, o + d * L], width * (1.25 if i % 2 == 0 else 0.85), 0.22))
        return self.spikes(S, colour, max(2.6, width * 0.30), under=RED if colour != RED else ORANGE, core=WHITE if colour != WHITE else None)

    def spiral(self, at, size, colour=INK, turns=2.6, width=5):
        a = np.linspace(0, turns * 2 * np.pi, 36)
        R = size * a / a[-1]
        return self.stroke(np.array(at) + np.stack([R * np.cos(a), R * np.sin(a)], 1), width, colour, 0, (0.05, 0.1), 0.6)

    def drops(self, at, n=9, sector=(200, 340), far=(60, 170), size=(8, 18), colour=CYAN):
        """Drawn water: sharp splinters that fly away from `at`."""
        r, s = self.rng(False), self.rng()
        S = []
        for a in np.radians(np.linspace(*sector, n) + r.uniform(-6, 6, n)):
            d = np.array([math.cos(a), math.sin(a)])
            c, z = np.array(at) + d * (r.uniform(*far) + s.uniform(-4, 4)), r.uniform(*size)
            S.append(([c + d * z * 1.2, c, c - d * z * 3.2], z * 1.05, 0.30))
        return self.spikes(S, colour, 3.4, None, WHITE)

    def splash(self, P, high, colour=WHITE, n=11, lean=0.0, spread=0.55):
        """Drawn water that shoots up from the line P: claws that end in needles, and splinters."""
        r, s, n = self.rng(False), self.rng(), int(n * 1.7)
        S, tips = [], []
        for i, q in enumerate(curve(P, n)):
            o = (i / max(n - 1, 1) - 0.5) * 2
            h = high * (r.uniform(1.0, 1.7) if i % 2 == 0 else r.uniform(0.45, 0.8)) * (1 + 0.08 * s.normal())
            x = lean * h + o * spread * h
            tip = q + [x, -h]
            S.append(([q + [0, 6], q + [0.18 * x, -0.45 * h], q + [0.55 * x, -0.82 * h], tip], r.uniform(0.20, 0.30) * high, 0.18))
            tips.append((tip, np.array([x, -h]) / np.hypot(x, h)))
        self.spikes(sorted(S, key=lambda q: q[0][3][1]), colour, 4.5, None if colour == WHITE else PURPLE, WHITE if colour != WHITE else (190, 235, 245))
        F = []
        for tip, d in tips[::2]:
            c, z = tip + d * r.uniform(10, 34) + r.uniform(-10, 10, 2), r.uniform(4, 8)
            F.append(([c - d * z, c, c + d * z * 2.6], z, 0.3))
        return self.spikes(F, colour, 2.8, None, None)

    def puff(self, at, size, colour=(92, 86, 104), n=11):
        """A cloud of black smoke that bursts: ragged points outside, fire in the middle."""
        r, s = self.rng(False), self.rng()
        a = np.linspace(0, 2 * np.pi, 2 * n, endpoint=False) + r.uniform(-0.08, 0.08, 2 * n)
        R = np.where(np.arange(2 * n) % 2, 0.72, r.choice([1.05, 1.25, 1.6], 2 * n)) * (1 + 0.05 * s.normal(0, 1, 2 * n))
        E = np.stack([np.cos(a) * R, 0.85 * np.sin(a) * R], 1) * size
        far = E / np.linalg.norm(E, axis=1)[:, None]
        for c, k, more in ((INK, 1.0, 6.0), (colour, 1.0, 0.0), (RED, 0.66, 0.0), (YELLOW, 0.36, 0.0)):
            self.fills([np.array(at) + E * k + far * more], c)
        return self

    def word(self, text, at, size, colour=YELLOW, angle=-8, edge=9, second=RED, grow=0.0, plate=None):
        """Letters as if painted, each one a little askew. at: their middle. second: the colour that hangs under them. grow: each letter
        larger than the one before. plate: colour of a burst of needles behind them."""
        r, s, k = self.rng(False), self.rng(), self.k
        glyphs, x = [], 0.0
        for i, ch in enumerate(text):
            pt = size * (1 + grow * i) * r.uniform(0.92, 1.10)
            f = signs.font(signs.BRUSH, int(pt * k))
            glyphs.append((ch, f, x, r.uniform(-9, 9) + s.uniform(-1.5, 1.5), r.uniform(-0.06, 0.06) * size, pt))
            x += (f.getlength(ch) / k if ch != " " else 0.3 * pt) + edge * 0.35
        a = math.radians(angle)
        if plate is not None:
            m = 34
            b = np.linspace(0, 2 * np.pi, 2 * m, endpoint=False) + r.uniform(-0.035, 0.035, 2 * m)
            out = np.where(np.arange(2 * m) % 2, 1.0, r.choice([1.22, 1.38, 1.75], 2 * m)) * (1 + 0.025 * s.normal(0, 1, 2 * m))
            E = np.stack([np.cos(b) * (x * 0.53 + size * 0.10), np.sin(b) * size * 0.72], 1)
            far = E / np.linalg.norm(E, axis=1)[:, None]
            for c, more, scale in ((INK, 7.0, 1.0), (plate, 0.0, 1.0), (ORANGE if plate == RED else RED, 0.0, 0.86)):
                Q = E * scale + far * ((out - 1) * size * 0.75 * scale + more * (1 + 1.2 * (out > 1)))[:, None]
                self.fills([Q @ np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]]) + at], c)
        layers = [Image.new("L", (self.A.shape[1], self.A.shape[0]), 0) for _ in range(3)]
        for ch, f, dx, turn, dy, pt in glyphs:
            if ch == " ":
                continue
            m = int(pt * k * 2.4)
            u = dx + f.getlength(ch) / k / 2 - x / 2
            c = np.array([at[0] + u * math.cos(a) - dy * math.sin(a), at[1] + u * math.sin(a) + dy * math.cos(a)]) * k
            for layer, stroke, off in ((0, edge, 0), (1, edge * 0.15, edge * 0.55), (2, 0, 0)):
                g = Image.new("L", (m, m), 0)
                ImageDraw.Draw(g).text((m / 2, m / 2), ch, font=f, fill=255, anchor="mm", stroke_width=int(stroke * k))
                g = g.rotate(-angle - turn, resample=Image.BICUBIC)
                if layer == 0:
                    g2 = Image.new("L", (m, m), 0)
                    g2.paste(g, (0, 0))
                    g2.paste(255, (int(edge * 0.6 * k), int(edge * 0.6 * k)), g.crop((0, 0, m - int(edge * 0.6 * k), m - int(edge * 0.6 * k))))
                    g = g2
                p = (int(c[0] - m / 2 + off * k * 0.6), int(c[1] - m / 2 + off * k * 0.6))
                layers[layer].paste(255, p, g)
        for _ in range(int(7 + size / 12)):  # spatters of the can
            u, v = r.uniform(-0.58, 0.58) * x, r.choice([-1, 1]) * r.uniform(0.50, 0.85) * size
            self.dot(
                (at[0] + u * math.cos(a) - v * math.sin(a), at[1] + u * math.sin(a) + v * math.cos(a)), r.uniform(1.5, 6.0), (INK, second)[int(r.integers(2))]
            )
        for q, c in zip(layers, (INK, second, colour)):
            self.lay(np.asarray(q), c)
        return self

    def eyes(self, root, to, size, look=(-0.5, -0.4), gap=(0.25, 1.0)):
        """Two eyeballs that shoot out of a head on their strings: the oldest joke of the cartoons. root: the eye in the picture; to: the
        middle between the balls at rest; size: their radius; look: where the pupils stand, -1 to 1. They overshoot, swing back and tremble."""
        s, q = self.rng(), self.age
        out = 1.0 if q > 5 else float(np.clip(1 - math.exp(-q * 9) * math.cos(q * 17), 0, 1.45))
        big = 0.45 + 0.55 * min(out, 1.15)
        root, to = np.array(root, float), np.array(to, float)
        d = to - root
        g = np.array(gap) * size * 1.02
        for sign, k in ((-1, 0.90), (1, 1.0)):  # the far one first
            r = size * k * big
            c = root + d * out * (1.10 if sign < 0 else 0.96) + sign * g * 0.92 * big + s.normal(0, 1.4, 2)
            e = root + sign * np.array([0.5, 2.0])
            m = (c - e) * 0.5 + e + np.array([0, 0.35 * size * sign])
            way = curve([e, e * 0.6 + m * 0.4 + [0, -4], m + [0, 5], c], 40)
            self.stroke(way, size * 0.44, INK, 0, (0.01, 0.01), 0.0).stroke(way, size * 0.26, (255, 120, 120), 0, (0.01, 0.01), 0.0)
            a = np.linspace(0, 2 * np.pi, 40, endpoint=False)
            ring = lambda R, squeeze=1.0: np.stack([np.cos(a) * R * squeeze, np.sin(a) * R], 1)
            self.fill(c + ring(r + size * 0.13), INK, wobble=0.5).fill(c + ring(r), WHITE, wobble=0.3)
            for b in np.radians([20, 62, 100, 140, 200, 318, 350]) + 0.4 * sign:  # veins
                f, n = np.array([math.cos(b), math.sin(b)]), np.array([-math.sin(b), math.cos(b)])
                V = [c + f * r * 0.97, c + f * r * 0.80 + n * r * 0.07, c + f * r * 0.68 - n * r * 0.05, c + f * r * 0.54 + n * r * 0.04]
                self.stroke(V, size * 0.085, RED, 0, (0.01, 1.0), 0.4)
            p = c + np.array(look) * r * 0.55 + s.normal(0, 0.8, 2)
            self.fill(p + ring(r * 0.33), INK, wobble=0.2).fill(p + r * np.array([-0.10, -0.13]) + ring(r * 0.11), WHITE, wobble=0.1)
        return self

    def finish(self):
        """The picture with the sheet on it."""
        C = cv2.resize(self.C * 1.0, (self.W, self.H), interpolation=cv2.INTER_AREA)
        A = cv2.resize(self.A, (self.W, self.H), interpolation=cv2.INTER_AREA)[..., None]
        return Image.fromarray(np.clip(np.asarray(self.im, np.float32) * (1 - A) + C, 0, 255).astype(np.uint8))


def _timed(name, sizes):
    """The vocabulary obeys at(): nothing before its time, and its sizes jump. Each call has its own chance, whatever came before."""
    plain = getattr(Sheet, name)
    import inspect

    sign = inspect.signature(plain)

    def drawn(self, *a, **k):
        self.calls += 1
        if self.g <= 0:
            return self
        inside, self.inside = getattr(self, "inside", False), True
        if not inside:
            self.count = 1000 * self.calls
            b = sign.bind(self, *a, **k)
            b.apply_defaults()
            for q in sizes:
                v = b.arguments[q]
                b.arguments[q] = tuple(x * self.g for x in v) if isinstance(v, tuple) else v * self.g
            plain(*b.args, **b.kwargs)
        else:
            self.calls -= 1
            plain(self, *a, **k)
        self.inside = inside
        return self

    drawn.__doc__ = plain.__doc__
    setattr(Sheet, name, drawn)


for _name, _sizes in dict(rush=(), dashes=(), burst=("r1", "r2"), flame=("long", "wide"), bolt=("size",), star=("size",), crown=("size",), shock=("r1", "r2"),
                          spiral=("size",), drops=("far", "size"), splash=("high",), puff=("size",), word=("size", "edge"), inked=(), stroke=(), eyes=(), embers=("far",)).items():  # fmt: skip
    _timed(_name, _sizes)


def impact(picture, at, paper=WHITE, ink=INK, spot=RED, boil=0, negative=False):
    """An impact frame: the picture for a moment as two inks, with a wedge of lines round the blow."""
    im = np.asarray(picture.convert("RGB"), np.float32) / 255
    g = cv2.GaussianBlur(im @ np.array([0.3, 0.55, 0.15], np.float32), (0, 0), 1.0)
    level = cv2.GaussianBlur(g, (0, 0), im.shape[1] * 0.05)
    k = np.clip((g - level * 0.75 - 0.10) / 0.05 + 0.5, 0, 1)
    if negative:
        k = 1 - k
    y, x = np.mgrid[0 : im.shape[0], 0 : im.shape[1]]
    d = np.hypot(x / im.shape[1] * 540 - at[0], y / im.shape[1] * 540 - at[1])
    near = np.clip((d - 120) / 200, 0, 1)
    base = np.array(paper) * (near[..., None]) + np.array(spot) * (1 - near[..., None])
    out = np.array(ink) * (1 - k[..., None]) + base * k[..., None]
    s = Sheet(Image.fromarray(out.astype(np.uint8)), boil)
    return s.rush(at, 34, (260, 420), (ink, ink, paper), (6, 26)).finish()
