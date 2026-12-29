"""The heart of the race in one take without a cut, 8.8 seconds of film: the boat charges at the camera, the camera chases it through the
water that the screw throws up, time slows down while the boat flies over a wave, then the camera shoots up over the palms and dives into
Tam's eyes. The world runs on its own clock; Clock says which second of it belongs to a second of the film."""

import math
import bpy
import numpy as np
import race
import wash
from realkit import bl
from realkit.geo import Geo, rot, smooth, xform
from scipy.ndimage import gaussian_filter1d

LENGTH = 8.8
SLOW = (2.80, 3.10, 4.90, 5.15, 0.30)  # film seconds: time slows down from .. to, speeds up again from .. to; how slow it gets
WAVE = 2.85  # second of the world at which the bow meets the big wave
# The flight. film second | camera: metres before the middle of the boat, to the right, over the water | what it looks at, in the same
# measures | upright angle of view | roll (degrees)
PATH = np.array([
    (0.00, 15.0, 0.9, 0.45, 0.0, 0.0, 1.05, 34, 0),
    (0.80, 9.6, 1.3, 0.40, 0.0, 0.0, 1.00, 46, 2),
    (1.35, 5.6, 1.75, 0.50, 0.0, 0.0, 0.95, 66, 6),
    (1.65, 0.8, 2.05, 0.65, -1.0, 0.0, 0.95, 74, 10),
    (1.95, -4.4, 1.7, 0.85, 0.5, 0.0, 0.95, 74, 5),
    (2.22, -8.2, -0.7, 1.10, 2.6, 0.0, 0.90, 72, -3),
    (2.46, -7.2, -2.7, 1.20, 2.0, 0.0, 1.00, 71, -7),
    (2.70, -4.4, -3.4, 1.30, 1.2, 0.0, 1.15, 70, -8),
    (3.10, 1.2, -3.4, 1.85, 1.2, 0.0, 1.60, 66, -6),
    (3.65, 4.6, -2.9, 2.30, 0.8, 0.0, 1.95, 60, -4),
    (4.25, 6.8, -2.2, 1.90, 0.6, 0.0, 1.85, 56, 0),
    (4.55, 8.0, -0.6, 1.10, 0.4, 0.0, 1.75, 54, 3),
    (4.80, 7.3, 1.3, 0.60, 0.2, 0.0, 1.55, 60, 5),
    (5.15, 3.6, 3.0, 1.10, -0.6, 0.0, 1.10, 68, 9),
    (5.50, -2.6, 3.2, 4.60, 3.0, 0.0, 0.60, 74, 6),
    (5.95, -8.5, 1.2, 16.0, 13.0, 0.0, 0.00, 78, 0),
    (6.35, -7.0, -0.4, 17.0, 24.0, 0.0, 0.00, 80, -5),
    (6.72, -1.6, -0.2, 7.6, 18.0, 0.0, 0.00, 86, -4),
    (6.98, 2.3, 0.0, 2.3, 15.0, 0.0, -0.50, 94, 0),
    (7.30, 2.0, 0.0, 1.3, 14.0, 0.0, -0.80, 98, 0),
    (9.50, 2.0, 0.0, 1.3, 14.0, 0.0, -0.80, 98, 0),
])  # fmt: skip
INTO = 6.96, 7.24  # film seconds in which the camera slips into his eyes


class Clock:
    def __init__(self, slow=SLOW):
        a, b, c, d, low = slow
        self.u = np.linspace(-1.0, 12.0, 13001)
        self.rate = 1 - (1 - low) * smooth(a, b, self.u) * (1 - smooth(c, d, self.u))
        self.t = np.concatenate([[0], np.cumsum(0.5 * (self.rate[1:] + self.rate[:-1]) * np.diff(self.u))]) - 1.0

    def world(self, u):
        return float(np.interp(u, self.u, self.t))

    def film(self, t):
        return float(np.interp(t, self.t, self.u))

    def speed(self, u):
        return float(np.interp(u, self.u, self.rate))


def on_film(s, clock):
    """The scene is asked for seconds of the film and shows the second of the world that belongs to it. Shutter and streaks follow."""
    picture = s.picture

    def shown(u, *a, **k):
        s.rate, s.frame = clock.speed(u), int(round(u * s.fps))
        s.now = clock.world(u)
        return picture(s.now, *a, **k)

    s.picture, s.rate, s.clock = shown, 1.0, clock
    return s


