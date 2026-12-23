"""Loose matter: embers, ash, straw, leaves, clods, chaff. Every cloud is integrated from its forces (gravity, drag towards a turbulent wind, bounce on the ground) with a fixed seed, then drawn as motion-blurred streaks."""
import functools, os, sys
import cv2
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from assets import world as w

G, S = 9.81, w.S


def turb(seed, L=6.0, n=7):
    """Smooth divergence-free wind noise of unit strength: sum of rotating plane waves, position (n, 3) and time -> (n, 3)."""
    r = np.random.default_rng(seed); k = r.normal(size=(n, 3)); k /= np.linalg.norm(k, axis=1, keepdims=True); s = L * r.uniform(.35, 1.6, n); a = np.cross(k, r.normal(size=(n, 3))); a /= np.linalg.norm(a, axis=1, keepdims=True); b = np.cross(k, a); ph = r.uniform(0, 6.283, n); k = k * (6.283 / s)[:, None]; om = r.uniform(.6, 1.6, n) * 6.283 * 1.3 / s ** .5; amp = (s / L) ** .4 / np.sqrt(n) * 1.4
    def f(x, t): q = x @ k.T + ph - om * t; return (np.cos(q) * amp) @ a + (np.sin(q) * amp) @ b
    return f


class Cloud:
    """One kind of particle over a whole shot: x, v (frames, n, 3), age (frames, n; negative = not born, beyond life = gone) and constant per-particle data."""

    def __init__(self, x, v, age, life, **data): self.x, self.v, self.age, self.life = x, v, age, life; self.__dict__.update(data)

    def alive(self, f): return (self.age[f] >= 0) & (self.age[f] < self.life)


def run(frames, born, x0, v0, life, wind, drag=2.0, grav=1.0, ground=None, bounce=.25, slide=6.0, pull=None, dt=1 / 60, fps=30, pre=0.0, **data):
    """Integrate a cloud. wind(x, t) -> air velocity; drag 1/s (scalar or per particle), grav: weight minus buoyancy in g; ground(x, y) -> height or None; pull(x, v, t) -> extra acceleration. born may be negative (before the shot) down to -pre seconds."""
    n = len(born); x, v = np.array(x0, float), np.array(v0, float); X = np.zeros((frames, n, 3), np.float32); V = np.zeros_like(X); A = np.zeros((frames, n), np.float32); drag = np.broadcast_to(np.asarray(drag, float), n)[:, None]; grav = np.broadcast_to(np.asarray(grav, float), n); sub = int(round(1 / fps / dt)); rest = np.zeros(n, bool)
    for i in range(-int(round(pre / dt)), frames * sub):
        t = i * dt
        if i >= 0 and i % sub == 0: f = i // sub; X[f], V[f], A[f] = x, v, t - born
        a = np.flatnonzero((t >= born) & (t < born + life) & ~rest)
        if not len(a): continue
        u = wind(x[a], t); d = drag[a]; e = np.exp(-d * dt); vt = u - np.array([0, 0, 1.]) * (grav[a] * G)[:, None] / np.maximum(d, 1e-3); q = vt + (v[a] - vt) * e; q = np.where(d > 1e-3, q, v[a] - np.array([0, 0, G * dt]) * grav[a][:, None])
        if pull is not None: q = q + pull(x[a], q, t) * dt
        p = x[a] + .5 * (v[a] + q) * dt
        if ground is not None:
            g = ground(p[:, 0], p[:, 1]); hit = p[:, 2] < g
            if hit.any(): p[hit, 2] = g[hit]; q[hit, 2] = np.abs(q[hit, 2]) * bounce; q[hit, :2] *= np.exp(-slide * dt * 3); slow = hit & (np.abs(q[:, 2]) < .35) & (np.hypot(q[:, 0], q[:, 1]) < .25); rest[a[slow]] = True; q[slow] = 0
        x[a], v[a] = p, q
    return Cloud(X, V, A, np.broadcast_to(np.asarray(life, float), n).astype(np.float32), **data)


@functools.lru_cache(None)
def ground_fn(x0=-60., x1=60., y0=-10., y1=240., d=.5):
    """Fast bilinear terrain height."""
    from scipy.ndimage import map_coordinates
    X, Y = np.meshgrid(np.arange(x0, x1, d), np.arange(y0, y1, d)); Z = w.height(X, Y); return lambda x, y: map_coordinates(Z, [(np.asarray(y) - y0) / d, (np.asarray(x) - x0) / d], order=1, mode="nearest")


# ---------------------------------------------------------------- drawing
SPLAT = np.dtype([(k, "f4") for k in ("x0", "y0", "x1", "y1", "r0", "r1", "z")] + [("col", "f4", 3), ("a", "f4"), ("soft", "f4")])


