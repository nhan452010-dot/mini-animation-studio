"""What the boat race comedy needs besides the REALISTIC library: a canal that bends, boats that race along it, the eyes of a passenger,
spray, motion blur of the camera, racing gear, gates with banners, a crowd and grandmother's kitchen."""

import math
import numpy as np
import bpy
from realkit import Scene, bl, signs
from realkit.delta import materials, timber
from realkit.delta.bank import River
from realkit.delta.market import steers
from realkit.geo import Geo, box, fbm, grid_quads, icosphere, rot, tube, xform
from realkit.people import acting, cast, clothes, fabrics, hair, headwear
from chop import Chop
from scipy.spatial import cKDTree

G = 9.81
noise = lambda t, f, k: float(fbm(np.array([[t * f, k, 0.2]]), 2)[0])

# ---------------------------------------------------------------- paint
PAINT = dict(racered=(0.62, 0.035, 0.025), raceyellow=(0.75, 0.42, 0.02), raceblue=(0.02, 0.13, 0.55), racewhite=(0.70, 0.70, 0.66))
for _name, _c in PAINT.items():
    materials.TABLE["small-" + _name] = lambda n, c=_c: materials.painted(n, c, wear=0.05, plank=0.0, rough=0.22, fade=0.05)
materials.SMALL = (*materials.SMALL, *PAINT)
# the floor of a hull is close to the eyes here: boards with seams instead of one long grain
materials.TABLE["inner"] = lambda n: materials.wood(n, (0.085, 0.058, 0.038), (0.24, 0.17, 0.11), 0.35, scale=0.45, plank=0.155)


# ---------------------------------------------------------------- the canal
class Track(River):
    """A canal along +y. half: metres from the middle to the water's edge. bend: metres it swings to either side, every `wave` metres."""

    def __init__(self, half=4.3, bend=3.2, wave=74.0, start=4.0):
        super().__init__(left=half, right=half)
        self.half, self.bend, self.k, self.start = half, bend, 2 * math.pi / wave, start
        self.boats = []  # those that follow it

    def mid(self, y):
        return self.bend * np.sin(self.k * (np.asarray(y, float) - self.start))

    def slope(self, y):
        return self.bend * self.k * np.cos(self.k * (np.asarray(y, float) - self.start))

    def height(self, x, y):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        return super().height(x - self.mid(y), y)

    def bank(self, side, y, off=0.0):
        """A place on the bank, `off` metres behind the water's edge."""
        return float(self.mid(y)) + side * (float(self.edge(side, y)) + off), y


def canal(track, seconds=2.0, sky="morning", **options):
    s = Scene(sky=sky, seconds=seconds, wind=(0.5, -0.6), size=(1080, 1920), **{"grain": 0.010, "exposure": 1.55, **options})
    s.sky = dict(s.sky, az=-165, el=58, fill=1.5)  # high sun from behind falls into the canal between the palms
    s.ground("mud", height=track.height, grass=9000, reach=60.0).water("river")
    s.track = track
    return s


def green(s, y0, y1, homes=((18, 1), (33, -1), (47, 1), (66, -1), (84, 1), (101, -1), (120, 1)), clear=(), skip=(), seed=5):
    """Nipa and coconut palms on both banks. homes: (y, side) of houses on stilts. clear: (y0, y1, side) kept free, for people.
    skip: (y, side) of single plants that would sweep across the lens."""
    r, track = np.random.default_rng(seed), s.track
    for i, (y, side) in enumerate(homes):
        s.house("stilt-house" if i % 3 != 2 else "river-shed", track.bank(side, y, 1.6), yaw=-90 * side, variant=i)
    for side in (-1, 1):

        def put(name, n, y, off, lo, hi):
            how = track.bank(side, y, off), r.uniform(0, 360), r.uniform(lo, hi), int(r.integers(n))
            if not any(abs(y - h) < 0.2 and q == side for h, q in skip):
                s.tree(name, *how)

        def free(y):
            return all(abs(y - h) > 4.3 or q != side for h, q in homes) and not any(a < y < b and q == side for a, b, q in clear)

        y = y0
        while y < y1:
            y += r.uniform(1.0, 1.9)
            if free(y):
                put("nipa", 4, y, r.uniform(-0.5, 0.5), 0.6, 1.05)
                put("nipa", 4, y + 0.7, r.uniform(1.6, 3.2), 0.8, 1.2)
        y = y0
        while y < y1:
            y += r.uniform(5, 10)
            if free(y):
                put("coconut", 4, y, r.uniform(1.5, 4.0), 0.75, 1.1)
            put("bank-tree", 3, y, r.uniform(9, 20), 0.9, 1.4)
            put("bank-tree", 3, y + 4, r.uniform(8, 24), 0.9, 1.4)


def weeds(s, *rafts):
    """Water hyacinth. rafts: (y, metres from the middle, plants)."""
    for y, dx, n in rafts:
        s.hyacinth((float(s.track.mid(y)) + dx, y), n, 0.45)


# ---------------------------------------------------------------- boats
def hollow(b, V):
    """Push the water mesh down where it would stand in the hull. The library does it for calm water; here waves reach up the planks."""
    h = b.hull.h
    i = np.flatnonzero((np.abs(V[:, :2] - b.M[:2, 3]) < b.L * 0.56).all(1))
    q = (V[i] - b.M[:3, 3]) @ b.M[:3, :3]
    u, side = -q[:, 1] / b.L + 0.5, q[:, 0]
    c = np.clip(u, 0.01, 0.99)
    v = np.clip((q[:, 2] - h.keel(c)) / (h.sheer(c) - h.keel(c)), 0, 1)
    inside = (u == c) & (v > 0) & (np.abs(side) < h.surf(c, v**0.85)[:, 1])
    V[i[inside], 2] = b.level - 0.9
    return V


def follow(b, track, y0, v, side=0.0, planing=1.0, bounce=1.0, heel=0.16, slide=0.0, way=None, hits=None):
    """The boat runs along the canal: the hull lifts its bow, leans into bends and hops over the ripples. way: metres along the canal as a
    function of the second, for a boat that changes its speed; v is then only its usual speed.
    hits: groups of small waves that it runs into (chop.py), instead of an even trembling."""
    pose, drift = b.pose, b.drift
    b.chop = None if hits is None else Chop(way or (lambda t: y0 + v * t), hits, b.scene.seconds)

    def state(t):
        y = y0 + v * t if way is None else float(way(t))
        turn = -track.bend * track.k**2 * math.sin(track.k * (y - track.start)) * v * v / G
        b.at, b.speed = np.array([float(track.mid(y)) + (side(t) if callable(side) else side), y]), 0.0
        b.yaw = math.pi - math.atan(float(track.slope(y))) + slide * turn
        b.course = np.array([math.sin(b.yaw), -math.cos(b.yaw)])
        M, n = pose(t), lambda f, k: noise(t, f, k + b.seed)
        up = 0.055 * planing + bounce * (0.035 * n(3.1, 1.0) + 0.010 * n(9.0, 2.0))
        roll = heel * turn + 0.035 * bounce * n(2.3, 3.0)
        lift = 0.05 * planing + 0.05 * bounce * n(3.6, 4.0)
        if b.chop:
            z, pitch, _ = b.chop.at(t)
            up, lift, roll = 0.055 * planing + pitch, 0.05 * planing + z, heel * turn + 0.022 * n(1.4, 3.0)
        return xform(None, (0, 0, lift)) @ M @ xform(rot((1, 0, 0), -up) @ rot((0, 1, 0), roll))

    def water(V):
        if b.chop:
            V[:, 2] += b.chop.height(V[:, 0] - track.mid(V[:, 1]), V[:, 1], b.second)
        return hollow(b, V)

    def moved(t):
        b.second = t
        return drift(t)

    b.pose, b.hollow, b.drift = state, water, moved
    track.boats.append(b)
    return b.drift(0.0)


def drops(name, colour, roughness, solid=0.46):
    """The white of thrown water. Its own mark in the picture data (sway under zero) tells camera_blur what is a drop."""

    def look(q):
        clear = q.principled(Base_Color=colour, Roughness=roughness, IOR=1.33)
        if solid < 1:  # light that has to go through hundreds of them makes a picture several times dearer
            clear = q.mixs(solid, q.bsdf("transp", (1, 1, 1, 1)), clear)
        mark = q.new("ShaderNodeValue")
        mark.outputs[0].default_value = -1.0
        q.out(clear, aovs=dict(sway=mark.outputs[0]))

    return bl.material(name, look)


