"""Speed test, not a shot of the film: a motor canoe on a narrow canal, seen by the passenger at the bow.
POV_V metres a second, POV_CAM low|high, POV_CANAL narrow|wide."""
import os, math
import numpy as np, bpy
from realkit import Scene, bl
from realkit.geo import Geo, tube, rot, xform, fbm, icosphere
from realkit.delta.bank import River
from realkit.delta.market import steers

V = float(os.environ.get("POV_V", 12.0))
LOW = os.environ.get("POV_CAM", "low") == "low"
NARROW = os.environ.get("POV_CANAL", "narrow") == "narrow"
BODY = int(os.environ.get("POV_BODY", 1))
RACER = int(os.environ.get("POV_RACER", 1))
W2 = 4.3 if NARROW else 24.0
A, K = 3.2, 2 * math.pi / 74.0
mid = lambda y: A * np.sin(K * (np.asarray(y, float) - 4))
slope = lambda y: A * K * np.cos(K * (np.asarray(y, float) - 4))


class Canal(River):
    def height(self, x, y):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        return super().height(x - mid(y), y)


def follow(b, y0, v, side=0.0, planing=1.0, bounce=1.0):
    """The boat runs along the canal; the hull lifts its bow, leans into bends and hops over the ripples."""
    pose, seed = b.pose, b.seed

    def state(t):
        y = y0 + v * t
        h = math.atan(float(slope(y)))
        turn = -A * K * K * math.sin(K * (y - 4)) * v * v / 9.81
        b.at, b.speed = np.array([float(mid(y)) + side, y]), 0.0
        b.yaw = math.pi - h
        b.course = np.array([math.sin(b.yaw), -math.cos(b.yaw)])
        M = pose(t)
        n = lambda f, k: float(fbm(np.array([[t * f, k + seed, 0.5]]), 2)[0])
        up = 0.055 * planing + 0.035 * bounce * n(3.1, 1.0) + 0.010 * bounce * n(9.0, 2.0)
        roll = 0.16 * turn + 0.035 * bounce * n(2.3, 3.0)
        lift = 0.05 * planing + 0.05 * bounce * n(3.6, 4.0)
        return xform(None, (0, 0, lift)) @ M @ xform(rot((1, 0, 0), -up) @ rot((0, 1, 0), roll))

    b.pose = state
    return b.drift(0.0)


def monkey_bridge(s, y, z=2.75):
    """Cau khi: one bamboo to walk on, one to hold, on crossed poles."""
    g, r = Geo(), np.random.default_rng(int(y))
    c = float(mid(y))
    w = W2 + 2.5
    def pole(a, b, rad):
        P = np.linspace(a, b, 14); P[:, 2] += 0.10 * np.sin(np.linspace(0, 3.14, 14)) * (abs(a[0] - b[0]) > 3)
        g.add(*tube(P, np.linspace(rad, rad * 0.8, 14), 9), mat=0)
    for k, dy in ((0, 0.0), (1, 0.09)):
        pole(np.array([c - w, y + dy, z - 0.25]), np.array([c + w, y + dy, z - 0.05]), 0.055)
    pole(np.array([c - w, y - 0.35, z + 0.75]), np.array([c + w, y - 0.30, z + 0.9]), 0.033)
    for x in (-w * 0.92, -2.6, 2.7, w * 0.92):
        pole(np.array([c + x - 0.1, y + 0.55, -2.0]), np.array([c + x + 0.05, y - 0.45, z + 1.0]), 0.05)
        pole(np.array([c + x + 0.1, y - 0.75, -2.0]), np.array([c + x - 0.05, y + 0.35, z + 0.35]), 0.05)
    bl.obj("monkey-bridge", bl.mesh("monkey-bridge", g, s.kit.list(["bamboo"])), lightgroup="glow")


def green(s, canal, y0, y1):
    r = np.random.default_rng(5)
    for side in (-1, 1):
        def put(name, n, y, off, lo, hi):
            x = float(mid(y)) + side * (float(canal.edge(side, y)) + off)
            s.tree(name, (x, y), r.uniform(0, 360), r.uniform(lo, hi), int(r.integers(n)))
        homes = [18.0, 47.0, 84.0, 120.0] if side > 0 else [33.0, 66.0, 101.0]
        for i, y in enumerate(homes):
            x = float(mid(y)) + side * (float(canal.edge(side, y)) + 1.6)
            s.house("stilt-house" if i % 2 == 0 else "river-shed", (x, y), yaw=-90 * side, variant=i)
        free = lambda y: all(abs(y - h) > 4.3 for h in homes)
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


