"""Python side of the compositor: plates, barley, wind, cameras, grade. CLI: python comp/comp.py S01 --frames 0,75 --scale .5 [--mp4 out.mp4]"""
import argparse, ctypes as C, functools, glob, json, os, subprocess, sys, time
import numpy as np
from scipy.ndimage import map_coordinates, gaussian_filter
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != HERE]; sys.path.insert(0, os.path.dirname(HERE))
if __name__ == "__main__": sys.modules["comp.comp"] = sys.modules["__main__"]      # one copy of the textures when run as a script
from assets import world as w
from shots import timeline as T

WORK = os.environ.get("DRAGON_WORK", "/home/user/work/dragon"); PL = f"{WORK}/plates"


def core():
    """The C++ compositor, compiled for this machine when its source is newer."""
    here = os.path.dirname(os.path.abspath(__file__)); o = f"{WORK}/core.so"; src = [f"{here}/core.cpp", f"{here}/common.hpp"]
    if not os.path.exists(o) or os.path.getmtime(o) < max(map(os.path.getmtime, src)): t = f"{o}.{os.getpid()}"; subprocess.run(["g++", "-O3", "-march=native", "-ffast-math", "-fopenmp", "-shared", "-fPIC", "-o", t, src[0]], check=True); os.replace(t, o)
    return C.CDLL(o)


L = core(); f3 = C.c_float * 3; fl = C.c_float; vp = C.c_void_p; ci = C.c_int
class Cam(C.Structure): _fields_ = [("p", f3), ("r", f3), ("u", f3), ("f", f3), ("fpx", fl), ("cx", fl), ("cy", fl)]
class Haze(C.Structure): _fields_ = [("col", f3), ("sunc", f3), ("k", fl), ("kz", fl), ("sd", f3), ("g", fl)]
class Grid(C.Structure): _fields_ = [("x0", fl), ("y0", fl), ("dx", fl), ("nx", ci), ("ny", ci), ("nl", ci), ("d", vp)]
class Row(C.Structure): _fields_ = [("y", fl), ("off", fl), ("sc", fl), ("tex", ci), ("seed", C.c_uint32)]
class RowP(C.Structure): _fields_ = [("sun", f3), ("sky", f3), ("fireb", f3), ("firef", f3), ("viol", f3), ("focus", fl), ("coc", fl), ("t", fl), ("emb", f3), ("H", fl), ("nt", ci), ("cut", fl)]
class Post(C.Structure): _fields_ = [("expo", fl), ("bloom", fl), ("bthr", fl), ("vig", fl), ("grain", fl), ("sat", fl), ("contrast", fl), ("lift", f3), ("gain", f3), ("warm", fl), ("ca", fl), ("seed", C.c_uint32), ("sharp", fl)]
SPLAT = np.dtype([(k, "f4") for k in ("x0", "y0", "x1", "y1", "r0", "r1", "z")] + [("col", "f4", 3), ("a", "f4"), ("soft", "f4")])
L.tex_new.restype = vp; L.tex_new.argtypes = [vp, ci, ci, ci]
L.rows.argtypes = [vp, vp, ci, ci, vp, vp, ci, ci, ci, vp, vp, vp, vp, vp, vp, vp, vp]; L.plate.argtypes = [vp, vp, ci, ci, vp, vp, ci, vp, vp, vp, ci, ci, vp, vp, ci, vp, vp, ci, fl, vp]; L.layer.argtypes = [vp, vp, ci, ci, vp, vp, fl]; L.splats.argtypes = [vp, vp, ci, ci, vp, ci]; L.post.argtypes = [vp, ci, ci, vp, vp]; L.warp.argtypes = [vp, vp, ci, ci, vp, ci, ci, vp, ci]
L.air.argtypes = [vp, vp, ci, ci, vp, vp, fl]; L.smear.argtypes = [vp, vp, ci, ci, vp, ci, ci]
ptr = lambda a: a.ctypes.data_as(vp) if a is not None else None
G_H, G_LX, G_LY, G_MASK, G_BURN, G_SUN, G_TR, G_TG, G_TB, G_FB, G_FF, G_VI, G_N = range(13)
SUNI = np.array([16.1, 11.96, 7.5]); BARLEY = np.array([.96, 1.10, 1.13]); SKYI = dict(fair=np.array([.40, .53, .68]), storm=np.array([.22, .26, .32]))