def eye(s, t):
    """Place of the camera at second t; far away while the scene has none yet."""
    return np.asarray(s.path(t)[0], float) if s.path else np.array([0.0, 0.0, 99.0])


def eye_speed(s, t, h=1 / 60):
    """Speed of the camera at second t: what flies past is drawn out by its speed as the camera sees it."""
    a, b = (eye(s, u) for u in (t - h, t + h))
    return (b - a) / (2 * h)


class Spray:
    """Drops thrown out where the bow cuts the water: closed form, so any second can be rendered. clear: seen so slowly that they are not
    white streaks but water that one looks through, see draw_glass."""

    def __init__(self, s, b, v, n=4200, seed=3, y=(-3.3, -1.0), slow=1.0, clear=False):
        r, n = np.random.default_rng(seed), 4 * n
        self.s, self.b, self.v, self.slow = s, b, v, slow  # slow: how much of a second passes in a second
        self.phase, self.life = r.uniform(0, 1, n), r.uniform(0.25, 0.55, n)
        self.side = np.where(r.uniform(size=n) < 0.5, -1, 1)
        self.y = r.uniform(*y, n)
        self.out, self.up = r.uniform(0.5, 3.4, n), r.gamma(3.0, 0.6, n) + 0.4
        self.back = r.uniform(0.35, 0.8, n) * v
        self.size = np.clip(r.lognormal(math.log(0.0021), 0.65, n), 0.0010, 0.0062)
        self.clear = clear
        if clear:
            glassy(s, self)
        else:
            U, F = icosphere(1)[:2]
            self.U, F = np.asarray(U, float), np.asarray(F)
            g = Geo()
            g.add(np.tile(self.U, (n, 1)), (F[None] + np.arange(n)[:, None, None] * len(self.U)).reshape(-1, 3), mat=0)
            white = drops("spray", (0.86, 0.86, 0.82, 1), 0.25)
            self.o = bl.obj("spray", bl.mesh("spray", g, [white]), lightgroup="glow")
        drift = b.drift

        def moved(t):
            out = drift(t)
            self.at(t)
            return out

        b.drift = moved

    def at(self, t):
        u = (t * self.slow / self.life + self.phase) % 1.0 * self.life
        half = 0.16 + 0.42 * np.clip((self.y + 4.0) / 2.6, 0, 1) ** 0.6
        blow = np.zeros(len(u))  # where the hull slams into a wave it throws more water, and higher
        for second, g in self.b.chop.slams() if self.b.chop else ():
            blow += 0.7 * g * np.exp(-(((t - u / self.slow - second) / 0.07) ** 2))
        up = self.up * (1 + 0.45 * np.minimum(blow, 1.5))
        P = np.stack([self.side * (half + self.out * u), self.y + self.back * u, -0.02 + up * u - G / 2 * u * u], 1)
        X = P @ self.b.M[:3, :3].T + self.b.M[:3, 3]
        near = np.linalg.norm(X - eye(self.s, t), axis=1)
        k = self.size * np.clip(u / 0.05, 0, 1) * (X[:, 2] > -0.03) * (self.phase * 7 % 1 < (0.55 + blow) * getattr(self.s, "rate", 1.0) ** 0.8) * np.clip(near - 0.7, 0, 1)  # nothing across the lens
        d = np.stack([self.side * self.out, self.back - self.v, up - G * u], 1) @ self.b.M[:3, :3].T - eye_speed(self.s, t) / self.slow
        speed = np.linalg.norm(d, axis=1)
        d /= speed[:, None]
        if self.clear:
            self.glass = X, k, d * (0.004 * speed * self.slow)[:, None], np.ones(len(k))
            return
        slim = 1 / (1 + k / (0.0019 * near + 1e-6))  # so near the lens a drop is a thin line: thick and white it looks like a grain of rice
        W = self.U[None] * (k * slim)[:, None, None]
        W = W + (W @ d[:, :, None]) * d[:, None] * (0.0085 * getattr(self.s, "rate", 1.0) ** 2.2 * speed / self.size / slim)[:, None, None]  # streaks, as the shutter sees them
        self.o.data.vertices.foreach_set("co", (X[:, None] + W).astype(np.float32).ravel())
        self.o.data.update()


def glassy(s, thrower):
    """The drops of this thrower are drawn into the finished picture by draw_glass."""
    s.glass = [*getattr(s, "glass", ()), thrower]