class Spray:
    """Drops thrown out where the bow cuts the water: closed form, so any second can be rendered."""
    def __init__(self, b, v, n=4200, seed=3):
        r = np.random.default_rng(seed)
        self.b, self.v, self.n = b, v, n
        self.phase, self.life = r.uniform(0, 1, n), r.uniform(0.25, 0.55, n)
        self.side = np.where(r.uniform(size=n) < 0.5, -1, 1)
        self.y = r.uniform(-3.3, -1.0, n)
        self.out, self.up = r.uniform(0.5, 3.4, n), r.gamma(3.0, 0.6, n) + 0.4
        self.back = r.uniform(0.35, 0.8, n) * v
        self.size = np.clip(r.lognormal(math.log(0.0055), 0.6, n), 0.003, 0.013)
        U, F = icosphere(1)[:2]
        self.U, self.F = np.asarray(U, float), np.asarray(F)
        V = np.zeros((n * len(self.U), 3)); g = Geo()
        g.add(V + np.tile(self.U, (n, 1)), (self.F[None] + np.arange(n)[:, None, None] * len(self.U)).reshape(-1, 3), mat=0)
        def f(q):
            q.out(q.principled(Base_Color=(0.86, 0.86, 0.82, 1), Roughness=0.25, IOR=1.33))
        self.o = bl.obj("spray", bl.mesh("spray", g, [bl.material("spray", f)]), lightgroup="glow")

    def at(self, t):
        u = (t / self.life + self.phase) % 1.0 * self.life
        half = 0.16 + 0.42 * np.clip((self.y + 4.0) / 2.6, 0, 1) ** 0.6
        P = np.stack([self.side * (half + self.out * u), self.y + self.back * u, -0.02 + self.up * u - 4.9 * u * u], 1)
        X = P @ self.b.M[:3, :3].T + self.b.M[:3, 3]
        k = self.size * np.clip(u / 0.05, 0, 1) * (X[:, 2] > -0.03)
        self.o.data.vertices.foreach_set("co", (X[:, None] + self.U[None] * k[:, None, None]).astype(np.float32).ravel())
        self.o.data.update()