# per-shot look: haze colour / forward sun lobe / extinction, focus (m), lens blur strength, exposure, grade
LOOK = dict(S01=dict(haze=((.44, .58, .80), (.50, .36, .20), .00042), focus=14.0, coc=.0045, expo=.46, bloom=.10, sat=1.10, contrast=.10, gain=(1.03, 1.0, .95)), S02=dict(haze=((.44, .58, .80), (.50, .36, .20), .00042), focus=8.5, coc=.0055, expo=.46, bloom=.10, sat=1.10, contrast=.10, gain=(1.03, 1.0, .95)), S03=dict(haze=((.44, .58, .80), (.46, .34, .20), .00050), focus=16.0, coc=.0030, expo=.44, bloom=.09, sat=1.08, contrast=.10, gain=(1.03, 1.0, .96)),
            S04=dict(haze=((.40, .46, .52), (.4, .28, .15), .0011), focus=12.0, coc=.0045, expo=.50, bloom=.10, sat=1.0, contrast=.12, gain=(1.0, 1.0, 1.0)), S05=dict(haze=((.055, .080, .120), (.08, .06, .04), .0010), focus=60.0, coc=.0035, expo=.74, bloom=.14, sat=1.02, contrast=.14, gain=(1.0, .99, 1.02)), S06=dict(haze=((.055, .080, .120), (.08, .06, .04), .0010), focus=16.0, coc=.0045, expo=.85, bloom=.14, sat=1.02, contrast=.14, gain=(1.0, .99, 1.02)),
            S07=dict(haze=((.060, .080, .115), (.10, .065, .035), .0014), focus=35.0, coc=.0040, expo=.80, bloom=.18, sat=1.05, contrast=.14, gain=(1.03, .99, .97)), S08=dict(haze=((.195, .135, .10), (.2, .1, .05), .0050), focus=14.0, coc=.0030, expo=.85, bloom=.20, sat=1.05, contrast=.14, gain=(1.04, .99, .96)), S09=dict(haze=((.165, .108, .074), (.15, .1, .05), .0050), focus=11.0, coc=.0045, expo=.95, bloom=.20, sat=1.05, contrast=.15, gain=(1.03, .98, .98)), S10=dict(haze=((.165, .108, .074), (.15, .1, .05), .0050), focus=9.0, coc=.0070, expo=.90, bloom=.22, sat=1.05, contrast=.15, gain=(1.03, .98, .98)))
OPEN = .33          # exposure of the camera's own movement in frames: a 120 degree shutter, so that every frame stays readable
FOLLOW = ("S06", "S10")          # the camera swings after the dragon: its layer is rendered with the movement relative to the lens and is not blurred by the camera again
PLATE_OF = dict(S01="P1", S02="P2", S03="P3", S04="P4", S05="P4", S07="P7", S08="P8", S09="P9", S10="P10"); SKYKIND = dict(S01="fair", S02="fair", S03="fair", S04="fair", S05="storm", S06="storm", S07="storm", S08="storm", S09="storm", S10="storm")



def look_at(shot, t):
    """Look of a shot at local time t: only S04 changes, from the clear morning to the storm."""
    k = dict(LOOK[shot])
    if shot == "S04": u = float(T.ease((t - .9) / 1.8)); q = lambda a, b: tuple(np.asarray(a) + (np.asarray(b) - np.asarray(a)) * u); k.update(haze=(q((.25, .35, .52), (.055, .080, .120)), q((.50, .36, .20), (.08, .06, .04)), .00034 + .00066 * u), expo=.45 + .20 * u, sat=1.09 - .07 * u, gain=q((1.03, 1.0, .95), (1.0, .99, 1.02)))
    return k


def light(shot, t):
    """Sun and sky gains at local time t."""
    K = T.LIGHT[shot]
    if shot == "S04": u = float(T.ease((t - .9) / 1.8)); return 1.0, 1.0 - .45 * u
    return K["ksun"], K["ksky"]


def front(t):
    """S04: cloud shadow that rolls from the village to the camera. Raster of sun visibility."""
    y = GY0 + GDX * np.arange(GNY); f = 170 - 115 * (t - .95); return np.repeat((1 - .72 * w.S(f - 32, f + 32, y))[:, None], GNX, 1).astype(np.float32)


# ---------------------------------------------------------------- camera
def band(t, seed, fs, amp):
    """Smooth seeded noise: a few incommensurate sines per axis."""
    r = np.random.default_rng(seed); f = r.uniform(fs[0], fs[1], 5); p = r.uniform(0, 6.283, 5); return amp * float(np.sum(np.sin(6.283 * f * t + p) * r.uniform(.5, 1, 5)) / 2.2)


def shake(shot, t):
    """Hand-held sway plus impacts: (yaw, pitch, roll) in radians and an offset in metres."""
    hand = dict(S01=.10, S02=.30, S03=.35, S04=.40, S05=.55, S06=.8, S07=.9, S08=1.5, S09=.9, S10=.6)[shot]; k = int(shot[1:]) * 100; d = np.radians(.42) * hand; y, p, r = band(t, k + 1, (.25, 1.1), d) + band(t, k + 4, (1.6, 3.2), d * .22), band(t, k + 2, (.25, 1.2), d) + band(t, k + 5, (1.6, 3.4), d * .25), band(t, k + 3, (.2, .8), d * .7); o = np.array([band(t, k + 6, (.2, .8), .018 * hand), 0, band(t, k + 7, (.3, 1.2), .014 * hand)])
    g = t + T.SHOTS[shot][0]
    for t0, a, dec in ((15.35, .16, 1.4), (22.55, 3.2, 1.5), (25.9, .8, 2.6), (27.1, .9, 2.6), (28.3, 1.3, 2.4), (29.4, 2.2, 2.0), (33.0, 1.4, 2.4), (35.8, 4.2, 3.2), (36.5, 5.0, 3.0), (39.8, 4.6, 3.0), (42.6, 2.6, .9)):
        s = g - t0
        if 0 <= s < 2.5: e = a * min(1, s / .04) * np.exp(-dec * s); y += np.radians(.55) * e * np.sin(6.283 * 7.3 * s + 1); p += np.radians(.70) * e * np.sin(6.283 * 8.9 * s); r += np.radians(.45) * e * np.sin(6.283 * 6.1 * s + 2)
    return y, p, r, o


