"""A head in Blender that can act: skin, eyes, mouth, lashes, brows and hair, posed by the 53 expression weights and a gaze."""

import bpy
import numpy as np
from scipy.spatial import cKDTree
from .. import bl
from ..geo import norm, rot, smooth
from . import data, face, hair as hairs, headwear, materials, register, skin

EYES = {"L": (21451, 22221, 23021), "R": (23021, 23791, 24591)}  # sclera from, iris from, end
TONGUE = 16372  # the first vertex of the tongue; the ones before are gums


def expression_names():
    return [str(n) for n in data.head()["names"]]


class HeadMesh:
    """Vertices of one person's head for any expression."""

    def __init__(self, weights, exaggerate=1.0):
        H = data.head()
        self.V = face.shape(weights).astype(np.float32)
        self.E = H["expression"]
        self.names = {n: i for i, n in enumerate(expression_names())}
        self.gain = exaggerate
        self.centre = {}
        for side, (a, b, c) in EYES.items():
            S = self.V[a:b]
            back = S[S[:, 1] > (S[:, 1].min() + S[:, 1].max()) / 2]
            s = np.linalg.lstsq(np.c_[2 * back, np.ones(len(back))], (back**2).sum(1), rcond=None)[0]
            self.centre[side] = s[:3]
        F = H["F"][H["part"] == "GumsTongue"]
        ids = np.unique(F[F.min(1) >= TONGUE])
        y = H["V"][ids, 1]
        share = [smooth(a, b, y) * k for a, b, k in ((-0.066, -0.076, 0.16), (-0.080, -0.090, 0.42))]
        root = [self.V[ids[np.argmin(np.abs(y - q) + np.abs(H["V"][ids, 0]))]] - [0, 0, 0.004] for q in (-0.070, -0.084)]
        self.tongue = ids, share, root

    def at(self, expression=None, gaze=(0.0, 0.0)):
        """expression: {name: weight}; a name without _L/_R sets both sides. gaze: degrees (to the person's left, up),
        or one pair per eye. The extra name "tongueUp" (0 to 1) lifts the tip of the tongue behind the upper teeth."""
        w = np.zeros(len(self.names), np.float32)
        expression = dict(expression or {})
        tongue = expression.pop("tongueUp", 0.0)
        for k, v in expression.items():
            for n in (k,) if k in self.names else (k + "_L", k + "_R"):
                w[self.names[n]] += v
        gaze = np.broadcast_to(np.asarray(gaze, float), (2, 2))
        for (yaw, pitch), side, out in zip(gaze, "LR", (1, -1)):  # the lids follow the eyes
            w[self.names[f"eyeLookOut_{side}"]] += max(0, yaw * out) / 35
            w[self.names[f"eyeLookIn_{side}"]] += max(0, -yaw * out) / 35
            w[self.names[f"eyeLookUp_{side}"]] += max(0, pitch) / 30
            w[self.names[f"eyeLookDown_{side}"]] += max(0, -pitch) / 35
        use = np.flatnonzero(np.abs(w) > 1e-4)
        V = self.V + np.tensordot(w[use] * self.gain, self.E[use], 1) if len(use) else self.V.copy()
        if tongue > 1e-3:
            ids, share, root = self.tongue
            for k in range(2):  # bends in two joints, so that the tip curls up behind the upper teeth
                a = share[k] * tongue
                d = V[ids] - root[k]
                V[ids] += np.stack(
                    [0 * a, d[:, 2] * np.sin(a) - d[:, 1] * (1 - np.cos(a)), -d[:, 1] * np.sin(a) - d[:, 2] * (1 - np.cos(a))], 1
                )
        for (yaw, pitch), side in zip(gaze, "LR"):
            a, _, c = EYES[side]
            R = rot((0, 0, 1), np.radians(yaw)) @ rot((1, 0, 0), -np.radians(pitch))
            V[a:c] = (V[a:c] - self.centre[side]) @ R.T + self.centre[side]
        return V


