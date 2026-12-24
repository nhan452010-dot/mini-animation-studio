"""Base clothes, cut from the body-hugging suit that comes with every MakeHuman body, so that they fit any build.

    t = Tailor(figure)
    shirt = t.shirt("cotton", (.5, .1, .1), sleeve=.4)         # Garment
    pants = t.trousers("silk", (.02, .02, .02))

Garments are solved as cloth (see cloth.solve). Their materials are in fabrics.py, hats and head scarves in headwear.py."""

import numpy as np
import scipy.sparse as sp
from scipy.spatial import cKDTree
from .. import bl
from ..geo import catmull, fbm, grid_quads, norm, smooth, tube
from . import body, cloth, fabrics, register, rig


def boundary(F):
    """Directed edges (m, 2) along the open rims of a quad mesh."""
    e = np.stack([F, np.roll(F, -1, 1)], -1).reshape(-1, 2)
    _, inv, c = np.unique(np.sort(e, 1), axis=0, return_inverse=True, return_counts=True)
    return e[c[inv.reshape(-1)] == 1]


def _relax(V, e, rounds, only=None):
    """Smooth vertices along the edges e."""
    n = len(V)
    A = sp.csr_matrix((np.ones(len(e) * 2), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (n, n))
    d = np.asarray(A.sum(1)).ravel()
    on = (d > 0) if only is None else only
    for _ in range(rounds):
        V = np.where(on[:, None], 0.5 * V + 0.5 * (A @ V) / np.maximum(d, 1)[:, None], V)
    return V


class Garment:
    """One piece of cloth: rest shape V, faces F, how it follows the bones and how the solver treats it."""

    def __init__(self, name, V, F, W, fabric, free, gap=0.006, stretch=1.035, bend=0.10, shear=0.24, gain=0.4, damp=1.4, friction=0.3,
                 over=None, arms=True, thick=0.0016, **attrs):  # fmt: skip
        self.name, self.V, self.F, self.fabric = name, np.asarray(V, float), np.asarray(F, np.int64), fabric
        self.skin = rig.Skin(V, W)
        self.free = np.asarray(free, float)
        self.E, self.L, self.stiff = cloth.links(self.F, self.V, stretch, bend, shear)
        n = len(V)
        self.gap = np.broadcast_to(np.asarray(gap, float), n).copy()
        self.tether, self.reach = np.full(n, -1, np.int64), np.zeros(n)
        self.gain, self.damp, self.friction = gain, damp, friction
        self.over, self.arms = over, arms  # over: garment below this one. arms: the sleeves collide with the arms
        self.thick = thick
        rim = np.unique(boundary(self.F))
        edge = cKDTree(self.V[rim]).query(self.V)[0]
        self.attrs = {"rest": self.V, "edge": edge, "ribbed": np.zeros(n), **attrs}
        self.o = None

    def make(self, prefix="", detail=1):
        """The Blender object."""
        me = bl.mesh_from_arrays(f"{prefix}_{self.name}", self.V, np.zeros((0, 3), int), self.F, attrs=self.attrs, mats=[self.fabric])
        self.o = bl.obj(me.name, me)
        if detail:  # a person far away wears the bare sheet: a quarter of the memory
            md = self.o.modifiers.new("smooth", "SUBSURF")
            md.levels = md.render_levels = detail
            md = self.o.modifiers.new("thick", "SOLIDIFY")
            md.thickness, md.offset = self.thick, -1.0
        return self.o


class Tailor:
    """Measurements of one body and the cutting of clothes."""

    def __init__(self, figure):
        self.sk = sk = figure.sk
        self.V = sk.V.copy()
        b = body.base()
        self.suit = b["F"]["helper-tights"]
        self._close_neck(*figure.scan)
        W, names = b["W"], b["names"]
        part = lambda *words: W[:, [i for i, n in enumerate(names) if any(w in n for w in words)]].sum(1)
        self.arm = part("upperarm", "lowerarm", "hand", *body.FINGERS)
        self.leg = part("thigh", "calf", "foot", "ball")
        self.N = body.normals(self.V, np.concatenate([b["F"]["body"], self.suit]))
        self.k = sk.leg / 0.80  # size of this body compared with an adult
        self.along = np.full(len(self.V), -9.0)  # place on the arm: 0 shoulder, about 0.5 elbow, 1 wrist
        for s in rig.SIDES:
            m = (self.arm > 0.5) & ((self.V[:, 0] > 0) == (s == "l"))
            self.along[m] = self._reach(s, self.V[m])
        self.neck, self.hip = sk["neck_01"], sk["thigh_l"]
        self.limb = self._limbs()

    def _reach(self, s, X):
        """Place of points along the arm of side s: 0 shoulder .. 1 wrist."""
        up, fore, hand = (self.sk[x] for x in rig.ARM[s])
        l1, l2 = np.linalg.norm(fore - up), np.linalg.norm(hand - fore)
        a, b = self.sk.lines[f"upperarm_{s}"], self.sk.lines[f"lowerarm_{s}"]
        low = smooth(-0.02, 0.02, (X - fore) @ norm(a + b))
        return (((X - up) @ a) * (1 - low) + (l1 + (X - fore) @ b) * low) / (l1 + l2)

    def _limbs(self):
        """Places on arms and legs, for prints: two coordinates across the limb and one along it, in metres."""
        joints = np.array([self.sk[x] for x in ("foot_l", "calf_l", "thigh_l")])  # from the ankle up
        x, y = (np.interp(self.V[:, 2], joints[:, 2], joints[:, i]) for i in (0, 1))
        out = np.stack([self.V[:, 0] - np.sign(self.V[:, 0]) * x, self.V[:, 1] - y, self.V[:, 2]], 1)
        for s in rig.SIDES:
            up, fore = (self.sk[x] for x in rig.ARM[s][:2])
            m = (self.arm > 0.02) & ((self.V[:, 0] > 0) == (s == "l"))
            a, b = self.sk.lines[f"upperarm_{s}"], self.sk.lines[f"lowerarm_{s}"]
            along = self._reach(s, self.V[m])
            k = smooth(0.35, 0.65, along)[:, None]
            axis = norm(a * (1 - k) + b * k)
            off = lambda o, line: self.V[m] - o - np.outer((self.V[m] - o) @ line, line)
            d = off(up, a) * (1 - k) + off(fore, b) * k
            y = norm(np.array([0, 1.0, 0]) - axis * axis[:, 1:2])
            x = np.cross(axis, y)
            out[m] = np.stack([(d * x).sum(1), (d * y).sum(1), along * self.sk.arm], 1)
        return out

    def _close_neck(self, X, F, rim):
        """The scanned neck is not the neck that the suit was made for: lay the suit on it, or collars stand off."""
        i = np.unique(self.suit)
        i = i[(self.V[i, 2] > rim[:, 2].min()) & (np.abs(self.V[i, 0]) < 0.14)]
        q, tri, w, dist = register.closest(self.V[i], X, F)
        N = body.normals(X, F)
        out = norm((N[tri] * w[..., None]).sum(1))
        k = smooth(0.0, 0.03, cKDTree(rim).query(q)[0]) * (dist < 0.05)
        self.V[i] += k[:, None] * (q + out * 0.003 - self.V[i])

    def height(self, f):
        """0 at the hip joints, 1 at the root of the neck."""
        return self.hip[2] + (self.neck[2] - self.hip[2]) * f

    # -------------------------------------------------------- cutting
    def _cut(self, g, rounds=1, relax=6):
        """The part of the suit where the field g (metres, one value per vertex) is negative, cut exactly along g = 0.
        Returns V, F, bone weights, normals, places along the arm, arm, limbs and which vertices lie on a rim."""
        keep = g[self.suit].min(1) < 0.03
        ids, F = body.compact(self.suit[keep])
        X = np.concatenate([self.V, self.N, self.along[:, None], self.arm[:, None], g[:, None], self.limb, self.sk.weights], 1)[ids]
        for _ in range(rounds):
            S, F = body.subdivide(F, len(X))
            X = S @ X
        g = X[:, 8]
        F = F[g[F].mean(1) < 0]
        e = body.edges(F)
        rim = np.unique(boundary(F))
        on = np.zeros(len(X), bool)
        on[rim] = True
        full = np.concatenate([e, e[:, ::-1]])
        full = full[on[full[:, 0]]]
        # slide every rim vertex along the edge on which the field comes closest to zero
        a, b = full[:, 0], full[:, 1]
        step = np.where(np.abs(g[a] - g[b]) > 1e-6, g[a] / np.where(np.abs(g[a] - g[b]) > 1e-6, g[a] - g[b], 1), 9)
        cost = np.where(step < -0.9, 9, np.abs(step - 0.0)) + np.where(on[b], 0.3, 0)
        order = np.lexsort((cost, a))
        first = order[np.r_[True, a[order][1:] != a[order][:-1]]]
        s = np.clip(step[first], -0.9, 0.8)
        X = X.copy()
        X[a[first]] += (X[b[first]] - X[a[first]]) * s[:, None]
        ids, F = body.compact(F)
        X, on = X[ids], on[ids]
        X[:, :3] = _relax(X[:, :3], boundary(F), 6)
        if relax:
            X[:, :3] = _relax(X[:, :3], body.edges(F), relax, ~on)
        return X[:, :3], F, X[:, 12:], norm(X[:, 3:6]), X[:, 6], X[:, 7].clip(0, 1), X[:, 9:12], on

    def _collar_field(self, drop=0.0, wide=0.05, raise_=0.0):
        """Height above the neckline: a tilted plane, cut deeper in front by drop in a V that is `wide` at the top."""
        V, n = self.V, self.neck
        z = V[:, 2] + 0.38 * (n[1] - V[:, 1]) - (n[2] + 0.012 * self.k + raise_)
        front = V[:, 1] < n[1]
        v = np.clip(1 - np.abs(V[:, 0]) / wide, 0, 1) if drop else 0
        return z * 0.93 + np.where(front, drop * v, 0)

    def shirt(self, fabric, hem=-0.02, sleeve=0.97, ease=0.016, sleeve_ease=0.020, flare=0.02, drop=0.0, wide=0.05, collar=0.0, free=1.4,
              below=0.0, slit=0.0, ribbing=False, name="shirt", seed=0):  # fmt: skip
        """Any straight top. hem: see height(), not under -0.03; below: metres added under it. sleeve: how far down the arm (0 shoulder,
        1 wrist). ease: distance from the skin, flare: more of it at the hem. drop, wide: V in front. slit: length of the open side seams.
        ribbing: a knitted band at the neck."""
        z0 = self.height(hem)
        arms = self.arm > 0.5
        g_neck = self._collar_field(drop, wide, collar)
        g = np.maximum(g_neck, np.where(arms, (self.along - sleeve) * self.sk.arm, z0 - self.V[:, 2]))
        V, F, W, N, along, arm, limb, on = self._cut(g)
        zr = np.clip((V[:, 2] - z0) / (self.neck[2] - z0), 0, 1)
        lump = fbm(V * 8 + seed * 7.7, 3)
        e = ease * (1 - 0.60 * smooth(0.74, 1.0, zr)) + flare * smooth(0.45, 0.0, zr)
        e = e * (1 - arm) + sleeve_ease * arm * smooth(-0.15, 0.45, along) * (0.6 + 0.9 * np.clip(along, 0, 1)) + 0.007 * arm
        neckline = on & (zr > 0.6) & (arm < 0.4)
        e = e * (1 - 0.8 * smooth(0.05, 0.0, cKDTree(V[neckline]).query(V)[0]))  # a collar lies on the neck
        X = V + N * (e * (1 + 0.30 * lump))[:, None]
        if below:
            X, F, i = self._lengthen(X, F, dict(arm=arm), below, slit)
            W, N, along, arm, limb = W[i], N[i], along[i], arm[i], limb[i]
            on, zr = on[i] & (np.arange(len(i)) < len(V)), zr[i]
        move = np.where(arm > 0.5, 0.040, 0.030 + 0.05 * smooth(0.6, 0.0, zr)) * free
        move = move * (1 - 0.80 * smooth(0.80, 1.0, zr) * (1 - arm))
        neckline = on & (zr > 0.6) & (arm < 0.4)
        move[neckline] = 0
        move[on & (arm > 0.5)] = 0.030
        ribbed = smooth(0.025, 0.012, cKDTree(X[neckline]).query(X)[0]) if ribbing else np.zeros(len(X))
        middle = 0.5 * (X[arm < 0.1, 1].min() + X[arm < 0.1, 1].max())
        rest = np.maximum(0.10 - np.abs(X[:, 1] - middle), 0)  # front and back are sheets that meet at the sides and on the shoulders
        trunk = np.stack([X[:, 0] + np.sign(X[:, 0]) * smooth(0.10, 0.15, np.abs(X[:, 0])) * rest * smooth(0.95, 0.80, zr),
                          X[:, 2] + smooth(0.78, 0.95, zr) * rest, 0 * along], 1)  # fmt: skip
        centre = np.where((N[:, 1] < -0.15) & (arm < 0.4), X[:, 0], 5.0)
        return Garment(name, X, F, W, fabric, move, stretch=1.05, bend=0.07, over="trousers",
                       front=np.stack([centre, X[:, 2] - z0 + below, 0 * along], 1), ribbed=ribbed,
                       limb=limb, trunk=trunk, around=fabrics.SLEEVE * arm)  # fmt: skip

    def _lengthen(self, X, F, columns, below, slit, flare=0.10, step=0.013):
        """Lengthen a top below the hips, where the suit divides into legs: rows hang from its hem. columns: arrays that every new
        vertex takes over from the hem. slit: leave the last part of the side seams open."""
        e = boundary(F)
        low = X[:, 2] < self.height(0.12)
        e = e[low[e].all(1) & (columns["arm"][e] < 0.5).all(1)]
        top = np.unique(e)
        rows = max(1, int(round(below / step)))
        c = X[top, :2].mean(0)
        out = X[top, :2] - c
        n = len(X)
        new = [np.c_[c + out * (1 + flare * k / rows * below / 0.1), X[top, 2] - below * k / rows] for k in range(1, rows + 1)]
        at = np.full(n, -1)
        at[top] = np.arange(len(top))
        line = lambda k: (lambda i: i) if k == 0 else (lambda i: n + (k - 1) * len(top) + at[i])
        G = [np.stack([e[:, 1], e[:, 0], line(k + 1)(e[:, 0]), line(k + 1)(e[:, 1])], 1) for k in range(rows)]
        G = [np.stack([line(k)(g[:, 0]), line(k)(g[:, 1]), g[:, 2], g[:, 3]], 1) for k, g in enumerate(G)]
        first = np.r_[np.arange(n), np.tile(top, rows)]
        X, F = np.concatenate([X, *new]), np.concatenate([F, *G])
        if slit:  # give the faces behind the side seam their own vertices
            for x in (1, -1):
                seam = top[np.argmax(x * X[top, 0] - 2 * np.abs(X[top, 1] - c[1]))]
                for k in range(rows + 1 - int(round(slit / step)), rows + 1):
                    if k < 1:
                        continue
                    v = line(k)(seam)
                    behind = (F == v).any(1) & (X[F].mean(1)[:, 1] > X[v, 1])
                    F[behind] = np.where(F[behind] == v, len(X), F[behind])
                    X, first = np.concatenate([X, X[v : v + 1] + [0, 0.003, 0]]), np.r_[first, first[v]]
        return X, F, first

    def trousers(self, fabric, cuff=0.09, waist=0.30, ease=0.012, flare=0.030, free=1.0, name="trousers", seed=0):
        """Trousers or shorts. cuff: height of the hem over the sole for a person of average size, in metres."""
        top = self.height(waist)
        arms = self.arm > 0.35
        g = np.where(arms, 9.0, np.maximum(self.V[:, 2] - top, cuff * self.k - self.V[:, 2]))
        V, F, W, N, _, _, limb, on = self._cut(g)
        k = np.clip((top - V[:, 2]) / (top - 0.05), 0, 1)
        inner = smooth(0.05, 0.0, np.abs(V[:, 0])) * smooth(0.45, 0.75, V[:, 2] / (self.hip[2] + 0.05))
        e = (ease + flare * smooth(0.15, 0.95, k)) * (1 + 0.35 * fbm(V * np.array([9, 9, 3.0]) + seed, 3)) * (1 - 0.8 * inner)
        e[k < 0.04] = 0.006
        move = (0.010 + 0.045 * smooth(0.08, 0.7, k)) * free * (1 - 0.6 * inner)
        move[k < 0.04] = 0.0
        return Garment(name, V + N * e[:, None], F, W, fabric, move, gap=0.005, stretch=1.03, bend=0.10, shear=0.22, arms=False,
                       limb=limb, around=np.full(len(V), fabrics.LEG))  # fmt: skip

    def scarf(self, fabric, tail=0.34, name="scarf", seed=0):
        """Khan ran: a checked scarf wound loosely round the neck, with two ends that hang down in front. tail: their length in metres."""
        sk, k = self.sk, self.k
        c = self.neck + np.array([0, -0.012, 0.018]) * k
        n, m = 56, 20
        a = np.linspace(0, 2 * np.pi + 0.06, n) + np.pi / 2  # it begins and ends at the nape
        ry = 0.084 * k
        P = np.stack(
            [0.078 * k * np.cos(a), c[1] + ry * np.sin(a) - 0.004, c[2] + 0.020 * np.sin(a) + 0.006 * np.sin(3 * a + seed) - 0.012], 1
        )
        f = np.arange(m) * 2 * np.pi / m
        prof = 1 + 0.22 * np.sin(5 * f + 2.2 * np.sin(a * 2 + seed)[:, None]) + 0.10 * np.sin(9 * f + a[:, None] * 3)
        V, _, F = tube(P, np.column_stack([np.full(n, 0.020), np.full(n, 0.031)]) * k, m, prof=prof, ref=(0, 0, 1), cap=False)
        W = np.zeros((len(V), sk.weights.shape[1]))
        W[:, sk.index["neck_01"]], W[:, sk.index["spine_03"]] = 0.45, 0.55
        lay = [np.stack([np.repeat(a * 0.091, m), np.tile(f * 0.028, n), 0 * V[:, 0]], 1)]
        V, F, W, free = [V], [F], [W], [np.zeros(len(V))]
        trunk = np.unique(self.suit)
        trunk = trunk[self.arm[trunk] < 0.4]
        tree = cKDTree(self.V[trunk])
        rows, cols = 24, 9
        v, t = np.linspace(-1, 1, cols), np.linspace(0, 1, rows)
        for s, length in ((1, tail), (-1, tail * 0.82)):
            q = np.array([s * 0.020 * k, c[1] - ry - 0.018, c[2] - 0.030])
            X = []
            for u in t:
                w = 0.024 + 0.040 * u**0.7
                X.append(np.stack([q[0] + v * w + s * 0.018 * u, q[1] + 0.009 * np.cos(v * 7 + seed + s) * (1 - 0.4 * u), 0 * v + q[2]], 1))
                q = q + np.array([s * 0.010, 0, -1]) * length / (rows - 1)
                j = tree.query(q)[1]
                N = self.N[trunk[j]]
                q[1] -= max(0, 0.046 - (q - self.V[trunk[j]]) @ N) * 0.9 * min(1, 0.2 - N[1])
            X = np.concatenate(X)
            F.append(grid_quads(rows, cols, wrap_b=False)[:, ::-1] + sum(map(len, V)))
            V.append(X)
            W.append(sk.weights[trunk[tree.query(X)[1]]])
            free.append(np.repeat(0.11 * smooth(0.10, 1.0, t), cols))
            lay.append(np.stack([np.tile(v * 0.10, rows), np.repeat(t * length, cols), 0 * X[:, 0]], 1))
        lay = np.concatenate(lay)
        return Garment(name, np.concatenate(V), np.concatenate(F), np.concatenate(W), fabric, np.concatenate(free), gap=0.012, stretch=1.0,
                       bend=0.12, over="shirt", arms=False, thick=0.0022, **{"print": lay})  # fmt: skip

    # -------------------------------------------------------- what the clothes hide
    def hidden(self, sleeve=None, neck=None, hem=None, cuff=None, waist=None):
        """Skin vertices well inside the clothes."""
        out = np.zeros(len(self.V), bool)
        n = body.SKIN
        V, arm = self.V[:n], self.arm[:n]
        if sleeve is not None:
            top = np.where(arm > 0.5, self.along[:n] < sleeve - 0.10, V[:, 2] > self.height(hem) + 0.06)
            out[:n] |= top & (self._collar_field(neck, 0.06)[:n] < -0.045)
        if cuff is not None:
            out[:n] |= (arm < 0.35) & (V[:, 2] < self.height(waist) - 0.02) & (V[:, 2] > cuff * self.k + 0.06)
        return out

    def sandals(self, sole, strap, thick=0.013):
        """Rubber flip-flops: rigid with the foot and the toes. Returns (name, V, F, W, material) twice per foot."""
        out = []
        for s, x in (("l", 1), ("r", -1)):
            i = np.flatnonzero((self.V[: body.SKIN, 2] < 0.022 * self.k) & (np.sign(self.V[: body.SKIN, 0]) == x))
            P = self.V[i, :2]
            c = P.mean(0)
            ang = np.linspace(0, 2 * np.pi, 96, endpoint=False)
            d = np.stack([np.cos(ang), np.sin(ang)], 1)
            reach = (P @ d.T).max(0) + 0.004  # support function: the outline is the envelope of its lines
            dr = np.gradient(np.r_[reach[-1], reach, reach[0]])[1:-1] / (ang[1] - ang[0])
            O = d * reach[:, None] + np.stack([-d[:, 1], d[:, 0]], 1) * dr[:, None]
            C = np.r_[O, O[:1]]
            a = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
            O = np.stack([np.interp(np.linspace(0, a[-1], 96, endpoint=False), a, C[:, i]) for i in (0, 1)], 1)
            for _ in range(8):
                O = 0.5 * O + 0.25 * (np.roll(O, 1, 0) + np.roll(O, -1, 0))
            c = O.mean(0)
            rings = [(0.0, 0.0), (0.90, 0.0), (1.0, -0.002), (1.0, -thick + 0.002), (0.97, -thick), (0.0, -thick)]
            R = np.concatenate([np.c_[c + (O - c) * r, np.full(len(O), z)] for r, z in rings])
            G = grid_quads(len(rings), len(O))
            near = body_near(self.V[i], R)
            out.append((f"sole_{s}", R, G, self.sk.weights[i][near], sole))
            foot, ball = self.sk[f"foot_{s}"], self.sk[f"ball_{s}"]
            toe = 0.5 * (body.joint(self.V, f"{s}-toe-1-1") + body.joint(self.V, f"{s}-toe-2-1"))
            line = norm((ball - foot) * [1, 1, 0])
            side = np.array([-line[1], line[0], 0])
            skin = self.V[: body.SKIN]
            f = skin[(np.sign(skin[:, 0]) == x) & (skin[:, 2] < 0.11 * self.k)]

            def over(p, wide=0.008):
                """Raise a point onto the instep."""
                q = f[np.linalg.norm((f - p)[:, :2], axis=1) < wide]
                return np.array([p[0], p[1], (q[:, 2].max() if len(q) else 0.0) + 0.0035])

            start = toe + line * 0.004
            for w in (1, -1):
                end = toe - line * 0.085 * self.k
                near = np.abs((O - end[:2]) @ line[:2]) < 0.02
                half = (w * ((O[near] - end[:2]) @ side[:2])).max() + 0.002
                a = np.array([[*start[:2], -0.002], over(start - line * 0.004)])
                m = [over(start * (1 - u) + end * u + side * w * half * u**1.1) for u in (0.3, 0.55, 0.8)]
                e = (end + side * w * half) * [1, 1, 0] + [0, 0, -0.004]
                C = catmull(np.concatenate([a, m, [e]]), 24)
                width = np.interp(np.linspace(0, 1, 24), [0, 0.25, 0.6, 1], [0.0025, 0.004, 0.0065, 0.006])
                Vt, _, Q = tube(C, np.column_stack([width * 0.45, width]), 8, ref=(0, 0, 1), cap=False)
                out.append((f"strap_{s}{w}", Vt, Q, self.sk.weights[i][body_near(self.V[i], Vt)], strap))
        return out


def body_near(P, X):
    return cKDTree(P).query(X)[1]