def camera(shot, t, S=1.0, handheld=True):
    """ctypes Cam (with shake), plus position, rotation rows and focal length in pixels."""
    pos, tg, vf = T.camera(shot, t); y, p, r, o = shake(shot, t) if handheld else (0, 0, 0, np.zeros(3)); pos = pos + o; R = T.cam_matrix(pos, np.asarray(tg) + o, r); fw = R[2] + R[0] * np.tan(y) + R[1] * np.tan(p); R = T.cam_matrix(pos, pos + fw * 10, r); f = T.fpx(vf) * S; W, H = int(T.W * S), int(T.H * S); return Cam(f3(*pos), f3(*R[0]), f3(*R[1]), f3(*R[2]), f, W / 2, H / 2), pos, R, f


# ---------------------------------------------------------------- barley
@functools.lru_cache(None)
def strips(kind, n):
    """Upload barley strips as mip-mapped 8-channel textures."""
    out = []
    for i in range(n):
        z = np.load(f"{WORK}/barley/{kind}_{i}.npz"); a = z["a"]; A = np.zeros((*a.shape, 8), np.float16); A[..., 0] = a; g = ("sun", "sky") if kind == "day" else ("back", "front"); A[..., 1:4] = z[g[0]]; A[..., 4:7] = z[g[1]]
        if kind == "burnt": A[..., 7] = z["sky"].mean(-1)
        A = np.ascontiguousarray(A); out.append(L.tex_new(ptr(A), A.shape[1], A.shape[0], 10))
    return (vp * n)(*out)


GX0, GY0, GDX, GNX, GNY = -70.0, -6.0, .25, 561, 525


def grid_xy(): return np.meshgrid(GX0 + GDX * np.arange(GNX), GY0 + GDX * np.arange(GNY))


@functools.lru_cache(None)
def static_grid():
    """Height, field mask and tint rasters shared by all field shots."""
    from lib.geo import fbm
    p = f"{WORK}/cache/grid2_{GNX}_{GNY}.npy"; X, Y = grid_xy()
    if os.path.exists(p) and os.path.getmtime(p) > os.path.getmtime(w.__file__): return np.load(p)
    G = np.zeros((G_N, GNY, GNX), np.float32); G[G_H] = w.height(X, Y); d = w.lane_dist(X, Y); n = lambda s, o: fbm(np.stack([X / s + o, Y / s - o, 0 * X + o], -1), 4); x0, x1, y0, y1 = T.PATCH; a = d + .5 * n(1.7, 3.) + .3 * n(.8, 9.) - 2.45; b = np.maximum(np.maximum(x0 - X, X - x1), np.maximum(y0 - Y, Y - y1)) + .5 * n(1.1, 5.); k = np.clip(.5 + (b - a) / 2.6, 0, 1)      # metres into the standing crop from the lane and from the mown patch; their corner is rounded
    m = w.S(-.2, .8, b * (1 - k) + a * k - 1.3 * k * (1 - k)) * w.S(125.2, 123.8, Y); G[G_MASK] = m; G[G_SUN] = 1
    a, b, c = n(19., 1.3), n(6.5, 8.1), n(45., 4.4); k = 1 + .30 * a + .22 * b; G[G_TR], G[G_TG], G[G_TB] = k * (1.0 + .10 * c), k * (1.0 + .02 * c), k * (1 - .22 * c - .08 * b); np.save(p, G); return G


@functools.lru_cache(None)
def noise2(seed, L0, L1, n=512):
    """Periodic band-limited gust pattern, unit variance, 0.5 m cells."""
    r = np.random.default_rng(seed); k = np.hypot(np.fft.fftfreq(n)[:, None], np.fft.fftfreq(n)[None] * 1.7) / .5; a = np.fft.ifft2(np.fft.fft2(r.normal(size=(n, n))) * np.exp(-(k * L0) ** 2) * (1 - np.exp(-(k * L1) ** 2))).real; return (a / a.std()).astype(np.float32)