def rolled(s, roll):
    """Lets the camera lean like something that flies. roll: second of the world -> degrees."""
    view = s._view

    def leaning(t, W, H):
        p, a, vf, M, R, f = view(t, W, H)
        q = math.radians(roll(t))
        c, k = math.cos(q), math.sin(q)
        M = np.array(M, float)
        x, y = M[:3, 0].copy(), M[:3, 1].copy()
        M[:3, 0], M[:3, 1] = c * x + k * y, c * y - k * x
        return p, a, vf, M, np.stack([M[:3, 0], M[:3, 1], -M[:3, 2]]), f

    s._view = leaning


def flight(s, me, tam, clock, v, side=lambda t: 0.0):
    """Path of the camera as a function of the second of the world. side: how far the boat keeps to the right."""
    from scipy.interpolate import PchipInterpolator

    U = np.linspace(-0.5, 9.4, 4753)
    K = PchipInterpolator(PATH[:, 0], PATH[:, 1:], axis=0)(np.clip(U, 0, None))
    K = gaussian_filter1d(K, 0.085 / (U[1] - U[0]), axis=0, mode="nearest")
    eyes = race.look_out(s, me, tam, vfov=98.0)
    # where the boat would be on calm water: the camera does not jump with it
    start = float(me.pose(0.0)[1, 3])

    def move(t):
        u = clock.film(t)
        k = [float(np.interp(u, U, K[:, i])) for i in range(8)]
        y = start + v * t
        place = lambda fore, right, up: np.array([float(s.track.mid(y + fore)) + side(t) + right, y + fore, up])
        p, q, vf = place(*k[:3]), place(*k[3:6]), k[6]
        w = float(smooth(*INTO, u))
        if w > 0:
            e, a, evf = eyes(t)
            far = np.linalg.norm(q - p)
            a = e + (a - e) / np.linalg.norm(a - e) * far
            p, q, vf = p + (e - p) * w, q + (a - q) * w, vf + (evf - vf) * w
        elif u > 5.2:  # the blow goes through the camera too
            q = q + np.array([0, 0, 0.25 * math.exp(-(u - 5.2) / 0.16) * math.sin((u - 5.2) * 46)])
        return p, q, vf

    s.camera(move=move)
    rolled(s, lambda t: float(np.interp(clock.film(t), U, K[:, 7])) * (1 - float(smooth(*INTO, clock.film(t)))))


# ---------------------------------------------------------------- white egrets that the noise drives out of the palms
class Egrets:
    def __init__(self, n=34, at=(0.0, 60.0, 5.0), since=4.4, seed=4):
        r = np.random.default_rng(seed)
        self.n, self.since = n, since
        self.P = np.asarray(at, float) + r.normal(0, 1, (n, 3)) * [7.0, 11.0, 1.4]
        self.v = np.stack([r.normal(0.6, 1.0, n), r.uniform(4.0, 7.0, n), r.uniform(1.6, 3.0, n)], 1)
        self.beat, self.phase, self.size = r.uniform(2.6, 3.4, n), r.uniform(0, 1, n), r.uniform(0.85, 1.15, n)
        g = Geo()
        body = [(0, 0.34, 0.0), (0.055, 0.10, 0.02), (-0.055, 0.10, 0.02), (0, 0.08, -0.06), (0, -0.42, 0.0), (0, 0.10, 0.07)]
        tris = [(0, 1, 5), (0, 5, 2), (0, 3, 1), (0, 2, 3), (4, 5, 1), (4, 2, 5), (4, 1, 3), (4, 3, 2)]
        self.body = np.array(body)
        # each wing: shoulder front and back, elbow front and back, tip
        F = [*tris, (6, 7, 8), (8, 7, 9), (8, 9, 10), (11, 13, 12), (13, 14, 12), (13, 15, 14)]
        white = bl.material("egret", lambda q: q.out(q.principled(Base_Color=(0.9, 0.9, 0.88, 1), Roughness=0.7, Emission_Color=(1, 0.98, 0.94, 1), Emission_Strength=0.35)))
        g.add(np.zeros((16 * n, 3)), (np.array(F)[None] + 16 * np.arange(n)[:, None, None]).reshape(-1, 3), mat=0)
        self.o = bl.obj("egrets", bl.mesh("egrets", g, [white], smooth=False), lightgroup="glow")

    def at(self, t):
        u = max(t - self.since, 0.0)
        X = self.P + self.v * u + [0, 0, -40.0 * (t < self.since)]
        a = 0.75 * np.sin(2 * np.pi * (self.beat * t + self.phase))
        b = 0.75 * np.sin(2 * np.pi * (self.beat * t + self.phase) - 0.9)
        V = np.zeros((self.n, 16, 3))
        V[:, :6] = self.body
        for side, first in ((1, 6), (-1, 11)):
            ex, ez = 0.24 * np.cos(a), 0.24 * np.sin(a)
            tx, tz = ex + 0.30 * np.cos(a * 0.5 + b), ez + 0.30 * np.sin(a * 0.5 + b)
            for i, (x, y, z) in enumerate(((0.03, 0.12, 0), (0.03, -0.10, 0), (ex, 0.15, ez), (ex, -0.11, ez), (tx, 0.0, tz))):
                V[:, first + i] = np.stack([side * (x + 0 * a), y + 0 * a, z + 0.04 + 0 * a], 1)
        h = np.arctan2(self.v[:, 0], self.v[:, 1])
        c, k = np.cos(h)[:, None], np.sin(h)[:, None]
        x, y = V[..., 0] * c + V[..., 1] * k, V[..., 1] * c - V[..., 0] * k
        V = np.stack([x, y, V[..., 2]], -1) * self.size[:, None, None] * 1.6 + X[:, None]
        self.o.data.vertices.foreach_set("co", V.astype(np.float32).ravel())
        self.o.data.update()