def draw_glass(s, C, z, t):
    """Drops of clear water in the linear picture C (z: depth of its pixels). A drop is a small ball lens: it shows what is behind it upside
    down, is dark at its rim, mirrors the sky at a flat angle, and has the spark of the sun on one side and its light gathered on the other."""
    import cv2

    H, W = z.shape
    p, _, _, _, R, f = s._view(t, W, H)
    behind = {b: cv2.GaussianBlur(C, (0, 0), b * W / 1080) for b in (4, 9, 18)}  # small drops see it smaller, so softer
    sun = R @ np.asarray(s.sun_dir, float)
    h = (sun + [0, 0, -1]) / np.linalg.norm(sun + [0, 0, -1])
    spark = float(np.percentile(C, 99.5)) * 3.0
    out, todo = C.copy(), []
    for g in s.glass:
        g.at(t)
        X, k, streak, swing = g.glass
        c, e = (X - p) @ R.T, streak @ R.T
        ok = (k > 1e-5) & (c[:, 2] > 0.25)
        c, e, k, swing = c[ok], e[ok], k[ok], swing[ok]
        q = np.stack([W / 2 + f * c[:, 0] / c[:, 2], H / 2 - f * c[:, 1] / c[:, 2]], 1)
        d = np.stack([f * e[:, 0] / c[:, 2], -f * e[:, 1] / c[:, 2]], 1)  # half the way it flies while the shutter is open, in pixels
        r = f * k / c[:, 2]
        reach = r * 1.2 + np.linalg.norm(d, axis=1) + 2
        ok = (r > 0.35) & (q[:, 0] > -reach) & (q[:, 0] < W + reach) & (q[:, 1] > -reach) & (q[:, 1] < H + reach)
        todo += [v for v in zip(q[ok], d[ok], r[ok], c[ok, 2], swing[ok], reach[ok])]
    for q, d, r, far, swing, reach in sorted(todo, key=lambda v: -v[3]):
        x0, x1 = max(int(q[0] - reach), 0), min(int(q[0] + reach) + 2, W)
        y0, y1 = max(int(q[1] - reach), 0), min(int(q[1] + reach) + 2, H)
        if x1 - x0 < 1 or y1 - y0 < 1:
            continue
        y, x = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        x, y, way = x + 0.5 - q[0], y + 0.5 - q[1], float(np.hypot(*d))
        n = d / way if way > 1e-3 else np.array([0.0, 1.0])
        along, across = x * n[0] + y * n[1], -x * n[1] + y * n[0]
        long, wide = r * swing + way, r / swing
        m = np.sqrt((along / long) ** 2 + (across / wide) ** 2)
        cover = np.clip((1 - m) * min(wide, long) + 0.5, 0, 1) * (z[y0:y1, x0:x1] > far) * min(1.0, r / 0.8) * (r / (r + 0.6 * way)) ** 0.6
        if not cover.any():
            continue
        m = np.minimum(m, 0.995)
        u, v = along / long * n[0] - across / wide * n[1], along / long * n[1] + across / wide * n[0]  # place on the ball, -1 to 1
        depth = np.sqrt(1 - m * m)
        wideness, back = 0.17 * H * (1 + 0.9 * m**3), behind[4 if r > 22 * W / 1080 else 9 if r > 9 * W / 1080 else 18]
        look = lambda sx, sy: cv2.remap(back, sx.astype(np.float32), sy.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        through = look(q[0] - u * wideness, q[1] - v * wideness) * (1.04 - 0.66 * np.clip((m - 0.66) / 0.34, 0, 1) ** 2)[..., None]
        mirror = look(q[0] + u * 0.3 * W, np.minimum(q[1], 0.45 * H) + v * 0.3 * H)
        flat = (0.03 + 0.97 * (1 - depth) ** 4)[..., None] * 0.75
        body = through * (1 - flat) + mirror * flat
        gathered = np.exp(-(((u + 0.62 * h[0]) ** 2 + (v - 0.62 * h[1]) ** 2) / 0.10))[..., None]
        body = body * (1 + 1.0 * gathered) + 0.10 * spark * gathered
        shine = np.exp(-(((u - h[0]) ** 2 + (v + h[1]) ** 2) / max(0.012, (0.55 / max(r, 0.6)) ** 2)))[..., None]
        body = body + spark * shine * min(1.0, r / 3)
        a = cover[..., None].astype(np.float32)
        out[y0:y1, x0:x1] = out[y0:y1, x0:x1] * (1 - a) + body.astype(np.float32) * a
    return out


class Beads:
    """Big drops that the bow throws up and that hang in the air when time slows down. clock(t): seconds of the world that have passed at
    film second t. burst: film seconds in which most of them are thrown."""

    def __init__(self, s, b, v, clock, burst=(0.0, 0.42), n=3000, seed=11):
        r = np.random.default_rng(seed)
        self.s, self.b, self.clock = s, b, clock
        a, e, last = clock(burst[0]) - 0.10, clock(burst[1]), clock(s.seconds)
        self.born = np.where(r.uniform(size=n) < 0.7, r.uniform(a, e, n), r.uniform(e, last, n))
        self.side = np.where(r.uniform(size=n) < 0.5, -1, 1)
        self.from_ = np.stack([self.side * r.uniform(0.10, 0.45, n), r.uniform(-4.6, -3.2, n), r.uniform(-0.05, 0.25, n)], 1)
        self.way = np.stack([self.side * r.gamma(2.2, 0.55, n), r.uniform(0.15, 0.55, n) * v, r.gamma(5.0, 0.72, n) + 0.8], 1)
        self.size = np.clip(r.lognormal(math.log(0.0052), 0.55, n), 0.0022, 0.0150)
        self.wobble = r.uniform(0, 6.28, (n, 2))
        glassy(s, self)
        drift = b.drift

        def moved(t):
            out = drift(t)
            self.at(t)
            return out

        b.drift = moved

    def at(self, t):
        h = 1 / 120
        u, rate = self.clock(t) - self.born, (self.clock(t + h) - self.clock(t - h)) / (2 * h)
        q = np.maximum(u, 0)[:, None]
        P = self.from_ + self.way * q - [0, 0, G / 2] * q * q
        M = self.b.M
        X = P @ M[:3, :3].T + M[:3, 3]
        near = np.linalg.norm(X - eye(self.s, t), axis=1)
        k = self.size * np.clip(u / 0.02, 0, 1) * (X[:, 2] > 0.0) * np.clip((near - 0.55) / 0.35, 0, 1)
        d = (self.way - [0, 0, G] * q) @ M[:3, :3].T * rate  # metres a second, as the camera sees it
        speed = np.linalg.norm(d, axis=1) + 1e-6
        d /= speed[:, None]
        self.glass = X, k, d * (0.004 * speed)[:, None], 1 + 0.10 * np.sin(self.wobble[:, 0] + 60 * q[:, 0])  # the last: water that swings


class Rooster:
    """The water that the screw throws up behind the boat, 2 to 3 metres high: drops, drawn out by their speed, and drifting mist. Closed
    form in time. v: metres a second of the boat; screw: where it turns, in the frame of the boat; since: second at which it starts;
    fine: size of the drops, trail: how long they are drawn out (near a slow camera thick short drops look like grains of rice)."""

    def __init__(self, s, b, v, screw, n=52000, puffs=420, high=2.7, seed=5, share=0.42, since=-99.0, fine=1.0, trail=1.0, solid=0.46):
        self.s, self.b, self.v, self.screw, self.share, self.since, self.trail = s, b, v, np.asarray(screw, float), share, since, trail
        r = np.random.default_rng(seed)
        self.r, self.n, self.m = r, n, puffs
        N = n + puffs
        self.phase, self.up = r.uniform(0, 1, N), np.sqrt(2 * G * high) * np.clip(r.beta(4, 1.6, N) * 1.12, 0.25, 1.08)
        self.out, self.fore = r.normal(0, 0.55, N), r.normal(0, 0.9, N)
        self.size = np.clip(r.lognormal(math.log(0.0052), 0.60, n), 0.002, 0.016) * fine
        self.life = 2 * self.up / G + 0.10
        U, F = icosphere(1)[:2]
        self.U, F = np.asarray(U, float), np.asarray(F)
        g = Geo()
        g.add(np.tile(self.U, (n, 1)), (F[None] + np.arange(n)[:, None, None] * len(self.U)).reshape(-1, 3), mat=0)
        water = drops("rooster", (0.88, 0.89, 0.86, 1), 0.3, solid)
        self.o = bl.obj("rooster", bl.mesh("rooster", g, [water]), lightgroup="glow")
        q = np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)], float)
        self.q, g = q, Geo()
        g.add(np.zeros((4 * puffs, 3)), quads=np.arange(4 * puffs).reshape(-1, 4), mat=0, uv2=np.tile(q, (puffs, 1)), rnd=np.repeat(r.uniform(0, 1, puffs), 4))

        def mist(k):
            uv, rnd = k.attr("uv2", out="Vector"), k.attr("rnd")
            far = k.v("LENGTH", uv)
            cloud = k.noise(k.v("ADD", k.v("SCALE", uv, scale=0.9), k.comb(k.mul(rnd, 37.0), k.mul(rnd, 91.0), 0.0)), scale=1.7, detail=5.0, rough=0.62)
            a = k.mul(k.mr(far, 1.0, 0.15, smooth=True), k.mr(cloud, 0.38, 0.72, smooth=True))
            white = k.adds(k.bsdf("diffuse", (0.55, 0.56, 0.55, 1)), k.bsdf("trans", (0.40, 0.41, 0.40, 1)))
            k.out(k.mixs(k.mul(a, k.attr("thin")), k.bsdf("transp", (1, 1, 1, 1)), white))

        g.A["thin"] = [np.zeros(4 * puffs)]
        self.p = bl.obj("mist", bl.mesh("mist", g, [bl.material("mist", mist)], smooth=False), lightgroup="glow")
        self.p.visible_shadow = False
        if solid >= 1:  # seen by the eye alone: light that wanders through the mist costs a third of the picture
            self.p.visible_diffuse = self.p.visible_glossy = self.p.visible_transmission = self.o.visible_diffuse = False
        drift = b.drift

        def moved(t):
            out = drift(t)
            self.at(t)
            return out

        b.drift = moved
        cycles = s._cycles

        def deep(*a, **k):  # light goes through every layer of the mist; the library stops after 16, and what lies behind them turns black
            s.sc.cycles.transparent_max_bounces = 256
            return cycles(*a, **k)

        s._cycles = deep

    def at(self, t):
        times = np.linspace(t - 2.2, t, 45)
        X, D = [], []
        for u in times:
            M = self.b.pose(u)
            X.append(M[:3, :3] @ self.screw + M[:3, 3])
            D.append(-M[:3, 1])
        self.b.pose(t)
        X, D = np.array(X), np.array(D)
        age = (t / self.life + self.phase) % 1.0 * self.life
        t0 = t - age
        at = lambda A: np.stack([np.interp(t0, times, A[:, k]) for k in range(3)], 1)
        P, d = at(X), at(D)
        wet = P[:, 2] < 0.12  # out of the water the screw throws nothing
        P[:, 2] = -0.02
        side = np.stack([-d[:, 1], d[:, 0], 0 * t0], 1)
        ropes = lambda f, k: fbm(np.stack([t0 * f, 0 * t0 + k, self.phase * 1.7], 1), 3)  # the screw throws in gusts
        up = self.up * (1 + 0.16 * ropes(7.0, 3.1))
        v = d * (self.share * self.v + self.fore)[:, None] + side * (self.out + 0.9 * ropes(5.0, 9.7))[:, None]
        v[:, 2] = up
        Y = P + v * age[:, None]
        Y[:, 2] -= G / 2 * age**2
        now = v - np.array([0, 0, G]) * age[:, None] - eye_speed(self.s, t)
        n, _ = self.n, self.m
        near = np.linalg.norm(Y[:n] - eye(self.s, t), axis=1)
        k = self.size * np.clip(age[:n] / 0.04, 0, 1) * (Y[:n, 2] > -0.02) * wet[:n] * (t0[:n] > self.since) * np.clip(near - 0.7, 0, 1)
        speed = np.linalg.norm(now[:n], axis=1)
        e = now[:n] / np.maximum(speed, 1e-6)[:, None]
        long = 1 + getattr(self.s, "rate", 1.0) ** 2.2 * speed * 0.010 / np.maximum(self.size, 1e-4) * 0.5 * self.trail  # half the shutter: drops are streaks
        W = self.U[None] * k[:, None, None]
        W = W + (W @ e[:, :, None]) * e[:, None] * (long - 1)[:, None, None]
        self.o.data.vertices.foreach_set("co", (Y[:n, None] + W).astype(np.float32).ravel())
        self.o.data.update()
        a, f = age[n:], np.clip(age[n:] / self.life[n:], 0, 1)
        C = P[n:] + v[n:] * a[:, None] * 0.92
        C[:, 2] += -G / 2 * a**2 * 0.86
        C[(t0[n:] < self.since) | ~wet[n:]] = (0, 0, -50)  # not one over the other in the picture: light gives up after so many clear layers
        cam = np.asarray(self.s.path(t)[0], float)
        z = C - cam
        far = np.linalg.norm(z, axis=1)
        z /= far[:, None]
        x = np.cross(z, [0, 0, 1.0])
        x /= np.linalg.norm(x, axis=1)[:, None]
        y = np.cross(x, z)
        R = (0.16 + 0.75 * f)[:, None, None]
        V = C[:, None] + R * (self.q[None, :, :1] * x[:, None] + self.q[None, :, 1:] * y[:, None])
        self.p.data.vertices.foreach_set("co", V.astype(np.float32).ravel())
        thin = np.repeat(np.clip(f / 0.10, 0, 1) * (1 - f) ** 0.6 * 0.62 * (t0[n:] > self.since) * np.clip((far - 2.0) / 3.0, 0, 1), 4)  # a camera in the plume still sees the boat
        self.p.data.attributes["thin"].data.foreach_set("value", thin.astype(np.float32))
        self.p.data.update()