def draw(F, x, v, r, col, a=1.0, soft=0.0, half=None, shutter=.5, near=.12, rmin=.55, dof=True, fade=1.5, haze=True, most=None):
    """Draw particles into Frame F: x, v (n, 3) world, r radius in metres, col (n, 3) radiance, a opacity, soft 0 disc .. 1 glow, half (n, 3) half length vector for straws. Small ones keep their energy as faint points, defocused ones spread it. With F.late (a list) they are kept for the end and streak along their path relative to the shaking camera; blurring a finished streak a second time would turn it into a slanted square. most: particles whose radius on the screen comes near this share of the picture height fade out."""
    if not len(x): return
    n = len(x); r = np.broadcast_to(np.asarray(r, float), n); a = np.broadcast_to(np.asarray(a, float), n); col = np.broadcast_to(np.asarray(col, float), (n, 3)); d = v * (.5 * shutter / 30); p0, p1 = x - d, x + d
    if half is not None: s = np.sign((half * d).sum(1, keepdims=True)); s[s == 0] = 1; p0, p1 = p0 - half * s, p1 + half * s
    R, c = F.R, F.cam; q0, q1 = (p0 - F.pos) @ R.T, (p1 - F.pos) @ R.T; ok = (q0[:, 2] > near) & (q1[:, 2] > near)
    if not ok.any(): return
    q0, q1, r, a, col = q0[ok], q1[ok], r[ok], a[ok], col[ok]; z = .5 * (q0[:, 2] + q1[:, 2]); px = lambda q: (c.cx + c.fpx * q[:, 0] / q[:, 2], c.cy - c.fpx * q[:, 1] / q[:, 2]); X0, Y0 = px(q0); X1, Y1 = px(q1)
    if F.late is not None: dx, dy, roll = F.sweep(); mx, my = dx - roll * (.5 * (Y0 + Y1) - F.H * .5), dy + roll * (.5 * (X0 + X1) - F.W * .5); X0, X1, Y0, Y1 = X0 + .5 * mx, X1 - .5 * mx, Y0 + .5 * my, Y1 - .5 * my
    m = (np.maximum(X0, X1) > -80) & (np.minimum(X0, X1) < F.W + 80) & (np.maximum(Y0, Y1) > -80) & (np.minimum(Y0, Y1) < F.H + 80)
    if not m.any(): return
    X0, Y0, X1, Y1, z, r, a, col = X0[m], Y0[m], X1[m], Y1[m], z[m], r[m], a[m], col[m]; rp = r * c.fpx / z; L = np.hypot(X1 - X0, Y1 - Y0); co = F.look["coc"] * abs(z - F.look["focus"]) / (z * F.look["focus"]) * c.fpx * .5 if dof else 0 * z; R_ = np.sqrt(np.maximum(rp, rmin * max(F.S, .5)) ** 2 + co ** 2)
    if half is None: e = np.minimum(1, (rp * (rp * np.pi + 2 * 0)) / (R_ * (np.pi * R_ + 2 * L)) * (1 + 0 * L)) if soft == 0 else np.minimum(1, rp ** 2 / R_ ** 2 * np.pi * R_ / (np.pi * R_ + 2 * L))
    else: e = np.minimum(1, rp / R_ * np.clip(np.linalg.norm(half[ok][m], axis=1) * 2 * c.fpx / z / np.maximum(L, 1e-3), .15, 1))
    e = e * np.clip((z - near) / fade, 0, 1) if fade else e; e = e if most is None else e * np.clip(2.5 * (1 - R_ / (most * F.H)), 0, 1); s = np.zeros(len(z), SPLAT); s["x0"], s["y0"], s["x1"], s["y1"] = X0, Y0, X1, Y1; s["r0"] = s["r1"] = R_; s["z"] = z; k = a * e
    if haze: T = np.exp(-F.look["haze"][2] * z); col = col * T[:, None] + np.array(F.look["haze"][0]) * (1 - T)[:, None] * (soft == 0)
    s["col"] = col * k[:, None]; s["a"] = k * (soft == 0); s["soft"] = np.where(co > 1.5, np.maximum(soft, .6), soft); s = s[np.argsort(-z)]; F.splats(s) if F.late is None else F.late.append(s)


def heat(h):
    """Colour of glowing matter: h 1 = yellow hot, 0 = dull red, already falling off in brightness."""
    h = np.clip(h, 0, 1.2)[:, None]; return np.concatenate([.15 + 1.0 * h, (.03 + .52 * h) * h ** .35, (.004 + .16 * h) * h], 1) * h ** 1.3