def far_land(s, y0, y1, n=420, seed=12):
    """What only the camera over the palms sees: orchards and coconut groves to the horizon, and roofs between them."""
    r = np.random.default_rng(seed)
    for _ in range(n):
        side, y = r.choice([-1, 1]), r.uniform(y0, y1)
        d = 24 + 260 * r.uniform() ** 1.7
        x = float(s.track.mid(y)) + side * d
        if r.uniform() < 0.42:
            s.tree("coconut", (x, y), r.uniform(0, 360), r.uniform(0.8, 1.25), int(r.integers(4)))
        else:
            s.tree("bank-tree", (x, y), r.uniform(0, 360), r.uniform(0.9, 1.7), int(r.integers(3)))


def open_sky(s, v, near=9.0):
    """Palms whose crowns would hang in the way of the camera are not planted, nor the nipa that would sweep across the lens when time slows
    down. Call it before the banks are planted."""
    plant, clock = s.tree, Clock()

    def way(a, b):
        u = np.linspace(a, b, 90)
        y = np.array([v * clock.world(q) for q in u]) + np.interp(u, PATH[:, 0], PATH[:, 1])
        return np.stack([[float(s.track.mid(q)) for q in y] + np.interp(u, PATH[:, 0], PATH[:, 2]), y], 1)

    paths = {"coconut": (way(5.2, 7.0), near), "nipa": (way(2.45, 3.35), 2.3)}

    def tree(kind, at, *a, **k):
        if kind in paths:
            path, room = paths[kind]
            if np.min(np.hypot(*(path - np.asarray(at, float)[:2]).T)) < room:
                return None
        return plant(kind, at, *a, **k)

    s.tree = tree


def wide_water():
    """The water is laid out along the view; the library makes it wide enough for a camera that looks ahead. This one looks down as well, and
    then the lower corners of the picture see far to the sides."""
    from realkit import water

    plain = water.surface

    def surface(waves, cam, fwd, vfov, aspect, *a, **k):
        f, hv = np.asarray(fwd, float) / np.linalg.norm(fwd), math.radians(vfov) / 2
        pitch, side = math.asin(f[2]), math.tan(hv) * aspect
        ahead = math.cos(pitch) + math.sin(pitch) * math.tan(hv)  # how far the lower edge of the picture reaches forward
        half = min(math.atan2(side, max(ahead, 0.05)) + 0.22, 1.35)
        low = vfov + 16  # and it reaches nearer to the camera: a wave that rises there would show its edge
        half = max(half, math.atan(side) * 1.22 + 0.05)
        return plain(waves, cam, fwd, low, math.tan((half - 0.05) / 1.22) / math.tan(math.radians(low) / 2), *a, **k)

    if plain.__name__ == "surface" and plain.__module__ == water.__name__:
        water.surface = surface


def floating(t, a, b, high):
    """How far something loose lifts off while the boat falls away under it: from second a to b, `high` metres at the top."""
    k = np.clip((np.asarray(t, float) - a) / (b - a), 0, 1)
    return high * np.sin(np.pi * k) ** 1.5