def also(b, do):
    """Call do(t) whenever boat b is put into the state of second t."""
    drift = b.drift

    def moved(t):
        out = drift(t)
        do(t)
        return out

    b.drift = moved


def moving(b, o, place):
    """Something loose on boat b: place(t) is its matrix in the frame of the boat."""
    drift = b.drift

    def moved(t):
        out = drift(t)
        o.matrix_basis = bl.Matrix(np.asarray(place(t), float).tolist())
        return out

    b.drift = moved
    moved(0.0)
    return o


# ---------------------------------------------------------------- people
def rush(t, x):
    """The air that somebody on a fast boat feels, in the frame of the boat (m/s): from the bow, in gusts."""
    return np.array([1.3 * math.sin(7.1 * t + x[0]), 7.5 + 2.5 * math.sin(9.3 * t) + 1.5 * math.sin(23 * t), 0.8 + math.sin(12.7 * t)])


def jolt(q, size=1.0, seed=0.0):
    """The boat hops over the ripples and shakes whoever sits on it. Before the hands are put in place."""
    n = lambda f, k: fbm(np.stack([q.t * f, 0 * q.t + k + seed, 0 * q.t + 0.4], 1), 2)
    q.root = q.root + np.stack([0.010 * n(3.0, 1.0), 0 * q.t, 0.016 * n(5.0, 2.0)], 1) * size
    one = np.ones(len(q.t))
    return q.lean(one * n(3.4, 5.0) * size, pitch=0.10).lean(one * n(2.7, 8.0) * size, side=0.08)


def helmet(V, colour=(0.7, 0.05, 0.03), seed=0):
    """Open-faced helmet with a short peak and a stripe."""
    skull = headwear.Skull(V)
    rim = lambda a: 0.36 - 0.86 * headwear.smooth(0.80, 1.25, np.abs(headwear._wrap(a)))
    X, a, u = headwear._cover(skull, rim, 0.030, points=96, rings=22, top=0.010)
    P = X.reshape(-1, 3)
    shell = bl.material(f"helmet{seed}{colour}", lambda n: n.out(n.principled(Base_Color=(*colour, 1), Roughness=0.12, Coat_Weight=0.6)))
    dark = bl.material("helmet-trim", lambda n: n.out(n.principled(Base_Color=(0.012, 0.012, 0.014, 1), Roughness=0.45)))
    parts = [("helmet", P, grid_quads(len(u), len(a)), {"rest": P}, shell, 0.004)]
    edge = np.concatenate([X[0], X[0][:1]])
    V1, T, Q = tube(edge, 0.0065, 8)
    parts.append(("helmet-rim", V1, Q, {"rest": V1}, dark, 0.0))
    th = np.linspace(-0.80, 0.80, 26)
    root = skull.c + headwear._dir(th, rim(th)) * (skull.radius(headwear._dir(th, rim(th))) + 0.033)[:, None]
    out = np.stack([0.010 * np.sin(th), -0.060 * np.cos(1.7 * th).clip(0), -0.004 - 0.012 * np.abs(th)], 1)
    B = np.stack([root + out * k for k in np.linspace(0, 1, 8)]).reshape(-1, 3)
    parts.append(("helmet-peak", B, grid_quads(8, 26, wrap_b=False), {"rest": B}, dark, 0.004))
    return headwear.Wear(parts, headwear._press(skull, rim, 0.009))


headwear.WEAR["helmet"] = helmet
ORANGE = (0.80, 0.16, 0.012)


def webbing(n, p, C, heights=(0.98, 1.12), colour=(0.015, 0.015, 0.018), silver=(0.62, 0.64, 0.62)):
    """Life jacket: black belts round the body with a buckle each, foam panels between them, a light band over the chest."""
    s = n.sep(p)
    near = lambda x, at, w: n.mr(n.m("ABSOLUTE", n.sub(x, at)), w + 0.0015, w - 0.0015)
    for z in heights:
        C = n.mix(near(s[1], z, 0.019), C, (*colour, 1))
        C = n.mix(n.mul(near(s[1], z, 0.026), near(s[0], 0.0, 0.030)), C, (0.03, 0.03, 0.034, 1))
    C = n.mix(near(s[1], 1.245, 0.017), C, (*silver, 1))
    for z in (1.05, 1.19):
        C = n.mix(n.mul(near(s[1], z, 0.004), 0.55), C, (0.20, 0.03, 0.004, 1))
    return C


fabrics.PATTERNS["webbing"] = webbing


def jacket(tailor, fabric, **cut):
    """A top of stiff foam: its rims stay where they were cut, so the armholes do not sink into the sleeves of the shirt."""
    g = tailor.shirt(fabric, **cut)
    g.free = np.minimum(g.free, 0.004)
    return g


clothes.Tailor.jacket = jacket


def vest(shirt=(0.62, 0.61, 0.58), k=1.0):
    """T-shirt with a thick life jacket over it. k: height of the person over 1.70 m."""
    under = dict(fabric="jersey", colour=shirt, hem=-0.03, sleeve=0.40, ease=0.012, sleeve_ease=0.010, flare=0.004, ribbing=True,
                 free=0.08)  # more play and it comes through the jacket  # fmt: skip
    belts = ("webbing", dict(heights=(0.98 * k, 1.12 * k)))
    over = dict(fabric="cotton", colour=ORANGE, pattern=belts, hem=0.05, sleeve=0.03, ease=0.060, flare=0.004, drop=0.07, wide=0.06, sleeve_ease=0.060,
                free=0.2, name="vest")  # fmt: skip
    return [("shirt", under), ("jacket", over)]


