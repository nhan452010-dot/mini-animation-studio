"""Water: a seeded sum of wind waves (and boat wakes) on a mesh that is dense where the camera looks. From the Cai Rang market."""

import numpy as np
from . import bl
from .geo import fbm, grid_quads, norm, smooth

G = 9.81

# rms: wave height (m), lo/hi: wave lengths (m), ripple: strength of the finest ripples, body: colour of the water itself, clear: roughness
WATERS = {
    "pond": dict(about="Sheltered water, almost a mirror", rms=0.0035, lo=0.25, hi=2.0, ripple=0.22, body=(0.018, 0.026, 0.018)),
    "lake": dict(about="Light breeze on a lake", rms=0.014, lo=0.28, hi=3.6, ripple=0.55, body=(0.014, 0.030, 0.032)),
    "river": dict(about="Silt-brown river as in the Mekong delta", rms=0.023, lo=0.28, hi=4.6, ripple=1.0, body=(0.124, 0.099, 0.058)),
    "sea": dict(about="Open water with a swell", rms=0.13, lo=0.4, hi=30.0, ripple=1.0, body=(0.008, 0.034, 0.044)),
}


class Waves:
    """Deterministic waves in metres and seconds."""

    def __init__(self, seed=4, wind=(0.45, -0.89), n=84, rms=0.023, lo=0.28, hi=4.6, spread=0.75):
        r = np.random.default_rng(seed)
        L = np.exp(r.uniform(np.log(lo), np.log(hi), n))
        a = np.arctan2(wind[1], wind[0]) + r.normal(0, spread, n)
        self.k = 2 * np.pi / L[:, None] * np.stack([np.cos(a), np.sin(a)], 1)
        self.w = np.sqrt(G * 2 * np.pi / L)
        mid = np.sqrt(lo * hi) * 1.1
        A = L**1.05 * np.exp(-(((np.log(L / mid)) / 1.05) ** 2)) * r.uniform(0.5, 1.3, n)
        self.a = A * rms * np.sqrt(2) / np.sqrt((A**2).sum())
        self.p = r.uniform(0, 6.283, n)
        self.L = L
        self.wakes = []

    def wake(self, p, d, speed, amp=0.06, width=0.6):
        """A boat that is at p at second 0 and moves along d."""
        self.wakes.append((np.asarray(p, float), norm(np.asarray(d, float)), speed, amp, width))
        return self

    def height(self, x, y, t, lmin=0.0, chop=False):
        """Surface height; waves shorter than lmin (may be an array) are left out. chop: also the sideways shift that sharpens crests."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        z = np.zeros(x.shape)
        dx, dy = np.zeros(x.shape), np.zeros(x.shape)
        gust = 0.62 + 0.55 * fbm(np.stack([x / 16.0 - 0.10 * t, y / 24.0 + 0.12 * t, 0 * x + 0.04 * t], -1), 2)
        for k, w, a, p, L in zip(self.k, self.w, self.a, self.p, self.L):
            f = a * gust * smooth(0.7, 1.6, L / np.maximum(lmin, 1e-3)) if np.ndim(lmin) or lmin else a * gust
            ph = k[0] * x + k[1] * y - w * t + p
            z += f * np.cos(ph)
            if chop:
                q = f * np.sin(ph) * 0.8 / np.linalg.norm(k)
                dx -= q * k[0]
                dy -= q * k[1]
        for P, d, v, A, wd in self.wakes:
            q = P + d * v * t
            rx, ry = x - q[0], y - q[1]
            b = -(rx * d[0] + ry * d[1])
            c = np.abs(-rx * d[1] + ry * d[0])
            lam = 2 * np.pi * v * v / G
            on = smooth(-0.3, 1.2, b)
            back = np.maximum(b, 0)
            env = np.exp(-(((c - b * 0.354) / (0.35 + 0.10 * back**0.75)) ** 2)) * on / np.sqrt(1 + back / 3.5)
            z += A * env * np.cos(2 * np.pi * (b * 0.58 + c * 0.82) / max(0.35, lam * 0.55))
            z += (
                A
                * 0.40
                * np.exp(-((c / (wd * 0.7 + 0.10 * back)) ** 2))
                * on
                * np.exp(-back / 9)
                * (np.cos(2 * np.pi * b / max(0.4, lam)) + 0.5 * fbm(np.stack([x * 3, y * 3, 0 * x + t * 2], -1), 3))
            )
        return (z, dx, dy) if chop else z

    def ride(self, x, y, yaw, length, width, t, seed=0, own=1.0):
        """How something afloat moves: lift (m), pitch and roll (rad, bow up and port side up). The average of the waves under it plus a
        slow roll of its own. yaw: heading in radians from +x."""
        c, s = np.cos(yaw), np.sin(yaw)
        U, V = np.meshgrid(np.linspace(-0.42, 0.42, 7) * length, np.linspace(-0.42, 0.42, 3) * width, indexing="ij")
        z = self.height(x + c * U - s * V, y + s * U + c * V, t, lmin=width * 0.6)
        w = 2 * np.pi / 3.1
        return (
            0.8 * z.mean() + own * 0.010 * np.sin(w * 0.83 * t + seed),
            0.8 * float((z * U).sum() / (U**2).sum()) + own * 0.006 * np.sin(w * 0.7 * t + 2.1 * seed),
            0.8 * float((z * V).sum() / (V**2).sum()) + own * 0.014 * np.sin(w * t + 1.3 * seed),
        )


def surface(waves, cam, fwd, vfov, aspect, t, level=0.0, far=900.0, nx=560, ny=800):
    """Displaced mesh laid out along the view: rows at even steps in the picture. Returns vertices and quads."""
    cam, f = np.asarray(cam, float), norm(np.asarray(fwd, float))
    up = max(cam[2] - level, 0.05)
    yaw = np.arctan2(f[1], f[0])
    pitch = np.arcsin(f[2])
    hv = np.radians(vfov) / 2
    far = max(far, up * 260)
    down = np.linspace(min(max(0.004, hv - pitch + 0.06), 1.45), up / far, ny)
    r = np.maximum.accumulate(up / np.tan(np.maximum(down, up / far)))
    r[0] = min(r[0], 1.5)
    half = np.arctan(np.tan(hv) * aspect) * 1.22 + 0.05
    th = np.linspace(-half, half, nx)
    R, T = np.meshgrid(r, th, indexing="ij")
    X, Y = cam[0] + R / np.cos(T) * np.cos(yaw - T), cam[1] + R / np.cos(T) * np.sin(yaw - T)
    step = np.maximum(np.gradient(r)[:, None], R * (th[1] - th[0]))
    z, dx, dy = waves.height(X, Y, t, lmin=step * 2.5, chop=True)
    fade = 1 / (1 + (R / 160.0) ** 2)
    return np.stack([X + dx * fade, Y + dy * fade, level + z * fade], -1).reshape(-1, 3), grid_quads(ny, nx, wrap_b=False)[:, ::-1]


def material(kind):
    """Opaque body under a clear reflecting surface. The node "clock" holds the time; the layer "water" marks these pixels, wave_x and wave_y hold the surface normal."""
    w = WATERS[kind]
    body = w["body"]
    c4 = lambda k: tuple(k * np.array(body)) + (1,)

    def f(n):
        ck = n.new("ShaderNodeValue")
        ck.name = "clock"
        t = ck.outputs[0]
        s = n.sep(n.geo("Position"))
        q = n.comb(n.add(s[0], n.mul(t, 0.10)), n.add(s[1], n.mul(t, 0.16)), 0.0)
        c = n.mix(n.mr(n.noise(q, 0.06, 4, 0.55), 0.3, 0.7), c4(0.82), c4(1.22))
        dist = n.new("ShaderNodeCameraData").outputs["View Distance"]
        gust = n.mr(n.noise(q, 0.045, 3, 0.5, w=n.mul(t, 0.05)), 0.34, 0.66, 0.30, 1.0)
        r1 = n.noise(n.v("MULTIPLY", q, (0.60, 1.9, 1.0)), 5.0, 3, 0.55, w=n.mul(t, 1.1))
        r2 = n.noise(n.v("MULTIPLY", q, (0.85, 1.5, 1.0)), 15.0, 2, 0.5, w=n.mul(t, 2.3))
        h = n.mul(n.add(n.mul(r1, 0.75), n.mul(r2, 0.22)), n.mul(gust, n.mul(n.mr(dist, 6.0, 90.0, 1.0, 0.10), w["ripple"])))
        nb = n.bump(h, 1.0, 0.030)
        q2 = n.sep(nb)
        n.out(
            n.principled(Base_Color=c, Roughness=n.mr(dist, 10.0, 160.0, 0.03, 0.16), IOR=1.333, Specular_IOR_Level=0.5, Normal=nb),
            aovs=dict(water=1.0, wave_x=q2[0], wave_y=q2[1]),
        )

    return bl.material("water_" + kind, f)
