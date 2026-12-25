"""A person who can perform: figure, clothes and hair, driven by a Motion (body) and a Face (expressions and speech).

p = Person("nam")                       # someone from cast.CAST
m = p.stand(at=(0, 3), yaw=20).sway().look((0, -3, 1.5)).plant()
p.act(m, Face(m.t).feel("friendly").say(speech))
p.show(1.5)                             # as at second 1.5; then render"""

import hashlib
import os
import pickle
from pathlib import Path
import numpy as np
from .. import bl
from ..geo import xform
from . import acting, body, cast, cloth, clothes, data, fabrics, face, motion, rig
from .figure import Figure

STEP = 1.0 / cloth.HZ


class _Rigid:
    """A small thing that hangs on the bones: a sole, a strap."""

    def __init__(self, name, V, F, W, material):
        me = bl.mesh_from_arrays(name, V, np.zeros((0, 3), int), F, attrs={"rest": V}, mats=[material])
        self.o, self.skin = bl.obj(name, me), rig.Skin(V, W)
        md = self.o.modifiers.new("smooth", "SUBSURF")
        md.levels = md.render_levels = 1


class Person:
    """name: of cast.CAST; changes: entries of it to replace, for example clothes=[...]. detail: 0 for people more than about ten metres
    away; with 1 each takes half a gigabyte while a picture is rendered."""

    def __init__(self, name, detail=1, seconds=5.0, fps=30, floor=0.0, wind=(0.3, 0.2, 0.0), boat=None, **changes):
        c = {**cast.CAST[name], **changes}
        self.name, self.spec, self.detail = name, c, detail
        self.seconds, self.fps, self.floor, self.wind = (
            seconds,
            fps,
            floor,
            wind,
        )  # of the scene; floor: height or function (x, y) -> height
        weights = face.identity(c["face_seed"], c.get("variety", 0.45), **c["face"])
        self.figure = f = Figure(name, weights, c["look"], c["build"], detail=detail, **c["head"])
        self.sk = f.sk
        t = clothes.Tailor(f)
        self.tailor = t
        self.garments, self.rigid, hide, self.lift = [], [], {}, 0.0
        for kind, o in c["clothes"]:
            o = dict(o)
            if kind == "sandals":
                self.lift = 0.013
                for n, V, F, W, m in t.sandals(fabrics.rubber(o["colour"]), fabrics.rubber(o.get("strap", o["colour"]))):
                    self.rigid.append(_Rigid(f"{name}_{n}", V, F, W, m))
                continue
            dye = {k: o.pop(k) for k in ("trim", "buttons", "pockets", "pattern") if k in o}
            cloth_ = fabrics.fabric(o.pop("fabric"), o.pop("colour"), flat=kind == "scarf", **dye)
            self.garments.append(getattr(t, kind)(cloth_, **o))
            if kind == "shirt":
                hide.update(sleeve=o.get("sleeve", 0.97), neck=o.get("drop", 0.0), hem=o.get("hem", -0.02))
            if kind == "trousers":
                hide.update(cuff=o.get("cuff", 0.09), waist=o.get("waist", 0.30))
        order = {None: 0, "trousers": 1, "shirt": 2}
        self.garments.sort(key=lambda g: order[g.over])  # what lies below is solved first
        f.clad(t.hidden(**hide))
        for g in self.garments:
            g.make(name, detail)
        b = body.base()
        ids = np.unique(b["F"]["helper-tights"])
        ids = np.r_[ids, np.flatnonzero(t.along[: body.SKIN] > 0.97)[::4]]  # the hands
        self.flesh = cloth.Body(f.sk.V[ids], t.N[ids], f.sk.weights[ids], t.arm[ids] > 0.5, t.along[ids] > 1.02)
        self.motion, self.held = None, []
        self.boat = boat  # on board, all places and directions are those of the boat (delta/craft.py)
        for o in self.objects:
            o.pass_index = 1  # how scene.py tells people from the rest
            if boat is not None and o.parent is None:
                o.parent = boat.e
        if boat is not None:
            f.head.root.parent = boat.e
        slots = [m for o in (f.body, *f.head.root.children) for m in getattr(o.data, "materials", ())]
        shaders = [n for m in dict.fromkeys(slots) if m is not None for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"]
        below = [n.inputs["Subsurface Scale" if n.inputs["Subsurface Weight"].is_linked else "Subsurface Weight"] for n in shaders]
        self._below = [(socket, socket.default_value) for socket in below]
        self.depth = 1.0

    @property
    def objects(self):
        f = self.figure
        return [
            f.body,
            *(o for o in f.head.root.children),
            *(g.o for g in self.garments),
            *(r.o for r in self.rigid),
            *(h[0] for h in self.held),
        ]

    # -------------------------------------------------------- motions made for this person, on the floor and for the length of the scene
    def _own(self, make, *what, **options):
        return make(self.sk, *what, self.seconds, **{"floor": self.floor, **options})

    def stand(self, **options):
        return self._own(motion.stand, **options)

    def sit(self, **options):
        return self._own(motion.sit, **options)

    def squat(self, **options):
        return self._own(motion.squat, **options)

    def play(self, clip, **options):
        return self._own(motion.play, clip, **options)

    def walk(self, path, clip="walk", **options):
        return self._own(motion.gait, clip, path, **options)

    def hold(self, thing, hand="r", at=(0.0, 0.0, 0.0), turned=np.eye(3)):
        """Carry a mesh. hand: "l", "r" or "both". at: metres from the middle of the palm towards the thumb, along the fingers and out of
        the palm; turned: 3 x 3 matrix in the same frame. With "both" it is carried between the palms: from the right to the left hand,
        away from the person, up."""
        o = bl.obj(f"{self.name}_holds", thing.copy())
        V = np.empty(len(o.data.vertices) * 3, np.float32)
        o.data.vertices.foreach_get("co", V)
        o.pass_index = 1
        if self.boat is not None:
            o.parent = self.boat.e
        self.held.append((o, V.reshape(-1, 3), hand, np.asarray(at, float), np.asarray(turned, float)))
        return self

    def _grasp(self, k, hand):
        """Middle of the palm, or between both palms, at step k: rotation, place."""
        P, R = self.P[k], self.motion.R[k]

        def palm(s):
            h = self.sk.index[f"hand_{s}"]
            Q = R[h] @ self.sk.palm[s]
            return Q, P[h] + Q @ [0, 0.075, 0.018]

        if hand != "both":
            return palm(hand)
        (_, a), (_, b) = palm("r"), palm("l")
        x = b - a
        x = x / np.linalg.norm(x)
        y = np.cross([0, 0, 1.0], x)
        y = y / np.linalg.norm(y)
        return np.stack([x, y, np.cross(x, y)], -1), (a + b) / 2

    # -------------------------------------------------------- performing
    def act(self, movement, expression=None, fps=None, floor=None, wind=None):
        """Take a performance: solves the clothes for every picture and keeps the result on disk."""
        fps, floor, wind = fps or self.fps, self.floor if floor is None else floor, self.wind if wind is None else wind
        movement.clear_hips()
        for hold in movement.late:
            hold(movement)
        movement.ease_elbows()
        self.motion, self.fps = movement if movement.shaped else movement.fingers(), fps
        self.face = expression or acting.Face(movement.t, seed=self.spec["head"].get("seed", 0)).look(movement.gaze)
        self.t0 = movement.t[0]
        n = int(np.floor((movement.t[-1] - 2 * STEP) * fps + 1e-6)) + 1
        self.frames = np.array([int(round((i / fps - self.t0) * cloth.HZ)) for i in range(n)])
        self.P = movement.P + [0, 0, self.lift]
        blow = wind if callable(wind) else lambda t, x: np.asarray(wind) * (1 + 0.5 * np.sin(1.7 * t + x[0]) + 0.3 * np.sin(4.1 * t))
        h = hashlib.sha1()
        for part in (cloth, clothes, body, rig):
            h.update(Path(part.__file__).read_bytes())
        path = movement.P[::12, 0]
        level = floor(path[:, 0], path[:, 1]) if callable(floor) else floor
        blown = [np.asarray(blow(q, p)) for q, p in zip(movement.t[::12], path)]
        h.update(
            repr(
                ({k: v for k, v in self.spec.items() if k != "about"}, fps, np.round(level, 4).tolist(), np.round(blown, 4).tolist())
            ).encode()
        )
        self.signature = hashlib.sha1(
            repr({k: v for k, v in self.spec.items() if k != "about"}).encode()
            + b"".join(np.round(v, 5).tobytes() for v in (movement.R, self.P, *self.face.curves()))
        ).hexdigest()  # everything that decides how this performance looks, with the words and sound behind it
        h.update(np.round(movement.R[::12], 5).tobytes() + np.round(self.P[::12], 5).tobytes())
        path = f"{data.ROOT}/draped/{self.name}-{h.hexdigest()[:14]}.pkl"
        if os.path.exists(path):
            with open(path, "rb") as q:
                self.draped = pickle.load(q)
        else:
            keep = np.stack([self.frames - 1, self.frames + 1], 1).ravel()
            self.draped = cloth.solve(self.garments, self.flesh, self.sk, self.P, movement.R, movement.t, keep, blow, motion.surface(floor))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            part = f"{path}.{os.getpid()}"
            with open(part, "wb") as q:
                pickle.dump(self.draped, q, 4)
            os.replace(part, path)
        return self

    def perform(self, movement, *moods, says=(), blinks=0.25, nods=0.6, ease=0.18, **where):
        """act() with a face made of moods: names of acting.MOODS or (mood or weights, from, to, amount), None for the start or the end.
        says: speech.Speech, one or several; the head nods with their stressed words (nods: how much). The eyes follow movement.look().
        blinks: a second; None for none at all but those of p.face.blink(second)."""
        lines = [says] if hasattr(says, "accents") else list(says)
        for line in lines:
            accents = line.accents(0.3)
            if nods and accents:
                movement.nod(*zip(*((t, k * nods) for t, k in accents)))
        f = acting.Face(movement.t, seed=len(self.name) + 3, blinks=blinks).look(movement.gaze)
        for q in moods:
            mood, a, b, amount = (*((q,) if isinstance(q, (str, dict)) else q), None, None, None, None)[:4]
            f.feel(mood, -9 if a is None else a, b, 1.0 if amount is None else amount, ease=ease)
        for line in lines:
            f.say(line)
        return self.act(movement, f, **where)

    def eyes(self, second=0.0):
        """Where the eyes are at this second of the performance, in the world: for shots.on(), Scene.lamp or somebody else's look()."""
        m = self.motion
        point = m.eyes()[int(np.argmin(np.abs(m.t - second)))] + [0, 0, self.lift]
        return point if self.boat is None else self.boat.world(point, second)

    def show(self, second, blur=False):
        """Put the person into the state of this second (the nearest picture of the performance). blur: prepare motion blur."""
        i = int(np.clip(round(second * self.fps), 0, len(self.frames) - 1))
        k = self.frames[i]
        state = lambda q: (self.P[q], self.motion.R[q], *self.face.at(q))
        around = dict(before=state(k - 1), after=state(k + 1), seconds=2 * STEP) if blur else {}
        now, last, coming = self.figure.pose(*state(k), **around)
        for g in self.garments:
            a, b = self.draped[g.name][2 * i], self.draped[g.name][2 * i + 1]
            bl.move(g.o.data, 0.5 * (a + b), (b - a) / (2 * STEP) if blur else None)
        for r in self.rigid:
            bl.move(r.o.data, r.skin.at(*now), (r.skin.at(*coming) - r.skin.at(*last)) / (2 * STEP) if blur else None)
        for o, V, hand, at, turned in self.held:
            place = lambda q: (lambda R, x: (R @ turned, x + R @ at))(*self._grasp(q, hand))
            (R, x), (R0, x0), (R1, x1) = place(k), place(k - 1), place(k + 1)
            o.matrix_basis = bl.Matrix(xform(R, x).tolist())
            bl.move(o.data, V, ((V @ R1.T + x1) - (V @ R0.T + x0)) @ R / (2 * STEP) if blur else None)
        self.now = i
        return self

    def crown(self):
        """The corners of a box around head and hair as shown now, in the world."""
        return self._world(self._crown())

    def _crown(self):
        k, h = self.frames[self.now], self.sk.index["head"]
        box = np.array([[x, y, z] for x in (-0.13, 0.13) for y in (-0.13, 0.15) for z in (0, 0.26)])
        return self.P[k, h] + box @ self.motion.R[k, h].T

    def _world(self, X):
        return X if self.boat is None else self.boat.world(X)

    def outline(self):
        """Points that enclose the person as shown now, in the world."""
        i = self.now
        P = self.P[self.frames[i]]
        hands = [P[self.sk.index[f"middle_03_{s}"]] + np.eye(3) * d for s in "lr" for d in (-0.05, 0.05)]
        toes = [P[self.sk.index[f"ball_{s}"]] + np.eye(3) * d for s in "lr" for d in (-0.13, 0.13)]
        M = np.array(self.figure.head.root.matrix_basis)
        worn = [X[::7] @ M[:3, :3].T + M[:3, 3] for _, X in self.figure.head.worn]
        worn += [V[::7] @ np.array(o.matrix_basis)[:3, :3].T + np.array(o.matrix_basis)[:3, 3] for o, V, *_ in self.held]
        cloth = [self.draped[g.name][2 * i] for g in self.garments]
        return self._world(np.concatenate([P, self._crown(), *hands, *toes, *worn, *cloth]))

    def scatter(self, amount):
        """How much light travels below the skin, 0 to 1. A few samples of it leave coloured dots, and on a small face nobody can see it."""
        if amount != self.depth:
            self.depth = amount
            for socket, full in self._below:
                socket.default_value = full * amount
        return self

    def visible(self, yes):
        for o in self.objects:
            o.hide_render = not yes
        return self