def downwash(shot, t):
    """List of ground jets (x, y, outflow speed, radius) under the dragon at local time t."""
    lag = .6 if shot == "S06" else 1.0; d = T.dragon_path(shot, max(0, t - lag * .5)) if shot in ("S04", "S06", "S07") else None
    if d is None: return []
    p, _ = d; h = max(6., p[2] - T.gz(np.clip(p[0], -60, 60), np.clip(p[1], 0, 200))); beat = .55 + .45 * np.sin(2 * np.pi * t / .85); return [(p[0], p[1] + 6, 24 * (15 / h) ** .8 * beat, 6 + .75 * h)]


@functools.lru_cache(4)
def wind(shot, frames):
    """Lean of the barley (rad, x and y) for every frame: each 0.5 m cell is a damped oscillator driven by gusts and downwash."""
    p = f"{WORK}/cache/wind_{shot}_{frames}.npy"
    if os.path.exists(p) and os.path.getmtime(p) > max(os.path.getmtime(__file__), os.path.getmtime(T.__file__)): return np.load(p, mmap_mode="r")
    x = GX0 + .5 * np.arange((GNX + 1) // 2); y = GY0 + .5 * np.arange((GNY + 1) // 2); X, Y = np.meshgrid(x, y); U = np.array(T.WIND[shot], float); sp = np.hypot(*U); th = np.zeros((2, *X.shape), np.float32); om = np.zeros_like(th); rng = np.random.default_rng(5); w0 = 2 * np.pi * (1.15 + .10 * noise2(9, 1.0, 3.)[:X.shape[0], :X.shape[1]]); ph = 6.28 * noise2(10, .5, 2.)[:X.shape[0], :X.shape[1]]; dt = 1 / 60; out = np.zeros((frames, 2, *X.shape), np.float16); n0 = int(7 / dt); ang = np.arctan2(U[1], U[0]); ca, sa = np.cos(ang), np.sin(ang)
    storm = shot not in ("S01", "S02", "S03"); amp = 1.0 if not storm else .8
    for i in range(-n0, frames * 2):
        t = i * dt; a = (X * ca + Y * sa); b = (-X * sa + Y * ca); s = lambda N, c, sx=1., sy=1.: map_coordinates(N, [((b * sy) / .5) % 512, (((a - c * t) * sx) / .5) % 512], order=1, mode="wrap"); g = .55 * s(noise2(1, 2.6, 9.), sp * .75) + .55 * s(noise2(2, 7.0, 26.), sp * .95) + .22 * s(noise2(3, 1.1, 4.), sp * .6); k = np.maximum(0, 1 + amp * .75 * g); gust = 1 if shot != "S04" else 1 + .9 * T.ease((t - .3) / 1.6); u = np.stack([U[0] * k * gust, U[1] * k * gust + .25 * sp * s(noise2(4, 3.0, 12.), sp * .7)])
        for cx, cy, v, R in (downwash(shot, t) if t > -1 else []): dx, dy = X - cx, Y - cy; r = np.hypot(dx, dy) + 1e-3; q = r / R; f = v * q * np.exp(.5 * (1 - q * q)) * (q < 1) + v * (q >= 1) / q ** 1.1; f = f * (1 + .30 * g); u = u + np.stack([dx / r * f, dy / r * f])
        m = np.hypot(u[0], u[1]); e = 1.22 * np.tanh(.0165 * m ** 1.55 / 1.22) / (m + 1e-4); q = u * e; fl_ = .035 * np.minimum(m / 6, 2.2) * np.sin(2 * np.pi * 2.7 * t + ph); q = q + np.stack([fl_, .6 * fl_]); acc = w0 ** 2 * (q - th) - 2 * (.22 + .02 * m) * w0 * om; om += acc * dt; th += om * dt
        if i >= 0 and i % 2 == 0: out[i // 2] = th
    np.save(p, out); return out


def field(shot, f, frames):
    """All rasters for one frame. Returns (array, Grid)."""
    G = static_grid().copy(); lean = np.asarray(wind(shot, frames)[f], np.float32); X, Y = np.arange(GNX) / 2, np.arange(GNY) / 2
    for k, l in ((0, G_LX), (1, G_LY)): import cv2; G[l] = cv2.resize(lean[k], (GNX, GNY), interpolation=cv2.INTER_CUBIC)
    return G


def as_grid(G): return Grid(GX0, GY0, GDX, GNX, GNY, len(G), ptr(G))


@functools.lru_cache(None)
def row_set(y0, y1=124.0, first=.3, near=14.0, growth=.030, seed=3, nt=6):
    """Barley rows fixed in the world, far to near. Dense near y0, then spaced with distance."""
    ys = []; y = y0; r = np.random.default_rng(seed)
    while y < y1: d = y - y0; ys.append(y); y += first * r.uniform(.88, 1.12) * max(1.0, d / near)
    n = len(ys); A = (Row * n)()
    for i, v in enumerate(ys[::-1]): A[i] = Row(v, r.uniform(0, 2640), r.uniform(.94, 1.06), int(r.integers(0, nt)), int(r.integers(1, 2 ** 31)))
    return A, n


# ---------------------------------------------------------------- plates
@functools.lru_cache(4)
def load_plate(name, half=False):
    """Images per light group, depth (smooth, pixel by pixel), camera (ctypes) and camera (dict) of a plate; half: averaged to half size for small previews."""
    m = json.load(open(f"{PL}/{name}.json")); c = dict(m["cam"]); G = {g: np.load(f"{PL}/{name}_{g}.npy") for g in m["groups"]}; z = np.load(f"{PL}/{name}_z.npy") if os.path.exists(f"{PL}/{name}_z.npy") else None; R = c["R"]
    if z is not None: from scipy.ndimage import maximum_filter, minimum_filter; q = (G[m["groups"][0]][..., 3] > .003) & (z > 9e4); near = minimum_filter(z, 5); z = np.where(q, near, z).astype(np.float32); q &= z > 9e4; z[q] = minimum_filter(z, 9)[q]      # partly covered edge pixels take the depth of the object, not of the sky
    if half:
        import cv2; h, w_ = (v // 2 for v in next(iter(G.values())).shape[:2]); G = {k: np.ascontiguousarray(cv2.resize(v[:2 * h, :2 * w_].astype(np.float32), (w_, h), interpolation=cv2.INTER_AREA).astype(np.float16)) for k, v in G.items()}; z = None if z is None else np.ascontiguousarray(z[:2 * h, :2 * w_].reshape(h, 2, w_, 2).min((1, 3))); c.update({k: c[k] / 2 for k in ("f", "cx", "cy")}, w=w_, h=h)
    if z is not None: s = maximum_filter(minimum_filter(z, 5), 5); o = minimum_filter(maximum_filter(s, 3), 3); z = np.stack([minimum_filter(np.where(o < 9e4, o, s), 3), z]).astype(np.float32)      # first layer: tufts, sheaves and foliage as one surface with its blended outline; depth that jumps from pixel to pixel would break them up into dots
    return G, z, Cam(f3(*c["p"]), f3(*R[0]), f3(*R[1]), f3(*R[2]), c["f"], c["cx"], c["cy"]), c


@functools.lru_cache(None)
def plate_focal(name): return json.load(open(f"{PL}/{name}.json"))["cam"]["f"]


def smear(img, v):
    """Motion blur of a premultiplied layer (H, W, 4) along movements v (h, w, 2) in pixels during the exposure."""
    img = np.ascontiguousarray(img, np.float32); v = np.ascontiguousarray(v, np.float32); o = np.empty_like(img); L.smear(ptr(img), ptr(o), img.shape[1], img.shape[0], ptr(v), v.shape[1], v.shape[0]); return o


class Frame:
    """Linear HDR frame buffer with depth, and the drawing calls that work on it."""

    def __init__(self, shot, f, S=1.0):
        self.shot, self.f, self.t, self.S = shot, f, f / T.FPS, S; self.late = self._sweep = self.lay = self.own = self.veil = self.zp = None; self.panned = False; self.glowing = None; self.W, self.H = int(T.W * S), int(T.H * S); self.fb = np.zeros((self.H, self.W, 4), np.float32); self.zb = np.full((self.H, self.W), 1e6, np.float32); self.cam, self.pos, self.R, self.fpx = camera(shot, self.t, S); self.look = look_at(shot, self.t); self.ksun, self.ksky = light(shot, self.t); h = self.look["haze"]; self.haze = Haze(f3(*h[0]), f3(*h[1]), h[2], 1 / 900., f3(*w.sun_dir(*T.LIGHT[shot]["sun"])), .55); self.frames = round((T.SHOTS[shot][1] - T.SHOTS[shot][0]) * T.FPS)

    def plate(self, name, gains, over=False, drift=None, shadow=None, haze=True):
        """Draw a plate; gains: group -> rgb; shadow: 2-D raster that dims the sun group; drift: cloud shift (x, y) in metres for skies."""
        G, z, pc, c = load_plate(name, plate_focal(name) > 1.8 * self.fpx); ks = list(gains); imgs = (vp * len(ks))(*[G[k].ctypes.data for k in ks]); g = np.array([np.broadcast_to(gains[k], 3) for k in ks], np.float32); h_, w_ = G[ks[0]].shape[:2]; sg = None; sd = None
        if shadow is not None: sg = Grid(GX0, GY0, GDX, GNX, GNY, 1, ptr(shadow)); sd = f3(*w.sun_dir(-60, 62))
        track = over and self.lay is not None; o3 = self.fb[..., 3].copy() if track else None
        if track: self.fb[..., 3] = 0
        L.plate(ptr(self.fb), ptr(self.zb), self.W, self.H, C.byref(self.cam), imgs, len(ks), ptr(g), None if z is None else ptr(z[0]), None if z is None else ptr(z[1]), w_, h_, C.byref(pc), C.byref(sg) if sg else None, ks.index("sun") if "sun" in ks else -1, C.cast(sd, vp) if sd else None, C.byref(self.haze) if haze and z is not None else None, int(over), 1500.0 if drift else 0.0, C.cast(f3(*drift, 0), vp) if drift else None)
        if track: a = self.fb[..., 3].copy(); self.under(a, self.zb); self.fb[..., 3] = a + o3 * (1 - a)
        if z is not None: self.note()

    def note(self):
        """Remember the depth of the plates without single straws and leaves: with one depth per pixel they would stand as dark dots in front of flames."""
        import cv2
        self.zp = self.zb.copy(); self.zo = cv2.medianBlur(np.minimum(self.zb, 1e5).astype(np.float32), 5 if self.S > .7 else 3)

    def solid(self, z):
        """Depth z for fire and smoke: thin plate details, where nothing has been drawn over them, do not count."""
        return z if self.zp is None else np.where(z == self.zp, self.zo, z)

    def under(self, a, z):
        """Something with coverage a and depth z came in front of the remembered layers."""
        if self.lay is not None: self.lay = self.lay * (1 - a[..., None]); self.back = np.where(a > .5, z, self.back).astype(np.float32)

    def mend(self, z0):
        """Average the outline of thin straws of a plate (depth z0) before barley: the depth test picks one or the other pixel by pixel."""
        import cv2
        m = cv2.medianBlur(z0, 3); n = cv2.boxFilter(((np.abs(z0 - m) > .03 * m + .05) & (np.minimum(z0, m) < 60)).astype(np.float32), -1, (5, 5)); y, x = np.nonzero((n > .05) & (self.zb > .97 * cv2.erode(z0, np.ones((3, 3), np.uint8)))); k = w.S(.05, .25, n[y, x])[:, None].astype(np.float32); b = cv2.GaussianBlur(self.fb, (5, 5), .85); self.fb[y, x] += (b[y, x] - self.fb[y, x]) * k

    def sky_front(self, name, el, soft=16.0, gain=1.0, drift=None):
        """Lay a second sky over the first below a rising front (elevation in degrees, torn edge)."""
        o = self.fb.copy(); self.plate(name, dict(sky=gain), drift=drift); n = self.fb; x, y = np.meshgrid((np.arange(0, self.W, 8) + 4 - self.cam.cx) / self.fpx, (self.cam.cy - np.arange(0, self.H, 8) - 4) / self.fpx); d = x[..., None] * self.R[0] + y[..., None] * self.R[1] + self.R[2]; e = np.degrees(np.arctan2(d[..., 2], np.hypot(d[..., 0], d[..., 1]))); a = np.degrees(np.arctan2(d[..., 0], d[..., 1])); from lib.geo import fbm; import cv2
        q = fbm(np.stack([a / 14 + .06 * self.t, e / 9 - .12 * self.t, 0 * a + 3], -1), 5); m = cv2.resize(w.S(soft * .5, -soft * .5, e - el + 16 * q).astype(np.float32), (self.W, self.H), interpolation=cv2.INTER_CUBIC)[..., None].clip(0, 1); self.fb = np.ascontiguousarray(o * (1 - m) + n * m)

    def sails(self, name, gains, speed=1):
        """Turning windmill sails (one stored angle per frame)."""
        G, _, _, c = load_plate(f"sails_{name}"); i = (self.f * speed) % c["n"]; R = c["R"]; pc = Cam(f3(*c["p"]), f3(*R[0]), f3(*R[1]), f3(*R[2]), c["f"], c["cx"], c["cy"]); a = [G[k][i] for k in ("sun", "sky")]; g = np.array([np.broadcast_to(gains[k], 3) for k in ("sun", "sky")], np.float32); n = c["w"]; z = np.full((n, n), c["dist"], np.float32); L.plate(ptr(self.fb), ptr(self.zb), self.W, self.H, C.byref(self.cam), (vp * 2)(*[q.ctypes.data for q in a]), 2, ptr(g), ptr(z), None, n, n, C.byref(pc), None, 0, None, C.byref(self.haze), 1, 0.0, None)

    def barley(self, G, y0, first=0, last=None, layer=None, layer_y=None, fire=None, burnt=False, ksun=None, ksky=None, focus=None, growth=.030, cut=.12):
        """Draw barley rows [first, last) of the set that starts at world y0; an optional premultiplied layer is sorted between them."""
        A, n = row_set(y0, growth=growth, nt=3 if fire or burnt else 6); ks, kk = self.ksun if ksun is None else ksun, self.ksky if ksky is None else ksky; sk = SKYI[SKYKIND[self.shot]]; P = RowP(f3(*(SUNI * ks * BARLEY)), f3(*(sk * kk * BARLEY)), f3(*(fire or (0, 0, 0))), f3(*(fire or (0, 0, 0))), f3(.55, .1, 1.), focus or self.look["focus"], self.look["coc"], self.t, f3(9., 2.6, .35), .95, 6, cut); g = as_grid(G)
        L.rows(ptr(self.fb), ptr(self.zb), self.W, self.H, C.byref(self.cam), A, n, first, n if last is None else last, C.byref(g), C.byref(self.haze), C.byref(P), strips("day", 6), strips("fire", 3) if fire else None, strips("burnt", 3) if burnt else None, ptr(layer), ptr(layer_y)); return n

    def dragon(self, path, fire=None, maw=.25, violet=1.0, air=None, draw=True, base=1.0, melt=0.0):
        """Dragon layer from render_dragon.py with its flickering light groups; returns the full-frame (rgba, depth). melt: softness (parts of the picture height) of what glows violet; the lattice of a wound that sweeps past the lens would turn into upright bars."""
        if fire is None: fire = .02 + .06 * float(T.ease((self.t - 1.2) / 3.6)) if self.shot == "S07" else .22      # S07: the light from below grows with the burning field, the skin stays brown-red
        from shots import dragon as sd; q = np.load(path); x0, y0, x1, y1 = q["box"]; s = sd.state(self.shot, self.t); g = self.t + T.SHOTS[self.shot][0]; flick = 1 + .16 * np.sin(17.1 * g) * np.sin(6.3 * g + 2) + .10 * np.sin(33.7 * g + 1); gain = dict(base=base, violet=violet * s["glow"], fire=fire * flick, maw=maw * s["maw"] * flick)
        l = np.zeros((self.H, self.W, 4), np.float32); z = np.full((self.H, self.W), 1e6, np.float32); l[y0:y1, x0:x1, 3] = q["a"]; z[y0:y1, x0:x1] = np.where(q["a"] > .02, q["z"], 1e6)
        for k, v in gain.items():
            if k not in q.files or v <= 0: continue
            e = q[k].astype(np.float32) * v
            if k == "violet":
                if melt: import cv2; hot = np.maximum(e - .12, 0); e = e - hot + cv2.GaussianBlur(hot, (0, 0), melt * self.H)
                self.glowing = np.s_[y0:y1, x0:x1], e          # eyes, jaws and wounds: what glows on the body itself
            l[y0:y1, x0:x1, :3] += e
        from scipy.ndimage import minimum_filter; b = (l[..., 3] > .02) & (z > 9e4); z[b] = minimum_filter(z, 7)[b]; air = .6 if air is None else air
        if self.shot == "S05": l *= float(T.ease((self.t - .6) / 1.1))      # it breaks out of the clouds
        L.air(ptr(l), ptr(z), self.W, self.H, C.byref(self.cam), C.byref(self.haze), air)
        if draw and self.shot in FOLLOW and not self.panned: self.own = l.copy(), z.copy(), self.fb.copy()
        if draw: self.layer(l, z, -2.0)
        return l, z

    def layer(self, rgba, z=None, bias=0.0):
        """Draw a layer and remember what it covers (lay, layz) and the depth behind it (back), so that volumes can treat its soft edges properly."""
        if z is not None:
            if self.lay is None: self.back = self.zb.copy(); self.lay = np.zeros_like(rgba); self.layz = np.full_like(self.zb, 1e6)
            m = np.clip((self.zb - z - bias + .1) / .2, 0, 1); m = (m * m * (3 - 2 * m))[..., None]; a = rgba[..., 3:] * m; self.lay = rgba * m + self.lay * (1 - a); self.layz = np.where(a[..., 0] > .02, z, self.layz)
        L.layer(ptr(self.fb), ptr(self.zb), self.W, self.H, ptr(rgba), ptr(z), bias)

    def splats(self, s, ztest=True): s = np.ascontiguousarray(s); L.splats(ptr(self.fb), ptr(self.zb) if ztest else None, self.W, self.H, ptr(s), len(s))

    def sweep(self):
        """Rotation of the camera during the exposure: shift of the picture in pixels (dx, dy) and roll."""
        if self._sweep is None: _, _, R1, _ = camera(self.shot, self.t + OPEN / T.FPS, self.S); q = R1[2]; self._sweep = self.fpx * (q @ self.R[0]) / (q @ self.R[2]), -self.fpx * (q @ self.R[1]) / (q @ self.R[2]), R1[0] @ self.R[1]
        return self._sweep

    def pan(self):
        """Blur what is drawn so far (premultiplied) by the camera's own movement. For a shot in which the camera follows something fast: that is drawn afterwards with its movement relative to the lens, and `panned` tells finish() that the blur is done."""
        self.panned = True; self.fb = self.swept(self.fb)

    def swept(self, img):
        """A premultiplied layer blurred by the camera's own movement."""
        dx, dy, roll = self.sweep()
        if np.hypot(dx, dy) + abs(roll) * self.H * .4 <= .6: return img
        y, x = (np.mgrid[0:16, 0:16] + .5) / 16; return smear(img, np.stack([dx - roll * (y - .5) * self.H, dy + roll * (x - .5) * self.W], -1))

    def shown(self, s):
        """Particles s dimmed by the share of each streak that nothing hides: one half behind stalks is drawn whole but fainter, not as a dotted line."""
        v = np.zeros(len(s), np.float32)
        for k in np.linspace(.04, .96, 9): x, y = s["x0"] + (s["x1"] - s["x0"]) * k, s["y0"] + (s["y1"] - s["y0"]) * k; v += self.zb[np.clip(y.astype(int), 0, self.H - 1), np.clip(x.astype(int), 0, self.W - 1)] > s["z"]
        v /= 9; s["col"] *= v[:, None]; s["a"] *= v; return s[v > 0]

    def settle(self):
        """Decide now what hides the particles that wait to be drawn at the end, before something new takes over the depth."""
        z = self.zb.copy()
        def held(paint):
            def f(G): now, G.zb = G.zb, z; paint(G); G.zb = now
            return f
        self.late = [held(s) if callable(s) else self.shown(s) for s in self.late or ()]

    def finish(self, motion=True, **kw):
        """Shake blur, bloom, grade, tone curve and grain. Returns uint8 RGB."""
        if motion and not self.panned:
            dx, dy, roll = self.sweep(); m = np.hypot(dx, dy) + abs(roll) * self.H * .4
            if m > .9: o = np.empty_like(self.fb); mo = np.array([dx, dy, roll], np.float32); L.warp(ptr(self.fb), ptr(o), self.W, self.H, None, 0, 0, ptr(mo), int(np.clip(m * 1.4 + 3, 3, 48))); self.fb = o
        for s in [q for q in self.late or () if callable(q)]: s(self)
        for s in [q for q in self.late or () if not callable(q)]: self.splats(self.shown(s), ztest=False)      # their streaks already contain the camera's own movement
        k = dict(self.look, **kw); P = Post(k["expo"], k["bloom"], k.get("bthr", 1.0), k.get("vig", .20), k.get("grain", .016), k["sat"], k["contrast"], f3(*k.get("lift", (0, 0, 0))), f3(*k["gain"]), 0, 0, self.f + int(self.shot[1:]) * 1000, k.get("sharp", .35)); out = np.empty((self.H, self.W, 3), np.uint8); L.post(ptr(self.fb), self.W, self.H, C.byref(P), ptr(out)); return out


def encoder(path, S=1.0, crf=15, preset="slow"):
    """ffmpeg pipe for raw RGB frames."""
    W, H = int(T.W * S), int(T.H * S); return subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(T.FPS), "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:v", "libx264", "-crf", str(crf), "-preset", preset, "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-movflags", "+faststart", path], stdin=subprocess.PIPE)


def save_jpg(path, im, q=93): from PIL import Image; Image.fromarray(im).save(path, quality=q)


@functools.lru_cache(1)
def dragon_rig(): from shots import dragon; return dragon.load()[1]


def base(shot, f, S=1.0):
    """Sky, plate, sails and barley of a shot without people, dragon, fire."""
    F = Frame(shot, f, S); ks, kk = F.ksun, F.ksky; sky = 1.0; sh = None
    if shot == "S04":
        from shots import dragon; sky = 1.0 - .22 * float(T.ease((F.t - .9) / 1.8)); sh = front(F.t)
        if F.t < 2.4: sh = sh * dragon.shadow(dragon_rig(), "S04", F.t)
    F.plate(f"sky_{shot}", dict(sky=sky), drift=(9 * F.t, -3 * F.t))
    if shot == "S04" and F.t > .5: F.sky_front("sky_S04b", 4 + 74 * float(T.ease((F.t - .6) / 2.3)), drift=(9 * F.t, -3 * F.t))
    p = PLATE_OF.get(shot); g = dict(sun=ks, sky=kk); F.zb[:] = 1e6
    if shot == "S06": F.barley(field(shot, f, F.frames), 38.10, growth=0, cut=.018); return F      # lying in the barley: only the ears around the lens
    if p in ("P3", "P8"): F.plate(p + "b", g, over=True); F.plate(p + "a", g, over=True); return F
    F.plate(p, g, over=True, shadow=sh)
    if os.path.exists(f"{PL}/sails_{p}.json"): F.sails(p, g)
    G = field(shot, f, F.frames); y0 = {"S01": -1.72, "S02": 42.75, "S04": 41.55, "S05": 41.35, "S07": 21.9}[shot]
    if sh is not None: G[G_SUN] *= sh
    F.barley(G, y0); return F


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("shot"); a.add_argument("--frames", default="0"); a.add_argument("--scale", type=float, default=.5); a.add_argument("--out", default="/home/user/work/tests/comp"); a.add_argument("--mp4"); a = a.parse_args(); os.makedirs(a.out, exist_ok=True)
    fr = [int(v) for v in a.frames.split(",")] if ":" not in a.frames else list(range(*[int(v) for v in a.frames.split(":")])); e = encoder(a.mp4, a.scale, 18, "fast") if a.mp4 else None
    for f in fr:
        t = time.time(); im = base(a.shot, f, a.scale).finish(); print(a.shot, f, round(time.time() - t, 2), "s", flush=True)
        if e: e.stdin.write(im.tobytes())
        else: save_jpg(f"{a.out}/{a.shot}_{f:04d}.jpg", im)
    if e: e.stdin.close(); e.wait()
