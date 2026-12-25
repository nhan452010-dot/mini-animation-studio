"""A scene of the REALISTIC style: say what stands where, then ask for pictures.

    from realkit import Scene
    s = Scene(sky="golden", seconds=5)
    s.ground("meadow", paths=[[(-1, -5), (2, 21)]])
    s.house("cottage", at=(2, 26), yaw=-15, chimney=True)
    s.tree("oak", at=(-6, 28))
    s.camera(at=(0, 0, 1.7), to=(0, 26, 4.5), vfov=50)

World: metres, z up, cameras usually look along +y. Angles in degrees. Everything is seeded: same scene, same second, same picture.

How a picture is made (layers, because path tracing a whole picture on a CPU takes minutes):
1. Solid things: Cycles, one image per light (sun, sky, every fire), denoised. While the camera stands still they are rendered once.
2. Water: only its part of the picture is rendered again for every frame.
3. Leaves and grass are moved in the wind by shifting their pixels (layer "sway").
4. Fire, smoke and dust: simulations marched in front of the depth map; fires light the scene and are mirrored in water.
5. Sky and haze behind, then bloom, grade, film curve and grain."""

import ctypes, hashlib, math, os, pickle
import numpy as np
from . import bl, effects, geo, ground as gd, houses, props, sky as sk, store, trees, volumes, water as wt
from .delta import bank, craft, gear, goods, materials, pieces, timber
from .geo import Geo, rot, smooth, xform
from .native import WORK, native

F3 = ctypes.c_float * 3


class _Post(ctypes.Structure):
    _fields_ = [
        ("expo", ctypes.c_float),
        ("bloom", ctypes.c_float),
        ("bthr", ctypes.c_float),
        ("vig", ctypes.c_float),
        ("grain", ctypes.c_float),
        ("sat", ctypes.c_float),
        ("contrast", ctypes.c_float),
        ("lift", F3),
        ("gain", F3),
        ("warm", ctypes.c_float),
        ("ca", ctypes.c_float),
        ("seed", ctypes.c_uint32),
        ("sharp", ctypes.c_float),
    ]


BUILDINGS = {  # name -> half footprint
    **{k: v[1] for k, v in houses.CATALOG.items()},
    "church": (6.0, 9.0),
    "windmill": (4.0, 4.0),
    **{k: p.foot for k, p in pieces.HOUSES.items()},
}
PROPS = {
    "well": props.well,
    "cart": lambda: props.cart(5, 14),
    "cart-empty": lambda: props.cart(6, 0),
    "barrel": props.barrel,
    "bucket": props.bucket,
    "haystack": lambda: props.haystack(3),
    "logs": lambda: logs(),
    **{k: p.make for k, p in pieces.PROPS.items()},
}
TREES = {**{k: v[2] for k, v in trees.CATALOG.items()}, **{k: p.height for k, p in pieces.TREES.items()}}  # name -> height
DELTA = bank, gear, geo, goods, pieces, timber  # the code that shapes what comes from the delta
MIST = 4000.0  # metres covered by the haze pass
GLOW = 0.30  # brightness of lit windows and film lights in the finished picture
HEAD_SPP = 64  # samples for heads of people that are small in the picture
HEAD_SIZE = 0.045  # of the height of the picture; smaller heads get no run of their own, which costs 10 s in a full scene, and plain skin


def logs(seed=3, n=7, r=0.42):
    """Firewood and a ring of stones for a camp fire."""
    rng = np.random.default_rng(seed)
    g = Geo()
    for i in range(n):
        a = i * 2.4 + rng.normal(0, 0.2)
        d = np.array([math.cos(a), math.sin(a), 0])
        houses.beam(
            g, rng, d * r * 0.95 + [0, 0, 0.04], -d * r * 0.18 + [0, 0, 0.20 + 0.02 * i], 0.075, 0.07, wob=0.012, rnd=rng.uniform(0.05, 0.5)
        )
    a = np.arange(13) * 2 * np.pi / 13
    C = np.stack([np.cos(a), np.sin(a), 0 * a], 1) * (r + 0.16) + [0, 0, 0.05]
    houses.stones(
        g,
        rng,
        C,
        np.stack([rng.uniform(0.20, 0.30, 13), rng.uniform(0.14, 0.2, 13), rng.uniform(0.18, 0.26, 13)], 1),
        np.eye(3),
        rough=0.16,
    )
    return g


def geometry(key, make):
    """Arrays of a mesh of the village, kept on disk. The key must say everything the shape depends on."""
    return store.geometry(key, make, (houses, trees, props))


