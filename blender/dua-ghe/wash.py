"""What a fast boat does to a narrow canal: its wake runs into the banks, runs up, throws foam and comes back; the air behind it drags
the plants along, and they swing back. Everything is a function of time, so any second can be rendered.

    wash = Wash(s, boat, v)      # after the green of the banks and the boat
    # the camera has to be given as move=..., else the library keeps the plants of the first picture"""

import math
import bpy
import numpy as np
from realkit import bl
from realkit.geo import Geo, fbm, icosphere, smooth

G = 9.81


class Wash:
    def __init__(self, s, b, v, stern=4.0, high=0.19, long=1.7, angle=0.30, near=(-12, 44), gale=1.0):
        """v: metres a second. high, long: height and length of the first waves (m). angle: between the course and the arms of the wake
        (rad). near: metres along the canal, seen from its y = 0, where plants bend and the banks splash. gale: how hard the air pulls."""
        self.s, self.b, self.v, self.stern, self.high, self.long = s, b, v, stern, high, long
        self.track, self.sin, self.cos = s.track, math.sin(angle), math.cos(angle)
        self.period = long / (v * self.sin)  # seconds between two crests at one place
        b.pose(0.0)
        self.y0 = float(b.pose(0.0)[1, 3]) - stern  # the stern at second 0
        self._water()
        self._drops(reach=near)
        self._plants(near, gale)
        drift = b.drift

        def moved(t):
            out = drift(t)
            self.at(t)
            return out

        b.drift = moved

    # ---------------------------------------------------------------- the water
    def behind(self, y, t):
        """Metres that the stern is ahead of y."""
        return self.y0 + self.v * t - y

    def arrives(self, y, c):
        """Second at which the first crest is at y, c metres beside the course."""
        return (c * self.cos / self.sin + y - self.y0) / self.v

    def swell(self, x, y, t, lmin=0.0):
        """Height that the boat adds, and how much the water foams (0 to 1)."""
        off = x - self.track.mid(y)
        c, side = np.abs(off), np.where(off < 0, -1, 1)
        edge = np.where(side < 0, self.track.edge(-1, y), self.track.edge(1, y))
        b = self.behind(y, t)
        fine = smooth(0.7, 1.6, self.long / np.maximum(lmin, 1e-3))
        rough = fbm(np.stack([x * 0.45, y * 0.45, 0 * x + 0.35 * t], -1), 2)

        def arm(c, share):
            n = b * self.sin - c * self.cos + 0.22 * rough  # metres behind the first crest, across the crests
            on = smooth(-0.35, 0.25, n) * np.exp(-np.maximum(n, 0) / (2.6 * self.long))
            ph = 2 * np.pi * n / self.long
            return share * self.high * on / np.sqrt(1 + np.maximum(c, 0) / 5.0) * (np.cos(ph) + 0.28 * np.cos(2 * ph))

        shoal = 1 + 0.75 * np.exp(-(((c - edge) / 1.1) ** 2))  # the bottom rises: the wave stands up
        z = arm(c, 1.0) * shoal + arm(2 * edge - c, 0.55) * smooth(0.0, 1.0, edge + 0.6 - c)
        z += arm(2 * edge + c, 0.28)  # from bank to bank
        back = np.maximum(b, 0)
        on = smooth(-0.2, 0.8, b)
        wide = 0.38 + 0.075 * back
        core = np.exp(-((c / wide) ** 2)) * on * np.exp(-back / 13.0)
        boil = fbm(np.stack([x * 2.6, y * 2.6, 0 * x + t * 1.7], -1), 3)
        z += core * (0.10 * boil * 1.6 - 0.10 * np.exp(-back / 1.6) + 0.12 * np.exp(-(((back - 3.2) / 1.5) ** 2)))
        z *= fine
        late = t - self.arrives(y, edge)
        beat = 0.55 + 0.45 * np.cos(2 * np.pi * late / self.period)
        line = np.exp(-(((c - edge + 0.10) / 0.55) ** 2)) * smooth(-0.05, 0.15, late) * np.exp(-np.maximum(late, 0) / 2.0) * beat
        crest = smooth(0.09, 0.22, z) * (b > 0) * 0.75
        strip = np.exp(-((c / (0.45 + 0.055 * back)) ** 4)) * on * np.exp(-back / 26.0)
        return z, np.clip(np.maximum(np.maximum(strip, 0.95 * line), crest), 0, 1)

    def _water(self):
        waves, plain, pour = self.s.waves, self.s.waves.height, self.s._pour

        def height(x, y, t, lmin=0.0, chop=False):
            out = plain(x, y, t, lmin, chop)
            z = self.swell(np.asarray(x, float), np.asarray(y, float), t, lmin)[0]
            return (out[0] + z, *out[1:]) if chop else out + z

        waves.height = height

        def poured(t, *a):
            pour(t, *a)
            m = self.s.wm
            V = np.empty(3 * len(m.vertices), np.float32)
            m.vertices.foreach_get("co", V)
            V = V.reshape(-1, 3).astype(float)
            if "foam" not in m.attributes:
                m.attributes.new("foam", "FLOAT", "POINT")
                self._foam(m.materials[0])
            m.attributes["foam"].data.foreach_set("value", self.swell(V[:, 0], V[:, 1], t)[1].astype(np.float32))
            m.update()

        self.s._pour = poured

    @staticmethod
    def _foam(material):
        """White water over the surface where the attribute "foam" says so, torn into flecks."""
        tree = material.node_tree
        out = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL")
        water = out.inputs["Surface"].links[0].from_socket
        new, link = tree.nodes.new, tree.links.new
        foam = new("ShaderNodeAttribute")
        foam.attribute_name = "foam"
        place = new("ShaderNodeNewGeometry")
        flat = new("ShaderNodeVectorMath")
        flat.operation, flat.inputs[1].default_value = "MULTIPLY", (1, 1, 0)
        link(place.outputs["Position"], flat.inputs[0])
        flecks = new("ShaderNodeTexNoise")
        flecks.inputs["Scale"].default_value, flecks.inputs["Detail"].default_value, flecks.inputs["Roughness"].default_value = 3.4, 7.0, 0.68
        flecks.inputs["Distortion"].default_value = 0.9
        link(flat.outputs[0], flecks.inputs["Vector"])
        sum_ = new("ShaderNodeMath")
        sum_.operation = "MULTIPLY_ADD"  # foam * 0.62 + noise
        sum_.inputs[1].default_value = 0.62
        link(foam.outputs["Fac"], sum_.inputs[0])
        link(flecks.outputs[0], sum_.inputs[2])
        edge = new("ShaderNodeMapRange")
        edge.interpolation_type = "SMOOTHSTEP"
        edge.inputs["From Min"].default_value, edge.inputs["From Max"].default_value = 0.80, 1.06
        edge.inputs["To Max"].default_value = 0.92
        link(sum_.outputs[0], edge.inputs["Value"])
        fine = new("ShaderNodeTexNoise")  # lumps and hollows inside the white: thick foam is not a smooth sheet
        fine.inputs["Scale"].default_value, fine.inputs["Detail"].default_value, fine.inputs["Roughness"].default_value = 9.0, 8.0, 0.72
        fine.inputs["Distortion"].default_value = 1.4
        link(flat.outputs[0], fine.inputs["Vector"])
        tone = new("ShaderNodeValToRGB")
        tone.color_ramp.elements[0].position, tone.color_ramp.elements[0].color = 0.36, (0.27, 0.20, 0.11, 1)
        tone.color_ramp.elements[1].position, tone.color_ramp.elements[1].color = 0.62, (0.78, 0.75, 0.67, 1)
        link(fine.outputs[0], tone.inputs[0])
        bump = new("ShaderNodeBump")
        bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.9, 0.10
        link(fine.outputs[0], bump.inputs["Height"])
        white = new("ShaderNodeBsdfPrincipled")
        white.inputs["Roughness"].default_value = 0.7
        link(tone.outputs[0], white.inputs["Base Color"])
        link(bump.outputs[0], white.inputs["Normal"])
        mix = new("ShaderNodeMixShader")
        link(edge.outputs[0], mix.inputs[0])
        link(water, mix.inputs[1])
        link(white.outputs[0], mix.inputs[2])
        link(mix.outputs[0], out.inputs["Surface"])

    # ---------------------------------------------------------------- drops where a crest hits the bank
    def _drops(self, n=15000, seed=8, reach=(-14, 40)):
        r = np.random.default_rng(seed)
        self.side, y = r.choice([-1, 1], n), r.uniform(*reach, n)
        edge = np.where(self.side < 0, self.track.edge(-1, y), self.track.edge(1, y))
        lump = np.clip(0.55 + 0.9 * fbm(np.stack([y * 0.9, self.side * 3.0, 0 * y], 1), 2), 0.15, 1.3)  # stalks and mud lumps break it unevenly
        wave = r.choice(4, n, p=(0.42, 0.28, 0.18, 0.12))
        self.t0 = self.arrives(y, edge) + wave * self.period + r.normal(0, 0.05, n)
        k = lump * 0.82**wave
        self.P0 = np.stack([self.track.mid(y) + self.side * (edge - r.uniform(-0.1, 0.35, n)), y, 0 * y + 0.03], 1)
        self.V0 = np.stack([self.side * r.normal(-0.25, 0.7, n), r.normal(1.0, 0.7, n), r.gamma(4.0, 0.62, n) * k], 1)
        self.size = np.clip(r.lognormal(math.log(0.0055), 0.55, n), 0.002, 0.015)
        U, F = icosphere(1)[:2]
        self.U, F = np.asarray(U, float), np.asarray(F)
        g = Geo()
        g.add(np.tile(self.U, (n, 1)), (F[None] + np.arange(n)[:, None, None] * len(self.U)).reshape(-1, 3), mat=0)
        white = bl.material("slap", lambda q: q.out(q.principled(Base_Color=(0.84, 0.82, 0.76, 1), Roughness=0.3, IOR=1.33)))
        self.o = bl.obj("slap", bl.mesh("slap", g, [white]), lightgroup="glow")

    # ---------------------------------------------------------------- plants
    def _plants(self, near, gale):
        """Every plant near the course gets a mesh of its own and a damped spring that the air pulls at."""
        rate = 120
        self.clock = np.arange(-1.0, self.s.seconds + 0.2, 1 / rate)
        kinds = dict(nipa=(0.95, 0.15, 1.65), coconut=(0.55, 0.10, 0.62))  # swings a second, damping, bend at full pull (rad)
        self.plants = []
        for o in list(bpy.data.objects):
            kind = o.name.split(".")[0]
            if kind not in kinds or not near[0] < o.location.y < near[1]:
                continue
            x, y = o.location.x, o.location.y
            off = x - float(self.track.mid(y))
            r = np.random.default_rng(int(abs(x) * 1000) + int(abs(y) * 7000))
            f, damp, most = kinds[kind]
            w, side = 2 * math.pi * f * r.uniform(0.85, 1.15), math.copysign(1, off)
            tau = self.clock - (y - self.y0) / self.v  # seconds since the stern went by
            far = 1 / (1 + (max(abs(off) - 3.6, 0) / 3.4) ** 2)
            hump = lambda at, wide: np.exp(-(((tau - at) / wide) ** 2))
            gust = fbm(np.stack([self.clock * 2.4, 0 * tau + x, 0 * tau + y], 1), 2) * np.where(tau > 0, np.exp(-np.maximum(tau, 0) / 1.1), 0)
            along = 1.0 * hump(0.22, 0.30) + 0.45 * hump(0.75, 0.45) + 0.7 * gust  # dragged after the boat
            across = side * (0.55 * hump(-0.38, 0.13) - 0.75 * hump(0.30, 0.28) + 0.5 * gust)  # pushed away by the bow, sucked in behind
            pull = np.stack([across, along], 1) * most * far * gale * r.uniform(0.85, 1.15)
            X, v = np.zeros_like(pull), np.zeros(2)
            for i in range(1, len(X)):
                v = v + (w * w * (pull[i] - X[i - 1]) - 2 * damp * w * v) / rate
                X[i] = X[i - 1] + v / rate
            size = np.linalg.norm(X, axis=1, keepdims=True)
            X *= np.tanh(size / 1.30) * 1.30 / np.maximum(size, 1e-6)  # stalks do not break
            o.data = m = o.data.copy()
            V = np.empty(3 * len(m.vertices), np.float32)
            m.vertices.foreach_get("co", V)
            V = V.reshape(-1, 3).astype(float)
            M = np.array(o.matrix_world.to_3x3() if o.matrix_world is not None else np.eye(3))
            M = M / np.linalg.norm(M[:, 0])
            W = V @ M.T  # world directions, size of the mesh
            q = r.uniform(0, 6.28, 3)
            foot, trunk = np.zeros(3), None
            if kind == "coconut":  # the crown swings round the top of the trunk, the trunk gives way a little
                slot, count = np.empty(len(m.polygons), np.int32), np.empty(len(m.polygons), np.int32)
                corner = np.empty(len(m.loops), np.int32)
                m.polygons.foreach_get("material_index", slot)
                m.polygons.foreach_get("loop_total", count)
                m.loops.foreach_get("vertex_index", corner)
                wood = np.zeros(len(W), bool)
                wood[corner[np.repeat(slot, count) == 0]] = True
                foot = W[wood & (W[:, 2] > W[wood, 2].max() - 0.03)].mean(0)
                trunk = np.clip(W[:, 2] / foot[2], 0, 1) ** 1.6 * 0.22
            d = W - foot
            share = np.clip(np.linalg.norm(d, axis=1) / (4.2 if trunk is None else 3.4), 0, 1.1) ** (0.85 if trunk is None else 1.2)
            if trunk is not None:
                share[wood] = 0
            a = np.arctan2(d[:, 1], d[:, 0])
            lag = 0.10 * share + 0.05 * (np.sin(3 * a + q[0]) + np.sin(5 * a + q[1]))
            vary = 1 + 0.22 * np.sin(2 * a + q[2]) + 0.12 * np.sin(7 * a + q[0])
            flutter = W @ r.normal(0, 5.0, 3)
            self.plants.append((m, M, W, foot, share * vary, trunk, lag, flutter, X, abs(pull).sum(1)))
        self.still = set()

    @staticmethod
    def _bend(W, foot, B):
        """Turn every vertex round `foot` towards its own B (rad, world x and y): the length of a stalk stays."""
        d, angle = W - foot, np.linalg.norm(B, axis=1)
        h = B / np.maximum(angle, 1e-9)[:, None]
        k = np.stack([-h[:, 1], h[:, 0], 0 * angle], 1)  # z x direction
        c, s = np.cos(angle)[:, None], np.sin(angle)[:, None]
        return foot + d * c + np.cross(k, d) * s + k * (k * d).sum(1)[:, None] * (1 - c)

    # ---------------------------------------------------------------- one picture
    def at(self, t):
        for i, (m, M, W, foot, share, trunk, lag, flutter, X, pull) in enumerate(self.plants):
            now = np.interp([t - 0.3, t - 0.15, t], self.clock, np.linalg.norm(X, axis=1)).max()
            if now < 0.012:
                if i not in self.still:
                    self.still.add(i)
                    m.vertices.foreach_set("co", (W @ M).astype(np.float32).ravel())
                    m.update()
                continue
            self.still.discard(i)
            B = np.stack([np.interp(t - lag, self.clock, X[:, j]) for j in (0, 1)], 1)
            blow = float(np.interp(t, self.clock, pull))
            shake = 0.10 * min(blow, 1.2) * np.sin(2 * math.pi * 6.5 * t + flutter)
            P = self._bend(W, foot, B * share[:, None] * (1 + shake)[:, None] + (0.35 * shake * share)[:, None] * [0.7, -0.7])
            if trunk is not None:
                P = self._bend(P, np.zeros(3), np.interp(t, self.clock, X[:, 1])[None, None] * trunk[:, None] * [0, 1.0] + 1e-9)
            m.vertices.foreach_set("co", (P @ M).astype(np.float32).ravel())
            m.update()
        u = t - self.t0
        P = self.P0 + self.V0 * u[:, None] + np.array([0, 0, -G / 2]) * (u * u)[:, None]
        v = self.V0 + np.array([0, 0, -G]) * u[:, None]
        k = self.size * np.clip(u / 0.04, 0, 1) * (P[:, 2] > -0.06)
        speed = np.maximum(np.linalg.norm(v, axis=1), 1e-3)
        d = v / speed[:, None]
        K = self.U[None] * k[:, None, None]
        K = K + (K @ d[:, :, None]) * d[:, None] * np.clip(0.008 * speed / self.size, 0, 6)[:, None, None]
        P[k <= 0] = (0, 0, -30)
        self.o.data.vertices.foreach_set("co", (P[:, None] + K).astype(np.float32).ravel())
        self.o.data.update()
