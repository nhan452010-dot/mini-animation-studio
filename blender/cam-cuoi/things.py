"""Things that only this clip needs: the banner of the contest, the mooring post for the egret, a star, the slipper that flies off."""

import os
import urllib.request

import bpy
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from realkit import bl
from realkit.delta import craft, goods, timber
from realkit.geo import Geo, rot, smooth, xform
from realkit.native import WORK

FONT = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
GRAVITY = np.array([0, 0, -9.81])


def font(name, size):
    path = f"{WORK}/fonts/{os.path.basename(name)}"
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        urllib.request.urlretrieve(FONT + name, path)
    return ImageFont.truetype(path, size)


def picture(name, im, rough=0.8):
    """Cloth that shows a picture at the places of the attribute uv2."""
    path = f"{WORK}/paintings/clip-{name}.png"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    im.convert("RGB").save(path)

    def f(n):
        t = n.new("ShaderNodeTexImage", image=bpy.data.images.load(path), interpolation="Cubic", extension="EXTEND")
        n.link(n.attr("uv2", out="Vector"), t.inputs[0])
        c = t.outputs["Color"]
        s = n.principled(Base_Color=c, Roughness=rough, Specular_IOR_Level=0.2, Normal=n.bump(n.noise(scale=700.0), 0.15, 0.0005))
        n.out(n.mixs(0.25, s, n.bsdf("trans", c)))

    return bl.material(name, f)


def banner(s, lines, x0, x1, y, z, height, floor, colours=((176, 16, 18), (255, 214, 64))):
    """A cloth between two bamboo poles. lines: words, one under the other; z: of its lower edge; the poles stand on `floor`."""
    wide = x1 - x0
    H = 900
    W = int(H * wide / height)
    im = Image.new("RGB", (W, H), colours[0])
    d = ImageDraw.Draw(im)
    d.rectangle([26, 26, W - 27, H - 27], outline=colours[1], width=9)
    room = (H - 110) / len(lines)
    for i, q in enumerate(lines):
        pt = int(room * 1.02)
        while (F := font("bevietnampro/BeVietnamPro-Black.ttf", pt)).getlength(q) > W - 170:
            pt -= 6
        d.text((W / 2, 55 + room * (i + 0.5)), q, font=F, fill=colours[1], anchor="mm")
    n, m = 60, 14
    u, v = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, m), indexing="ij")
    sag = 0.10 * 4 * u * (1 - u)
    wave = 0.030 * np.sin(17 * u + 2.0 * v) * np.sin(np.pi * u) + 0.018 * np.sin(31 * u - 3 * v + 1.0)
    V = np.stack([x0 + wide * u, y + wave * (1 - 0.35 * v), z + height * v - sag * (1 - 0.25 * v)], -1).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(n - 1), np.arange(m - 1), indexing="ij")
    a = (i * m + j).ravel()
    Q = np.stack([a, a + m, a + m + 1, a + 1], 1)
    me = bl.mesh_from_arrays(
        "banner", V, np.zeros((0, 3), int), Q, attrs=dict(uv2=np.stack([u, v], -1).reshape(-1, 2)), mats=[picture("banner", im)]
    )
    bl.obj("banner", me)
    g = Geo()
    top = z + height + 0.30
    for x, k in ((x0 - 0.06, 1), (x1 + 0.06, -1)):
        P = np.stack([x + k * -0.03 * np.linspace(0, 1, 12), y + 0.03 + 0 * np.linspace(0, 1, 12), np.linspace(floor - 0.4, top, 12)], 1)
        timber.bamboo_pole(g, P, 0.034, 0.024, mat=0, n=12, seed=int(10 * abs(x)))
        for e in (0.02, height - 0.02):
            timber.rope(g, timber.sag((x, y + 0.03, z + e), (x + k * 0.08, y, z + e - 0.01), 0.0, 5), 0.006, mat=1)
    bl.obj("banner-poles", bl.mesh("banner-poles", g, s.kit.list(("bamboo", "nylon"))))
    return top


