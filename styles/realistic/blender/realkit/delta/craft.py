"""A boat in a scene: hull, cargo, sales pole and everything else that floats with it. Made by Scene.boat.

    b = s.boat("ghe-awning", at=(-4.5, 15.6), yaw=6, cargo="pineapple", number="CT - 03609")
    b.prop("stool", at=(0.4, -3.8))
    lan = s.person("lan", on=b)
    lan.act(lan.stand(at=b.spot("bow")[:2], yaw=20).sway().plant())

Everything on a boat is placed in the frame of the boat: metres, x to port, y towards the stern, z up from the waterline. So at yaw 0,
when the bow points at -y like the front of every building and person of the library, these are the directions of the world, and a
person on board with yaw 0 looks over the bow."""

import bpy
import numpy as np
from .. import bl, geo, store
from ..geo import Geo, norm, rot, xform
from . import boats, gear, goods, timber
from .pieces import PIECES, PROPS

FORE = xform(rot((0, 0, 1), -np.pi / 2))  # from the frame of hulls (x to the bow) to that of the boat
CODE = (boats, gear, goods, timber, geo)

# name -> (hull, length in metres, what it is)
BOATS = {
    "ghe-awning": ("awning", 14.0, "Trading boat with an arched tin house and an awning over the hold"),
    "ghe-house": ("house", 14.0, "Trading boat with a long timber house, ladder and wheelhouse"),
    "ghe-open": ("open", 14.0, "Trading boat with a big open hold, matting fence and a small shelter aft"),
    "sampan": (boats.Sampan, 5.2, "Small rowing boat of buyers and hawkers"),
    "canoe": (boats.Canoe, 8.4, "Long narrow motor canoe (vo lai) with a long-tail engine"),
}


def hull(kind, length=None, seed=0, load=0.5, red=True):
    make, L, _ = BOATS[kind]
    L = length or L
    return boats.Ghe(L, seed, load, make, red) if isinstance(make, str) else make(L, seed=seed, load=load)