def embers(F, C, f, gain=30.0, violet=False, size=1.0):
    """Glowing specks that cool with age and flicker while they tumble."""
    m = C.alive(f)
    if not m.any(): return
    age, life = C.age[f][m], C.life[m]; u = age / life; h = C.hot[m] * (1 - u) ** .7 * (.72 + .28 * np.sin(C.ph[m] + C.fl[m] * age)) * np.minimum(1, age / .06); col = heat(h) * gain
    if violet: col = np.stack([.62 * h ** 1.2 + .5 * h ** 4, .10 * h ** 1.6 + .5 * h ** 4, 1.0 * h ** .9], 1) * gain
    draw(F, C.x[f][m], C.v[f][m], C.r[m] * size, col, soft=.35, fade=.8, haze=False, most=.0055)          # one that nearly touches the lens would be a big glowing stick


def bits(F, C, f, light, alb=None, shine=.25, m=None):
    """Straw, leaves, chaff: thin slats that turn; light (3,) or (n, 3) irradiance over pi; m: only these."""
    m = C.alive(f) if m is None else m
    if not m.any(): return
    age = C.age[f][m]; an = C.ph[m] + C.fl[m] * age; e1, e2 = C.e1[m], C.e2[m]; d = e1 * np.cos(an)[:, None] + e2 * np.sin(an)[:, None]; k = .55 + .45 * abs(np.sin(an * 1.37 + 1)); col = (C.alb[m] if alb is None else np.asarray(alb)) * np.asarray(light) * k[:, None] * (1 + shine * (np.sin(an * 2 + C.ph[m]) > .9)[:, None]); u = np.minimum(1, np.minimum(age / .1, (C.life[m] - age) / .4)); draw(F, C.x[f][m], C.v[f][m], C.r[m], col, a=u, half=d * C.len[m][:, None] / 2)


@functools.lru_cache(None)
def lumps(n=12, k=56):
    """Normal maps with coverage (k, k, 4) of a few irregular lumps of earth; one unit is k / 2.9 pixels."""
    from lib.geo import fbm
    y, x = np.mgrid[0:k, 0:k]; x, y = (x + .5) / k * 2.9 - 1.45, 1.45 - (y + .5) / k * 2.9; out = []
    for i in range(n):
        a = np.arctan2(y, x); q = lambda s, o: fbm(np.stack([x * s + o, y * s - o, 0 * x + 7 * i], -1), 4); rim = .86 + .30 * fbm(np.stack([np.cos(a) * 1.1, np.sin(a) * 1.1, 0 * a + 5 * i], -1), 3) + .10 * np.cos(2 * a + i); d = np.hypot(x, y) / rim; h = np.sqrt(np.clip(1 - d ** 2, 0, 1)) + .34 * q(2.2, 3.) * np.clip(1 - d, 0, 1) ** .5
        gy, gx = np.gradient(h, 2.9 / k); m = np.stack([-gx, gy, np.full_like(h, .8)], -1); m /= np.linalg.norm(m, axis=-1, keepdims=True); out.append(np.concatenate([m, S(1.03, .95, d)[..., None]], -1).astype(np.float32))
    return out


def clods(F, C, f, light):
    """Stones and lumps of earth, lit from above, tumbling while they fly and half sunk where they come to rest. They fade out between 3.2 and 1.6 m from the lens: closer ones would only be large blurred discs."""
    m = C.alive(f)
    if not m.any(): return
    i = np.flatnonzero(m); v, r = C.v[f][m], C.r[m]; turn = 2.4 * i + np.where(np.linalg.norm(v, axis=1) > .05, C.age[f][m] * (6 + i % 7), 0); x, col = C.x[f][m] + np.array([0, 0, .35]) * r[:, None], C.alb[m] * np.asarray(light); _lumps(F, i, x, v, r, col, turn, None, 1.6, 1.6, 1.2, lambda b: draw(F, x[b], v[b], r[b], col[b] * .75, near=1.6, fade=1.6))


def flakes(F, C, f, light):
    """Ash: torn flakes of soot that turn over while they drift."""
    m = C.alive(f)
    if not m.any(): return
    i = np.flatnonzero(m); an = C.ph[m] + C.fl[m] * C.age[f][m]
    def small(b): k = np.zeros(len(m), bool); k[i[b]] = True; bits(F, C, f, light, m=k)
    _lumps(F, i, C.x[f][m], C.v[f][m], .8 * C.r[m] + .45 * C.len[m], C.alb[m] * np.asarray(light), .6 * an + i, .16 + .84 * abs(np.cos(.8 * an + 3 * C.ph[m])), .35, .8, 1.6, small)