def racer(s, b, who, colour, mood="deadpan", look=None, amount=1.0, detail=1, turn=0.15, yaw=0, says=(), moods=(), act=None, wind=rush, steer=True, **face):
    """Somebody in a life jacket and a helmet at the engine of b. steer: a hand on the tiller; from the side that arm looks cut off."""
    c = cast.CAST[who]
    legs = [q for q in c["clothes"] if q[0] != "shirt" and q[0] != "scarf"]
    p = s.person(who, on=b, detail=detail, clothes=[*vest(tuple(0.5 * c for c in colour)), *legs], head=dict(c["head"], wear=[("helmet", dict(colour=colour))]))
    at = (0.02, -b.hull.engine[0] - 0.35)
    q = steers(p, at, yaw) if steer else p.sit(at=at, yaw=yaw, floor=p.boat.floor(*at), seat=0.26, forward=0.36, spread=0.16, lean=0.05).breathe()
    if look is not None:
        q.look(look(q.t) if callable(look) else look, body=turn)
    if act:
        act(q)
    return p.perform(q, (mood, None, None, amount), *([face] if face else []), *moods, says=says, wind=wind)


def play(p, m, mood, amount=1.0, eye=None, blinks=0.0, **more):
    """Perform m with a face; more: weights on top of the mood. eye: point to look at, in the frame of the boat."""
    if eye is not None:
        m.look(eye)
    f = acting.Face(m.t, seed=len(p.name), blinks=blinks).look(m.gaze).feel(mood, amount=amount)
    if more:
        f.feel(more)
    p.act(m, f)
    return p


def passenger(s, b, clothes=None, hands=-2.45, head=None, moods=("panicked",), lean=0.10, says=(), shake=1.0, wind=rush, act=None, **face):
    """Tam on the front seat, holding on to both sides. His eyes are the camera of most shots. act: function of his motion for what he does
    besides, before the hands grip; it may return the hands that are then busy, as {"r": (from, to)} in seconds."""
    more = {k: v for k, v in dict(clothes=clothes, head=head).items() if v is not None}
    tam = s.person("tam", on=b, detail=1, **more)
    seat, floor = b.hull.seat(1.5) + 0.013, -0.045
    q = tam.sit(at=(0.0, -1.50), yaw=0, floor=floor, seat=seat - floor, forward=0.42, spread=0.15, lean=lean, hands=None)
    q.breathe()
    jolt(q, shake)
    busy = (act(q) if act else None) or {}
    for side, x in (("l", 1), ("r", -1)):
        w, z = b.side(hands), b.hull.h.sheer(np.array(-hands / b.L + 0.5)) + 0.045
        spot = dict(palm=(-x * 0.25, 0, -1), fingers=(x * 0.75, -0.6, -0.35), shape="grip")
        for a, e in ((-9, busy[side][0]), (busy[side][1], 99)) if side in busy else ((None, None),):
            q.reach(side, (x * (w + 0.02), hands, z), a, e, ease=0.2, **spot)
    tam.perform(q, *moods, says=says, wind=wind, **face)
    return tam


# the grandmother of "Treo gi ban nay": silver bun, small round face, a flowered suit and her scarf round the neck
NGOAI = dict(
    face=dict(
        cast.WOMAN, face_width=1.2, jaw_width=-1.8, chin_width=-1.6, face_length=-1.2, cheeks_forward=1.4, eye_open=0.2, nose_width=0.8,
        nose_length=-0.8, lip_upper=0.6, lip_lower=0.6,
    ),
    face_seed=3,
    head=dict(style=("tied", dict(knot="bun", volume=0.012, sides=0.10)), grey=0.90, brow=0.3, seed=24, lashes=0.5),
    clothes=[*cast.suit(cast.VIOLET, cast.ROSES, 0.93), cast.scarf(), ("sandals", dict(colour=(0.07, 0.06, 0.05)))],
)  # fmt: skip


def blown(V, back=1.0, length=0.085, seed=0, **options):
    """Hair after 43 km/h: it stands up and to the back, in tufts."""
    out, rng = [], np.random.default_rng(seed)
    for X, r in hair.short(V, top=length, side=0.022, seed=seed, **options):
        X = np.array(X)
        root, k = X[:, 0], X.shape[1]
        c = root.mean(0)
        n = root - (c - [0, 0, 0.03])
        n /= np.linalg.norm(n, axis=1)[:, None]
        L = np.linalg.norm(np.diff(X, axis=1), axis=2).sum(1)
        tuft = rng.normal(0, 0.30, (90, 3))[cKDTree(root[rng.integers(len(root), size=90)]).query(root)[1]]
        d = n + tuft + back * np.array([0, 0.75, 0.55]) + rng.normal(0, 0.07, n.shape)
        d /= np.linalg.norm(d, axis=1)[:, None]
        w = np.clip((L - 0.022) / 0.03, 0, 1)[:, None, None]  # the short hair at the sides stays
        s = np.linspace(0, 1, k)[None, :, None]
        Y = root[:, None] + d[:, None] * L[:, None, None] * s + np.array([0, 0.018, -0.006]) * s**2
        out.append((X * (1 - w) + Y * w, r))
    return out


hair.STYLES["blown"] = blown


def lily(V, seed=0):
    """A small water hyacinth that landed on the head."""
    skull, r = headwear.Skull(V), np.random.default_rng(seed + 2)
    d = np.array([-0.15, -0.12, 1.0]) / 1.02
    foot = skull.c + d * (skull.radius(d[None])[0] + 0.045)
    leaf, stalk, flower = Geo(), Geo(), Geo()
    for i in range(13):
        a, tilt, L = i * 2.4 + r.uniform(0, 0.5), r.uniform(0.35, 1.25), r.uniform(0.05, 0.10)
        way = np.array([math.cos(a) * math.sin(tilt), math.sin(a) * math.sin(tilt), math.cos(tilt)])
        e = foot + way * L
        P = np.linspace(foot, e, 7)
        T, _, Q = tube(P, np.array([4, 7, 8, 6, 4, 3, 2.5]) * 0.001, 8, cap=False)
        stalk.add(T, quads=Q)
        n = way * 0.6 + [0, 0, 0.8]
        n /= np.linalg.norm(n)
        u = np.cross(n, way + [0.01, 0, 0])
        u /= np.linalg.norm(u)
        v, w = np.cross(n, u), r.uniform(0.024, 0.036)
        q, f = np.meshgrid(np.linspace(0.02, 1, 6), np.arange(18) * 2 * np.pi / 18, indexing="ij")
        X = e + w * ((q * np.cos(f))[..., None] * u + (q * np.sin(f))[..., None] * v * 0.92 + (0.35 * q**2)[..., None] * n)
        leaf.add(X.reshape(-1, 3), quads=grid_quads(6, 18))
    for i in range(9):
        c = foot + [0.004 * math.cos(i * 2), 0.004 * math.sin(i * 2), 0.055 + 0.009 * i]
        for k in range(5):
            f = k * 1.257 + i
            o = np.array([math.cos(f), math.sin(f), 0.35])
            t = np.array([-math.sin(f), math.cos(f), 0]) * 0.007
            flower.add(np.array([c, c + o * 0.011 - t, c + o * 0.024, c + o * 0.011 + t]), quads=[[0, 1, 2, 3]])
    parts = []
    for name, g in (("leaf", leaf), ("stalk", stalk), ("flower", flower)):
        X, _, Q = g.arrays()[:3]
        parts.append(("lily-" + name, X, Q, {}, materials.TABLE["hyacinth-" + name]("lily-" + name), 0.0))
    return headwear.Wear(parts, lambda X: X)


headwear.WEAR["lily"] = lily


def grandmother(s, b, mood="friendly", amount=0.8, look=None, grip=None, says=(), moods=(), act=None, shake=0.6, wind=rush, blinks=0.25, nods=0.6, **face):
    """Ba ngoai at the engine, as calm as at home. grip: the end of the tiller of the big engine, on the boat; without it the small one.
    moods: more of them, as in Person.perform. act: function of her motion, for what she does besides; the right hand steers."""
    p = s.person("ba-ngoai", on=b, detail=1, **NGOAI)
    if grip is None:
        q = steers(p, (0.02, -b.hull.engine[0] - 0.35), 0)
    else:
        at = (0.04, 2.55)
        q = jolt(p.sit(at=at, yaw=0, floor=b.floor(*at), seat=0.26, forward=0.36, spread=0.16, lean=0.05), shake)
    if look is not None:
        q.look(look)
    if act:
        act(q)
    if grip is not None:
        q.reach("r", np.asarray(grip) + [0.0, 0.06, 0.03], palm=(0.35, 0, -1), fingers=(-0.45, -0.75, -0.3), shape="grip").breathe()
    more = [face] if face else []
    return p.perform(q, (mood, None, None, amount), *more, *moods, says=says, wind=wind, blinks=blinks, nods=nods)