def star(at, r=0.16):
    """A five-pointed star of gold paper, seen from -y."""
    a = np.pi / 2 + np.arange(10) * np.pi / 5
    q = np.where(np.arange(10) % 2 == 0, r, r * 0.42)
    rim = np.stack([np.cos(a) * q, 0 * a, np.sin(a) * q], 1)
    V = np.concatenate([rim, [[0, -r * 0.28, 0], [0, r * 0.28, 0]]]) + np.asarray(at, float)
    i = np.arange(10)
    T = np.concatenate([np.stack([i, (i + 1) % 10, 0 * i + 10], 1), np.stack([(i + 1) % 10, i, 0 * i + 11], 1)])
    gold = bl.material("star", lambda n: n.out(n.principled(Base_Color=(0.85, 0.50, 0.06, 1), Roughness=0.35, Metallic=0.35)))
    bl.obj("star", bl.mesh_from_arrays("star", V, T, np.zeros((0, 4), int), mats=[gold], smooth=False))


def core(boat, y0, y1, height, inside=0.17):
    """The dark leaves in the depth of a heap of Boat.heap(): from near by one could see through between the fruits."""
    h = boat.hull.h
    w = 0.74 * float(h.width(0.0, h.top - 0.02))
    f = goods.mound(-y1, -y0, -w, w, float(h.top) - 0.12, height + 0.12, boat.seed, 0.4)
    n, m = 60, 24
    x, y = np.meshgrid(np.linspace(-y1 + 0.08, -y0 - 0.08, n), np.linspace(-w, w, m), indexing="ij")
    z = f(x, y) - inside
    z[:, [0, -1]] = 0.0
    z[[0, -1]] = 0.0
    a = (np.arange(n - 1)[:, None] * m + np.arange(m - 1)).ravel()
    Q = np.stack([a, a + m, a + m + 1, a + 1], 1)
    V = np.stack([x, y, z], -1).reshape(-1, 3)
    leaves = bl.material(
        "heap-core",
        lambda n: n.out(
            n.principled(Base_Color=n.mix(n.noise(scale=26.0), (0.003, 0.005, 0.002, 1), (0.016, 0.022, 0.006, 1)), Roughness=0.9)
        ),
    )
    boat._own("core", bl.mesh_from_arrays("core", V, np.zeros((0, 3), int), Q, mats=[leaves]), craft.FORE)


def post(s, at, floor, top, r=0.055):
    """A mooring post beside the stage, with a few turns of rope."""
    g = Geo()
    n = 14
    P = np.stack([at[0] + 0.012 * np.sin(np.linspace(0, 5, n)), 0 * np.arange(n) + at[1], np.linspace(floor - 0.6, top, n)], 1)
    timber.bamboo_pole(g, P, r, r * 0.92, mat=0, n=16, seed=5)
    u = np.linspace(0, 2 * np.pi, 20)
    for k in range(5):
        ring = np.stack([at[0] + (r + 0.010) * np.cos(u), at[1] + (r + 0.010) * np.sin(u), top - 0.22 + 0.020 * k + 0.003 * u], 1)
        timber.rope(g, ring, 0.010, mat=1)
    bl.obj("post", bl.mesh("post", g, s.kit.list(("trim", "rope"))))


def rim(boat, y0, y1, rows=3):
    """Pineapples along both sides of the boat, where Boat.heap() leaves the edge of the hull free."""
    h, rng = boat.hull.h, np.random.default_rng(11)
    r, long_ = goods.KINDS["pineapple"]["r"], goods.KINDS["pineapple"]["len"]
    P, R = [], []
    for side in (-1, 1):
        for k in range(rows):
            for x in np.arange(-y1 + 0.1 + (k % 2) * long_ / 2, -y0 - 0.1, long_ * 0.97):
                turn = rot((0, 0, 1), rng.normal(0, 0.13) + np.pi * (rng.uniform() < 0.86)) @ rot(
                    (0, 1, 0), np.pi / 2 + rng.normal(0, 0.08)
                )
                y = float(h.width(x, h.top - 0.02)) - r * (0.55 + 0.85 * k)
                at = np.array([x + rng.normal(0, 0.012), side * y, h.top + r * (0.75 + 1.55 * k) + rng.normal(0, 0.008)])
                R.append(turn @ rot((0, 0, 1), rng.uniform(0, 6.28)) * rng.uniform(0.92, 1.08))
                P.append(at - R[-1] @ [0, 0, 0.12])
    boat._pile("pineapple", np.array(P), rng.integers(0, 4, len(P)), np.array(R), craft.FORE)