def _curves(name, X, radius, mat, rng, col=None):
    m, k = X.shape[:2]
    c = bpy.data.hair_curves.new(name)
    c.add_curves([k] * m)
    c.position_data.foreach_set("vector", X.astype(np.float32).ravel())
    a = c.attributes.get("radius") or c.attributes.new("radius", "FLOAT", "POINT")
    a.data.foreach_set("value", np.tile(radius * (1 - 0.7 * np.linspace(0, 1, k) ** 3), m).astype(np.float32))
    c.attributes.new("own", "FLOAT", "CURVE").data.foreach_set("value", rng.uniform(0, 1, m).astype(np.float32))
    c.materials.append(mat)
    return bl.obj(name, c, col=col)


class Head:
    """Blender objects of one head. Call pose(...) for every frame, then render. Everything hangs on the empty object `root`."""

    def __init__(
        self,
        name,
        weights,
        look,
        style=("short", {}),
        haircolour=(0.012, 0.009, 0.008),
        grey=0.0,
        iris=(0.055, 0.026, 0.012),
        brow=1.0,
        stubble=0,
        lashes=0.8,
        exaggerate=1.0,
        detail=1,
        seed=0,
        shape=None,
        wear=(),
    ):
        """wear: hats and scarves, names of headwear.WEAR with their options."""
        H = data.head()
        self.mesh = HeadMesh(weights, exaggerate)
        if shape is not None:
            self.mesh.V = shape(self.mesh.V)
        V, F, part = self.mesh.V, H["F"], H["part"]
        rng = np.random.default_rng(seed)
        self.root = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(self.root)
        self.parts, self.strands = [], []
        paint = skin.textures(small=not detail, hair=haircolour, seed=seed, **look)
        ms = [materials.skin(f"{name}_{p}", *paint[p], fade=True) for p in ("Face", "BackHead")]
        pocket = materials.flesh(name + "_mouth", (0.28, 0.055, 0.045), 0.3)
        gums = materials.flesh(name + "_gums", (0.46, 0.12, 0.10), 0.3, grain=1)
        teeth = materials.flesh(name + "_teeth", (0.62, 0.55, 0.44), 0.18, 0.0012)
        eye = materials.eye(name + "_eye", iris)
        outer = np.isin(part, ("Face", "BackHead")) & (F.max(1) < 11248)
        inner = np.isin(part, ("Face", "BackHead")) & (F.min(1) >= 9409) & ~outer
        edge = cKDTree(V[register.scan_rim()]).query(V)[0]
        self._mesh("skin", outer, ms, (part[outer] == "BackHead").astype(int), sub=detail, attrs={"fade": smooth(0.006, 0.022, edge)})
        self._mesh("pockets", inner, [pocket], sub=0)
        self._mesh("gums", part == "GumsTongue", [gums], sub=min(detail, 1))
        self._mesh("teeth", part == "Teeth", [teeth], sub=0)
        self._mesh("tears", part == "LacrimalFluid", [materials.tear(name + "_tear")], sub=0)
        for side, word in (("L", "Left"), ("R", "Right")):
            a, _, c = EYES[side]
            d = V[a:c] - self.mesh.centre[side]
            u = norm(d)
            ang = np.zeros(len(V))
            ang[a:c] = np.degrees(np.arccos(np.clip(-u[:, 1], -1, 1)))
            turn = np.zeros(len(V))
            turn[a:c] = np.abs(np.arctan2(u[:, 2], u[:, 0]))
            extra = {"ang": ang, "turn": turn}
            self._mesh("eye" + side, part == "Sclera" + word, [eye], sub=1, attrs=extra)
        dark = materials.hair(name + "_hair", haircolour, grey=grey)
        fine = materials.hair(name + "_fine", tuple(1.3 * c for c in haircolour), 0.4, grey=grey * 0.5)
        kind, options = style
        locks = hairs.STYLES[kind](V, seed=seed, **options)
        self.worn = []
        for hat, how in wear:
            w = headwear.WEAR[hat](V, seed=seed, **how)
            locks = [(w.tuck(np.asarray(X).reshape(-1, 3)).reshape(np.shape(X)), r) for X, r in locks]
            for part, X, Q, attrs, cloth, thick in w.parts:
                me = bl.mesh_from_arrays(f"{name}_{part}", X, np.zeros((0, 3), int), Q, attrs={"rest": X, **attrs}, mats=[cloth])
                o = self._add(bl.obj(me.name, me))
                if thick:
                    md = o.modifiers.new("thick", "SOLIDIFY")
                    md.thickness, md.offset = thick, 0.0
                self.worn.append((o, np.asarray(X, float)))
        if not detail:  # far away: fewer and thicker strands
            locks = [(X[::5], 2.2 * r) for X, r in locks]
        self.hair = [self._add(_curves(f"{name}_hair{i}", X, r, dark, rng)) for i, (X, r) in enumerate(locks)]
        self.hair_points = [np.asarray(X, float).reshape(-1, 3) for X, _ in locks]
        bound = [hairs.brows(V, thick=brow, seed=seed)] if brow else []
        if stubble:
            bound.append(hairs.stubble(V, n=stubble, seed=seed))
        for i, (b, r) in enumerate(bound):
            self.strands.append((b, self._add(_curves(f"{name}_brow{i}", b.at(V), r, fine, rng))))
        if lashes:
            b = hairs.Lashes(V, length=lashes, seed=seed)
            self.strands.append((b, self._add(_curves(f"{name}_lashes", b.at(V), 0.00007, dark, rng))))

    def _add(self, o):
        o.parent = self.root
        return o

    def _mesh(self, name, pick, mats, which=None, sub=0, attrs=None):
        H = data.head()
        F, FT = H["F"][pick], H["FT"][pick]
        ids = np.unique(F)
        f = np.searchsorted(ids, F)
        tri = f[:, 2] == f[:, 3]
        order = np.concatenate([np.flatnonzero(tri), np.flatnonzero(~tri)])
        V = self.mesh.V[ids]
        extra = {"rest": V, **{k: a[ids] for k, a in (attrs or {}).items()}}
        me = bl.mesh_from_arrays(f"{self.root.name}_{name}", V, f[tri][:, :3], f[~tri], attrs=extra, mats=mats)
        if which is not None:
            me.polygons.foreach_set("material_index", which[order].astype(np.int32))
        uv = np.concatenate([H["uv"][FT[tri][:, :3]].reshape(-1, 2), H["uv"][FT[~tri]].reshape(-1, 2)])
        me.uv_layers.new(name="uv").data.foreach_set("uv", (uv - np.floor(uv)).astype(np.float32).ravel())
        o = self._add(bl.obj(me.name, me))
        if sub:
            md = o.modifiers.new("smooth", "SUBSURF")
            md.levels = md.render_levels = sub
            md.boundary_smooth = "PRESERVE_CORNERS"
        self.parts.append((o, ids))
        return o

    def pose(self, expression=None, gaze=(0.0, 0.0), matrix=None):
        """matrix: place of the head."""
        return self.put(self.mesh.at(expression, gaze), matrix)

    def put(self, V, matrix=None, before=None, after=None, seconds=0.0):
        """Place finished vertices. before, after: (vertices, matrix) shortly before and after this moment, `seconds` apart, for motion blur."""
        blur = before is not None

        def speed(X0, X1):
            """Velocity as seen from the space of the head."""
            (_, M0), (_, M1) = before, after
            moved = (X1 @ M1[:3, :3].T + M1[:3, 3]) - (X0 @ M0[:3, :3].T + M0[:3, 3])
            return moved @ np.linalg.inv(matrix[:3, :3]).T / seconds

        U = speed(before[0], after[0]) if blur else None
        for o, ids in self.parts:
            bl.move(o.data, V[ids], U[ids] if blur else None)
        for b, o in self.strands:
            bl.move_curves(
                o.data, b.at(V).reshape(-1, 3), speed(b.at(before[0]).reshape(-1, 3), b.at(after[0]).reshape(-1, 3)) if blur else None
            )
        for o, X in zip(self.hair, self.hair_points):
            bl.move_curves(o.data, None, speed(X, X) if blur else None)
        for o, X in self.worn:
            bl.move(o.data, X, speed(X, X) if blur else None)
        if matrix is not None:
            from mathutils import Matrix

            self.root.matrix_basis = Matrix(np.asarray(matrix, float).tolist())
        return V


__all__ = ["Head", "HeadMesh", "expression_names", "register"]