class Scene:
    def __init__(
        self,
        sky="morning",
        seconds=5.0,
        fps=30,
        size=(1440, 2560),
        seed=1,
        wind=(1.6, 0.5),
        exposure=1.0,
        clear=None,
        bloom=0.12,
        contrast=0.12,
        grain=0.014,
        blur=True,
    ):
        """wind: metres per second along x and y, for leaves, clouds and waves. exposure: factor on that of the sky. clear: metres at which haze hides 63 %. blur: motion blur of people."""
        if sky not in sk.SKIES:
            raise KeyError(f'no sky "{sky}"; there are: {", ".join(sk.SKIES)}')
        self.sky_name, self.sky = sky, sk.SKIES[sky]
        self.seconds, self.fps, self.size, self.seed, self.wind = seconds, fps, size, seed, np.asarray(wind, float)
        self.rng = np.random.default_rng(seed)
        self.look = dict(expo=self.sky["expo"] * exposure, bloom=bloom, contrast=contrast, grain=grain, sat=self.sky.get("sat", 1.06))
        self.clear = clear or self.sky["clear"]
        self.blur = blur
        self.fine_heads = True  # heads get samples of their own; without, a draft is a third faster, with dots where hair meets the sky
        self.sc = bl.reset()
        self.meshes = {}
        self.fx = []
        self.places = []
        self.paths = []
        self.people = []
        self.boats = []
        self.rafts = []
        self.lamps = []
        self.level = None
        self.height = lambda x, y: 0.0 * np.asarray(x, float)
        self.kind = None
        self.waves = None
        self.path = None
        self._plate = {}
        self._back = {}
        self._ready = False
        self.stamp = None
        self.M = houses.materials(bl, night=1.0 if sky in ("dusk", "moonlight") else 0.0)
        self.T = trees.materials(bl)
        self.kit = materials.Kit()

    @property
    def movers(self):
        """What can be somewhere else in the next picture. Boats come first: water and people on board follow them."""
        return [*self.boats, *self.rafts, *self.people]

    # ---------------------------------------------------------------- what stands in it
    def ground(self, kind="meadow", height=None, paths=(), width=2.4, grass=16000, reach=45.0, hills=1.0):
        """Land. height: function (x, y) -> z, else soft hills. paths: polylines of bare earth. grass: number of tufts near the camera, reach: how far they go."""
        self.kind = kind
        self.paths = [np.asarray(p, float) for p in paths]
        self.width = width
        self.height = height or (lambda x, y: gd.rolling(x, y, hills, self.seed * 3.7))
        self.grass = (grass, reach)
        return self

    def water(self, kind="lake", level=0.0):
        """Water wherever the ground lies below `level`. Call after ground()."""
        w = wt.WATERS[kind]
        self.level = level
        self.water_kind = kind
        self.waves = wt.Waves(self.seed + 3, self.wind if np.any(self.wind) else (1, 0), rms=w["rms"], lo=w["lo"], hi=w["hi"])
        return self

    def z(self, x, y):
        return float(self.height(np.array(float(x)), np.array(float(y))))

    def add(self, name, arrays, mats, at, yaw=0.0, scale=1.0, sink=0.0, foot=1.0):
        """Any mesh as arrays (V, tris, quads, tri slots, quad slots, attributes). at: (x, y) on the ground or (x, y, z)."""
        if name not in self.meshes:
            self.meshes[name] = bl.mesh_from_arrays(name, *arrays, mats)
        z = at[2] if len(at) == 3 else self.z(*at) - sink
        self.places.append((at[0], at[1], foot))
        return bl.obj(name, self.meshes[name], xform(rot((0, 0, 1), math.radians(yaw)), (at[0], at[1], z), scale), lightgroup="glow")

    def mesh(self, name, make, mats, modules):
        """A mesh from the delta, made once for a scene. make() returns a Geo, mats: names of materials."""
        if name not in self.meshes:
            flat = name.split(".")[0] in pieces.HOUSES
            self.meshes[name] = bl.mesh_from_arrays(name, *store.geometry(name, make, modules), self.kit.list(mats), not flat)
        return self.meshes[name]

    def piece(self, name, variant=0):
        """Mesh of something from delta/pieces.py."""
        p = pieces.PIECES[name]
        i = variant % p.variants
        return self.mesh(f"{name}.{i}", lambda: p.make(i), p.slots(i), DELTA)

    def _place(self, name, at, yaw, variant, scale=1.0):
        p = pieces.PIECES[name]
        z = at[2] if len(at) == 3 else (self.level or 0.0) if p.level else self.z(*at)
        if not p.level:  # grass goes on below what stands on stilts
            self.places.append((at[0], at[1], max(p.foot)))
        return bl.obj(
            name, self.piece(name, variant), xform(rot((0, 0, 1), math.radians(yaw)), (at[0], at[1], z), scale), lightgroup="glow"
        )

    def goods(self, kind):
        """Four meshes of one kind of produce."""
        if kind not in goods.KINDS:
            raise KeyError(f'no goods "{kind}"; there are: {", ".join(goods.KINDS)}')
        if kind not in self.meshes:
            make = goods.KINDS[kind]["make"]
            self.meshes[kind] = [
                bl.mesh_from_arrays(f"{kind}{i}", *store.geometry(f"{kind} {i}", lambda i=i: make(i), DELTA), self.kit.produce(kind))
                for i in range(4)
            ]
        return self.meshes[kind]

    def sample(self, kind, i=0):
        """Mesh of what hangs from a sales pole for one kind of goods: a single fruit or a bunch."""
        key = f"hanging {kind} {i}"
        if key not in self.meshes:
            self.meshes[key] = bl.mesh_from_arrays(key, *store.geometry(key, lambda: goods.hanging(kind, i), DELTA), self.kit.produce(kind))
        return self.meshes[key]

    def house(self, name, at, yaw=0.0, lit=False, burnt=0.0, chimney=False, fire=False, detail=62, variant=0):
        """A building. lit: light in the windows. burnt: roof damage 0..1.3. chimney: smoke, True or a density such as 2.5. fire: burning
        roof. detail: straws per square metre of thatch. variant: of the houses at the river, see delta/pieces.py."""
        if name not in BUILDINGS:
            raise KeyError(f'no building "{name}"; there are: {", ".join(BUILDINGS)}')
        if name in pieces.HOUSES:
            if lit or burnt or chimney or fire:
                raise ValueError(f"{name} has no lights, chimney or thatched roof")
            return self._place(name, at, yaw, variant)
        cottage = name in houses.CATALOG
        key = f"{name}_{int(lit)}_{burnt}_{detail}"
        if not cottage and (burnt or fire or chimney):
            raise ValueError(f"{name} has no thatched roof or chimney")
        if cottage:
            k = dict(houses.CATALOG[name][0], lit=lit, dens=detail)
            make = lambda: houses.cottage(burn=houses.burnt(k["seed"] + 100, burnt) if burnt else None, **k)
        else:
            make = {"church": lambda: props.church(lit=float(lit)), "windmill": props.windmill}[name]
        hx, hy = BUILDINGS[name]
        o = self.add(key, geometry(key, make), self.M, at, yaw, foot=max(hx, hy))
        a = math.radians(yaw)
        base = np.array(o.matrix_world.translation)
        if name == "windmill":
            self.add("sails", geometry("sails", props.sails), self.M, tuple(base + rot((0, 0, 1), a) @ self.hub()), yaw)
        if chimney:
            self.effect(
                "chimney-smoke",
                tuple(base + rot((0, 0, 1), a) @ houses.chimney_top(name)),
                dens=float(chimney),
                yaw=math.degrees(math.atan2(self.wind[1], self.wind[0])) if np.any(self.wind) else 0,
                offset=self.rng.uniform(0, 5),
            )
        if fire:
            L, D = houses.CATALOG[name][0]["L"], houses.CATALOG[name][0]["D"]
            self.effect(
                "roof-fire",
                tuple(base + [0, 0, houses.eaves(name) + 0.1]),
                yaw=yaw,
                stretch=(L / 9, D / 5.6, 1.1),
                offset=self.rng.uniform(0, 5),
            )
        return o

    @staticmethod
    def hub():
        return np.array([0.0, -3.95, 10.6])

    def tree(self, name, at, yaw=None, scale=1.0, variant=0):
        """variant: of the palms."""
        if name in pieces.TREES:
            return self._place(name, at, self.rng.uniform(0, 360) if yaw is None else yaw, variant, scale)
        make, k, _ = trees.CATALOG[name]
        self.T_slots = trees.slots(self.T)
        return self.add(
            name,
            geometry(f"tree {name} {k}", lambda: make(**k)),
            self.T_slots,
            at,
            self.rng.uniform(0, 360) if yaw is None else yaw,
            scale,
            sink=0.08 * scale,
            foot=0.5,
        )

    def prop(self, name, at, yaw=0.0, scale=1.0, variant=0):
        """variant: colour or shape of things from the delta."""
        if name in pieces.PROPS:
            return self._place(name, at, yaw, variant, scale)
        return self.add(name, geometry("prop " + name, PROPS[name]), self.M, at, yaw, scale, foot=1.5 if name == "logs" else 0.8)

    def boat(self, kind, at, yaw=0.0, cargo=None, fill=0.75, pole=None, number="CT - 07392", finish="grey", length=None, load=0.5,
             red=True, speed=0.0, seed=None, dressed=True):  # fmt: skip
        """A boat from delta/craft.py. yaw 0: the bow points at -y. cargo: goods, one name or several from the stern to the bow, heaped to
        `fill` metres over the gunwale. pole: goods that hang from the sales pole, top down. finish: colours, see delta/materials.py.
        red: red headboard with painted eyes. load: 0 empty .. 1 deep in the water. speed: metres a second over the bow. dressed: with
        what a family keeps on board. Call water() first."""
        if kind not in craft.BOATS:
            raise KeyError(f'no boat "{kind}"; there are: {", ".join(craft.BOATS)}')
        seed = len(self.boats) if seed is None else seed
        h = craft.hull(kind, length, seed, load, red)
        trading = kind.startswith("ghe")
        if finish not in (finishes := materials.FINISHES if trading else materials.SMALL):
            raise KeyError(f'no finish "{finish}" for {kind}; there are: {", ".join(finishes)}')
        mats = self.kit.boat(finish, number, seed) if trading else self.kit.small(finish)
        name = f"{kind} {len(self.boats)}"
        b = craft.Boat(self, name, h, mats, at, yaw, speed, seed, 1.0 if trading else 1.6)
        if cargo:
            b.cargo(cargo, fill)
        if pole:
            b.pole(pole)
        if trading and dressed:
            b.dress()
        if speed > 0.2 and self.waves is not None:
            self.waves.wake(b.at + b.course * b.L * 0.45, b.course, speed, min(0.07, 0.030 * speed**0.6), 0.5 * b.width)
        self.boats.append(b)
        return b

    def hyacinth(self, at, n=8, spread=0.5, current=(0.06, -0.10)):
        """A raft of water hyacinth that drifts with the current (metres a second). spread: metres."""
        slots = ["hyacinth-leaf", "hyacinth-stalk", "hyacinth-flower"]
        plants = [self.mesh(f"hyacinth.{i}", lambda i=i: bank.hyacinth(i, 0.28 + 0.06 * i, 60 + 18 * i), slots, DELTA) for i in range(5)]
        r = craft.Raft(self, plants, at, n, spread, current, self.seed * 101 + len(self.rafts))
        self.rafts.append(r)
        return r

    def person(self, name, on=None, **changes):
        """Someone from people.cast. Give them a performance: p.act(motion, face); see people/person.py. on: the boat they are on; then
        places and directions are those of the boat. In front of a fixed camera only the part of the picture around people is rendered
        for every frame."""
        from .people.person import Person

        self.sc.cycles_curves.shape = "RIBBONS"
        air = np.array([*self.wind, 0.0]) * 0.35  # near the ground, between things
        if on is not None:
            air = (air - [*(on.course * on.speed), 0.0]) @ rot((0, 0, 1), on.yaw)
        floor = self.height if on is None else on.floor
        p = Person(name, seconds=self.seconds, fps=self.fps, floor=floor, wind=tuple(air), boat=on, **changes)
        self.people.append(p)
        return p

    def lamp(self, at, to, strength=1.0, size=1.6, color=(1.0, 0.95, 0.88)):
        """A film light outside the picture: soft light for faces that the sun leaves dark. strength 1 is as much light at `to` as the
        whole sky gives. size: metres across; the larger, the softer."""
        self.lamps.append((np.asarray(at, float), np.asarray(to, float), strength, size, color))
        return self

    def woods(self, where, n=1500, area=(-400, 400, 120, 900), scale=(0.8, 1.35)):
        """Many far trees. where: function (x, y) -> bool array; area: x0, x1, y0, y1."""
        r = np.random.default_rng(self.seed + 7)
        x, y = r.uniform(area[0], area[1], n * 6), r.uniform(area[2], area[3], n * 6)
        ok = np.asarray(where(x, y), bool)
        if self.level is not None:
            ok &= self.height(x, y) > self.level + 0.4
        x, y = x[ok][:n], y[ok][:n]
        low = [
            bl.mesh_from_arrays(
                f"far_{k}", *geometry(f"far {k}", lambda k=k: trees.tree(**{**trees.CATALOG[k][1], **trees.LOW})), trees.slots(self.T)
            )
            for k in ("oak", "ash", "poplar")
        ]
        return bl.instancer(
            "woods",
            low,
            np.stack([x, y, self.height(x, y) - 0.2], 1),
            r.choice(3, len(x), p=(0.5, 0.4, 0.1)),
            M=gd.upright(r, len(x), r.uniform(*scale, len(x)), 0.1),
        )

    def effect(
        self,
        name,
        at,
        yaw=0.0,
        scale=1.0,
        stretch=(1, 1, 1),
        start=0.0,
        offset=0.0,
        speed=1.0,
        dens=1.0,
        emis=1.0,
        light=3.0,
        fade=None,
        mirror=False,
    ):
        """Fire, smoke or dust. start: second at which it appears. fade: (seconds in, second it goes out) or None. dens, emis: factors on smoke and flames; light: factor on the light they throw on the scene."""
        effects.element(name)
        p = np.array([at[0], at[1], at[2] if len(at) == 3 else self.z(at[0], at[1])], float)
        L = np.diag([*(np.array(stretch, float) * scale), 1.0]) @ np.diag([1, -1.0 if mirror else 1.0, 1, 1])
        M = xform(rot((0, 0, 1), math.radians(yaw)), p) @ L
        self.fx.append(
            dict(
                name=name,
                M=M,
                start=start,
                offset=offset,
                speed=speed,
                dens=dens,
                emis=emis * effects.EFFECTS[name].get("glow", 0.35 if name in effects.FLAMES else 0.0),
                fade=fade,
                light=light,
            )
        )
        return self

    def camera(self, at=None, to=None, vfov=45.0, move=None):
        """A fixed camera, or move: function second -> (position, target, vfov)."""
        self.fixed = move is None
        self.path = move or (lambda t: (np.array(at, float), np.array(to, float), vfov))
        return self

    # ---------------------------------------------------------------- set up once
    def _finish(self):
        if self._ready:
            return
        if self.path is None:
            raise RuntimeError("the scene has no camera")
        P = [self.path(t) for t in np.linspace(0, self.seconds, 9)]
        c = np.mean([p[0] for p in P], 0)
        az = np.unwrap([math.atan2(*(np.asarray(p[1]) - p[0])[:2]) for p in P])
        self.fwd = float((az.min() + az.max()) / 2)
        half = min(
            math.pi,
            (az.max() - az.min()) / 2 + math.atan(math.tan(math.radians(max(p[2] for p in P)) / 2) * self.size[0] / self.size[1]) + 0.30,
        )
        if self.kind:
            bl.obj("ground", gd.mesh("ground", self.kind, self.height, c, paths=self.paths, width=self.width, level=self.level))
            n, reach = self.grass
            if n:
                r = np.random.default_rng(self.seed + 9)
                x, y, d = gd.spread(r, n, c, self.fwd, half, 0.9, reach)
                z = self.height(x, y)
                ok = np.ones(n, bool)
                if self.paths:
                    ok &= (
                        gd.path_distance(x, y, self.paths) + 0.5 * gd.fbm(np.stack([x * 0.45, y * 0.45, 0 * x], -1), 4)
                        > self.width / 2 + 0.1
                    )
                if self.level is not None:
                    ok &= z > self.level + 0.16
                if gd.GROUNDS[self.kind]["bare"] >= 1:
                    ok &= r.uniform(0, 1, n) < 0.06
                for px, py, foot in self.places:
                    ok &= np.hypot(x - px, y - py) > foot * 0.72
                x, y, z, d = x[ok], y[ok], z[ok], d[ok]
                dry = gd.GROUNDS[self.kind]["dry"]
                tufts = [bl.mesh(f"tuft{i}", trees.grass_tuft(i, dry=min(1, dry * (0.8 + 0.12 * i))), [self.T["grass"]]) for i in range(5)]
                if len(x):
                    bl.instancer(
                        "grass",
                        tufts,
                        np.stack([x, y, z], 1),
                        r.integers(0, 5, len(x)),
                        M=gd.upright(r, len(x), r.uniform(0.6, 1.35, len(x)) * (1 + 0.014 * d), 0.3),
                    )
        s = self.sky
        tint = np.array(s.get("tint", (1, 1, 1)))
        f, sun = sk.dome(self.sky_name, 2048)
        self.sun_dir = sk.direction(s["az"], s["el"])
        self.sun = sun * s.get("sun", 1.0) * tint
        self.groups = ["sky", "glow"]
        bl.world_env(f, 1.0, group="sky")
        self.sky_gain = s.get("sky", 1.0) * tint
        self.shine = {}
        if self.sun.max() > 0:
            bl.sun(self.sun_dir, tuple(self.sun / self.sun.max()), float(self.sun.max()), s.get("soft", 0.8), group="sun")
            self.groups.insert(0, "sun")
        import OpenEXR

        I = np.asarray(OpenEXR.File(f).channels()["RGB"].pixels, np.float32)
        h = I.shape[0] // 2
        el = (np.arange(h) + 0.5) / h * np.pi / 2
        s_fill = s.get("fill", 1.0)
        self.fill = (
            (I[:h].mean(1) * (np.sin(np.pi / 2 - el) * np.cos(np.pi / 2 - el))[:, None]).sum(0)
            / (np.sin(np.pi / 2 - el) * np.cos(np.pi / 2 - el)).sum()
            * self.sky_gain
            * s_fill
        )  # mean sky radiance, lights the smoke
        for i, e in enumerate(self.fx):
            if e["name"] not in effects.FLAMES:
                continue
            q = [self._stage(t, only=i).lights(per=2) for t in np.linspace(max(e["start"], 0) + 1.0, max(e["start"], 0) + 6.0, 6)]
            q = [L for L in q if len(L) == 2]
            if not q:
                continue
            L = np.mean(q, 0)
            g = f"fire{i}"
            e["ref"] = L[:, 3:6].sum(0)
            print(f"{e['name']}: light {e['ref'].round(1)} at {L[:, :3].mean(0).round(1)}, radius {L[:, 6].round(2)}", flush=True)
            self.groups.append(g)
            for k in L:
                lamp = bpy_lamp(g, k, e["light"])
                lamp.visible_glossy = False
        for at, to, strength, size, color in self.lamps:
            light = strength * math.pi * float(self.fill.mean())  # what should arrive, per square metre
            softbox(at, to, light * math.pi * float(((to - at) ** 2).sum()) / GLOW, size, color)
        self.cam = bl.camera(np.eye(4), vfov=45)
        q = self.sc.world.mist_settings
        q.use_mist, q.start, q.depth, q.falloff = True, 0.0, MIST, "LINEAR"
        self._ready = True

    # ---------------------------------------------------------------- one picture
    def _stage(self, t, only=None):
        """The volumes at second t."""
        S = volumes.Stage()
        for i, e in enumerate(self.fx):
            u = t - e["start"]
            if u < 0 or (only is not None and i != only):
                continue
            k = 1.0
            if e["fade"] and only is None:
                k = min(1.0, u / max(e["fade"][0], 1e-3))
                out = e["fade"][1]
                k *= 1.0 if out is None else max(0.0, min(1.0, (out - t) / 1.0))
            for f, w in effects.takes(e["name"], u, e["offset"], e["speed"]):
                S.add(
                    effects.element(e["name"]),
                    f,
                    e["M"],
                    dens=e["dens"],
                    emis=e["emis"],
                    smoke=effects.EFFECTS[e["name"]]["smoke"],
                    fade=w * k,
                )
        return S

    def _view(self, t, W, H):
        p, a, vf = self.path(t)
        p, a = np.asarray(p, float), np.asarray(a, float)
        M = bl.look(p, a)
        R = np.stack([M[:3, 0], M[:3, 1], -M[:3, 2]])
        f = H / 2 / math.tan(math.radians(vf) / 2)
        return p, a, vf, M, R, f

    def _solid(self, W, H, spp, box=None, heads=()):
        """Cycles picture as light groups plus helper layers. box: (x0, y0, x1, y1) in pixels, the only part to render. heads: boxes
        that get more samples, because hair is finer than a pixel and everybody looks at faces."""
        import cv2

        r = self.sc.render
        movers = self.movers
        if movers:
            r.fps, r.use_motion_blur, r.motion_blur_shutter = self.fps, self.blur, 0.5
            self.sc.cycles.max_bounces, self.sc.cycles.transparent_max_bounces = 6, 16
        names = [a.name for a in self.sc.view_layers[0].aovs]
        bl.setup_render(
            W,
            H,
            spp,
            passes=("z", "mist", "albedo", "normal") + (("index",) if movers else ()),
            groups=self.groups,
            aovs=[a for a in ("sway", "water", "wave_x", "wave_y", "skin") if a not in names],
            threshold=0.03,
        )
        L = self._cycles(W, H, box, heads)
        x0, y0, x1, y1 = box or (0, 0, W, H)
        for q in heads:
            q = (max(q[0], x0), max(q[1], y0), min(q[2], x1), min(q[3], y1))
            w, h = q[2] - q[0], q[3] - q[1]
            fine = int(min(6000 / max(h, 1), HEAD_SPP))
            if min(w, h) < max(24, HEAD_SIZE * H) or fine < 1.5 * spp:
                continue
            self.sc.cycles.samples = fine
            N = self._cycles(W, H, q, [q])
            k = np.zeros((h, w), np.float32)
            k[8:-8, 8:-8] = 1
            k = cv2.GaussianBlur(k, (0, 0), 2.0)
            cut = np.s_[q[1] - y0 : q[3] - y0, q[0] - x0 : q[2] - x0]
            for g, v in L["C"].items():
                v[cut] += (N["C"][g] - v[cut]) * k[..., None]
            for g in ("a", "far"):
                L[g][cut] += (N[g] - L[g][cut]) * k
        return L

    def _cycles(self, W, H, box, calm=()):
        """One run of Cycles over the box (or everything), denoised. calm: boxes where coverage and haze are smoothed too, for thin hair
        in front of the distance."""
        import cv2

        r = self.sc.render
        r.use_border = box is not None
        r.use_crop_to_border = False
        if box:
            r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = box[0] / W, box[2] / W, 1 - box[3] / H, 1 - box[1] / H
        p = f"{WORK}/tmp/{os.getpid()}.exr"
        bl.render_exr(p, 1)
        E = bl.read_exr(p)
        os.remove(p)
        cut = np.s_[box[1] : box[3], box[0] : box[2]] if box else np.s_[:, :]
        E = {k: v[cut] for k, v in E.items()}
        C, A = bl.denoised_groups(E, self.groups)
        one = lambda k: E[k] if E[k].ndim == 2 else E[k][..., 0]
        if self.people:
            C = {g: even_skin(v, E["Denoising Albedo"], one("skin"), max(1.5, 0.008 * H)) for g, v in C.items()}
        A, mist = np.clip(A, 0, 1), one("Mist")
        x0, y0 = box[:2] if box else (0, 0)
        for q in calm:
            part = np.s_[max(q[1] - y0, 0) : max(q[3] - y0, 0), max(q[0] - x0, 0) : max(q[2] - x0, 0)]
            a = A[part].copy()
            if a.size:
                near = np.ones((3, 3), np.uint8)
                solid, empty = cv2.erode(a, near) > 0.999, cv2.dilate(a, near) < 0.001
                A[part] = np.where(solid, 1, np.where(empty, 0, cv2.GaussianBlur(a, (0, 0), 0.8)))
                mist[part] = cv2.GaussianBlur(mist[part].copy(), (0, 0), 0.8)
        far = MIST * np.clip((mist - (1 - A)) / np.maximum(A, 0.02), 0, 1)
        z = np.where(one("Depth") > 1e6, 1e9, one("Depth")).astype(np.float32)
        # behind glass and at painted signs the haze pass is only a noisy guess; keep it within the depths found around the pixel
        box5 = np.ones((5, 5), np.uint8)
        far = np.clip(far, np.minimum(0.95 * cv2.erode(z, box5), MIST), 1.05 * cv2.dilate(z, box5))
        return dict(
            C=C,
            a=A,
            z=z,
            far=far,
            sway=one("sway"),
            water=one("water"),
            wave=np.stack([one("wave_x"), one("wave_y")], -1),
            who=(one("Object Index") > 0.5).astype(np.float32) if self.movers else np.zeros_like(A),  # what has pass_index 1
        )

    def _layers(self, t, W, H, spp, view):
        """Solid layers at second t: reused while the camera stands still, with fresh water."""
        import cv2

        p, a, vf, M, R, f = view
        self.cam.matrix_world = bl.Matrix(M.tolist())
        self.cam.data.lens = 18.0 / math.tan(math.radians(vf) / 2)
        key = (W, H, spp, np.round(M, 6).tobytes(), round(vf, 5))
        wet = self.waves is not None
        movers = self.movers
        for q in [*self.boats, *self.rafts]:
            q.drift(t)
        if wet:
            self._pour(t, p, a, vf, W, H)
        alone = self.fixed or not movers  # else the camera moves and there is nothing to reuse
        if not alone:
            key += (round(t, 6),)  # what moves is part of this picture, even while a moving camera rests
        if key not in self._plate:
            for q in movers:
                q.visible(not alone)
            if not alone:
                self._show(t, view, H)
            heads = [] if alone else self._heads(view, W, H)
            self._plate = {key: self._kept(key, t, lambda: self._solid(W, H, spp, heads=heads))}
        L = self._plate[key]
        if not alone:
            return L
        box = self._wet_box(L, W, H) if wet and t != L["t"] else None
        if movers:
            self._show(t, view, H)
            for q in movers:
                q.visible(True)
            box = self._movers_box(view, W, H, box)
        if box is None:
            return L
        N = self._solid(W, H, spp, box, self._heads(view, W, H))
        cut = np.s_[box[1] : box[3], box[0] : box[2]]
        k = np.zeros(N["z"].shape, np.float32)
        if wet:
            k = cv2.GaussianBlur((np.maximum(L["water"][cut], N["water"]) > 0.02).astype(np.float32), (0, 0), 1.2)
        if movers:
            k = np.maximum(k, self._changed({q: v[cut] for q, v in L["C"].items()}, L["z"][cut], N, H))
        h, w = k.shape  # the outermost pixels of a partial picture are not complete
        inside = np.zeros_like(k)
        inside[2 * (box[1] > 0) : h - 2 * (box[3] < H), 2 * (box[0] > 0) : w - 2 * (box[2] < W)] = 1
        k = k * inside
        O = {q: v.copy() for q, v in L.items() if q not in ("C", "t")}
        O["still"] = L
        O["C"] = {g: v.copy() for g, v in L["C"].items()}
        for g in O["C"]:
            O["C"][g][cut] += (N["C"][g] - O["C"][g][cut]) * k[..., None]
        O["a"][cut] += (N["a"] - O["a"][cut]) * k
        hard = k > 0.5
        for q in ("z", "far", "sway", "water", "wave", "who"):
            O[q][cut] = np.where(hard[..., None] if O[q].ndim == 3 else hard, N[q], O[q][cut])
        return O

    def _show(self, t, view, H):
        """People as at second t, their skin as simple as their size in the picture allows."""
        p, _, _, _, R, f = view
        for q in self.people:
            away = ((q.show(t, self.blur).crown().mean(0) - p) @ R.T)[2]
            q.scatter(float(smooth(HEAD_SIZE, 1.4 * HEAD_SIZE, 0.26 * f / max(away, 0.05) / H)))  # a head is 26 cm high

    def _wet_box(self, L, W, H):
        """The part of the picture with water (x0, y0, x1, y1)."""
        y, x = np.nonzero(L["water"] > 0.02)
        if len(y) == 0:
            return None
        m = 12
        return tuple(int(v) for v in (max(x.min() - m, 0), max(y.min() - m, 0), min(x.max() + m, W), min(y.max() + m, H)))

    def _heads(self, view, W, H):
        """Boxes (x0, y0, x1, y1) around the heads in the picture."""
        if not self.fine_heads:
            return []
        p, _, _, _, R, f = view
        boxes = []
        for q in self.people:
            c = (q.crown() - p) @ R.T
            if (c[:, 2] > 0.05).all():
                x, y = W / 2 + f * c[:, 0] / c[:, 2], H / 2 - f * c[:, 1] / c[:, 2]
                b = (max(x.min() - 10, 0), max(y.min() - 10, 0), min(x.max() + 10, W), min(y.max() + 10, H))
                if b[2] > b[0] and b[3] > b[1]:
                    boxes.append(tuple(int(v) for v in b))
        return boxes

    def _movers_box(self, view, W, H, box):
        """The part of the picture that people, boats and their shadows can reach, together with box."""
        p, _, _, _, R, f = view
        X = [q.outline() for q in self.movers]
        if self.sun.max() > 0 and self.sun_dir[2] > 0.05:
            for q in list(X):
                g = q - self.sun_dir * ((q[:, 2] - self.height(q[:, 0], q[:, 1])) / self.sun_dir[2])[:, None]
                X.append(g)
        X = np.concatenate(X)
        X = np.concatenate([X, X * [1, 1, 0] + [0, 0, 1] * self.height(X[:, 0], X[:, 1])[:, None]])
        c = (X - p) @ R.T
        if (c[:, 2] < 0.05).all():
            return box
        if (c[:, 2] < 0.05).any():  # something passes the camera
            return 0, 0, W, H
        x, y = W / 2 + f * c[:, 0] / c[:, 2], H / 2 - f * c[:, 1] / c[:, 2]
        m = 0.03 * H
        b = (max(x.min() - m, 0), max(y.min() - m, 0), min(x.max() + m, W), min(y.max() + m, H))
        if box is not None:
            b = (min(b[0], box[0]), min(b[1], box[1]), max(b[2], box[2]), max(b[3], box[3]))
        b = tuple(int(v) for v in b)
        return b if b[2] - b[0] > 8 and b[3] - b[1] > 8 else box

    def _changed(self, C, z, N, H):
        """Where people, boats or their shadows change the picture, 0 to 1. Elsewhere the still picture stays, so that nothing flickers."""
        import cv2

        grey = lambda q: sum(v.mean(-1) for v in q.values())
        a, b = grey(C), grey(N["C"])
        soft = max(1.5, 0.0035 * H)
        d = cv2.GaussianBlur(b - a, (0, 0), soft) / (cv2.GaussianBlur(a, (0, 0), soft) + 0.02 * float(np.median(a)) + 1e-6)
        shade = smooth(0.03, 0.10, np.abs(d))
        body = (np.abs(np.minimum(z, 1e4) - np.minimum(N["z"], 1e4)) > 0.02 * np.minimum(z, 50) + 0.01).astype(np.float32)
        body = cv2.dilate(body, np.ones((5, 5), np.uint8))
        # between something bright on the ground (a white slipper) and its shadow the difference passes through zero: close that slit
        w = 2 * int(round(soft)) + 1
        k = cv2.morphologyEx(np.maximum(body, shade.astype(np.float32)), cv2.MORPH_CLOSE, np.ones((w, w), np.uint8))
        return cv2.GaussianBlur(k, (0, 0), 1.0)

    def _kept(self, key, t, make):
        """Solid layers of a fixed camera, kept on disk for other processes and for a clip that continues (render.py sets `stamp`)."""
        if not (self.stamp and self.fixed):
            return dict(make(), t=t)
        p = f"{WORK}/plates/{self.stamp}_{hashlib.md5(repr(key).encode()).hexdigest()[:10]}.pkl"
        if os.path.exists(p):
            with open(p, "rb") as f:
                return pickle.load(f)
        L = dict(make(), t=t)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        part = f"{p}.{os.getpid()}"
        with open(part, "wb") as f:
            pickle.dump(L, f, 4)
        os.replace(part, p)
        return L

    def _pour(self, t, p, a, vf, W, H):
        V, Q = wt.surface(self.waves, p, a - p, vf, W / H, t, self.level, nx=min(560, int(W * 0.6)), ny=min(800, int(H * 0.42)))
        for b in self.boats:
            b.hollow(V)
        if not hasattr(self, "wm") or len(self.wm.vertices) != len(V):
            self.wm = bl.mesh_from_arrays("water", V, np.zeros((0, 3), int), Q, mats=[wt.material(self.water_kind)])
            bl.obj("water", self.wm)
            self.clock = self.wm.materials[0].node_tree.nodes["clock"]
        else:
            self.wm.vertices.foreach_set("co", V.astype(np.float32).ravel())
            self.wm.update()
        self.clock.outputs[0].default_value = t

    def _sway(self, L, t, f):
        """Shift of the picture (pixels) where leaves and grass move in the wind."""
        import cv2

        s = L["sway"]
        speed = float(np.hypot(*self.wind))
        if speed == 0 or s.max() < 0.01:
            return None
        H, W = s.shape
        q = 4
        small = lambda v: cv2.resize(v.astype(np.float32), (W // q, H // q), interpolation=cv2.INTER_AREA)
        amp = small(s)
        z = small(np.minimum(L["z"], 400))
        amp = cv2.GaussianBlur(cv2.dilate(amp, np.ones((5, 5), np.uint8)), (0, 0), 2.0)
        y, x = np.mgrid[0 : H // q, 0 : W // q].astype(np.float32) * q
        X, Y = (x - W / 2) * z / f, (H / 2 - y) * z / f
        from .geo import perlin

        n = lambda size, rate, o: perlin(np.stack([X / size - rate * t * 0.6, Y / size + o, z / size * 0.6 + rate * t], -1))
        g = 0.5 + 0.5 * perlin(np.stack([X / 14 - 0.22 * speed * t, Y * 0 + 3.1, 0 * X + 0.1 * t], -1))
        k = amp * f / np.maximum(z, 1) * 0.034 * speed**0.8 * (0.35 + g)
        dx = k * (n(2.6, 0.55, 0) + 0.55 * n(0.8, 1.3, 5) + 0.5 * (g - 0.4))
        dy = k * 0.45 * (n(2.2, 0.6, 9) + 0.6 * n(0.7, 1.4, 2))
        up = lambda v: cv2.resize(v.astype(np.float32), (W, H), interpolation=cv2.INTER_LINEAR)
        return np.clip(up(dx), -14, 14), np.clip(up(dy), -14, 14)

    def _mirror(self, L, S, view, W, H, scale):
        """Fire and smoke seen in the water: the volumes from below the surface, bent by the waves, by the share water reflects."""
        import cv2

        m = L["water"]
        if m.max() < 0.02 or not S.items:
            return None
        p, a, vf, M, R, f = view
        q = np.array([1, 1, -1.0])
        V = S.render(
            (np.array([p[0], p[1], 2 * self.level - p[2]]), R * q, f, W / 2, H / 2),
            W,
            H,
            scale,
            sun_dir=self.sun_dir,
            sun_rgb=self.sun,
            sky_rgb=self.fill,
            zmin=None,
            zmax=np.ascontiguousarray(np.where(m > 0.02, 1e9, 0).astype(np.float32)),
            step=1.5,
        )
        if V[..., 3].max() < 0.004 and V[..., :3].max() < 0.004:
            return None
        w = L["wave"] / np.maximum(m, 0.02)[..., None]
        n = np.dstack([w, np.sqrt(np.maximum(1 - (w**2).sum(-1), 0.01))]) @ R.T.astype(np.float32)
        y, x = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.stack([(x + 0.5 - W / 2) / f, (H / 2 - y - 0.5) / f, np.ones_like(x)], -1)
        d /= np.linalg.norm(d, axis=-1, keepdims=True)
        dn = (d * n).sum(-1, keepdims=True)
        c = np.clip(-dn[..., 0], 0, 1)
        fresnel = 0.02 + 0.98 * (1 - c) ** 5
        up = (R @ np.array([0, 0, 1.0])).astype(np.float32)
        r = d - 2 * dn * n
        r = (
            r - 2 * (r @ up)[..., None] * up
        )  # reflected at the wave, then folded back at the flat surface: a direction of the mirrored camera
        k = f / np.maximum(r[..., 2], 0.05)
        B = cv2.remap(
            V,
            (W / 2 + r[..., 0] * k - 0.5).astype(np.float32),
            (H / 2 - r[..., 1] * k - 0.5).astype(np.float32),
            cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_CONSTANT,
        )
        return B * (fresnel * m)[..., None].astype(np.float32)

    def picture(self, t, scale=1.0, spp=48, hold=True):
        """The finished picture at second t as (H, W, 3) uint8. scale: of the size of the scene."""
        import cv2

        self._finish()
        W, H = (int(round(v * scale / 2)) * 2 for v in self.size)
        view = self._view(t, W, H)
        p, a, vf, M, R, f = view
        L = self._layers(t, W, H, spp, view)
        S = self._stage(t)
        y, x = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.stack([(x + 0.5 - W / 2) / f, (H / 2 - y - 0.5) / f, np.ones_like(x)], -1) @ R.astype(np.float32)
        gain = {"sun": 1.0, "sky": self.sky_gain * self.sky.get("fill", 1.0), "glow": GLOW}
        for i, e in enumerate(self.fx):
            if "ref" in e:
                P = self._stage(t, only=i).lights(per=2)
                k = P[:, 3:6].sum(0) / e["ref"] if len(P) else np.zeros(3)
                u = t - e["start"]
                j = (
                    1.0
                    if not e["fade"]
                    else min(1.0, max(u, 0) / max(e["fade"][0], 1e-3))
                    * (1.0 if e["fade"][1] is None else max(0.0, min(1.0, e["fade"][1] - t)))
                )
                gain[f"fire{i}"] = np.clip(k, 0, 3) * j * (u >= 0)

        def lit(L):
            """Colour, coverage and distance in one picture of five channels."""
            C = np.zeros((H, W, 3), np.float32)
            for g in self.groups:
                q = L["C"][g] * np.float32(gain[g])
                if g == "sun" and S.items:
                    q = q * self._shade(L, S, p, d, W, H)[..., None]
                C += q
            return np.dstack([C, L["a"], L["far"]]).astype(np.float32)

        Q, z = lit(L), L["z"]
        still = L.get("still", L)  # without people
        D = self._sway(still, t, f)
        if D is not None:
            warp = lambda v, how=cv2.INTER_LINEAR: cv2.remap(v, x - D[0], y - D[1], how, borderMode=cv2.BORDER_REFLECT)
            stay = (L["water"] > 0.02).astype(np.float32)
            back = Q
            if L["who"].any():  # people and boats keep their shape in front of leaves and grass that move
                who = cv2.GaussianBlur(cv2.dilate(L["who"], np.ones((5, 5), np.uint8)), (0, 0), 1.0)
                # held as far as `who` reaches, else its soft rim would show the ground without their shadow
                stay = np.maximum(stay, cv2.GaussianBlur(cv2.dilate(L["who"], np.ones((15, 15), np.uint8)), (0, 0), 1.0))
                if still is L:
                    stay = np.maximum(stay, smooth(0.0, 0.1, warp(who)))
                else:
                    back = Q + (lit(still) - Q) * who[..., None]
            moved = np.dstack([np.maximum(warp(back[..., :4], cv2.INTER_CUBIC), 0), warp(back[..., 4])])
            Q = moved + (Q - moved) * stay[..., None]
        C, A, far = Q[..., :3], np.minimum(Q[..., 3], 1), Q[..., 4]
        width = 8192 if H > 1400 else 4096
        if width not in self._back:
            self._back = {width: sk.Backdrop(self.sky_name, width)}
        B = self._back[width]
        drift = self.wind * 5.0 * t
        q = 4
        small = cv2.resize(d, (W // q, H // q), interpolation=cv2.INTER_AREA)
        rim = cv2.resize(cv2.GaussianBlur(B.rim(small), (0, 0), W / q * 0.05), (W, H), interpolation=cv2.INTER_LINEAR)
        haze = (1 - np.exp(-far / self.clear))[..., None].astype(np.float32)
        C = C * (1 - haze) + A[..., None] * haze * rim + (1 - A[..., None]) * B.look(d, drift)
        if S.items:
            r = self._mirror(L, S, view, W, H, 0.35 if scale > 0.6 else 0.5)
            if r is not None:
                C = r[..., :3] + C * (1 - r[..., 3:])
            depth = np.ascontiguousarray(cv2.medianBlur(np.where(A > 0.5, z, 1e9).astype(np.float32), 5 if H > 1400 else 3))
            col = rim[int(H * 0.5)].mean(0)
            hz = np.array([*col, 0, 0, 0, 1 / self.clear, 0, *self.sun_dir, 0], np.float32)
            V = S.render(
                (p, R, f, W / 2, H / 2),
                W,
                H,
                0.5 if H > 1400 else 1.0,
                sun_dir=self.sun_dir,
                sun_rgb=self.sun,
                sky_rgb=self.fill,
                zmax=depth,
                haze=hz,
                seed=int(t * self.fps),
            )
            V = cv2.GaussianBlur(V, (3, 3), 0)  # the ray steps are dithered from pixel to pixel; this takes the pattern out
            C = V[..., :3] + C * (1 - V[..., 3:])
        return self._develop(C, int(round(t * self.fps)))

    def _shade(self, L, S, p, d, W, H):
        """Sunlight that gets through the smoke, per pixel."""
        import cv2

        q = 6
        z = cv2.resize(np.minimum(L["z"], 3000).astype(np.float32), (W // q, H // q), interpolation=cv2.INTER_NEAREST)
        r = cv2.resize(d, (W // q, H // q), interpolation=cv2.INTER_AREA)
        T = S.transmit(p + r * z[..., None], self.sun_dir).reshape(H // q, W // q)
        return cv2.resize(cv2.GaussianBlur(T, (0, 0), 1.0), (W, H), interpolation=cv2.INTER_LINEAR)

    def _develop(self, C, seed):
        k = self.look
        H, W = C.shape[:2]
        fb = np.ascontiguousarray(np.dstack([np.maximum(C, 0), np.ones((H, W))]), np.float32)
        out = np.empty((H, W, 3), np.uint8)
        P = _Post(
            k["expo"], k["bloom"], 1.0, 0.20, k["grain"], k["sat"], k["contrast"], F3(0, 0, 0), F3(1.01, 1.0, 0.985), 0, 0, seed, 0.30
        )
        global _post
        if _post is None:
            _post = ctypes.CDLL(native("post.so"))
        ptr = lambda v: v.ctypes.data_as(ctypes.c_void_p)
        _post.post(ptr(fb), W, H, ctypes.byref(P), ptr(out))
        return out


_post = None


def even_skin(C, albedo, skin, soft):
    """Light on skin without coloured dots: with few samples every channel scatters below the surface on its own, and small feet and
    fingers turn green and pink. The brightness of every pixel stays, the colour of the light comes from the skin around it."""
    import cv2

    if skin.max() < 0.5:
        return C
    white = np.float32([0.2126, 0.7152, 0.0722])
    paint = np.maximum(albedo[..., :3], 0.02)
    k = np.clip(skin, 0, 1) * (skin > 0.6)
    light = C / paint * k[..., None]
    hue = cv2.GaussianBlur(light, (0, 0), soft)
    Q = paint * hue
    Q *= ((C @ white) / np.maximum(Q @ white, 1e-6))[..., None]
    return np.where(((hue @ white) > 1e-5)[..., None], C + (Q - C) * k[..., None], C).astype(np.float32)


def softbox(at, to, watts, size, color):
    import bpy

    L = bpy.data.lights.new("softbox", "AREA")
    L.shape, L.size, L.energy, L.color = "DISK", size, watts, color
    o = bl.obj("softbox", L, bl.look(at, to), lightgroup="glow")
    o.visible_camera = o.visible_glossy = False
    return o


def bpy_lamp(group, k, gain):
    """Point light for a part of a fire: k = x, y, z, power r, g, b, radius."""
    import bpy

    power = float(max(k[3:6].max(), 1e-3))
    L = bpy.data.lights.new(group, "POINT")
    L.energy = power * gain
    L.color = tuple(float(v) for v in k[3:6] / power)
    L.shadow_soft_size = float(max(k[6], 0.05))
    return bl.obj(group, L, xform(None, k[:3]), lightgroup=group)