class Slipper:
    """The right slipper of a person, once it is off the foot: it flies, and later it drifts by. One of scene.rafts."""

    def __init__(self, scene, person, motion, off, speed, spin, drift, afloat=1.35):
        """off: second at which it leaves the foot; speed: metres a second then; spin: (axis, turns a second).
        drift: (first, last second, place at the first, place at the last, turns on the way) on the water.
        afloat: how much larger it is there, to be seen on a telephone."""
        self.afloat = afloat
        self.scene, self.off, self.path = scene, off, drift
        self.worn = [r.o for r in person.rigid if "_r" in r.o.name.rsplit(person.name, 1)[-1]]
        self.parts = []
        sk, m = person.sk, motion
        foot = sk.index["foot_r"]
        c = np.array([sk["foot_r"][0], (sk["foot_r"][1] + sk["ball_r"][1]) / 2 - 0.02, 0.0])
        for r in person.rigid:
            if r.o in self.worn:
                o = bl.obj("slipper", r.o.data.copy())
                V = r.skin.V - c
                bl.move(o.data, V)
                o.pass_index = 1
                q = o.modifiers.new("smooth", "SUBSURF")
                q.levels = q.render_levels = 1
                self.parts.append((o, V))
        k = int(np.argmin(np.abs(m.t - off)))
        self.R0 = m.R[k, foot]
        self.p0 = m.P[k, foot] + [0, 0, person.lift] + self.R0 @ (c - sk["foot_r"])
        self.v0, self.axis, self.turns = np.asarray(speed, float), np.asarray(spin[0], float), spin[1]
        self.now = None
        scene.rafts.append(self)

    def place(self, t):
        """Rotation and place at second t, or None while it is on the foot or out of sight."""
        a, b, p, q, turns = self.path
        if t < self.off:
            return None
        if t < min(self.off + 0.9, a):  # by then it is above the picture; its fall would only be a smear
            u = t - self.off
            return rot(self.axis, 2 * np.pi * self.turns * u) @ self.R0, self.p0 + self.v0 * u + 0.5 * GRAVITY * u * u
        if a <= t <= b:
            u = (t - a) / (b - a)
            x = np.asarray(p, float) + (np.asarray(q, float) - p) * u
            w = self.scene.waves
            h = lambda dx, dy: float(w.height(np.array(x[0] + dx), np.array(x[1] + dy), t, lmin=0.25))
            z, sx, sy = h(0, 0), (h(0.12, 0) - h(-0.12, 0)) / 0.24, (h(0, 0.12) - h(0, -0.12)) / 0.24
            tilt = rot((1, 0, 0), np.radians(22)) @ rot((0, 1, 0), -np.arctan(sx)) @ rot((1, 0, 0), np.arctan(sy))  # its top towards us
            yaw = 2 * np.pi * turns * float(smooth(0.05, 0.95, np.array(u))) + np.pi * 0.5
            return tilt @ rot((0, 0, 1), yaw) * self.afloat, np.array([x[0], x[1], (self.scene.level or 0.0) + z + 0.035])
        return None

    def drift(self, t, step=1 / 120):
        self.now = self.place(t)
        if self.now is not None:
            (R, x), before, after = self.now, self.place(t - step) or self.now, self.place(t + step) or self.now
            for o, V in self.parts:
                o.matrix_world = bl.Matrix(xform(R, x).tolist())
                bl.move(o.data, V, ((V @ after[0].T + after[1]) - (V @ before[0].T + before[1])) @ np.linalg.inv(R).T / (2 * step))
        return self

    def outline(self):
        c = self.p0 if self.now is None else self.now[1]
        return c + np.array([(x, y, z) for x in (-0.16, 0.16) for y in (-0.16, 0.16) for z in (-0.1, 0.1)])

    def visible(self, yes):
        for o, _ in self.parts:
            o.hide_render = not yes or self.now is None
        return self