class Boat:
    def __init__(self, scene, name, h, mats, at, yaw=0.0, speed=0.0, seed=0, lively=1.0):
        """h: from hull(). mats: materials in the order of timber.SLOTS. speed: metres a second over the bow. lively: how much it rolls."""
        self.scene, self.kit, self.name, self.hull, self.seed, self.lively = scene, scene.kit, name, h, seed, lively
        self.at, self.yaw, self.speed = np.asarray(at, float)[:2], np.radians(yaw), speed
        self.course = np.array([np.sin(self.yaw), -np.cos(self.yaw)])
        self.L, self.width = h.L, 2 * h.h.b
        self.trading = isinstance(h, boats.Ghe)
        self.top = 2.2  # height of all that stands on it
        self.e = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(self.e)
        self.objects, self.swinging, self.oars, self.wash = [], [], [], None
        self.count = 0
        self._put("hull", h.key, h.build, mats, FORE, smooth=False)
        self.drift(0.0)

    # ---------------------------------------------------------------- where things are
    @property
    def spots(self):
        """Names of the places on this boat."""
        return ("bow", "hold", "house", "stern", "roof") if self.trading else ("bow", "middle", "stern")

    def spot(self, name):
        """A place on the planks: (x, y, z)."""
        h, L = self.hull, self.L
        if self.trading:
            x = {
                "bow": h.deck[0] + 0.05,
                "hold": (h.hold["x0"] + h.hold["x1"]) / 2,
                "house": h.cabin[1] + 0.32,  # in front of its door
                "stern": h.stern[0] - 0.15,
                "roof": (h.cabin[0] + h.cabin[1]) / 2 + 0.6,
            }[name]
            return np.array([0.0, -x, h.roof if name == "roof" else self.floor(0.0, -x)])
        x = {"bow": L * 0.28, "middle": 0.0, "stern": -L * 0.37}[name]
        return np.array([0.0, -x, self.floor(0.0, -x)])

    def floor(self, x, y):
        """Height of the planks at a place on the boat; accepts arrays."""
        y = np.asarray(y, float)
        z = np.vectorize(self.hull.floor)(-y)
        return z if y.ndim else float(z)

    def side(self, y, z=None):
        """How far the inside of the hull is from the middle at y, by default just below the gunwale."""
        return float(self.hull.h.width(-y, self.hull.top - 0.02 if z is None else z))

    def world(self, point, t=None):
        """A place on the boat, or many, seen from the world; at second t, or as it lies now."""
        M = self.M if t is None else self.pose(t)
        return np.asarray(point, float) @ M[:3, :3].T + M[:3, 3]

    def here(self, point, t=0.0):
        """A point of the world seen from the boat as it lies at second t in calm water: for somebody on board to look at."""
        p = self.at + self.course * self.speed * t
        return (np.asarray(point, float) - [*p, self.level]) @ rot((0, 0, 1), self.yaw)

    @property
    def level(self):
        return self.scene.level or 0.0

    # ---------------------------------------------------------------- what is on it
    def _own(self, name, data, M=None):
        o = bl.obj(f"{self.name}_{name}", data, M)
        return self._adopt(o)

    def _adopt(self, o):
        o.parent = self.e
        o.pass_index = 1  # scene.py keeps what moves apart from leaves that sway
        self.objects.append(o)
        return o

    def _put(self, name, key, make, mats, M=None, smooth=True):
        """An object from a Geo. key: what it is known by on disk, None for shapes that are quick to build."""
        g = make().arrays() if key is None else store.geometry(key, make, CODE)
        return self._own(name, bl.mesh_from_arrays(f"{self.name}_{name}", *g, mats, smooth), M)

    def _next(self):
        self.count += 1
        return self.count

    def put(self, name, mesh, at, yaw=0.0):
        """Any mesh, for example of signs.py. at: (x, y) on the planks or (x, y, z)."""
        z = at[2] if len(at) == 3 else self.floor(at[0], at[1])
        return self._own(f"{name}{self._next()}", mesh, xform(rot((0, 0, 1), np.radians(yaw)), (at[0], at[1], z)))

    def without(self, *what):
        """Take things off again: "pole" (the sales pole with its samples), "anchor" (the rope that crosses the picture in front of a bow),
        "wash", or any part of the name of an object."""
        hung = {o.name for o, *_ in self.swinging}
        for k in what:
            for o in [o for o in self.objects if k in o.name or (k == "pole" and (o.name in hung or o.name.endswith("_beo")))]:
                self.objects.remove(o)
                bpy.data.objects.remove(o)
            if k == "pole":
                self.swinging = []
            if k == "wash":
                self.wash = None
        return self

    def prop(self, name, at, yaw=0.0, variant=0, scale=1.0):
        """Something from pieces.PROPS. at: (x, y) on the planks or (x, y, z)."""
        if name not in PROPS:
            raise KeyError(f'no prop "{name}"; there are: {", ".join(PROPS)}')
        z = at[2] if len(at) == 3 else self.floor(at[0], at[1])
        self.top = max(self.top, z + PIECES[name].height * scale)
        M = xform(rot((0, 0, 1), np.radians(yaw)), (at[0], at[1], z), scale)
        return self._own(f"{name}{self._next()}", self.scene.piece(name, variant), M)

    def _pile(self, kind, P, which, R, M=None):
        o = bl.instancer(f"{self.name}_pile{self._next()}", self.scene.goods(kind), P, which, M=R)
        if M is not None:
            o.matrix_world = bl.Matrix(M.tolist())
        for q in bpy.data.collections[o.name + "_protos"].objects:
            q.pass_index = 1
        return self._adopt(o)

    def _over(self, kind, P, which, R):
        """How far each piece of a heap would reach through the side of the hull, in metres. All in the frame of the hull."""
        h, out = self.hull.h, np.zeros(len(P))
        for k, me in enumerate(self.scene.goods(kind)):
            V = np.empty(len(me.vertices) * 3, np.float32)
            me.vertices.foreach_get("co", V)
            V = V.reshape(-1, 3)[:: max(1, len(me.vertices) // 300)]
            i = np.flatnonzero(which == k)
            X = np.einsum("nij,vj->nvi", R[i], V) + P[i, None]
            gap = np.abs(X[..., 1]) - h.width(X[..., 0], X[..., 2])
            out[i] = np.where(X[..., 2] < h.top, gap, 0).max(1, initial=0)
        return out

    def heap(self, kind, y0, y1, height, seed=None):
        """Goods across the whole hull from y0 to y1 (towards the stern), heaped up to `height` metres over the gunwale."""
        h, seed = self.hull.h, self.seed if seed is None else seed
        x0, x1 = -max(y0, y1), -min(y0, y1)
        zt, r = float(h.top), goods.KINDS[kind]["r"]
        if self.trading:
            base, below, flat, limit = self.hull.hold["z"], 0.35, 0.5, 2400
        else:
            base, below, flat, limit = -0.03, 0.12, 0.4, 900
        w = float(h.width((x0 + x1) / 2, zt - (0 if self.trading else 0.02)))
        f = goods.mound(x0, x1, -w, w, zt - below, height + below, seed, flat)
        P, which, R = goods.heap(kind, x0, x1, -w, w, f, base, seed * 7, limit)
        P = P[near := np.abs(P[:, 1]) < h.width(P[:, 0], np.minimum(P[:, 2], zt)) - r * 0.3]
        which, R = which[near], R[near]
        over = self._over(kind, P, which, R)
        P[:, 1] -= np.sign(P[:, 1]) * np.minimum(over, 1.5 * r)  # moved in from the side
        ok = self._over(kind, P, which, R) < 0.01
        self.top = max(self.top, zt + height + r)
        return self._pile(kind, P[ok], which[ok], R[ok], FORE)

    def cargo(self, kinds, height=0.75):
        """Fill the hold, or the middle of a small boat, with one or more kinds of goods from the stern to the bow."""
        kinds = [kinds] if isinstance(kinds, str) else list(kinds)
        x0, x1 = (self.hull.hold["x0"], self.hull.hold["x1"]) if self.trading else (-0.12 * self.L, 0.30 * self.L)
        gap = 0.0 if self.trading else 0.10
        X = np.linspace(x0, x1 + gap, len(kinds) + 1)
        for i, k in enumerate(kinds):
            self.heap(k, -X[i], -(X[i + 1] - gap), height, self.seed + i)
        return self

    def basket(self, kind, at, r=0.27, height=0.20, seed=0):
        """A bamboo basket full of goods. at: (x, y) on the planks or (x, y, z)."""
        at = np.array([at[0], at[1], at[2] if len(at) == 3 else self.floor(at[0], at[1])], float)
        name = f"basket {r} {height}"
        self._own(f"basket{self._next()}", self.scene.mesh(name, lambda: goods.basket(r, height), ["basket"], CODE), xform(None, at))
        q = r * 0.9
        f = goods.mound(-q, q, -q, q, height * 0.8, 0.12, seed, 0.3)
        P, which, R = goods.heap(kind, -q, q, -q, q, f, height * 0.35, seed, 160)
        ok = np.hypot(P[:, 0], P[:, 1]) < q - goods.KINDS[kind]["r"] * 0.5
        return self._pile(kind, P[ok] + at, which[ok], R[ok])

    def pole(self, kinds, at=None, height=4.8, lean=None, seed=None):
        """Cay beo: the pole at the bow with samples of what is for sale, from the top down. lean: per metre of height, to port and aft."""
        seed = self.seed if seed is None else seed
        lean = lean or ((0.06, -0.05), (-0.20, 0.08), (0.30, -0.10), (-0.12, -0.02), (0.18, 0.05))[seed % 5]
        if at is None:
            at = FORE[:3, :3] @ self.hull.pole if self.trading else self.spot("bow") + [0.15, 0, 0]
        g, hung, top = goods.beo(list(kinds), height, lean, seed)
        self._own("beo", bl.mesh(f"{self.name}_beo", g, self.kit.list(("bamboo", "red" if seed % 2 else "nylon"))), xform(None, at))
        self.top = max(self.top, at[2] + top[2])
        for j, (kind, q, R) in enumerate(hung):
            o = self._own(f"sample{j}", self.scene.sample(kind, j % 3))
            self.swinging.append((o, q + at, R, 0.8 + 0.1 * (j % 4), j * 1.7 + seed))
        return self

    def dress(self, flowers=True, laundry=True):
        """What a family keeps on its trading boat: flower pots, stacked baskets, buckets on the roof, washing, the anchor rope."""
        if not self.trading:
            raise ValueError("only trading boats have a house and a foredeck to dress")
        h, seed = self.hull, self.seed
        house = h.kind == "house"
        x0, x1 = h.cabin
        rng = np.random.default_rng(seed + 40)
        hull = lambda x, y, z: (y, -x, z)
        for q in range(3):
            y = rng.uniform(x0 + (2.9 if house else 0.5), x1 - 0.5)
            self.prop("plastic-bucket", hull(y, rng.uniform(-0.6, 0.6), h.roof - 0.05), variant=q)
        x = x0 + (3.4 if house else 1.2)
        self.prop("crate", hull(x, 0.3, h.roof - 0.02), yaw=-78, variant=0)
        self.prop("crate", hull(x + 0.05, 0.28, h.roof + 0.24), yaw=-84, variant=1)
        self.prop("stool", hull(x1 + 0.38, -0.45, h.top - 0.03), variant=seed % 2)
        self.prop("kettle", hull(x1 + 0.30, 0.55, h.top - 0.03), yaw=-90)
        self.prop("lidded-pot", hull(x1 + 0.35, 0.95, h.top - 0.03), yaw=-90)
        at = hull(x1 + 0.55, 0.62 * (-1) ** seed, h.top - 0.02)
        for j in range(2 + seed % 2):
            self.prop("bamboo-basket", (at[0], at[1], at[2] + 0.085 * j), yaw=rng.uniform(0, 360))
        if flowers:
            x = h.hold["x1"] + 0.42
            z = float(h.h.sheer(np.array(x / self.L + 0.5))) - 0.07
            w = float(h.h.half(np.array(x / self.L + 0.5))) - 0.30
            pots = [(x + rng.uniform(-0.05, 0.10), s * w, z) for s in ((1, -1), (1,), (-1, 1))[seed % 3]]
            pots += [(x1 - 0.35, y, h.roof - 0.03) for y in (-0.75, -0.38)] if house else []
            for j, p in enumerate(pots):
                self.prop("flowerpot", hull(*p), yaw=rng.uniform(0, 360), variant=(seed + 2 * j) % 6)
        if laundry:
            self._laundry(rng)
        self._anchor()
        return self

    def _laundry(self, rng):
        h = self.hull
        (x0, x1), z, y = h.cabin, h.top + 1.42, h.eaves + 0.02
        g = Geo()
        line = timber.sag((x1 + 0.1, y - 0.1, z - 0.05), (x0 - 0.1, y + 0.10, z - 0.10), 0.05)
        timber.rope(g, line, 0.004, mat=0)
        for q in range(rng.integers(2, 5)):
            t = rng.uniform(0.05, 0.45)
            p = line[0] * (1 - t) + line[-1] * t + [0, 0.10, -0.04]
            timber.laundry(g, p, rng.uniform(0.18, 0.30), rng.uniform(0.45, 0.7), 1 + q % 3, q + self.seed)
        mats = self.kit.list(("rope", "wash-red", "wash-white", "wash-blue"))
        o = self._own("wash", bl.mesh(f"{self.name}_wash", g, mats), FORE)
        V = np.empty(len(o.data.vertices) * 3, np.float32)
        o.data.vertices.foreach_get("co", V)
        self.wash = o, V.reshape(-1, 3), z - 0.10

    def _anchor(self):
        """Rope coiled round a post of the bow and running down into the water."""
        L, h, side = self.L, self.hull, (-1) ** self.seed
        g = Geo()
        p = np.array([L / 2 - 1.15, 0.34, h.deck[2] + 0.30])
        u = np.linspace(0, 2 * np.pi, 16)
        for k in range(5):
            timber.rope(g, np.stack([0.075 * np.cos(u), 0.075 * np.sin(u), 0.022 * k - 0.06 + 0.003 * u], 1) + p, 0.011, 0)
        timber.rope(g, timber.sag(h.bow, (L / 2 + 2.9, 0.7 * side, -1.3), 0.34), 0.011, 1)
        self._own("anchor", bl.mesh(f"{self.name}_anchor", g, self.kit.list(("wet-rope", "rope"))), FORE)

    # ---------------------------------------------------------------- rowing
    def row(self, person, period=2.3, y=None):
        """Someone stands at the stern and pushes two crossed oars. Returns the motion, to add looks to and to hand to person.act."""
        from ..people import motion

        h = self.hull.h
        x = -self.L * 0.37 if y is None else -y
        zf = float(h.sheer(np.array(x / self.L + 0.5))) - (0.02 if x < -self.L * 0.42 else 0.12)
        k = person.sk["upperarm_l"][2] / 1.30
        g = Geo()
        pins, xp = {}, x + 0.42
        zt = float(h.sheer(np.array(xp / self.L + 0.5)))
        for s in (1, -1):
            p = np.array([xp, s * (float(h.half(np.array(xp / self.L + 0.5))) - 0.01), 0])
            timber.beam(g, p + [0, 0, zt - 0.15], p + [0, s * 0.02, zt + 0.30], 0.035, 0.035, timber.TRIM, up=(1, 0, 0))
            u = np.linspace(0, 2 * np.pi, 12)
            timber.rope(g, np.stack([p[0] + 0.035 * np.cos(u), p[1] + 0.035 * np.sin(u), 0 * u + zt + 0.24], 1), 0.007)
            pins[s] = np.array([p[1], -p[0] - 0.03, zt + 0.24])
        self._own("pins", bl.mesh(f"{self.name}_pins", g, self.kit.small("grey")), FORE)

        def grip(t, s):
            """Where the hand of the port (1) or starboard (-1) oar is: the oars cross in front of the rower."""
            a = 2 * np.pi * np.asarray(t, float) / period
            return np.stack([0 * a - s * 0.13, -(x + (0.34 + 0.15 * np.sin(a)) * k), zf + 1.02 * k + 0.085 * np.cos(a)], -1)

        mesh = self.scene.mesh("oar", _oar, ["oar"], CODE)
        self.oars.append(({s: self._own(f"oar{s}", mesh) for s in (1, -1)}, pins, grip))
        m = motion.stand(person.sk, person.seconds, at=(0.0, -x), floor=zf)
        push = np.sin(2 * np.pi * m.t / period)
        m.root += np.stack([0 * push, 0.02 - 0.05 * push, -0.03 - 0.012 * np.abs(push)], 1)
        m.lean(1 + 0 * push, pitch=0.20).lean(push, pitch=0.16)
        spots = {"l": (0.10, -0.20, 0.15), "r": (-0.11, 0.16, 0.30)}
        motion.feet(m, (0.0, -x), 0.0, spots, (0.1, -1, 0))

        def hold(m):
            """Each hand lies on the outer half of its crossbar, the fingers over the front."""
            for side, s in (("l", -1), ("r", 1)):
                out = 1.0 if side == "l" else -1.0
                p = grip(m.t, s)
                d = norm(pins[s] - p)
                bar = norm(np.cross([0, 0, 1.0], d))
                ahead = np.cross(bar, [0, 0, 1.0])
                palm = norm(0.45 * ahead - [0, 0, 1.0])
                on = p - 0.05 * d + out * 0.052 * bar - 0.030 * palm - [0, 0, person.lift]
                m.reach(side, on, palm=palm, fingers=norm(ahead - [0, 0, 0.1]), pole=(out * 0.6, 0.35, -0.8), along=0.085)

        m.hand("l", "grip").hand("r", "grip")
        m.late.append(hold)  # the oars do not follow a chest that turns to look at somebody
        return m

    # ---------------------------------------------------------------- moving
    def move_to(self, at, yaw, speed=0.0):
        """Another place, yaw in degrees and speed. Before anybody on board looks at something."""
        self.at, self.yaw, self.speed = np.asarray(at, float)[:2], np.radians(yaw), speed
        self.course = np.array([np.sin(self.yaw), -np.cos(self.yaw)])
        return self.drift(0.0)

    def glide(self, metres):
        """The boat follows metres(t), a function of the second: how far along its course it is from where it stands."""
        pose, start = self.pose, self.at.copy()

        def moved(t):
            self.at, self.speed = start + self.course * metres(t), 0.0
            return pose(t)

        self.pose = moved
        return self.drift(0.0)

    def knock(self, at, size=0.17, period=0.75, fade=0.9):
        """Something hits the boat at second `at`; it rolls until it is calm again. size: radians. See moves.flail."""
        pose = self.pose

        def rolled(t):
            u = max(t - at, 0.0)
            return pose(t) @ xform(rot((0, 1, 0), size * np.sin(2 * np.pi * u / period) * np.exp(-u / fade)))

        self.pose = rolled
        return self.drift(0.0)

    # ---------------------------------------------------------------- time
    def pose(self, t):
        """Matrix from the boat to the world at second t."""
        p = self.at + self.course * self.speed * t
        head = self.yaw - np.pi / 2
        lift, pitch, roll = 0.0, 0.0, 0.0
        if self.scene.waves is not None:
            lift, pitch, roll = self.scene.waves.ride(*p, head, self.L, self.width, t, self.seed, self.lively)
        R = rot((0, 0, 1), head) @ rot((0, 1, 0), -pitch) @ rot((1, 0, 0), roll) @ rot((0, 0, 1), np.pi / 2)
        return xform(R, (*p, self.level + lift))

    def drift(self, t):
        """Put the boat and everything that moves on it into the state of second t."""
        self.M = self.pose(t)
        self.e.matrix_world = bl.Matrix(self.M.tolist())
        for o, q, R, period, phase in self.swinging:
            a = 0.045 * np.sin(6.283 * t / (1.3 * period) + phase) + 0.05
            b = 0.030 * np.sin(6.283 * t / (1.6 * period) + 2 * phase)
            o.matrix_basis = bl.Matrix(xform(rot((1, 0, 0), a) @ rot((0, 1, 0), b) @ R, q).tolist())
        for oars, pins, grip in self.oars:
            for s, o in oars.items():
                p = grip(t, s)
                d = norm(pins[s] - p)
                flat = norm(np.cross([0, 0, 1.0], d))
                o.matrix_basis = bl.Matrix(xform(np.stack([np.cross(flat, d), flat, d], 1), p).tolist())
        if self.wash:
            o, V, z = self.wash
            low = np.maximum(z - V[:, 2], 0)
            X = V.copy()
            X[:, 1] -= low * (0.10 + 0.09 * np.sin(1.7 * t + V[:, 0] * 1.3 + self.seed) + 0.04 * np.sin(4.3 * t + V[:, 0] * 5))
            X[:, 0] += low * 0.05 * np.sin(2.3 * t + self.seed)
            o.data.vertices.foreach_set("co", X.astype(np.float32).ravel())
            o.data.update()
        return self

    def hollow(self, V):
        """Push the water mesh down where it would stand in the hull. V: vertices of the water, changed in place."""
        h = self.hull.h
        i = np.flatnonzero((np.abs(V[:, :2] - self.M[:2, 3]) < self.L * 0.56).all(1))
        if len(i) == 0:
            return V
        q = (V[i] - self.M[:3, 3]) @ self.M[:3, :3]
        u, side = -q[:, 1] / self.L + 0.5, q[:, 0]
        c = np.clip(u, 0.03, 0.97)
        v = np.clip(-h.keel(c) / (h.sheer(c) - h.keel(c)), 0, 1)
        inside = (u == c) & (h.keel(c) < -0.04) & (np.abs(side) < h.surf(c, v**0.85)[:, 1] - 0.035)
        V[i[inside], 2] = self.level - 0.9
        return V

    def push_aside(self, X, room=0.34):
        """Move floating plants, (n, 2) in the world and changed in place, out of the way of the hull as it lies now: else their leaves
        would reach through the planks. room: metres from the side."""
        q = (np.column_stack([X, np.full(len(X), self.M[2, 3])]) - self.M[:3, 3]) @ self.M[:3, :3]
        u = -q[:, 1] / self.L + 0.5
        i = np.flatnonzero((u > -0.08) & (u < 1.08))
        if len(i):
            k = np.clip(u[i], 0.01, 0.99)
            wide = np.asarray(self.hull.h.half(k), float) + room
            wide *= np.clip(np.minimum(u[i] + 0.08, 1.08 - u[i]) / 0.08, 0, 1)  # plants pass round the ends
            x = q[i, 0]
            near = np.abs(x) < wide
            q[i[near], 0] = np.where(x[near] < 0, -1, 1) * wide[near]
            X[i[near]] = (q[i[near]] @ self.M[:3, :3].T + self.M[:3, 3])[:, :2]
        return X

    def outline(self):
        """Points that enclose the boat as it lies now, in the world."""
        a, b = self.L / 2, self.width / 2 + 0.5
        far = 2.7 if self.trading or self.oars or isinstance(self.hull, boats.Canoe) else 0.7
        b += 1.0 if self.oars else 0.0
        return self.world([(x, y, z) for x in (-b, b) for y in (-a - far, a + far) for z in (-0.3, self.top + 0.2)])

    def visible(self, yes):
        for o in self.objects:
            o.hide_render = not yes
        return self


def _oar():
    g = gear.oar(3.0)
    gear.crossbar(g, np.array([0, 0, -0.05]))
    return g


class Raft:
    """Water hyacinth that drifts with the current: every plant rides the waves by itself."""

    def __init__(self, scene, meshes, at, n, spread, current, seed):
        r = np.random.default_rng(seed)
        self.scene, self.current = scene, np.asarray(current, float)
        self.plants = []
        for _ in range(n):
            o = bl.obj("hyacinth", meshes[r.integers(len(meshes))])
            o.pass_index = 1
            p = np.array([at[0] + r.normal(0, spread), at[1] + r.normal(0, spread * 0.8)])
            self.plants.append((o, p, r.uniform(0, 2 * np.pi), r.uniform(0.8, 1.2)))
        self.drift(0.0)

    def drift(self, t):
        X = np.array([p for _, p, _, _ in self.plants]) + self.current * t
        for b in self.scene.boats:
            b.push_aside(X)
        level = self.scene.level or 0.0
        z = self.scene.waves.height(X[:, 0], X[:, 1], t, lmin=0.8) if self.scene.waves is not None else 0 * X[:, 0]
        self.now = np.column_stack([X, level + z + 0.005])
        for (o, _, a, k), p in zip(self.plants, self.now):
            o.matrix_world = bl.Matrix(xform(rot((0, 0, 1), a), p, k).tolist())
        return self

    def outline(self):
        a, b = self.now.min(0) - [0.5, 0.5, 0.1], self.now.max(0) + [0.5, 0.5, 0.35]
        return np.array([(x, y, z) for x in (a[0], b[0]) for y in (a[1], b[1]) for z in (a[2], b[2])])

    def visible(self, yes):
        for o, *_ in self.plants:
            o.hide_render = not yes
        return self


def clashes(fleet, times):
    """Boats that run into each other: [(name, name, first second, depth in metres)] for hulls that overlap by more than 3 cm."""

    def frame(b, t):
        head = b.yaw - np.pi / 2
        return np.array([[np.cos(head), np.sin(head)], [-np.sin(head), np.cos(head)]]), b.at + b.course * b.speed * t

    def outline(b, t):
        u = np.linspace(0.01, 0.99, 40)
        w, x = np.maximum(np.asarray(b.hull.h.half(u), float), 0.02), (u - 0.5) * b.L
        R, p = frame(b, t)
        return np.concatenate([np.stack([x, s * w], 1) for s in (-1, 0, 1)]) @ R + p

    def depth(b, P, t):
        R, p = frame(b, t)
        q = (P - p) @ R.T
        u = q[:, 0] / b.L + 0.5
        d = np.asarray(b.hull.h.half(np.clip(u, 0.01, 0.99)), float) - np.abs(q[:, 1])
        return np.where((u > 0.01) & (u < 0.99), d, -1.0).max()

    out = []
    for i, a in enumerate(fleet):
        for b in fleet[i + 1 :]:
            worst = np.array([max(depth(b, outline(a, t), t), depth(a, outline(b, t), t)) for t in times])
            if (worst > 0.03).any():
                out.append((a.name, b.name, round(float(times[np.argmax(worst > 0.03)]), 2), round(float(worst.max()), 2)))
    return out