# ---------------------------------------------------------------- the eyes of the passenger
def look_out(s, b, tam=None, vfov=96.0, ahead=13.0, aim=None, shake=1.0, eye=(0.03, -1.65, 0.82)):
    """Path of a camera where Tam's eyes are. aim: function second -> point of the world; without it he looks along the canal."""
    track = s.track
    look = None if tam is None else tam.motion.eyes()

    def move(t):
        M, n = b.pose(t), lambda f, k: noise(t, f, k)
        e = np.array(eye, float)
        if tam is not None:
            e = np.array([np.interp(t, tam.motion.t, look[:, k]) for k in range(3)]) + [0, -0.07, tam.lift + 0.05]
        calm = shake * (0.35 if b.chop else 1.0)
        nod = b.chop.at(t)[1:] if b.chop else (0.0, 0.0)
        e = e + [0.03 * calm * n(1.7, 1), 0, 0.03 * calm * n(2.1, 2) + nod[1]]
        p = M[:3, :3] @ e + M[:3, 3]
        if aim is None:
            y = p[1] + ahead
            q = np.array([float(track.mid(y)) + shake * 0.6 * n(1.3, 5), y, -1.15 + calm * 0.8 * n(1.6, 6)])
        else:
            q = np.array(aim(t), float)
        q[2] += np.hypot(*(q - p)[:2]) * (0.30 * nod[0] + 0.38 * nod[1])  # a blow makes him nod; else his eyes hold on to the canal
        return p, q, vfov

    return move


def through_eyes(s, b, tam=None, shutter=0.9, **how):
    """The camera is where Tam's eyes are, see look_out."""
    s.camera(move=look_out(s, b, tam, **how))
    return camera_blur(s, b, shutter)


def camera_blur(s, me, shutter=0.9, steps=15):
    """Motion blur of the camera from depth. The library blurs only people; here the world rushes by and the own boat stands still."""
    import cv2

    develop, solid = s._develop, s._solid

    def marked(*a, **k):
        L = solid(*a, **k)
        s.wet_drops, L["sway"] = np.clip(-L["sway"], 0, 1), np.maximum(L["sway"], 0)
        return L

    s._solid = marked

    def blurred(C, seed):
        t, rate, (H, W) = getattr(s, "now", seed / s.fps), getattr(s, "rate", 1.0), C.shape[:2]
        seed = getattr(s, "frame", seed)
        p, _, _, _, R, f = s._view(t, W, H)
        L = next(iter(s._plate.values()))
        y, x = np.mgrid[0:H, 0:W].astype(np.float32)
        z = np.where(L["a"] > 0.5, np.minimum(L["z"], 4000), 4000).astype(np.float32)
        X = np.stack([(x + 0.5 - W / 2) / f * z, (H / 2 - y - 0.5) / f * z, z], -1) @ R.astype(np.float32) + p.astype(np.float32)
        thing = (L["water"] < 0.02) & (L["who"] > 0.5)
        rides, own = [], np.zeros((H, W), bool)
        for b in (me, *(o for o in s.track.boats if o is not me)):  # what is on a boat moves with it
            B = b.pose(t)
            q = (X - B[:3, 3]) @ B[:3, :3]
            on = thing & ~own & (np.abs(q[..., 0]) < 0.72) & (np.abs(q[..., 1]) < 4.8) & (q[..., 2] < 1.6) & (q[..., 2] > -0.2)
            if b is me:  # an arm that he stretches out over the side
                on |= thing & ~own & (np.abs(q[..., 0]) < 1.3) & (np.abs(q[..., 1] + 2.1) < 1.3) & (q[..., 2] < 1.6) & (q[..., 2] > 0.35)
            own |= on
            rides.append((b, on, q))

        def seen(u):
            pu, _, _, _, Ru, fu = s._view(u, W, H)
            Y = X.copy()
            for b, on, q in rides:
                Bu = b.pose(u)
                Y[on] = q[on] @ Bu[:3, :3].T + Bu[:3, 3]
            c = (Y - pu) @ Ru.T
            d = np.maximum(c[..., 2], 0.05)
            return W / 2 + fu * c[..., 0] / d - 0.5, H / 2 - fu * c[..., 1] / d - 0.5

        h = (shutter(t) if callable(shutter) else shutter) * rate**1.5 / s.fps / 2  # slow motion is filmed with a shorter shutter: drops hang like beads
        a, b = seen(t - h), seen(t + h)
        for o, *_ in rides:
            o.pose(t)
        dx, dy = (b[0] - a[0]).astype(np.float32), (b[1] - a[1]).astype(np.float32)
        k = np.minimum(1, 0.22 * W / np.maximum(np.hypot(dx, dy), 1e-3))
        dx, dy = dx * k, dy * k
        C, o = C.astype(np.float32), cv2.GaussianBlur(own.astype(np.float32), (0, 0), 0.7)
        d = getattr(s, "wet_drops", None)  # drops are drawn as streaks already: the rest is blurred without them and they lie on top
        d = np.zeros((H, W), np.float32) if d is None or d.shape != (H, W) else d.astype(np.float32)
        free, m = (d < 0.05).astype(np.float32), max(1.5, W / 130)
        if d.max() > 0.05:
            soft = lambda v: cv2.GaussianBlur(v.astype(np.float32), (0, 0), m)
            n = soft(free) + 1e-4
            dx, dy, o = (np.where(free > 0, v, soft(v * free) / n) for v in (dx, dy, o))
        e = 2 * round(W / 360) + 1
        round_it = cv2.GaussianBlur(cv2.dilate((o > 0.5).astype(np.float32), np.ones((e, e), np.uint8)), (0, 0), 0.7)
        round_it = np.maximum(round_it, o)  # the soft edge of a sleeve reaches past its mask: that rim must not smear over a dark bank
        S, Q = np.zeros_like(C), np.zeros((H, W), np.float32)
        jitter = np.random.default_rng(seed).uniform(-0.5, 0.5, (H, W)).astype(np.float32)
        take = lambda v, mx, my: cv2.remap(v, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        for i in range(steps):
            u = (i + 0.5 + jitter) / steps - 0.5
            mx, my = x + dx * u, y + dy * u
            on = take(o, mx, my)  # the boat does not smear over the water, nor the water over the boat
            w = o * on + (1 - round_it) * (1 - take(round_it, mx, my)) + (round_it - o) * (1 - np.abs(on - o))
            w = w * take(free, mx, my) + 1e-6
            S += take(C, mx, my) * w[..., None]
            Q += w
        d = np.clip(d / 0.9, 0, 1)[..., None]
        C = S / Q[..., None] * (1 - d) + C * d
        return develop(draw_glass(s, C, z, t) if getattr(s, "glass", None) else C, seed)

    s._develop = blurred
    return s


def no_specks(s):
    """Between white drops and the far bank single pixels stay black, where neither layer covers them: they take the colour around them."""
    import cv2

    develop, solid = s._develop, s._solid

    def marked(*a, **k):
        L = solid(*a, **k)
        s.drops_near = cv2.dilate((L["sway"] < -0.02).astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
        L["sway"] = np.maximum(L["sway"], 0)
        return L

    def clean(C, seed):
        C = C.astype(np.float32)
        near = getattr(s, "drops_near", None)
        if near is not None and near.shape == C.shape[:2] and near.any():
            for _ in range(2):
                M = np.stack([cv2.medianBlur(np.ascontiguousarray(C[..., k]), 5) for k in range(3)], -1)
                bad = near & (C.sum(-1) < 0.62 * M.sum(-1))
                C = np.where(bad[..., None], M, C)
        return develop(C, seed)

    s._solid, s._develop = marked, clean
    return s


# ---------------------------------------------------------------- things along the canal
def monkey_bridge(s, y, z=2.75, posts=(-2.6, 2.7)):
    """Cau khi: a bamboo to walk on, one to hold, on crossed poles. Returns the middle of the bamboo."""
    g, c, w = Geo(), float(s.track.mid(y)), s.track.half + 2.5

    def pole(a, b, r):
        a, b = np.array(a, float), np.array(b, float)
        P = np.linspace(a, b, 14)
        P[:, 2] += 0.10 * np.sin(np.linspace(0, 3.14, 14)) * (abs(a[0] - b[0]) > 3)
        V, T, Q = tube(P, np.linspace(r, r * 0.8, 14), 9)
        g.add(V, T, Q, mat=0, uvw=V)

    for dy in (0.0, 0.09):
        pole((c - w, y + dy, z - 0.15), (c + w, y + dy, z - 0.15), 0.055)
    pole((c - w, y + 0.45, z + 0.75), (c + w, y + 0.40, z + 0.85), 0.033)
    for x in (-w * 0.92, *posts, w * 0.92):
        pole((c + x - 0.1, y + 0.75, -2.0), (c + x + 0.05, y - 0.25, z + 0.35), 0.05)
        pole((c + x + 0.1, y - 0.55, -2.0), (c + x - 0.05, y + 0.55, z + 1.0), 0.05)
    bl.obj("monkey-bridge", bl.mesh("monkey-bridge", g, s.kit.list(["bamboo"])), lightgroup="glow")
    return np.array([c, y, z - 0.05])


def banner(text, w, h, paper=(196, 20, 16), ink=(255, 222, 60), sag=0.10, seed=3):
    """Cloth with writing that hangs between two posts and faces -y; its middle is the origin."""
    im = signs.lettering(text, (2000, int(2000 * h / w)), paper, ink, signs.PLAIN, seed)
    n, m = 60, 10
    U, V = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, m), indexing="ij")
    X = (U - 0.5) * w
    Z = (V - 0.5) * h - sag * 4 * U * (1 - U) + 0.02 * np.sin(U * 40) * (1 - V)
    Y = 0.05 * np.sin(U * 17) + 0.03 * np.sin(U * 31 + V * 2)
    g = Geo()
    g.add(np.stack([X, Y, Z], -1).reshape(-1, 3), quads=grid_quads(n, m, wrap_b=False), mat=0, uv2=np.stack([U, V], -1).reshape(-1, 2))
    return bl.mesh("banner " + text, g, [signs.picture(im, 0.8)])