def scene():
    s = Scene(sky=os.environ.get("POV_SKY", "morning"), seconds=float(os.environ.get("POV_S", 3.0)), wind=(0.5, -0.6), size=(1080, 1920), grain=0.010, exposure=float(os.environ.get("POV_EXPO", 1.55)))
    s.sky = dict(s.sky, az=-165, el=58, fill=1.5)          # high sun from behind: light falls into the canal between the palms
    canal = Canal(left=W2, right=W2)
    s.ground("mud", height=canal.height, grass=int(os.environ.get("POV_GRASS", 9000)), reach=60.0).water("river")
    end = V * s.seconds
    green(s, canal, -6, end + 130)
    if NARROW:
        monkey_bridge(s, 27.0)
    for y, dx, n in ((9, -1.9, 7), (15, 2.1, 9), (24, -2.3, 10), (33, 2.2, 8), (41, -2.0, 9), (52, 2.4, 10), (63, -2.2, 9), (75, 2.0, 9)):
        s.hyacinth((float(mid(y)) + dx * (1 if NARROW else 4), y), n, 0.45)
    me = s.boat("canoe", (0, 0), 180, finish="green", seed=4)
    follow(me, 0.0, V)
    if RACER:
        him = s.boat("canoe", (0, 0), 180, finish="blue", seed=9)
        follow(him, 15.0, V * 0.55, side=1.75)
        him.speed = V * 0.55
        p = s.person("anh-bay", on=him, detail=0)
        him.speed = 0.0
        p.perform(steers(p, (0.02, -him.hull.engine[0] - 0.35), 0), "panicked")
    me.heap("pumpkin", -3.25, -2.75, 0.02, 3)
    if BODY:
        me.course, me.speed = np.array([0.0, 1.0]), V * 0.6
        tam = s.person("tam", on=me, detail=1)
        me.speed = 0.0
        seat, floor = me.hull.seat(1.5) + 0.013, -0.045
        q = tam.sit(at=(0.0, -1.50), yaw=0, floor=floor, seat=seat - floor, forward=0.42, spread=0.15, lean=0.10, hands=None)
        for side, x in (("l", 1), ("r", -1)):
            y = -2.45
            w = me.side(y)
            q.reach(side, (x * (w + 0.02), y, me.hull.h.sheer(np.array(-y / me.L + 0.5)) + 0.045), palm=(-x * 0.25, 0, -1), fingers=(x * 0.75, -0.6, -0.35), shape="grip")
        q.breathe()
        tam.perform(q, "panicked")
    spray = Spray(s, me, V)
    drift = me.drift
    def moved(t):
        out = drift(t); spray.at(t); return out
    me.drift = moved

    y_seat, z_eye, vf = (-2.35, 0.80, 96.0) if LOW else (-2.35, 2.6, 60.0)

    def move(t):
        M = me.pose(t)
        n = lambda f, k: float(fbm(np.array([[t * f, k, 0.2]]), 2)[0])
        eye = np.array([0.03, y_seat, z_eye]) + [0.03 * n(4, 1), 0, 0.04 * n(5, 2) + 0.008 * n(14, 3)]
        if BODY and LOW:
            i = int(np.argmin(np.abs(tam.motion.t - t)))
            eye = tam.motion.eyes()[i] + [0, 0, tam.lift] + (eye - [0.03, y_seat, z_eye]) + [0, -0.07, 0.05]
        p = M[:3, :3] @ eye + M[:3, 3]
        y = p[1] + 13.0                                # the eyes go into the bend first, the bow follows
        q = np.array([float(mid(y)) + 0.6 * n(1.3, 5), y, -1.15 + 0.8 * n(2.2, 6)])
        return p, q, vf

    s.camera(move=move)
    develop = s._develop

    def blurred(C, seed, shutter=0.55, steps=15):
        """Motion blur of the camera, from depth: the library blurs only people."""
        import cv2
        t = seed / s.fps
        H, W = C.shape[:2]
        p, _, _, M, R, f = s._view(t, W, H)
        L = next(iter(s._plate.values()))
        y, x = np.mgrid[0:H, 0:W].astype(np.float32)
        z = np.where(L["a"] > 0.5, np.minimum(L["z"], 4000), 4000).astype(np.float32)
        X = np.stack([(x + 0.5 - W / 2) / f * z, (H / 2 - y - 0.5) / f * z, z], -1) @ R.astype(np.float32) + p.astype(np.float32)
        B = me.pose(t)
        q = (X - B[:3, 3]) @ B[:3, :3]
        own = (np.abs(q[..., 0]) < 0.72) & (np.abs(q[..., 1]) < 4.5) & (q[..., 2] < 1.3) & (q[..., 2] > -0.2) & (L["water"] < 0.02) & (L["who"] > 0.5)
        def seen(u):
            pu, _, _, _, Ru, fu = s._view(u, W, H)
            Bu = me.pose(u)
            Y = np.where(own[..., None], q @ Bu[:3, :3].T + Bu[:3, 3], X)
            c = (Y - pu) @ Ru.T
            d = np.maximum(c[..., 2], 0.05)
            return W / 2 + fu * c[..., 0] / d - 0.5, H / 2 - fu * c[..., 1] / d - 0.5
        h = shutter / s.fps / 2
        a, b = seen(t - h), seen(t + h)
        me.pose(t)
        dx, dy = (b[0] - a[0]).astype(np.float32), (b[1] - a[1]).astype(np.float32)
        k = np.minimum(1, 0.22 * W / np.maximum(np.hypot(dx, dy), 1e-3)); dx *= k; dy *= k
        C = C.astype(np.float32)
        o = cv2.GaussianBlur(own.astype(np.float32), (0, 0), 0.7)
        S, Q = np.zeros_like(C), np.zeros((H, W), np.float32)
        rng = np.random.default_rng(seed).uniform(-0.5, 0.5, (H, W)).astype(np.float32)
        for i in range(steps):
            u = (i + 0.5 + rng) / steps - 0.5
            mx, my = x + dx * u, y + dy * u
            w = 1 - np.abs(cv2.remap(o, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) - o) + 1e-3
            S += cv2.remap(C, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) * w[..., None]; Q += w
        return develop(S / Q[..., None], seed)

    s._develop = blurred
    return s