def _lumps(F, i, x, v, r, col, turn, flat, near, fade, least, small):
    """Draw the particles i as lumps (flat: their thickness 0..1 when they are flakes); small(mask) draws those below `least` pixels or too fast to show a shape."""
    q = (x - F.pos) @ F.R.T; e = v @ F.R.T * (.25 / 30); z = q[:, 2]; ok = z > near; zz = np.maximum(z, .3); X, Y = F.cam.cx + F.fpx * q[:, 0] / zz, F.cam.cy - F.fpx * q[:, 1] / zz; dx, dy, roll = F.sweep() if F.late is not None else (0, 0, 0)
    sx, sy = 2 * F.fpx * (e[:, 0] - q[:, 0] / zz * e[:, 2]) / zz - dx + roll * (Y - F.H / 2), -2 * F.fpx * (e[:, 1] - q[:, 1] / zz * e[:, 2]) / zz - dy - roll * (X - F.W / 2); L, rp = np.hypot(sx, sy), r * F.fpx / zz; big = ok & (rp > least) & (L < 5 * rp) & (X > -40) & (X < F.W + 40) & (Y > -40) & (Y < F.H + 40)
    if (~big & ok).any(): small(~big & ok)
    if not big.any(): return
    J = np.flatnonzero(big); job = [(int(i[k]), X[k], Y[k], rp[k], z[k], r[k], sx[k], sy[k], float(np.clip((z[k] - near) / fade, 0, 1)), col[k], turn[k], None if flat is None else flat[k]) for k in J[np.argsort(-z[J])]]
    paint = lambda G: [_lump(G, *a) for a in job]
    paint(F) if F.late is None else F.late.append(paint)


def _lump(F, i, X, Y, rp, z, r, sx, sy, a, col, ang, flat):
    N = lumps(); q = N[i % len(N)]; k = q.shape[0]; s = rp * 2.9 / k; t = s * (flat or 1); L = np.hypot(sx, sy); h = int(np.ceil(rp * 1.5 + L / 2 + 2)); x0, y0 = int(np.floor(X)) - h, int(np.floor(Y)) - h; n = 2 * h + 1; X0, Y0, X1, Y1 = max(x0, 0), max(y0, 0), min(x0 + n, F.W), min(y0 + n, F.H)
    if X1 <= X0 or Y1 <= Y0: return
    c, w_ = np.cos(ang), np.sin(ang); M = np.array([[c * s, w_ * t, X - x0 - .5 - (c * s + w_ * t) * (k - 1) / 2], [-w_ * s, c * t, Y - y0 - .5 - (c * t - w_ * s) * (k - 1) / 2]]); p = cv2.warpAffine(q if t > .5 else cv2.GaussianBlur(q, (0, 0), sigmaX=max(.4 / s, .01), sigmaY=max(.4 / t, .01)), M, (n, n), flags=cv2.INTER_LINEAR)
    nx, ny = p[..., 0] * c - p[..., 1] * w_, p[..., 0] * w_ + p[..., 1] * c; lit = .24 + .95 * np.clip(.20 * nx + .88 * ny + .42 * p[..., 2], 0, 1); al = p[..., 3]
    if flat: lit = .35 * lit + .45
    g = np.dstack([lit * al, al, p[..., 2]])
    if L > 1.2: t = int(np.ceil(L)) | 1; K = np.zeros((t + 2, t + 2), np.float32); o = (t + 1) / 2; cv2.line(K, (int(round(o - sx / 2)), int(round(o - sy / 2))), (int(round(o + sx / 2)), int(round(o + sy / 2))), 1.0, 1, cv2.LINE_AA); g = cv2.filter2D(g, -1, K / K.sum())
    g = g[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0]; zb = F.zb[Y0:Y1, X0:X1]; vis = cv2.blur(S(-.2, .2, (zb - z) / r + g[..., 2]).astype(np.float32), (3, 3)) * a
    if F.veil is not None: vis = vis * F.veil[Y0:Y1, X0:X1]
    T = np.exp(-F.look["haze"][2] * z); o = F.fb[Y0:Y1, X0:X1]; al = (g[..., 1] * vis)[..., None]; o[..., :3] = o[..., :3] * (1 - al) + (g[..., 0] * vis)[..., None] * (col * T).astype(np.float32) + al * (np.array(F.look["haze"][0]) * (1 - T)).astype(np.float32)


def axes(rng, n):
    """Two random perpendicular unit vectors per particle."""
    a = rng.normal(size=(n, 3)); a /= np.linalg.norm(a, axis=1, keepdims=True); b = np.cross(a, rng.normal(size=(n, 3))); b /= np.linalg.norm(b, axis=1, keepdims=True); return a, b