def gate(s, y, text, z=3.6, half=None, h=1.05):
    """Two painted posts in the water with a banner and pennants between them."""
    half = half or s.track.half * 0.80
    c = float(s.track.mid(y))
    g = Geo()
    for x in (-half, half):
        for k in range(8):
            a, b = -1.5 + k * 0.75, -1.5 + (k + 1) * 0.75
            V, T, Q = tube(np.array([(c + x, y, a), (c + x, y, b)]), 0.075, 12)
            g.add(V, T, Q, mat=k % 2, uvw=V)
    colours = [(0.75, 0.05, 0.03), (0.85, 0.85, 0.80), (0.85, 0.60, 0.03), (0.03, 0.25, 0.65), (0.05, 0.45, 0.12)]
    for row, (zz, dy) in enumerate(((z + h / 2 + 0.70, 0.0), (z + 0.55, 3.0), (z + 2.1, -3.0))):
        P = timber.sag((c - half, y + dy, zz), (c + half, y + dy, zz), 0.35, 60)
        timber.rope(g, P, 0.008, mat=1)
        for i in range(0, 58, 2):
            a, b = P[i], P[i + 1] + (P[i + 1] - P[i]) * 0.5
            tip = (a + b) / 2 + [0, 0.10 * math.sin(i * 1.3), -0.34]
            g.add(np.array([a, b, tip]), [[0, 1, 2]], mat=(i // 2 + row) % 5)
    paint = [bl.material(f"pennant{i}", lambda n, c=c: n.out(n.principled(Base_Color=(*c, 1), Roughness=0.6))) for i, c in enumerate(colours)]
    bl.obj("gate", bl.mesh("gate", g, paint, smooth=False), lightgroup="glow")
    for turned in (0.0, math.pi):  # painted on both sides
        bl.obj("banner", banner(text, 2 * half - 0.3, h), xform(rot((0, 0, 1), turned), (c, y + 0.06 * turned, z)), lightgroup="glow")  # the two cloths wave: closer, one comes through the letters of the other


def jetty(s, side, y0, y1, z=0.75, off=-0.6, deep=2.2):
    """Planks on posts along the bank, for the crowd. Returns a function (metres along, metres back) -> place."""
    g, track = Geo(), s.track
    x0, _ = track.bank(side, (y0 + y1) / 2, off)
    r = np.random.default_rng(3)
    for y in np.arange(y0, y1, 0.22):
        V, T, Q = box(deep, 0.20, 0.035, (x0 + side * deep / 2 + r.normal(0, 0.03), y, z - 0.02), 0.004)
        g.add(V, T, Q, mat=0, uvw=V)
    for y in np.arange(y0, y1 + 0.1, 1.6):
        for d in (0.1, deep - 0.1):
            V, T, Q = tube(np.array([(x0 + side * d, y, -2.0), (x0 + side * d, y, z - 0.03)]), 0.055, 8)
            g.add(V, T, Q, mat=1, uvw=V)
    bl.obj("jetty", bl.mesh("jetty", g, s.kit.list(["deck", "bamboo"])), lightgroup="glow")
    return lambda along, back: (x0 + side * (0.35 + back), y0 + along)


def crowd(s, place, side, z, who, toward, seed=1, detail=0, start=0.5):
    """People who cheer. who: names of the cast, one behind the other along the jetty. toward: point they look at."""
    from realkit.people import moves

    r = np.random.default_rng(seed)
    for i, name in enumerate(who):
        at = place(start + 0.85 * i, 0.55 * (i % 2) + r.uniform(0, 0.1))
        p = s.person(name, detail=detail)
        q = p.stand(at=at, yaw=moves.aim(at, toward), floor=z, width=0.14)
        if i % 3 != 1:
            moves.arms_wide(q) if i % 3 == 0 else moves.cheer(q, 0.6 + 0.1 * i, jump=0.05)
        q.look(toward)
        play(p, q, ("shouting", "surprised", "laughing")[i % 3], 0.9)


def confetti(s, middle, size, n=900, seed=4):
    """Paper in the air, in a box around `middle`."""
    r = np.random.default_rng(seed)
    P = np.asarray(middle, float) + (r.uniform(-0.5, 0.5, (n, 3))) * size
    a, b = r.normal(size=(n, 3)), r.normal(size=(n, 3))
    a /= np.linalg.norm(a, axis=1)[:, None]
    b -= (a * b).sum(1)[:, None] * a
    b /= np.linalg.norm(b, axis=1)[:, None]
    g = Geo()
    colours = [(0.85, 0.05, 0.04), (0.90, 0.65, 0.03), (0.05, 0.30, 0.80), (0.08, 0.60, 0.15), (0.85, 0.10, 0.45), (0.9, 0.9, 0.86)]
    for i in range(n):
        u, v = a[i] * 0.028, b[i] * 0.018
        g.add(np.array([P[i] - u - v, P[i] + u - v, P[i] + u + v, P[i] - u + v]), quads=[[0, 1, 2, 3]], mat=i % 6)
    mats = [bl.material(f"paper{i}", lambda q, c=c: q.out(q.principled(Base_Color=(*c, 1), Roughness=0.6))) for i, c in enumerate(colours)]
    bl.obj("confetti", bl.mesh("confetti", g, mats, smooth=False), lightgroup="glow")


def podium(s, at, z, side):
    """Three steps with numbers, their front towards the canal. at: middle of the front."""
    g, white = Geo(), bl.material("podium", lambda n: n.out(n.principled(Base_Color=(0.75, 0.73, 0.68, 1), Roughness=0.5)))
    for k, (dy, h) in enumerate(((0.0, 0.62), (-0.72, 0.42), (0.72, 0.30))):
        V, T, Q = box(0.66, 0.70, h, (at[0] + side * 0.33, at[1] + dy, z + h / 2), 0.006)
        g.add(V, T, Q, mat=0)
        sign = banner(str(k + 1), 0.30, 0.26, sag=0.0)
        bl.obj(f"number{k}", sign, xform(rot((0, 0, 1), -side * math.pi / 2), (at[0] - side * 0.05, at[1] + dy, z + h / 2)), lightgroup="glow")
    bl.obj("podium", bl.mesh("podium", g, [white]), lightgroup="glow")


def clothesline(s, y, z=2.15, half=None, items=9, seed=2):
    """Washing across the canal, low enough to touch."""
    c, half = float(s.track.mid(y)), half or s.track.half + 0.8
    g, r = Geo(), np.random.default_rng(seed)
    P = timber.sag((c - half, y, z + 0.25), (c + half, y, z + 0.25), 0.30, 40)
    timber.rope(g, P, 0.005, mat=0)
    for x in (-half, half):
        V, T, Q = tube(np.array([(c + x, y, -1.5), (c + x, y, z + 0.5)]), 0.045, 9)
        g.add(V, T, Q, mat=4, uvw=V)
    for i in range(items):
        k = (i + 0.6) / (items + 0.2) * 39
        p = P[int(k)] + (P[min(int(k) + 1, 39)] - P[int(k)]) * (k % 1)
        timber.laundry(g, p + [0, 0, -0.02], r.uniform(0.2, 0.34), r.uniform(0.5, 0.8), 1 + i % 3, i + seed, yaw=0.0)
    mats = s.kit.list(("rope", "wash-red", "wash-white", "wash-blue", "bamboo"))
    bl.obj("clothesline", bl.mesh("clothesline", g, mats), lightgroup="glow")


# ---------------------------------------------------------------- the kitchen
def rice_cooker(lid=True):
    """Electric cooker, 27 cm wide: slots white, red, steel, black, glass. Its plug lies beside it."""
    g = Geo()
    timber.lathe(g, [(0, 0.012), (0.115, 0.012), (0.128, 0.03), (0.135, 0.10), (0.135, 0.19), (0.128, 0.205)], 0, 48)
    timber.lathe(g, [(0.1355, 0.055), (0.1375, 0.06), (0.1375, 0.085), (0.1355, 0.09)], 1, 48)
    timber.lathe(g, [(0.140, 0.205), (0.140, 0.211), (0.112, 0.211), (0.110, 0.09), (0.0, 0.085)], 2, 48)
    if lid:
        timber.lathe(g, [(0.132, 0.211), (0.128, 0.222), (0.08, 0.245), (0.0, 0.255)], 2, 48)
        timber.lathe(g, [(0.0, 0.255), (0.014, 0.256), (0.020, 0.275), (0.016, 0.288), (0.0, 0.292)], 3, 24)
    for x in (-1, 1):
        V, T, Q = box(0.045, 0.06, 0.018, (x * 0.152, 0, 0.165), 0.005)
        g.add(V, T, Q, mat=3)
    V, T, Q = box(0.055, 0.02, 0.075, (0, -0.138, 0.075), 0.006)
    g.add(V, T, Q, mat=3)
    V, T, Q = box(0.022, 0.012, 0.012, (0, -0.151, 0.062), 0.003)
    g.add(V, T, Q, mat=1)
    cord = np.array([(0.11, 0.05, 0.03), (0.20, 0.0, 0.008), (0.26, -0.13, 0.007), (0.19, -0.22, 0.007), (0.10, -0.235, 0.007), (0.03, -0.25, 0.010)])
    from realkit.geo import catmull

    V, T, Q = tube(catmull(cord, 60), 0.0045, 8)
    g.add(V, T, Q, mat=3)
    V, T, Q = box(0.045, 0.026, 0.020, (0.0, -0.252, 0.012), 0.005)
    g.add(V, T, Q, mat=3)
    for y in (-0.260, -0.244):
        V, T, Q = tube(np.array([(-0.022, y, 0.012), (-0.042, y, 0.012)]), 0.0024, 8)
        g.add(V, T, Q, mat=2)
    look = dict(
        white=((0.80, 0.79, 0.75), 0.25, 0), red=((0.62, 0.03, 0.03), 0.3, 0), steel=((0.62, 0.62, 0.62), 0.22, 1), black=((0.015, 0.015, 0.016), 0.4, 0)
    )
    mats = [
        bl.material("cooker-" + k, lambda n, c=c, r=r, m=m: n.out(n.principled(Base_Color=(*c, 1), Roughness=r, Metallic=m))) for k, (c, r, m) in look.items()
    ]
    return bl.mesh("cooker", g, mats)


def cooker_lid():
    g = Geo()
    timber.lathe(g, [(0.132, -0.044), (0.128, -0.033), (0.08, -0.010), (0.0, 0.0)], 0, 48)
    timber.lathe(g, [(0.0, 0.0), (0.014, 0.001), (0.020, 0.020), (0.016, 0.033), (0.0, 0.037)], 1, 24)
    return bl.mesh("cooker-lid", g, [bpy.data.materials["cooker-steel"], bpy.data.materials["cooker-black"]])


def kitchen(s, at=(0.0, 0.0), z=1.2):
    """The open kitchen behind the house, on stilts over the canal: floor, board wall, table, stove and pots. Returns the height of the
    table and its middle. The camera looks along +y."""
    x0, y0 = at
    g = Geo()
    for i, x in enumerate(np.arange(-2.6, 2.6, 0.16)):
        V, T, Q = box(0.152, 4.6, 0.035, (x0 + x, y0 + 0.4, z - 0.018), 0.004)
        g.add(V, T, Q, mat=0, uvw=V[:, [1, 0, 2]])
    for i, x in enumerate(np.arange(-2.6, 2.6, 0.20)):  # the wall behind, with a window
        for a, b in ((0, 0.95), (1.75, 2.6)) if -0.2 < x < 1.45 else ((0, 2.6),):
            V, T, Q = box(0.194, 0.025, b - a, (x0 + x, y0 + 2.3 + 0.006 * (i % 2), z + (a + b) / 2), 0.003)
            g.add(V, T, Q, mat=1, uvw=V[:, [2, 0, 1]])
    for x in (-2.6, -0.3, 1.5, 2.6):
        for y in (2.25, -1.8) if abs(x) > 2 else (2.25,):
            V, T, Q = box(0.09, 0.09, 4.4, (x0 + x, y0 + y, z + 0.5), 0.006)
            g.add(V, T, Q, mat=2, uvw=V[:, [2, 0, 1]])
    for zz in (0.95, 1.75):
        V, T, Q = box(1.8, 0.07, 0.06, (x0 + 0.6, y0 + 2.26, z + zz), 0.004)
        g.add(V, T, Q, mat=2, uvw=V)
    top = 0.72
    for i in range(4):
        V, T, Q = box(1.5, 0.165, 0.035, (x0, y0 + 0.62 + 0.17 * i, z + top - 0.018), 0.005)
        g.add(V, T, Q, mat=0, uvw=V)
    for x in (-0.68, 0.68):
        for y in (0.62, 1.10):
            V, T, Q = box(0.06, 0.06, top - 0.03, (x0 + x, y0 + y, z + top / 2 - 0.02), 0.004)
            g.add(V, T, Q, mat=2, uvw=V[:, [2, 0, 1]])
    V, T, Q = box(1.7, 0.24, 0.03, (x0 - 1.55, y0 + 2.12, z + 1.45), 0.004)
    g.add(V, T, Q, mat=2, uvw=V)
    bl.obj("kitchen", bl.mesh("kitchen", g, s.kit.list(["deck", "boards-teal", "trim"])), lightgroup="glow")
    for name, x, y, zz, v in (("lidded-pot", -2.05, 2.1, 1.465, 0), ("kettle", -1.55, 2.1, 1.465, 0), ("bowls", -1.1, 2.1, 1.465, 0),
                              ("stove", 1.9, 1.75, 0, 0), ("noodle-pot", 1.9, 1.75, 0.17, 0), ("plastic-bucket", -1.7, 1.6, 0, 1),
                              ("bamboo-basket", -2.1, 1.7, 0, 0), ("bowls", 0.52, 1.0, top, 0)):  # fmt: skip
        s.prop(name, (x0 + x, y0 + y, z + zz), variant=v)
    return z + top, (x0, y0 + 0.86)
