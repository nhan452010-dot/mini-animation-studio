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

    def inked(self, P, width, colour, edge=5, dry=0.8, taper=(0.35, 0.9), wobble=1.5):
        """A coloured stroke with ink under it."""
        if self.age < 0.3:
            P = curve(np.asarray(P, float), 40)[: max(4, int(40 * (0.25 + self.age / 0.3 * 0.75)))][::3]
        c = self.count
        self.fills(self.bristles(P, width, dry, taper, wobble, edge), INK)
        self.count = c
        return self.stroke(P, width, colour, dry, taper, wobble)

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
        """Fire out of a pipe: tongues that lick, one colour inside the other. angle: degrees, 0 to the right, 90 up."""
        a = math.radians(angle)
        d, q = np.array([math.cos(a), -math.sin(a)]), np.array([math.sin(a), math.cos(a)])
        r = self.rng()
        for k, c in ((1.0, RED), (0.74, ORANGE), (0.48, YELLOW), (0.24, WHITE)):
            j = lambda x: x * (1 + 0.12 * r.normal())
            way = [(0.0, 0.50), (0.18, j(1.05)), (0.40, j(1.10)), (0.62, j(1.30)), (0.50, j(0.70)), (0.80, j(0.62)), (j(1.05), j(0.18)),
                   (0.78, j(-0.28)), (0.86, j(-0.80)), (0.55, j(-0.62)), (0.60, j(-1.20)), (0.34, j(-0.98)), (0.15, j(-0.95)), (0.0, -0.50)]  # fmt: skip
            P = np.array([np.array(at) + d * long * k * u + q * wide * k * v for u, v in way])
            self.shape(curve(P, 90), c, 6 if k == 1 else 0.1, 0.0)
        return self

    def bolt(self, at, size, angle=0, colour=YELLOW):
        P = np.array([(0.1, -1), (-0.45, 0.12), (-0.05, 0.08), (-0.25, 1), (0.5, -0.22), (0.08, -0.16), (0.42, -1)]) * size
        a = math.radians(angle)
        return self.shape(P @ np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]]) + at, colour, 5)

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
            self.inked([P[i], P[i + 1]], size * 0.17, colour, 4, dry=0, taper=(0.02, 0.02))
        return self

    def shock(self, at, r1=60, r2=95, sector=(200, 340), n=7, colour=WHITE, width=9):
        """Short strokes round a head: fright, surprise, a roar."""
        for a in np.radians(np.linspace(*sector, n)):
            d = np.array([math.cos(a), math.sin(a)])
            self.inked([np.array(at) + d * r1, np.array(at) + d * r2], width, colour, 3.5, dry=0.1, taper=(0.08, 0.8))
        return self

    def spiral(self, at, size, colour=INK, turns=2.6, width=5):
        a = np.linspace(0, turns * 2 * np.pi, 36)
        R = size * a / a[-1]
        return self.stroke(np.array(at) + np.stack([R * np.cos(a), R * np.sin(a)], 1), width, colour, 0, (0.05, 0.1), 0.6)

    def drops(self, at, n=9, sector=(200, 340), far=(60, 170), size=(8, 18), colour=CYAN):
        """Drawn water: tears that fly away from `at`."""
        r = self.rng(False)
        for a in np.radians(np.linspace(*sector, n) + r.uniform(-6, 6, n)):
            d, q = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
            c, s = np.array(at) + d * r.uniform(*far), r.uniform(*size)
            t = np.linspace(0, np.pi, 9)
            P = [c - d * s * 1.8, *[c + q * s * 0.62 * math.cos(b) + d * s * 0.75 * math.sin(b) for b in t]]
            self.shape(P, colour, 4, 0.6)
            self.stroke([c + q * s * 0.25 - d * s * 0.5, c + q * s * 0.28 + d * s * 0.15], s * 0.22, WHITE, 0, (0.1, 0.3), 0.2)
        return self

    def splash(self, P, high, colour=WHITE, n=11, lean=0.0, spread=0.55):
        """Drawn water that shoots up from the line P: strokes of the brush that curl over at the top, and drops."""
        r, s, Q = self.rng(False), self.rng(), curve(P, n)
        plan = []
        for i, q in enumerate(Q):
            o = (i / max(n - 1, 1) - 0.5) * 2
            h = high * r.uniform(0.6, 1.25) * (1 + 0.06 * s.normal())
            x = lean * h + o * spread * h
            tip = q + [x, -h]
            plan.append(([q, q + [0.22 * x, -0.45 * h], q + [0.62 * x, -0.86 * h], tip], r.uniform(0.22, 0.32) * high, tip))
        for way in (True, False):
            for K, w, tip in plan:
                c = self.count
                if way:
                    self.fills(self.bristles(K, w, 0.5, (0.02, 1.0), 0.8, 4.0), INK)
                else:
                    self.fills(self.bristles(K, w, 0.5, (0.02, 1.0), 0.8), colour)
                self.count = c + 1
            self.count -= len(plan) if way else 0
        for K, w, tip in plan[::2]:
            for _ in range(2):
                at = tip + np.array([r.uniform(-18, 18), r.uniform(-30, 6)])
                e = r.uniform(2.5, 6.0)
                self.dot(at, e + 2.6, INK).dot(at, e, colour)
        return self

    def puff(self, at, size, colour=(228, 224, 232), n=8):
        """A cloud of smoke."""
        r = self.rng()
        a = np.linspace(0, 2 * np.pi, 72, endpoint=False)
        R = size * (0.80 + 0.24 * np.abs(np.sin(a * n / 2 + r.uniform(-0.1, 0.1)))) * (1 + 0.03 * np.sin(2 * a))
        self.shape(np.array(at) + np.stack([R * np.cos(a), 0.82 * R * np.sin(a)], 1), colour, 5, 0.3)
        return self.stroke(np.array(at) + size * np.array([(-0.35, 0.05), (-0.1, 0.28), (0.25, 0.1)]), 4, INK, 0, (0.2, 0.4))

    def word(self, text, at, size, colour=YELLOW, angle=-8, edge=9, second=RED, grow=0.0):
        """Letters as if painted, each one a little askew. at: their middle. second: the colour that hangs under them. grow: each letter
        larger than the one before."""
        r, s, k = self.rng(False), self.rng(), self.k
        glyphs, x = [], 0.0
        for i, ch in enumerate(text):
            pt = size * (1 + grow * i) * r.uniform(0.92, 1.10)
            f = signs.font(signs.BRUSH, int(pt * k))
            glyphs.append((ch, f, x, r.uniform(-9, 9) + s.uniform(-1.5, 1.5), r.uniform(-0.06, 0.06) * size, pt))
            x += (f.getlength(ch) / k if ch != " " else 0.3 * pt) + edge * 0.35
        a = math.radians(angle)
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
                          spiral=("size",), drops=("far", "size"), splash=("high",), puff=("size",), word=("size", "edge"), inked=(), stroke=()).items():  # fmt: skip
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
