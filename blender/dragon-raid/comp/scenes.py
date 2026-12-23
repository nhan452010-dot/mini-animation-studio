"""The finished pictures, shot by shot: sky, plate, barley, villagers, dragon, fire, smoke, dust and loose matter in depth order.
CLI: python comp/scenes.py S09 --frames 0:120:30 [--scale .5] [--people DIR] [--dragon DIR] [--out DIR | --mp4 FILE]   (DIR holds <shot>/<frame:04d>.npz at the same scale)"""
import argparse, functools, hashlib, inspect, os, pickle, sys, time
import numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != HERE]; sys.path.insert(0, os.path.dirname(HERE))
from assets import world as w, dragon as dg
from comp import comp as C, particles as Q
from shots import timeline as T, dragon as sd
from lib.geo import fbm
from sim.vol import Element, Stage

LAYERS = dict(people=os.environ.get("DRAGON_PEOPLE", f"{C.WORK}/people"), dragon=os.environ.get("DRAGON_LAYERS", f"{C.WORK}/dragon"))
S, ease, gz = T.w.S, T.ease, T.gz
el = functools.lru_cache(None)(Element)
FIRE = np.array([1.0, .42, .12]); VIOLET = np.array([.55, .12, 1.0]); STRAW = np.array([.62, .44, .19]); DUST = (.62, .47, .33); SOOTY = (.34, .245, .165)
STORMY = C.SKYI["storm"] / C.SKYI["fair"]


# ---------------------------------------------------------------- placing things
def place(o, s=1.0, yaw=0.0, stretch=(1, 1, 1), mirror=False, slope=(0, 0)):
    """Matrix local -> world: scale, optional mirror in y, turn about the vertical, lean the floor to the slope of the ground, move."""
    c, q = np.cos(yaw), np.sin(yaw); M = np.eye(4); M[:3, :3] = np.array([[c, -q, 0], [q, c, 0], [0, 0, 1]]) @ np.diag(np.array(stretch) * s * [1, -1 if mirror else 1, 1]); M[2, :3] += np.asarray(slope) @ M[:2, :3]; M[:3, 3] = o; return M


def slope(x, y, d=3.5): return (gz(x + d, y) - gz(x - d, y)) / (2 * d), (gz(x, y + d) - gz(x, y - d)) / (2 * d)


def along(o, d, s=1.0, axis="z", up=(0, 0, 1), long=1.0, roll=0.0):
    """Matrix that points the local z (or x) axis along d; the other axes stay as upright as possible."""
    d = np.asarray(d, float); d = d / np.linalg.norm(d); up = np.asarray(up, float); a = np.cross(up, d); a = np.cross([1., .2, 0], d) if np.linalg.norm(a) < .05 else a; a /= np.linalg.norm(a); b = np.cross(d, a); c, q = np.cos(roll), np.sin(roll); a, b = c * a + q * b, c * b - q * a; M = np.eye(4); M[:3, 3] = o
    M[:3, :3] = np.stack([a, b, d * long] if axis == "z" else [d * long, a, b], 1) * s; return M


@functools.lru_cache(4096)
def bones(shot, k):
    """Skeleton of the dragon at time k / 3000 s: spine, wings, mouth position and direction (cheap: no skin is deformed)."""
    from lib.geo import rot
    P = sd.pose(shot, k / 3000)
    if P is None: return None
    rig = dg.Rig(None); sp, _, info = rig.bones(P); W = {}
    for side, nm in ((1, "L"), (-1, "R")): A = sp.frame(np.array([dg.WS[0]]))[1]; W[nm] = dg.wing(P["wing" + nm], side, sp.map((dg.WS * [1, side, 1])[None])[0], A[0])
    c, A = sp.frame(np.array([dg.X1 - .55])); y, p, r = P["head"][1], P["head"][0], P["head"][2]; R = A[0] @ rot((0, 0, 1), y) @ rot((0, 1, 0), -p) @ rot((1, 0, 0), r); h = c[0] + A[0] @ np.array([1.25, 0, .02]); return dict(sp=sp, W=W, head=(R, h), mouth=R @ np.array([3.1, 0, -.55]) + h, dir=R @ np.array([.995, 0, -.10]), pos=np.asarray(P["pos"], float), R=P["R"], feet={q: v[1] for q, v in info.items()})


def skel(shot, t): return bones(shot, int(round(max(t, 0) * 3000)))


def irradiance(P, L, N=None, wrap=.25):
    """Light of point lamps L (k, 7: position, power rgb, radius) at world points P (..., 3)."""
    E = np.zeros(P.shape, np.float32)
    for q in np.asarray(L, np.float32):
        v = q[:3] - P; r2 = (v * v).sum(-1) + 1e-4; k = 1 / (4 * np.pi * (r2 + q[6] ** 2)); k = k * .5 if N is None else k * np.clip(((N * v).sum(-1) / np.sqrt(r2) + wrap) / (1 + wrap), 0, 1); E += k[..., None] * q[3:6]
    return E


# ---------------------------------------------------------------- layers
def world_points(F, z, q=4):
    """World positions (and normals) behind every q-th pixel of a depth map."""
    d = cv2.resize(z, (F.W // q, F.H // q), interpolation=cv2.INTER_NEAREST); h_, w_ = d.shape; x, y = np.meshgrid(((np.arange(w_) + .5) * F.W / w_ - F.cam.cx) / F.fpx, (F.cam.cy - (np.arange(h_) + .5) * F.H / h_) / F.fpx); P = F.pos + (x[..., None] * F.R[0] + y[..., None] * F.R[1] + F.R[2]) * np.minimum(d, 2e3)[..., None]; a, b = np.gradient(P, axis=1), np.gradient(P, axis=0); N = np.cross(b, a); N /= np.linalg.norm(N, axis=-1, keepdims=True) + 1e-9; N = np.where(((F.pos - P) * N).sum(-1, keepdims=True) < 0, -N, N); return P.astype(np.float32), cv2.blur(N, (3, 3)).astype(np.float32), d


def plate(F, name, gains, q=None, lights=None, over=True, esky=1.0, **kw):
    """Plate over the frame; q: villager file whose ground shadows dim sun and sky; lights: lamps that relight a plate without fire groups (its sky light gives the surface colour)."""
    if (q is None or "gsun" not in q.files) and lights is None: return F.plate(name, gains, over=over, **kw)
    fb, zb, lay = F.fb, F.zb, F.lay; part = {}; F.lay = None
    for k in gains: F.fb, F.zb = np.zeros_like(fb), zb.copy(); F.plate(name, {k: gains[k]}, over=True, haze=False, **kw); part[k] = F.fb
    z = F.zb; F.fb = fb; new = z < zb; out = np.zeros_like(fb); up = lambda a: cv2.resize(a.astype(np.float32), (F.W, F.H), interpolation=cv2.INTER_LINEAR)
    for k, v in part.items():
        m = up(q["g" + k]) if q is not None and "g" + k in q.files else 1.0; out[..., :3] += v[..., :3] * m; out[..., 3] = v[..., 3]
    if lights is not None and len(lights): P, N, d = world_points(F, np.where(new, z, 1e6)); E = irradiance(P, lights, N) * (d < 900)[..., None]; out[..., :3] += part["sky"][..., :3] / np.maximum(np.broadcast_to(gains["sky"], 3), 1e-3) / esky * up(E)
    C.L.air(C.ptr(out), C.ptr(z), F.W, F.H, C.C.byref(F.cam), C.C.byref(F.haze), 1.0); F.fb = np.ascontiguousarray(out + fb * (1 - out[..., 3:])); F.zb = np.ascontiguousarray(np.where(out[..., 3] > .5, z, zb).astype(np.float32)); F.lay = lay; F.under(out[..., 3], z); F.note()


def soil(F, rgb=(.050, .034, .018)):
    """Dark earth between the stalks wherever a ray runs into the ground and no plate covers it."""
    x, y = np.meshgrid((np.arange(F.W) + .5 - F.cam.cx) / F.fpx, (F.cam.cy - np.arange(F.H) - .5) / F.fpx); d = x * F.R[0][2] + y * F.R[1][2] + F.R[2][2]; m = (d < -.01) & (F.zb > 1e5); F.fb[m, :3] = np.asarray(rgb, np.float32) * (C.SKYI[C.SKYKIND[F.shot]] * F.ksky); F.zb[m] = np.minimum((F.pos[2] - T.gz(F.pos[0], F.pos[1])) / -d[m], 2e3)
    if F.lay is not None: F.back[m] = F.zb[m]


def fade_top(F, name, bg, zb, part=.08):
    """Dissolve the upper border of a plate that was just drawn into what was there before (bg, zb), for views that look higher than the plate."""
    _, _, pc, c = C.load_plate(name, C.plate_focal(name) > 1.8 * F.fpx); x, y = np.meshgrid((np.arange(F.W) + .5 - F.cam.cx) / F.fpx, (F.cam.cy - np.arange(F.H) - .5) / F.fpx); d = x[..., None] * F.R[0] + y[..., None] * F.R[1] + F.R[2]
    k = S(0, part * c["h"], pc.cy - pc.fpx * (d @ np.array(pc.u[:])) / np.maximum(d @ np.array(pc.f[:]), 1e-3)).astype(np.float32); F.fb = np.ascontiguousarray(bg * (1 - k[..., None]) + F.fb * k[..., None]); F.zb = np.ascontiguousarray(np.where(k > .5, F.zb, zb).astype(np.float32))


def people(F, fire=.5, tint=None):
    """Villagers of this frame: (rgba, depth, file) or (None, None, None)."""
    p = f"{LAYERS['people']}/{F.shot}/{F.f:04d}.npz"
    if not os.path.exists(p):
        if os.path.isdir(os.path.dirname(p)): raise FileNotFoundError(p)          # a shot with villagers must not lose them silently
        return None, None, None
    q = np.load(p); x0, y0 = np.round(q["box"][:2] * F.S).astype(int); a = q["a"].astype(np.float32); h, w_ = a.shape; h, w_ = min(h, F.H - y0), min(w_, F.W - x0); l = np.zeros((F.H, F.W, 4), np.float32); z = np.full((F.H, F.W), 1e6, np.float32); a = a[:h, :w_]; sk = np.array(STORMY if C.SKYKIND[F.shot] == "storm" else (1, 1, 1)) if tint is None else np.asarray(tint); rgb = q["sun"][:h, :w_] * np.float32(F.ksun) + q["sky"][:h, :w_] * (sk * F.ksky).astype(np.float32) + q["fire"][:h, :w_] * np.float32(fire); l[y0:y0 + h, x0:x0 + w_, :3] = rgb; l[y0:y0 + h, x0:x0 + w_, 3] = a; z[y0:y0 + h, x0:x0 + w_] = np.where(a > .01, q["z"][:h, :w_].astype(np.float32), 1e6); C.L.air(C.ptr(l), C.ptr(z), F.W, F.H, C.C.byref(F.cam), C.C.byref(F.haze), 1.0); return l, z, q


def world_y(F, z):
    """World y of every pixel of a depth map."""
    x, y = np.meshgrid((np.arange(F.W) + .5 - F.cam.cx) / F.fpx, (F.cam.cy - np.arange(F.H) - .5) / F.fpx); return np.ascontiguousarray((F.pos[1] + (x * F.R[0][1] + y * F.R[1][1] + F.R[2][1]) * np.minimum(z, 1e5)).astype(np.float32))


def tuck(F, l, z):
    """Hide the parts of the villagers that stand behind stubble, sheaves or walls, with a soft edge instead of single pixels."""
    return np.ascontiguousarray(l * cv2.blur(S(.50, .20, z - F.zb).astype(np.float32), (3, 3))[..., None])


def mark(F, l, z): F.zb = np.ascontiguousarray(np.where(l[..., 3] > .5, np.minimum(F.zb, z), F.zb).astype(np.float32))


def dragon(F, draw=True, **kw):
    p = f"{LAYERS['dragon']}/{F.shot}/{F.f:04d}.npz"; return F.dragon(p, draw=draw, **kw) if os.path.exists(p) else (None, None)


def smoke_light(F): sk = C.SKYI[C.SKYKIND[F.shot]]; return dict(sun_dir=w.sun_dir(*T.LIGHT[F.shot]["sun"]), sun_rgb=C.SUNI * F.ksun, sky_rgb=sk * F.ksky)


def volumes(F, st, scale=.5, zmin=None, zmax=None, gain=1.0, over=True, haze=True, step=1.0, fine=False, move=None):
    """March the volumes of a stage in front of the opaque scene and lay them over the frame. Returns the layer.
    Where a dragon or villager layer has just been drawn, the fire in front of it and the fire behind it are marched separately and mixed by its soft edge; one depth per pixel would give a saw-tooth outline in front of bright flames. move: movement across the picture during the exposure (see moves). fine: straws of the plate that stand in front of the flames are mixed by coverage (one more march of their part of the picture)."""
    if F.own is not None and over: return _volumes_follow(F, st, scale, zmin, 1e9 if zmax is None else zmax, gain, haze, step)
    if F.lay is not None and over: return _volumes_deep(F, st, scale, zmin, 1e9 if zmax is None else zmax, gain, haze, step, move)
    zb = np.minimum(F.solid(F.zb) if fine else F.zb, 1e9 if zmax is None else zmax).astype(np.float32); V = st.render((F.pos, F.R, F.fpx, F.cam.cx, F.cam.cy), F.W, F.H, scale, zmin=zmin, zmax=np.ascontiguousarray(zb), haze=F.haze if haze else None, seed=F.f, step=step, **smoke_light(F))
    if fine: thin(F, st, V, zb, 1e9 if zmax is None else zmax, scale, zmin, haze, step)
    if gain != 1.0: V[..., :3] *= gain
    soften(V, zb); V = V if move is None else C.smear(V, move)
    if over: F.fb[..., :3] = V[..., :3] + F.fb[..., :3] * (1 - V[..., 3:])
    return V


def thin(F, st, V, zb, zmax, scale, zmin, haze, step):
    """Thin straws of the plate that zb leaves out: march once more up to them and mix by their share of the pixels around."""
    if F.zp is None: return
    m = (F.zb == F.zp) & (zb > 1.03 * F.zb + .05) & (F.zb < 60); c = cv2.GaussianBlur(m.astype(np.float32), (5, 5), 1.0); y, x = np.nonzero((c > .02) & (V[..., 3] > .02))
    if len(y) < 40: return
    x0, y0, x1, y1 = int(max(x.min() - 8, 0)) & ~1, int(max(y.min() - 8, 0)) & ~1, int(min(x.max() + 9, F.W)), int(min(y.max() + 9, F.H)); k = np.s_[y0:y1, x0:x1]; z = np.ascontiguousarray(np.minimum(cv2.erode(np.minimum(F.zb, 1e9), np.ones((5, 5), np.uint8)), zmax)[k].astype(np.float32)); near = st.render((F.pos, F.R, F.fpx, F.cam.cx - x0, F.cam.cy - y0), x1 - x0, y1 - y0, scale, zmin=None if zmin is None else (np.ascontiguousarray(zmin[k]) if np.ndim(zmin) else zmin), zmax=z, haze=F.haze if haze else None, seed=F.f, step=step, **smoke_light(F)); c = c[k][..., None]; V[k] += (near - V[k]) * c


def soften(V, z):
    """Smooth the volumes across jumps of the depth that cuts them off: there is only one depth per pixel."""
    k = np.ones((3, 3), np.uint8); z = np.minimum(z, 1e5).astype(np.float32); lo, hi = cv2.erode(z, k), cv2.dilate(z, k); e = hi > 1.12 * lo + .05; V[e] = cv2.GaussianBlur(V, (3, 3), .85)[e]


def calm(z):
    """Depth of a moving layer without its noise: every pixel holds the depth at one random moment of the exposure, and flames that touch the surface would break up into dots."""
    z = np.minimum(z, 1e5).astype(np.float32); m = cv2.medianBlur(cv2.medianBlur(z, 5), 5); b = cv2.GaussianBlur(m, (0, 0), 1.6); return np.where(abs(b - m) < .02 * m + .15, b, m)


def _volumes_follow(F, st, scale, zmin, zmax, gain, haze, step):
    """As _volumes_deep where the camera follows the dragon (FOLLOW). The dragon's layer is already blurred by its movement relative to the lens, so the camera's own movement blurs only what is behind it and what stands in front of it (grass, ground), each on its own; the flames in front of the dragon move with it."""
    l, z, base = F.own; a = l[..., 3:]; k = lambda n: np.ones((n, n), np.uint8); n = 2 * int(min(np.hypot(*F.sweep()[:2]), 60) * .7) + 9; on = cv2.dilate((a[..., 0] > .01).astype(np.uint8), k(7)) > 0
    zd = np.where(a[..., 0] > .02, calm(z), cv2.erode(z, k(n))); f = np.where(zd < 9e4, S(-1.9, -2.1, F.back - zd), 0).astype(np.float32); full = (cv2.erode((a[..., 0] > .995).astype(np.uint8), k(n)) > 0) & (cv2.dilate(f, k(n)) < .01)          # f: what stands in front of the dragon, whose depth is carried on a little beyond its outline
    go = lambda zz: st.render((F.pos, F.R, F.fpx, F.cam.cx, F.cam.cy), F.W, F.H, scale, zmin=zmin, zmax=np.ascontiguousarray(zz.astype(np.float32)), haze=F.haze if haze else None, seed=F.f, step=step, **smoke_light(F)); z1, z0 = np.where(on, np.minimum(zd, zmax), 0), np.where(full, 0, np.minimum(F.back, zmax)); V1, V0 = go(z1), go(z0); V1[..., :3] *= gain; V0[..., :3] *= gain; soften(V1, z1); soften(V0, z0); mv = moves(F, F.shot, F.t); V1 = V1 if mv is None else C.smear(V1, mv); V = a * V1 + (1 - a) * V0
    R = V0.copy(); R[..., :3] += base[..., :3] * (1 - V0[..., 3:]); R[..., 3] = 1; top = F.swept(np.ascontiguousarray(R * f[..., None])); R = F.swept(R); X = a * V1[..., :3] + (1 - V1[..., 3:]) * l[..., :3] + (1 - a) * R[..., :3]
    F.fb[..., :3] = top[..., :3] + (1 - top[..., 3:]) * X; F.panned = True; F.lay = F.own = None; return V


def _volumes_deep(F, st, scale, zmin, zmax, gain, haze, step, move):
    l, a, z = F.lay[..., :3], F.lay[..., 3:], calm(F.layz); k = lambda n: np.ones((n, n), np.uint8); on = cv2.dilate((a[..., 0] > .01).astype(np.uint8), k(7)) > 0; full = cv2.erode((a[..., 0] > .995).astype(np.uint8), k(9)) > 0
    z1 = np.where(on, np.minimum(np.where(a[..., 0] > .02, z, cv2.erode(z, k(9))), zmax), 0); z0 = np.where(full, 0, np.minimum(F.back, zmax)); go = lambda zz: st.render((F.pos, F.R, F.fpx, F.cam.cx, F.cam.cy), F.W, F.H, scale, zmin=zmin, zmax=np.ascontiguousarray(zz.astype(np.float32)), haze=F.haze if haze else None, seed=F.f, step=step, **smoke_light(F))
    V1, V0 = go(z1), go(z0); V1[..., :3] *= gain; V0[..., :3] *= gain; soften(V1, z1); soften(V0, z0); V1, V0 = (V1, V0) if move is None else (C.smear(V1, move), C.smear(V0, move))
    F.fb[..., :3] = a * V1[..., :3] + (1 - V1[..., 3:]) * l + (1 - a) * V0[..., :3] + (1 - V0[..., 3:]) * np.maximum(F.fb[..., :3] - l, 0); F.lay = None; return a * V1 + (1 - a) * V0


def shimmer(F, V, amp=2.6, rise=.05):
    """Hot air bends the light above flames: small moving displacement where the flames glow and a little higher."""
    h, w_ = F.H // 4, F.W // 4; L = cv2.resize(V[..., 0] + V[..., 2] * .5, (w_, h), interpolation=cv2.INTER_AREA); m = np.minimum(L / 3.0, 1.0); m = cv2.GaussianBlur(m, (0, 0), h * .02); up = max(1, int(h * rise)); m = np.maximum(m, .8 * np.vstack([m[up:], np.zeros((up, w_), np.float32)])); m = cv2.GaussianBlur(m, (0, 0), h * .012)
    if m.max() < .01: return
    y, x = np.mgrid[0:h, 0:w_].astype(np.float32); k = 256 / h; t = F.t; n = lambda a, b, p: np.sin(x * k * a + p) * np.sin(y * k * b + 9.0 * t + 1.7 * p) + .6 * np.sin(x * k * a * 2.1 - y * k * b * 1.3 - 15 * t + 2 * p); d = np.stack([n(.55, .42, 1.), n(.47, .60, 4.)], -1) * (m * amp * F.S)[..., None]; o = np.empty_like(F.fb); d = np.ascontiguousarray(d.astype(np.float32)); C.L.warp(C.ptr(F.fb), C.ptr(o), F.W, F.H, C.ptr(d), w_, h, None, 1); F.fb = o


def glow(F, P, radius, rgb, zcut=True):
    """Soft light in the air around a world point."""
    q = (np.asarray(P) - F.pos) @ F.R.T
    if q[2] < .5: return
    x, y, r = F.cam.cx + F.fpx * q[0] / q[2], F.cam.cy - F.fpx * q[1] / q[2], F.fpx * radius / q[2]; X, Y = np.meshgrid(np.arange(0, F.W, 4) + 2 - x, np.arange(0, F.H, 4) + 2 - y); g = np.exp(-(X * X + Y * Y) / (2 * r * r)) * .75 + .25 / (1 + (X * X + Y * Y) / (r * r)) ** 1.5; g = cv2.resize(g.astype(np.float32), (F.W, F.H)); F.fb[..., :3] += g[..., None] * np.asarray(rgb, np.float32)


# ---------------------------------------------------------------- the dragon's own fire
#          rest position, size, share of outward direction
OPEN = [((7.0, .55, -2.3), 1.35), ((1.7, 2.15, -.8), 1.15), ((2.2, -2.15, -.6), 1.15), ((4.7, 2.45, -1.6), .85), ((5.0, -2.35, -1.8), .95), ((9.4, 1.15, .05), .85), ((8.7, -1.35, -.2), .85), ((11.9, 1.0, -.1), .65), ((11.2, -1.0, .2), .75), ((13.9, .86, .1), .5), ((13.6, -.86, -.1), .5),
        ((-4.6, 3.15, -1.9), 1.0), ((-4.4, -3.15, -1.5), 1.0), ((-10.3, 1.25, .1), .8), ((-13.4, -1.1, .05), .75), ((-17.8, .85, .1), .65), ((-22.5, -.6, .05), .55), ((4.8, .9, 2.2), .95), ((-1.8, -.7, 2.0), .95)]
SMOKE = [((3.4, 0, 2.2), 1.15), ((-3.2, .4, 1.7), 1.0), ((-12.0, 0, 1.0), .85), ((8.6, 0, 1.0), .7), ((1.4, 2.2, .2), .75), ((.6, -2.2, .2), .75), ((12.4, 0, .7), .5)]


ARMS = [("S", "E", .45, .60), ("E", "W", .22, .65), ("E", "W", .66, .60)]      # wounds on the wing arms: from joint, to joint, share of the way, size
SIZES = np.array([k for _, k in OPEN] + [k for *_, k in ARMS] * 2)


@functools.lru_cache(8192)
def _wounds(shot, k):
    q = np.array([o for o, _ in OPEN]); b = bones(shot, k)
    if b is None: return None
    ax = np.stack([q[:, 0], 0 * q[:, 1], np.interp(q[:, 0], dg.SECT[:, 0], dg.SECT[:, 1])], 1); P, A, X = b["sp"].map(q), b["sp"].map(ax), b["sp"].map(ax + [.2, 0, 0]); N, X = P - A, X - A; pa, na, xa = [], [], []
    for nm in "LR":
        W = b["W"][nm]
        for i, j, u, _ in ARMS: n = W["n"][0 if i == "S" else 1]; d = W[j] - W[i]; pa.append(W[i] + d * u + n * .5); na.append(n); xa.append(d)
    P, N, X = np.concatenate([P, pa]), np.concatenate([N, na]), np.concatenate([X, xa]); return P, N / np.linalg.norm(N, axis=1, keepdims=True), X / np.linalg.norm(X, axis=1, keepdims=True)


def wounds(shot, t):
    """World position, outward direction and direction of the limb for all burning wounds (trunk, then the arms of the left and right wing), or None."""
    return _wounds(shot, int(round(t * 3000)))


def vents(shot, t):
    """World position, outward direction, velocity and size of every burning wound."""
    a, b = wounds(shot, max(t, 0)), wounds(shot, max(t, 0) + .05)
    return [] if a is None or b is None else [(p, n, (p2 - p) / .05, k) for p, n, p2, k in zip(a[0], a[1], b[0], SIZES)]


def loop(f, a, period, over=14):
    """Endless playback of a stationary simulation: (frame, weight) pairs, with a cross-fade where it starts again."""
    f = f % period; out = [(a + f + over, 1.0)]
    if f > period - over: k = (f - period + over) / over; out = [(a + f + over, 1 - k), (a + f + over - period, k)]
    return out


@functools.lru_cache(8192)
def _drift(shot, k):
    """Velocity and acceleration of every wound, smoothed over a tenth of a second, half of it taken from the body so that the beating arms do not whip their flames about."""
    t = k / 3000; h = .05; p = [wounds(shot, max(t + q * h, 0)) for q in (-1, 0, 1)]; b = [skel(shot, max(t + q * h, 0)) for q in (-1, 0, 1)]
    if any(x is None for x in (*p, *b)): return None
    p = [.5 * x[0] + .5 * y["pos"] for x, y in zip(p, b)]; g = min(h, t); return (p[2] - p[0]) / (h + g), (p[2] - 2 * p[1] + p[0]) / h ** 2


@functools.lru_cache(None)
def over_skin(i, L):
    """Slope and curvature of the lowest smooth line that starts at trunk wound i, runs L metres towards the tail and stays clear of the skin (chest and thighs bulge, the waist falls away)."""
    x, y, z = OPEN[i][0]; r = np.array([y, z - dg.zc(x)]); r = r / np.linalg.norm(r); rad = lambda q: 1 / np.sqrt((r[0] / dg.ry(q)) ** 2 + (r[1] / dg.rz(q)) ** 2) + dg.zc(q) * r[1]; s_ = np.linspace(L / 24, L, 24); h = rad(np.maximum(x - s_, -33.0)) - rad(x); best = None
    for c in np.linspace(-.9 / L, .3 / L, 13):          # curvature; for each the smallest slope that clears the skin
        a = max(float(((h + .10 - c * s_ ** 2) / s_).max()), .08); gap = a * s_ + c * s_ ** 2 - h; cost = float((gap ** 2).mean()) + 2.0 * a * a
        if best is None or cost < best[0]: best = (cost, a, c)
    return min(best[1], .75), best[2]


def flies(shot): return shot in ("S05", "S06", "S07", "S08")


def side(shot, t, i):
    """Root and outward direction of the weak fire of wound i. On a spread wing it burns on the lower side, where the wind presses it along the web; the web would hide it from the ground otherwise."""
    P, N, _ = wounds(shot, t); return (P[i] - N[i], -N[i]) if i >= len(OPEN) and flies(shot) else (P[i], N[i])


def swept(shot, t, i, wind, L, rise=3.5):
    """How the air lays the weak fire of wound i along the body: unit direction, the bend across it (metres per square metre) and the speed of the air. The air comes from ahead and follows the skin towards the tail; on the lee side the flames may leave it a little."""
    X = wounds(shot, t)[2]; D = _drift(shot, int(round(t * 3000))); n, trunk = side(shot, t, i)[1], i < len(OPEN); back = -X[i] if trunk else -np.asarray(skel(shot, t)["R"])[:, 0]; v, acc = (np.zeros(3), np.zeros(3)) if D is None else (D[0][i], D[1][i]); a = np.array([wind[0], wind[1], rise]) - v; V = float(np.linalg.norm(a)); d = a / max(V, 9.0) + .95 * back; d = d / np.linalg.norm(d); q = float(d @ n); lift, sag = over_skin(i, round(L)) if trunk else (.13, 0)
    d = d - q * n; d = d / (np.linalg.norm(d) + 1e-9); lift = max(lift, min(q, .30)); u = d + lift * n; u = u / np.linalg.norm(u); g = -(acc - (acc @ u) * u) / (2 * max(V, 9.0) ** 2); g = g - min(float(g @ n), 0) * n; c = sag * n + g; c = c - (c @ u) * u; m = np.linalg.norm(c); return u, c * min(1.0, .5 / (m * L + 1e-9)), V


@functools.lru_cache(None)
def _airway(shot):
    ts = np.arange(0, T.SHOTS[shot][1] - T.SHOTS[shot][0] + .26, .05); w_ = np.array([*T.WIND[shot][:2], 0.]); v = np.array([np.linalg.norm(w_ - (D[0][:len(OPEN)].mean(0) if (D := _drift(shot, int(round(t * 3000)))) is not None else 0)) for t in ts]); v = np.maximum(v, 7.0); return ts, np.concatenate([[0], np.cumsum(.5 * (v[1:] + v[:-1]) * .05)])


def airway(shot, t):
    """Metres of air that have passed the dragon since the start of the shot: the clock of everything the wind carries off it."""
    return float(np.interp(t, *_airway(shot)))


def stream(st, shot, t, i, wind, size, emis, fade=1.0, pose=None):
    """Weak fire of wound i, blown along the skin towards the tail; pose: time of the body, where it differs from the clock t of the flames."""
    at = t if pose is None else pose; p, n = side(shot, at, i); h1, h2 = np.sin(12.99 * i + 1.3), np.sin(78.23 * i + 4.1); k = SIZES[i] ** .75 * size * (1.0 + .20 * h1 + .10 * np.sin((2.3 + .7 * h2) * t + 1.7 * i)); e, c, V = swept(shot, at, i, wind, 7.5 * k); round_ = i >= len(OPEN) or not -6 < OPEN[i][0][0] < 8.5; long = float(np.clip(.75 + V / 22, 1.1, 2.1)) * (1 + .16 * h2)
    z = n - e * (n @ e); z = z / np.linalg.norm(z); y = np.cross(z, e); m = 1 if i % 2 else -1; M = np.eye(4); M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = e * k * long, y * k * m, z * k, p + n * (.10 if round_ else .20) * k; q = (k * long) ** 2 / k; f0 = 30 * airway(shot, t) / (17 * 1.9 * SIZES[i] ** .75 * (1 + .2 * h1) * (1 + .16 * h2)) + 53 * i                    # a stronger wind draws the flames out
    for f, w_ in loop(f0, 0, 170): st.add(el("vtail" if round_ else "vstream"), f, M, dens=.8, emis=emis, ramp="violet", smoke=(.16, .13, .19), fade=fade * w_, bend=(m * q * (c @ y), 0, q * (c @ z), 0))
    return p + e * 1.3 * k * long + n * .4 * k, k


def jet(st, shot, t, i, wind, size, emis, press, pose=None):
    """Fire of wound i under pressure: a burst that shoots straight out of the skin and fans out, in two tongues where the wound is large. Every burst starts its own simulation, a few hundredths of a second apart from wound to wound."""
    P, N, X = wounds(shot, t if pose is None else pose); B = [b for b in sd.BURSTS.get(shot, ()) if b <= t]; q = np.array([*wind, 1.5]) * .030; out = None
    for g in range(2 if SIZES[i] >= .8 else 1):
        h = np.sin(np.array([12.99, 78.23, 37.7]) * (i + 31 * g) + [1.3, 4.1, 2.2]); f = (t - B[-1] - .035 * (1 + h[0]) - .05 * g) * 30 if B else -1.0
        if not B: f = 95 + 7 * h[0] + t * 34
        elif f < 0: continue
        else: f = f * (1.10 + .15 * h[1]) + 6 * (1 - np.exp(-.45 * f))          # the first round puff is over in a moment
        k = SIZES[i] ** .5 * size * (.40 + .60 * press) * (1 + .15 * h[2]) * (1 - .22 * g); d = N[i] + .15 * h + (.30 - .72 * g) * X[i] * (SIZES[i] >= .8) + [0, 0, .10]; d = d / np.linalg.norm(d); M = along(P[i] - N[i] * .12, d, k, axis="x", long=1.05 + .15 * h[1]); M[:3, 1] *= 1 if (i + g) % 2 else -1; st.add(el("vjet"), f, M, dens=.7, emis=emis, ramp="violet", smoke=(.16, .13, .19), fade=float(S(.0, .22, press)), bend=(q @ M[:3, 1], 0, q @ M[:3, 2], 0)); out = out or (P[i] + d * 1.5 * k, k)
    return out


def dragon_fire(st, shot, t, wind, size=1.0, dens=1.0, smoke=1.0, drop=(), emis=.22, lamp=900.0, blow=1.0, pose=None, press=None):
    """Violet fire out of the wounds and the smoke that pours off the back. In flight the fire is weak and the air blows it along the skin towards the tail; when the dragon lands and roars it is under pressure (state press) and shoots straight out of the body. Each wound has its own strength and slow flaring. pose, press: time of the body and pressure of the fire, where the picture sets them apart from the shot."""
    at = t if pose is None else pose; v = wounds(shot, at); wind = np.array(wind[:2], float); press = sd.state(shot, t)["press"] if press is None else press
    if v is None: return
    for i in range(len(SIZES)):
        if i in drop: continue
        a = stream(st, shot, t, i, wind, size * (1 - .45 * press), emis, 1 - .5 * press, pose); b = jet(st, shot, t, i, wind, blow, emis * 1.45, press, pose) if press > .02 else None
        for q, k, e in ((a, 1.0, 1 - .5 * press), (b, .55, press)):
            if q is not None: st.lamps.append([*q[0], *(VIOLET * lamp * e * k * q[1] ** 2 * (1 + .25 * np.sin(17 * t + 2.3 * i) * np.sin(7.1 * t + i))), .8 * q[1]])
    b, D = skel(shot, at), _drift(shot, int(round(at * 3000)))
    for i, (q, k) in enumerate(SMOKE):
        if smoke <= 0: break
        p = b["sp"].map(np.array([q]))[0]; d = np.array([*wind, 0.]) - (D[0][:len(OPEN)].mean(0) if D is not None else 0); sp = float(np.linalg.norm(d)); h = np.sin(12.99 * i + 1.3)
        if sp > 9:          # torn off by the wind of the flight
            if i in (3, 5): continue
            f = k * size * (.62 + .10 * h); d = d / sp - .45 * b["R"][:, 0] + np.array([0, 0, .16]); lg = float(np.clip(sp / 17, .8, 1.5)); M = along(p, d, f, axis="x", long=lg, roll=i * 1.3)
            for g, w_ in loop(30 * airway(shot, t) / (17 * 1.1 * k) + 47 * i, 0, 170): st.add(el("wake"), g, M, dens=1.5 * smoke * dens, smoke=(.17, .15, .19), fade=w_)
        else: d = d * .9 + np.array([0, 0, 7.5]); st.add(el("trail"), (t * 16.5 + i * 47) % 150 + 40, along(p, d, k * size * .55, long=.75, roll=i * 1.3), dens=1.3 * smoke * dens, smoke=(.20, .175, .225))


def pools(st, shot, t, wind, which, emis=.20):
    """Fire that stands in the wounds `which` themselves, seen from close by: three small flames that lean with the wind."""
    if wounds(shot, t) is None: return
    for i in which:
        P, n = side(shot, t, i); e, _, _ = swept(shot, t, i, wind, 5.0); b = np.cross(n, e); b = b / np.linalg.norm(b); k = SIZES[i]
        for j, (x, y) in enumerate(((-.42, .10), (-.05, -.38), (.12, .36))):
            for f, w_ in loop(t * 30 * (1.25 + .1 * j) + 61 * j + 37 * i, 0, 180): st.add(el("violet"), f, along(P + (e * x + b * y) * k + n * .05, .72 * e + .55 * n, .34 * k * (1 - .1 * j), axis="z", long=1.0, roll=2.1 * j + i), dens=.7, emis=emis, ramp="violet", smoke=(.16, .13, .19), fade=w_)


def jaws(st, shot, t, wind, emis=.2, k=1.0):
    """Fire that leaks out of the open jaws in flight: it licks over the teeth and the wind blows it back along both cheeks."""
    a, b = skel(shot, t), skel(shot, t + .05)
    if a is None or b is None or k <= 0: return
    R, h = a["head"]; u = np.array([wind[0], wind[1], 1.5]) - (b["mouth"] - a["mouth"]) / .05; V = np.linalg.norm(u); u = .55 * u / V - .45 * a["dir"]; g = 30 * airway(shot, t) / 24
    for q in (1, -1):
        d = u + q * .30 * R[:, 1] + .10 * R[:, 2]; p = R @ np.array([1.75, .40 * q, -.42]) + h
        for f, w_ in loop(g * (1.0 + .11 * q) + 60 + 71 * q, 0, 170): st.add(el("vtail"), f, along(p, d, .52, axis="x", long=1.25, roll=.7 * q), dens=.8, emis=emis, ramp="violet", smoke=(.16, .13, .19), fade=k * w_)
    for f, w_ in loop(t * 30 * 1.15 + 20, 0, 180): st.add(el("violet"), f, along(R @ np.array([1.55, 0, -.62]) + h, .55 * R[:, 2] - .25 * a["dir"] + .35 * u, .36, axis="z", long=1.1), dens=.7, emis=emis * 1.3, ramp="violet", smoke=(.16, .13, .19), fade=k * w_)


def moves(F, shot, t, step=16):
    """How far everything on the dragon moves across the picture while the shutter is open, in pixels on a coarse grid: flames that stay sharp on a body blurred by its own speed would look painted on. Where the camera follows the dragon (FOLLOW) the movement counts relative to the lens, as in its layer."""
    h = (C.OPEN if shot in C.FOLLOW else .5) / 60; q = [wounds(shot, max(t + k * h, 0)) for k in (-1, 1)]; b = [skel(shot, t + k * h) for k in (-1, 1)]
    if any(x is None for x in (*q, *b)): return None
    p = []
    for k, x, y in zip((-1, 1), q, b):
        _, o, R, _ = C.camera(shot, t + k * h, F.S) if shot in C.FOLLOW else (0, F.pos, F.R, 0); X = np.concatenate([x[0], [y["mouth"]], *(np.asarray(y["W"][n]["rays"])[:, ::12].reshape(-1, 3) for n in "LR")]); c = (X - o) @ R.T; p.append(np.stack([F.cam.cx + F.fpx * c[:, 0] / c[:, 2], F.cam.cy - F.fpx * c[:, 1] / c[:, 2], c[:, 2]], 1))
    ok = (p[0][:, 2] > 2) & (p[1][:, 2] > 2)
    if not ok.any(): return None
    a, c = p[0][ok], p[1][ok]; d = (c - a)[:, :2]; n = np.hypot(*d.T)[:, None]; d = d * np.minimum(1, .12 * F.H / (n + 1e-6)); m = .5 * (a + c)[:, :2]; w_, h_ = F.W // step, F.H // step; Y, X = np.mgrid[0:h_, 0:w_]; X, Y = (X + .5) * F.W / w_, (Y + .5) * F.H / h_; g = 1 / ((X[..., None] - m[:, 0]) ** 2 + (Y[..., None] - m[:, 1]) ** 2 + (.03 * F.H) ** 2) ** 1.5; return ((g @ d) / g.sum(-1, keepdims=True)).astype(np.float32)


def halo(F, V, k=.16):
    """Light that the violet fire (layer V) and the glowing eyes, jaws and wounds spread in the air around them."""
    E = V[..., :3].copy(); b, e = F.glowing if F.glowing else (None, None)
    if e is not None: E[b] += np.maximum(e - .5, 0)
    h, w_ = F.H // 4, F.W // 4; E = cv2.resize(np.minimum(E, 12), (w_, h), interpolation=cv2.INTER_AREA); g = .6 * cv2.GaussianBlur(E, (0, 0), h * .008) + .4 * cv2.GaussianBlur(E, (0, 0), h * .028); F.fb[..., :3] += k * cv2.resize(g, (F.W, F.H), interpolation=cv2.INTER_LINEAR)


# ---------------------------------------------------------------- burning village
def eave(i): return (2.07, 4.28, 4.27, 2.09, 2.11, 2.09, 4.31, 2.06)[i]


ROOFS = {0: ("roofx", .10, .92), 1: ("roofy", .55, 1.0), 2: ("roofy", .05, .86), 3: ("roofx", .62, .95), 4: ("roofy", .90, .90), 5: ("roofx", .30, 1.0), 6: ("roofx", .85, .88), 7: ("roofy", .30, .93)}      # house -> simulation, place in its time span, speed


def roof_frame(i, shot, t):
    """Frame of the fire on house i: it never wraps inside a shot."""
    _, o, v = ROOFS[i]; n = (T.SHOTS[shot][1] - T.SHOTS[shot][0]) * 30 * v; return 42 + o * (196 - n) + t * 30 * v


def village_fire(st, shot, t, houses=tuple(ROOFS), windows=True, dens=1.0, emis=1.0):
    """Burning roofs, windows and doors of the houses beside the lane at local time t."""
    for i in houses:
        x, y, yaw, k = w.HOUSES[i]; kit = w.KIT[k]; h = float(w.height(x, y)) + .12
        st.add(el(ROOFS[i][0]), roof_frame(i, shot, t), place((x, y, h + eave(i) + .1), 1.0, np.radians(yaw if i % 2 else yaw - 180), (kit["L"] / 9, 1.12, 1.24)), dens=.9 * dens, emis=emis, smoke=(.085, .070, .060))      # every roof has the same wind: from the left, a little towards the camera
        if not windows or i > 5: continue
        n = len(kit["front"]); a = np.radians(yaw); ex, ey = np.array([np.cos(a), np.sin(a)]), np.array([-np.sin(a), np.cos(a)])
        for j, c in enumerate(kit["front"]):
            if c not in "wd" or (i + j) % 3 == 1: continue
            p = np.array([x, y]) + ex * ((j + .5) / n - .5) * kit["L"] - ey * (kit["D"] / 2 + .02); st.add(el("window"), 20 + (37 * j + 13 * i) % 40 + t * 30 * .85, place((p[0], p[1], h + (1.15 if c == "w" else .75)), 1.05 if c == "w" else 1.35, a, mirror=(i + j) % 2 == 0), emis=emis, smoke=(.05, .045, .04))


def columns(st, g, spots, dens=1.0):
    """Tall smoke of burning farms further away: (x, y, scale, offset)."""
    for i, (x, y, s, o) in enumerate(spots): st.add(el("column"), ((g - 24) * 30 * .8 + o) % 200 + 30, place((x, y, float(w.height(np.clip(x, -60, 60), min(y, 230))) + 1), s, -.05 * i, mirror=i % 2 == 1), dens=dens, smoke=(.11, .095, .085))


# ---------------------------------------------------------------- loose matter per shot (built once per process)
def breeze(shot, seed, amp=.45, L=5.0):
    """Mean wind of a shot with turbulence."""
    u = np.array([*T.WIND[shot], 0.]); s = np.hypot(*u[:2]); n = Q.turb(seed, L); m = Q.turb(seed + 50, L * .3)
    return lambda x, t: u * np.clip(.25 + .75 * ((x[:, 2] - Q.ground_fn()(x[:, 0], x[:, 1])) / 3.0), .25, 1.2)[:, None] + s * amp * (n(x, t) + .45 * m(x, t))


def rand(seed): return np.random.default_rng(seed)


def ember_cloud(shot, n, src, dur, pre, seed, life=(1.6, 4.5), lift=4.5, amp=.7, pull=None, speed=(1.5, 5.0), size=(.006, .018), extra=None):
    """Embers born at src(rng, n, time) -> positions, lifted by hot air that cools with height."""
    r = rand(seed); b = r.uniform(-pre, dur, n); x0 = src(r, n, b); v0 = r.normal(0, 1.0, (n, 3)) + np.stack([0 * b, 0 * b, r.uniform(*speed, n)], 1); air = breeze(shot, seed, amp, 4.0); g = Q.ground_fn()
    def wind(x, t): u = air(x, t); h = x[:, 2] - g(x[:, 0], x[:, 1]); u[:, 2] += lift * np.exp(-np.maximum(h - 4, 0) / 14); return u if extra is None else u + extra(x, t)
    frames = int(round(dur * 30)); return Q.run(frames, b, x0, v0, r.uniform(*life, n), wind, drag=r.uniform(2.2, 5.0, n), grav=r.uniform(.03, .10, n), ground=g, pull=pull, pre=max(pre, 0), r=r.uniform(*size, n) * r.choice([1, 1, 1, 1.7], n), hot=r.uniform(.55, 1.1, n), ph=r.uniform(0, 6.28, n), fl=r.uniform(9, 34, n))


def bit_cloud(shot, n, b, x0, v0, seed, life=(2.0, 4.5), wind=None, length=(.03, .16), alb=STRAW, frames=None, pre=0.0, fall=(.10, .35)):
    """Straws, husks and leaves carried by the wind."""
    r = rand(seed); e1, e2 = Q.axes(r, n); c = np.asarray(alb) * r.uniform(.55, 1.25, (n, 1)) * r.uniform(.92, 1.08, (n, 3)); return Q.run(frames or int(round((T.SHOTS[shot][1] - T.SHOTS[shot][0]) * 30)), b, x0, v0, r.uniform(*life, n), wind or breeze(shot, seed, .6), drag=r.uniform(3.0, 7.0, n), grav=r.uniform(*fall, n), ground=Q.ground_fn(), pre=pre, r=r.uniform(.0007, .0019, n), len=r.uniform(*length, n), alb=c, e1=e1, e2=e2, ph=r.uniform(0, 6.28, n), fl=r.uniform(-18, 18, n))


def clod_cloud(frames, t0, at, n, seed, v=(3.0, 11.0), up=.75, spread=.8, size=(.012, .085)):
    """Earth and stones thrown up by a slamming claw."""
    r = rand(seed); a = r.uniform(0, 6.283, n); q = r.uniform(0, 1, n) ** .5; s = r.uniform(*v, n) * r.uniform(.5, 1, n); z = r.uniform(size[1] ** -1.5, size[0] ** -1.5, n) ** (-1 / 1.5); e = np.radians(r.uniform(18, 82, n)); s = s * (.05 / (z + .03)) ** .25; v0 = np.stack([np.cos(a) * np.cos(e) * s * spread, np.sin(a) * np.cos(e) * s * spread, np.sin(e) * s * up], 1); x0 = np.array(at) + np.stack([np.cos(a) * q * 1.3, np.sin(a) * q * 1.3, 0 * a + .05], 1); return Q.run(frames, t0 + r.uniform(0, .10, n), x0, v0, np.full(n, 9.), lambda x, t: np.zeros_like(x), drag=.15 + .004 / z, grav=1.0, ground=Q.ground_fn(), bounce=.22, slide=9.0, r=z, alb=np.array([.115, .080, .052]) * r.uniform(.5, 1.5, (n, 1)))


def roof_src(houses=tuple(ROOFS), y_near=0.0):
    """Random points on the burning roofs."""
    def f(r, n, b): i = r.choice(houses, n); H = np.array([w.HOUSES[k][:2] for k in i]); e = np.array([eave(k) for k in i]); q = r.uniform(-1, 1, n); u = r.uniform(-1, 1, n); return np.stack([H[:, 0] + q * 2.6, H[:, 1] + u * 4.2, w.height(H[:, 0], H[:, 1]) + e + 4.8 * (1 - abs(q)) + .4], 1)
    return f


def mix_src(*fs):
    """Several sources with weights: (weight, function)."""
    def f(r, n, b): k = r.choice(len(fs), n, p=np.array([q for q, _ in fs]) / sum(q for q, _ in fs)); X = [g(r, n, b) for _, g in fs]; return np.stack(X)[k, np.arange(n)]
    return f


def box_src(x, y, z):
    """Points in a box above the ground."""
    def f(r, n, b): X, Y = r.uniform(*x, n), r.uniform(*y, n); return np.stack([X, Y, w.height(X, Y) + r.uniform(*z, n)], 1)
    return f


def path_src(): 
    """S07: embers rise where the field already burns."""
    def f(r, n, b): A = np.array([sd.aim_point(min(max(q - LAG - abs(r.exponential(1.1)), .95), 5.2)) for q in b]); A[:, 0] += r.uniform(-5, 5, n); A[:, 1] += r.normal(0, 1.4, n); A[:, 2] = w.height(A[:, 0], A[:, 1]) + r.uniform(.3, 3.0, n); return A
    return f


def vent_src(shot):
    """Sparks torn out of the dragon's wounds: positions at birth."""
    def f(r, n, b):
        out = np.zeros((n, 3))
        for i, t in enumerate(b): v = vents(shot, max(t, .02)); p, q, u, k = v[int(r.integers(0, len(v)))]; out[i] = p + q * .3 + r.normal(0, .25 * k, 3)
        return out
    return f


@functools.lru_cache(None)
def loose(shot):
    """All particle clouds of a shot by name. Integrating them takes minutes, so they are kept on disk until something they depend on changes."""
    key = "".join(inspect.getsource(f) for f in (clouds, breeze, ember_cloud, bit_cloud, clod_cloud, roof_src, mix_src, box_src, path_src, vent_src, ash, vents, Q.turb, Q.run, Q.Cloud)) + repr((OPEN, ROOFS)) + "".join(open(m.__file__).read() for m in (T, sd)); p = f"{C.WORK}/cache/loose_{shot}_{hashlib.md5(key.encode()).hexdigest()[:10]}.pkl"
    if os.path.exists(p): return pickle.load(open(p, "rb"))
    c = clouds(shot); q = f"{p}.{os.getpid()}"
    with open(q, "wb") as f: pickle.dump(c, f, 4)
    os.replace(q, p); return c


def clouds(shot):
    """Integrate the particle clouds of a shot."""
    a, b = T.SHOTS[shot]; D = min(b - a, 4.5) if shot == "S10" else b - a; n30 = int(round(D * 30));          # S10: the scene is gone when the fire has reached the lens
    r = rand(int(shot[1:]) * 7 + 1); c = {}; g = Q.ground_fn()
    def motes(n, x, y, z, seed): q = rand(seed); X, Y = q.uniform(*x, n), q.uniform(*y, n); P = np.stack([X, Y, w.height(X, Y) + q.uniform(*z, n)], 1); return Q.run(n30, np.full(n, -9.), P, np.zeros((n, 3)), np.full(n, 99.), breeze(shot, seed, .30, 3.0) if shot != "S03" else (lambda f: lambda x, t: .16 * f(x, t))(breeze(shot, seed, .8, 2.0)), drag=6.0, grav=.004, r=q.uniform(.0007, .0020, n), alb=np.array([1., .86, .55]) * q.uniform(.5, 1.3, (n, 1)))
    if shot == "S01": c["motes"] = motes(420, (-9, 7), (0, 22), (.5, 3.2), 5)
    if shot == "S02":
        c["motes"] = motes(380, (-4, 5), (43.5, 58), (.3, 2.6), 6); n = 420; bt = r.choice([.20, 1.50], n) + r.uniform(-.15, .45, n); q = r.uniform(-1.3, .9, n); X = np.stack([1.0 + q + .3 * r.normal(size=n), 47.9 + .35 * r.normal(size=n), 0 * q], 1); X[:, 2] = w.height(X[:, 0], X[:, 1]) + r.uniform(.05, .3, n); c["chaff"] = bit_cloud(shot, n, bt, X, np.stack([-2.2 + r.normal(0, 1, n), -.3 + r.normal(0, .6, n), r.uniform(.6, 2.6, n)], 1), 8, life=(.5, 1.7), length=(.010, .055), fall=(.25, .6)); c["chaff"].r *= .8
    if shot == "S03": c["motes"] = motes(520, (-4, 5), (129.5, 150), (.2, 4.5), 7)
    if shot in ("S04", "S05", "S06"):
        n = 1500 if shot == "S04" else 900; bt = r.uniform(-3 if shot != "S04" else .5, D, n); X, Y = r.uniform(-14, 9, n), r.uniform(44, 84, n); c["straw"] = bit_cloud(shot, n, bt, np.stack([X, Y, w.height(X, Y) + r.uniform(.5, 1.6, n)], 1), r.normal(0, 1.2, (n, 3)) + [0, 0, 1.5], 21, life=(3, 6), pre=3.0, length=(.02, .13))
    if shot == "S06":
        def blast(x, t):
            p = T.dragon_path("S06", t - .30)[0]; dx, dy = x[:, 0] - p[0], x[:, 1] - p[1]; q = np.hypot(dx, dy) + .3; k = np.exp(-((t - 1.55) / .55) ** 2); f = 26 * k * (q / 7) * np.exp(.5 * (1 - (q / 9) ** 2)); h = np.exp(-np.maximum(x[:, 2] - g(x[:, 0], x[:, 1]), 0) / 3.5); return np.stack([dx / q * f * h, dy / q * f * h, 6.5 * k * h * (q > 4)], 1)
        base = breeze(shot, 31, .7, 3.0); m = Q.turb(77, 2.2); wd = lambda x, t: base(x, t) + blast(x, t) * (1 + .5 * m(x, t)); n = 5200; bt = 1.0 + r.gamma(2.0, .22, n); X, Y = .1 + r.normal(0, 5.5, n), 40.5 + r.normal(0, 6.5, n); Z = w.height(X, Y) + r.uniform(.05, 1.15, n); c["blast"] = bit_cloud(shot, n, bt, np.stack([X, Y, Z], 1), r.normal(0, 2, (n, 3)) + [0, 0, 3.5], 33, life=(1.2, 3), wind=wd, length=(.015, .17)); n = 260; bt = 1.1 + r.gamma(2.0, .2, n); X, Y = .1 + r.normal(0, 4.5, n), 41 + r.normal(0, 5, n); c["leaf"] = bit_cloud(shot, n, bt, np.stack([X, Y, w.height(X, Y) + r.uniform(.05, .9, n)], 1), r.normal(0, 2, (n, 3)) + [0, 0, 4], 34, life=(1.5, 3), wind=wd, length=(.05, .13), alb=(.33, .27, .09)); c["leaf"].r *= 6.5; n = 6000; bt = 1.05 + r.gamma(2.0, .25, n); X, Y = .1 + r.normal(0, 5.0, n), 41 + r.normal(0, 5.5, n); c["grit"] = Q.run(n30, bt, np.stack([X, Y, w.height(X, Y) + r.uniform(.02, .5, n)], 1), r.normal(0, 2, (n, 3)) + [0, 0, 3.5], r.uniform(.9, 2.6, n), wd, drag=r.uniform(3, 9, n), grav=r.uniform(.2, .7, n), ground=g, r=r.uniform(.0006, .0022, n), alb=np.array([.40, .29, .17]) * r.uniform(.5, 1.5, (n, 1)))
    if shot == "S07":
        c["ember"] = ember_cloud(shot, 5200, path_src(), D, -.95 - LAG - .1, 41, life=(1.2, 4.0), lift=7.5, amp=.8); q = box_src((-26, 14), (24, 90), (1, 13)); n = 900; bt = r.uniform(1.8, D, n); c["ash"] = ash(shot, n, bt, q(r, n, bt), 43, D)
    if shot in ("S08", "S09", "S10"):
        roofs = roof_src((0, 1, 2, 3, 4, 5, 6, 7) if shot == "S08" else (2, 3, 4, 5, 6, 7) if shot == "S09" else (0, 1, 2, 3, 4, 5)); low = box_src((-5.5, 5.5), (130, 176) if shot == "S08" else (143, 172), (.1, 6.5)); inh = None
        if shot == "S10":
            def inh(x, v, t): m = skel("S10", t)["mouth"]; d = m - x; q = np.linalg.norm(d, axis=1, keepdims=True); k = S(1.95, 2.35, t) * S(3.12, 3.0, t); return k * d / q * 95 * np.exp(-q / 7.5) - k * v * 1.2
        c["ember"] = ember_cloud(shot, dict(S08=5600, S09=4600, S10=5200)[shot], mix_src((3, roofs), (2, low)), D, 4.0, 51 + int(shot[1:]), life=(1.5, 5.0), lift=3.6, amp=.75, pull=inh, size=(.0035, .012)); n = 700; bt = r.uniform(-5, D, n); q = box_src((-9, 8), (129, 160) if shot == "S08" else (139, 160), (.3, 9)); c["ash"] = ash(shot, n, bt, q(r, n, bt), 57, D)
    if shot == "S08": n = 700; r2 = rand(63); b3 = 3.0 + r2.exponential(.22, n); X = np.array([7.4, 154.8, float(w.height(8.1, 154.8)) + 6.0]) + r2.normal(0, 1, (n, 3)) * [1.4, 2.6, .8]; k = r2.normal(0, 1, (n, 3)); v = k / np.linalg.norm(k, axis=1, keepdims=True) * r2.uniform(2, 9, (n, 1)) + [-1.5, -.8, 5.5]; f = breeze(shot, 64, .8, 3.0); c["burst"] = Q.run(n30, b3, X, v, r2.uniform(.8, 2.8, n), lambda x, t: f(x, t) + [0, 0, 3.0 * np.exp(-(t - 3.0) / .8) if t > 3 else 0], drag=r2.uniform(.8, 3, n), grav=r2.uniform(.1, .7, n), ground=g, r=r2.uniform(.006, .022, n), hot=r2.uniform(.7, 1.15, n), ph=r2.uniform(0, 6.28, n), fl=r2.uniform(9, 30, n))
    if shot == "S09": c["clod1"] = clod_cloud(n30, .30, (-2.4, 154.4, gz(-2.4, 154.4)), 520, 71); c["clod2"] = clod_cloud(n30, 1.0, (3.7, 151.4, gz(3.7, 151.4)), 620, 72)
    if shot == "S10": c["clod1"] = clod_cloud(n30, .30, (-1.95, 151.3, gz(-1.95, 151.3)), 560, 73); c["clod2"] = clod_cloud(n30, .31, (3.75, 150.3, gz(3.75, 150.3)), 560, 74)
    if shot in ("S05", "S06", "S07", "S08", "S09", "S10"):
        n = 1400 if shot in ("S09", "S10") else 900; lo, hi = (.9, D) if shot == "S05" else (.02, D - .1); r3 = rand(81); bt = np.sort(r3.uniform(lo - (0 if shot in ("S05", "S07") else 1.0), hi, n)); bt = np.maximum(bt, lo - 1e-3 * r3.uniform(0, 1, n)); X = vent_src(shot)(r3, n, bt); V = np.zeros((n, 3))
        for i, t in enumerate(bt): p = skel(shot, t), skel(shot, t + .05); V[i] = (p[1]["pos"] - p[0]["pos"]) / .05 * .72
        f = breeze(shot, 82, .8, 3.0); c["spark"] = Q.run(n30, bt, X, V + r3.normal(0, 1.6, (n, 3)) + [0, 0, 1.0], r3.uniform(.7, 2.4, n), lambda x, t: f(x, t) + [0, 0, 1.6], drag=r3.uniform(1.2, 3.2, n), grav=r3.uniform(.05, .5, n), ground=g, r=r3.uniform(.008, .022, n) * (1.8 if shot in ("S05", "S08") else 1), hot=r3.uniform(.6, 1.1, n), ph=r3.uniform(0, 6.28, n), fl=r3.uniform(9, 30, n))
    if shot in sd.BURSTS:          # sparks that the violet jets throw out of the wounds
        n = 1700; r4 = rand(83); B = np.array(sd.BURSTS[shot]); j = r4.choice(len(B), n, p=np.array([1.0] * (len(B) - 1) + [1.6]) / (len(B) + .6)); bt = np.sort(np.minimum(B[j] + np.where(r4.uniform(size=n) < .55, r4.exponential(.10, n), r4.uniform(0, .6, n) * np.where(j == len(B) - 1, 2.6, 1)), D - .1)); X, V = np.zeros((n, 3)), np.zeros((n, 3))
        for i, t in enumerate(bt): v = vents(shot, t); p, q, u, k = v[int(r4.choice(len(v), p=SIZES / SIZES.sum()))]; e = q + r4.normal(0, .26, 3); X[i] = p + q * .3 + r4.normal(0, .18 * k, 3); V[i] = .6 * u + e / np.linalg.norm(e) * r4.uniform(6, 23)
        f = breeze(shot, 84, .8, 3.0); c["jet"] = Q.run(n30, bt, X, V, r4.gamma(2.2, .42, n) + .2, lambda x, t: f(x, t) + [0, 0, 1.2], drag=r4.uniform(1.0, 3.4, n), grav=r4.uniform(.15, .75, n), ground=g, r=r4.uniform(.006, .020, n), hot=r4.uniform(.7, 1.15, n), ph=r4.uniform(0, 6.28, n), fl=r4.uniform(9, 30, n))
    return c


def ash(shot, n, born, x0, seed, D):
    """Grey flakes that sink and drift."""
    r = rand(seed); e1, e2 = Q.axes(r, n); return Q.run(int(round(D * 30)), born, x0, np.zeros((n, 3)), r.uniform(3, 7, n), breeze(shot, seed, .7, 3.0), drag=7.0, grav=r.uniform(.05, .16, n), ground=Q.ground_fn(), pre=5.0, r=r.uniform(.003, .010, n), len=r.uniform(.008, .028, n), alb=np.array([.20, .185, .175]) * r.uniform(.4, 1.6, (n, 1)), e1=e1, e2=e2, ph=r.uniform(0, 6.28, n), fl=r.uniform(-8, 8, n))


# ---------------------------------------------------------------- the shots
def flick(t, k=0.0): return float(1 + .13 * np.sin(9.7 * t + k) * np.sin(4.1 * t + 2 * k) + .07 * np.sin(23 * t + 3 * k) + .04 * np.sin(41 * t + k))


def skylight(F, sun=1.0):
    """Irradiance / pi that falls on small loose things."""
    return C.SUNI * F.ksun * .30 * sun + C.SKYI[C.SKYKIND[F.shot]] * F.ksky * .9


def field_shot(F, name, y0, people_=True, sun_raster=None, mid=None):
    """Plate, sails, villagers sorted between the rows of barley; mid = (world y, function): drawn when the rows behind that y are done."""
    g = dict(sun=F.ksun, sky=F.ksky); l, z, q = people(F) if people_ else (None, None, None); plate(F, name, g, q, **({} if sun_raster is None else dict(shadow=sun_raster)))
    if os.path.exists(f"{C.PL}/sails_{name}.json"): F.sails(name, g)
    soil(F); church_cross(F); G = C.field(F.shot, F.f, F.frames); z0 = F.zb.copy()
    if sun_raster is not None: G[C.G_SUN] *= sun_raster
    if l is not None: l = tuck(F, l, z)
    kw = dict(layer=l, layer_y=None if l is None else world_y(F, z)); i = 0
    if mid: A, n = C.row_set(y0); i = int(np.searchsorted([-A[k].y for k in range(n)], -mid[0])); F.barley(G, y0, last=i, **kw); mark(F, l, z) if l is not None else None; mid[1](F)
    F.barley(G, y0, first=i, **kw)
    if l is not None: mark(F, l, z)
    F.mend(z0)


def church_cross(F):
    """The iron cross on the spire, too thin for the plates: they lose parts of it."""
    p = np.array([[1.821, 214.322, 52.22], [1.820, 214.324, 52.52]]); e = F.pos - p; p = p + e / np.linalg.norm(e, axis=1, keepdims=True); Q.draw(F, p, np.zeros((2, 3)), np.full(2, .062), np.array([.05, .052, .058]) * (.35 + .65 * F.ksun), half=np.array([[0, 0, .95], [.417, -.05, 0]]), fade=0)


def birds(F, n=5, seed=3, at=(-14, 70, 26), v=(4.2, 1.5, .3)):
    """A few swallows: two bent wings each."""
    r = rand(seed)
    for i in range(n):
        o = np.array(at) + r.normal(0, 1, 3) * [7, 10, 3.5]; ph, hz, sc = r.uniform(0, 6.28), r.uniform(3.2, 4.4), r.uniform(.8, 1.2); t = F.t; p = o + np.array(v) * t + np.array([np.sin(.9 * t + ph), np.cos(.7 * t + ph), .6 * np.sin(1.3 * t + 2 * ph)]) * 1.4; h = np.array(v) + [np.cos(.9 * t + ph) * 1.3, -np.sin(.7 * t + ph), 0]; h /= np.linalg.norm(h); side = np.cross(h, [0, 0, 1.]); glide = S(.2, .8, np.sin(.8 * t + ph)); fl = np.sin(6.283 * hz * t + ph) * (1 - .8 * glide); X, H, R_ = [p], [h * .09 * sc], [.022 * sc]
        for s in (1, -1): a = p + side * s * .10 * sc + np.array([0, 0, .07 * fl * sc]) - h * .01; b = p + side * s * .25 * sc + np.array([0, 0, .20 * fl * sc]) - h * .10 * sc; X += [(p + a) / 2, (a + b) / 2]; H += [(a - p) / 2, (b - a) / 2]; R_ += [.016 * sc, .011 * sc]
        Q.draw(F, np.array(X), np.zeros((5, 3)), np.array(R_), np.array([.05, .055, .07]), half=np.array(H), fade=0)


def s01(F):
    t = F.t; F.plate("sky_S01", dict(sky=1.0), drift=(9 * t, -3 * t)); F.zb[:] = 1e6; birds(F); field_shot(F, "P1", -1.72); c = loose("S01"); Q.draw(F, c["motes"].x[F.f], c["motes"].v[F.f], c["motes"].r, c["motes"].alb * 7.0 * F.ksun, a=.0, soft=.5)


def s02(F):
    t = F.t; F.plate("sky_S02", dict(sky=1.0), drift=(9 * (t + 5), -3 * (t + 5))); F.zb[:] = 1e6; c = loose("S02"); field_shot(F, "P2", 42.75, mid=(47.4, lambda F: Q.bits(F, c["chaff"], F.f, skylight(F)))); Q.draw(F, c["motes"].x[F.f], c["motes"].v[F.f], c["motes"].r, c["motes"].alb * 6.0, a=.0, soft=.5)


def chimneys(st, shot, t):
    """Thin morning smoke of the hearths."""
    for i in (1, 3, 5, 6):
        x, y, yaw, k = w.HOUSES[i]; kit = w.KIT[k]; a = np.radians(yaw); q = kit["chim"] * kit["L"] / 2 * 1.0 if "chim" in kit else .32 * kit["L"] / 2; top = {1: 10.15, 6: 10.15, 0: 7.5, 7: 7.5, 3: 7.26, 5: 7.74}[i]; st.add(el("column"), (t * 13 + 31 * i) % 150 + 60, place((x + np.cos(a) * q, y + np.sin(a) * q, float(w.height(x, y)) + top), .052 + .008 * (i % 3), .3 - .1 * i), dens=1.1, emis=0.0, smoke=(1.7, 1.75, 1.85))


def s03(F):
    t = F.t; F.plate("sky_S03", dict(sky=1.0), drift=(9 * (t + 9.5), -3 * (t + 9.5))); F.zb[:] = 1e6; g = dict(sun=F.ksun, sky=F.ksky); l, z, q = people(F); e = np.s_[int(.20 * F.H):int(.245 * F.H), :int(.03 * F.W)]; sky = F.fb[e].copy(); plate(F, "P3b", g, q); plate(F, "P3a", g); F.fb[e] = sky; F.zb[e] = 1e6; church_cross(F)      # the tip of a finial that only flickers in and out at the left edge
    if l is not None: F.layer(l, z, 0.0)
    st = Stage(); chimneys(st, "S03", t); volumes(F, st); c = loose("S03")["motes"]; Q.draw(F, c.x[F.f], c.v[F.f], c.r, c.alb * 5.0, a=.0, soft=.5)


def s04(F):
    t = F.t; u = float(ease((t - .9) / 1.8)); d = (9 * t, -3 * t); F.plate("sky_S04", dict(sky=1.0 - .22 * u), drift=d); F.zb[:] = 1e6
    if t > .5: F.sky_front("sky_S04b", 4 + 74 * float(ease((t - .6) / 2.3)), drift=d)
    sh = C.front(t); sh = sh * sd.shadow(C.dragon_rig(), "S04", t) if t < 2.4 else sh; field_shot(F, "P4", 41.55, sun_raster=sh); F.late = []; Q.bits(F, loose("S04")["straw"], F.f, skylight(F, 1 - .7 * u) * 1.3)


def s05(F):
    t = F.t; F.plate("sky_S05", dict(sky=1.0), drift=(9 * t, -3 * t)); F.zb[:] = 1e6; p, _ = T.dragon_path("S05", max(t, .3)); k = S(.15, .7, t) * S(2.4, 1.0, t); L = np.sqrt(np.clip(F.fb[..., :3].mean(-1, keepdims=True) / .25, 0, 4)); a = F.fb.copy(); F.fb[:] = 0; glow(F, p, 42, VIOLET * .34 * k * flick(t * 1.7) + FIRE * .10 * k); F.fb[..., :3] = a[..., :3] + F.fb[..., :3] * L; F.fb[..., 3] = 1
    l, z = dragon(F); e = float(ease((t - .6) / 1.0))
    if l is not None or t > .7: st = Stage(); dragon_fire(st, "S05", t, T.WIND["S05"], size=1.45 + .7 * (1 - S(1.5, 3.2, t)), smoke=1.0); halo(F, volumes(F, st, 1.0, gain=e if e < 1 else 1.0, move=moves(F, "S05", t)), .16 * e) if e > .02 else None
    Q.embers(F, loose("S05")["spark"], F.f, gain=16, violet=True); field_shot(F, "P4", 41.35); F.late = []; Q.bits(F, loose("S05")["straw"], F.f, skylight(F) * 1.2)


def s06(F):
    """The camera follows the dragon, so three things are blurred one by one: what stands behind it, the dragon itself (relative to the lens, almost sharp) and what flies and grows in front of it."""
    t = F.t; F.plate("sky_S06", dict(sky=1.0), drift=(9 * t, -3 * t)); F.zb[:] = 1e6; plate(F, "P4", dict(sun=F.ksun, sky=F.ksky)); soil(F); F.pan()
    dragon(F, melt=.0045); st = Stage(); dragon_fire(st, "S06", t, T.WIND["S06"], size=1.10, emis=.19, smoke=.9); jaws(st, "S06", t, T.WIND["S06"]); pools(st, "S06", t, T.WIND["S06"], (0, 1, 2)); halo(F, volumes(F, st, move=moves(F, "S06", t))); back, F.fb = F.fb, np.zeros_like(F.fb)
    du = Stage(); du.lamps = list(st.lamps); du.add(el("wash"), (t - 1.0) * 30, place((.1, 41.6, gz(.1, 42)), 1.0, 0.0, (1, 1, 2.5)), dens=.8, smoke=DUST); dust_at(du, t, 1.12, -4.2, 48.5, 1.25, .8, .6); dust_at(du, t, 1.20, 4.6, 50.5, 1.35, .8, 2.2); F.fb = volumes(F, du, over=False); c = loose("S06"); Q.embers(F, c["spark"], F.f, gain=14, violet=True)
    G = C.field("S06", F.f, F.frames); A, n = C.row_set(38.10, growth=0); i = int(np.searchsorted([-A[k].y for k in range(n)], -41.0)); F.barley(G, 38.10, last=i, growth=0, cut=.018); F.late = []; Q.bits(F, c["blast"], F.f, skylight(F) * 1.3); Q.draw(F, c["grit"].x[F.f], c["grit"].v[F.f], c["grit"].r, c["grit"].alb * skylight(F), a=c["grit"].alive(F.f) * .9, fade=.3); F.barley(G, 38.10, first=i, growth=0, cut=.018); Q.bits(F, c["leaf"], F.f, skylight(F) * 1.2); Q.bits(F, c["straw"], F.f, skylight(F) * 1.2)
    F.pan(); F.fb[..., :3] += back[..., :3] * (1 - F.fb[..., 3:]); F.fb[..., 3] = 1


LAG = T.LAG


@functools.lru_cache(None)
def burn_line(gap=6.2):
    """Where and when the breath sets the barley alight in S07: rows of (local time, x, y), far to near."""
    q = np.array([[t, *sd.aim_point(t)[:2]] for t in np.arange(.95, 5.21, .02)]); out = [q[0]]
    for r in q:
        if out[-1][2] - r[2] >= gap: out.append(r)
    return np.array(out) + [LAG, 0, 0]


def burnt_field(t):
    """Raster 0..1 of burning (rising edge) and charred barley."""
    q = np.array([[s + LAG, *sd.aim_point(s)[:2]] for s in np.arange(.85, 5.4, .05)])[::-1]; X, Y = C.grid_xy(); ty, xc = np.interp(Y[:, 0], q[:, 2], q[:, 0]), np.interp(Y[:, 0], q[:, 2], q[:, 1]); age = t - ty[:, None]; ok = (Y[:, 0] < q[-1, 2]) & (Y[:, 0] > q[0, 2]); n = C.noise2(12, .8, 4.)[:X.shape[0], :X.shape[1]] if X.shape[1] <= 512 else np.pad(C.noise2(12, .8, 4.), ((0, max(0, X.shape[0] - 512)), (0, X.shape[1] - 512)), mode="wrap")[:X.shape[0], :X.shape[1]]; d = X - xc[:, None] - .45 * np.maximum(age, 0); half = 5.0 + .55 * np.maximum(age, 0) + .8 * n; e = age - .16 * np.maximum(abs(d) - 1.5, 0); return (S(0, 2.1, e) * S(.5, -.5, abs(d) - half) * ok[:, None]).astype(np.float32)


def light_field(G, L, k=1.0):
    """Fire light on the barley, split into light from behind and from the front as seen by the camera."""
    x, y = C.GX0 + 2.0 * np.arange(C.GNX // 8 + 1), C.GY0 + 2.0 * np.arange(C.GNY // 8 + 1); X, Y = np.meshgrid(x, y); P = np.stack([X, Y, w.height(X, Y) + .8], -1); up = lambda a: np.maximum(cv2.warpAffine(a.astype(np.float32), np.array([[8, 0, 0], [0, 8, 0]], float), (C.GNX, C.GNY), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE), 0); B_, A_ = np.zeros(X.shape), np.zeros(X.shape)
    for q in np.asarray(L): v = q[:3] - P; e = q[3:6].mean() / (4 * np.pi * ((v * v).sum(-1) + q[6] ** 2)); b = .5 + .5 * np.tanh((q[1] - Y) / 3.0); B_ += e * b; A_ += e * (1 - b)
    G[C.G_FB], G[C.G_FF] = up(B_) * k, up(A_) * k


def s07(F):
    t = F.t; F.plate("sky_S07", dict(sky=.92), drift=(9 * t, -3 * t)); F.zb[:] = 1e6; dragon(F); st = Stage(); B = burn_line(); lit = []
    for i, (ti, x, y) in enumerate(B):
        if t <= ti: continue
        st.add(el("wildfire_a" if i % 2 else "wildfire_b"), min((t - ti) * 30, 239), place((x - 1.8 + .9 * np.sin(2.3 * i), y, gz(x, y) - .1), .92 + .10 * np.sin(1.7 * i), -.33 + .10 * np.sin(i), (1.05, 1.5, 1.0), mirror=i % 3 == 0, slope=slope(x, y)), smoke=(.19, .155, .12), dens=1.1); lit.append((x, y))
    n = len(lit); b = skel("S07", t); a = sd.aim_point(t); m = b["mouth"]; jet = t > .92; u = a - m
    if jet: q = t - .92; st.add(el("breath"), q * 30 + 9 * (1 - np.exp(-5 * q)), along(m, u, .92, axis="x", long=1.30), dens=.28, emis=.6 - .2 * float(S(3.4, 5.0, t)), smoke=(.12, .10, .08))     # little smoke of its own: the dragon behind it stays visible
    L = st.lights(per=1, items=range(n)) if n else np.zeros((0, 7), np.float32)
    if jet: L = np.concatenate([L, st.lights(per=4, items=(n,))])
    dragon_fire(st, "S07", t, T.WIND["S07"], size=1.45, smoke=.9); plate(F, "P7", dict(sun=F.ksun, sky=F.ksky), lights=L if len(L) else None); soil(F); F.sails("P7", dict(sun=F.ksun, sky=F.ksky)) if os.path.exists(f"{C.PL}/sails_P7.json") else None
    G = C.field("S07", F.f, F.frames); G[C.G_BURN] = burnt_field(t); light_field(G, L); y0 = 21.9; fc = tuple(FIRE * 1.0); A, nr = C.row_set(y0, nt=3); ys = -np.array([A[i].y for i in range(nr)]); done, far = 0, None; zs = lambda x, y: float((np.array([x, y, gz(x, y) + 1.0]) - F.pos) @ F.R[2]); l, z, _ = people(F, fire=.55); cuts = lit[1::2] if n > 3 else lit; kw = {}
    if l is not None: l = tuck(F, l, z); kw = dict(layer=l, layer_y=world_y(F, z))
    for x, y in cuts: i = int(np.searchsorted(ys, -(y - 2.6))); F.barley(G, y0, first=done, last=i, fire=fc, burnt=True, **kw); done = i; zn = zs(x, y - 2.6); volumes(F, st, zmin=zn, zmax=far, fine=True); far = zn
    F.barley(G, y0, first=done, fire=fc, burnt=True, **kw)
    if l is not None: mark(F, l, z)
    V = volumes(F, st, zmax=far, fine=True); c = loose("S07"); F.late = []; shimmer(F, F.fb * (F.fb[..., :1] > 6), amp=2.0); Q.embers(F, c["ember"], F.f, gain=34); Q.embers(F, c["spark"], F.f, gain=14, violet=True); Q.flakes(F, c["ash"], F.f, skylight(F) + FIRE * .25)


def ember_sky(F, name, t, dark=.30, top=.085):
    """The storm sky over the burning village: smoke has closed it, so bright gaps are dimmed and everything takes the colour of the fires, warmer and brighter towards the horizon."""
    F.plate(name, dict(sky=dark), drift=(9 * t, -3 * t)); F.zb[:] = 1e6; c = F.fb[..., :3]; l = (c @ np.array([.30, .50, .20], np.float32)); l = l / (1 + l / top); y = (F.cam.cy - np.arange(F.H) - .5) / F.fpx; el = np.arctan2(y * F.R[1][2] + F.R[2][2], np.sqrt(np.maximum(1 + y * y - (y * F.R[1][2] + F.R[2][2]) ** 2, 1e-6))); h = np.exp(-np.maximum(el, 0) / .42)[:, None].astype(np.float32); F.fb[..., :3] = (l[..., None] * (.35 + .65 * h[..., None]) + .016 * h[..., None] + .003) * np.array([1.35, .78, .50], np.float32) + .10 * np.minimum(c, top)


def blaze(F, k=0.0, g=.9): return dict(sun=F.ksun, sky=F.ksky * np.array([1.12, .92, .70]), fireL=g * flick(F.t, k + .3), fireR=g * flick(F.t, k + 2.1))


def s08(F):
    t, g = F.t, F.t + 30; ember_sky(F, "sky_S08", t); dragon(F, fire=.24, air=.2)          # lit by the burning houses below, or it would vanish in the smoke
    l, z, q = people(F, fire=.55); gn = blaze(F); boom = float(np.exp(-max(t - 3.05, 0) / .5) * (t > 3.0)); gn["fireR"] *= 1 + .9 * boom; plate(F, "P8b", gn, q); plate(F, "P8a", gn)
    if l is not None: F.layer(l, z, 0.0)
    st = Stage(); village_fire(st, "S08", t, dens=.55, emis=.6); columns(st, g, ((-27, 192, .50, 20), (24, 186, .46, 90), (-52, 226, .72, 60), (47, 272, .80, 130)), .55); st.add(el("collapse"), (t - 3.0) * 30, place((7.4, 154.8, float(w.height(8.1, 154.8)) + 3.4), .78, -.3), smoke=(.10, .08, .065)); dragon_fire(st, "S08", t, T.WIND["S08"], size=1.6, smoke=1.0); V = volumes(F, st); shimmer(F, V); c = loose("S08"); F.late = []; Q.embers(F, c["ember"], F.f, gain=30); Q.embers(F, c["burst"], F.f, gain=42); Q.embers(F, c["spark"], F.f, gain=14, violet=True); Q.flakes(F, c["ash"], F.f, skylight(F) + FIRE * .5)


def dust_at(st, t, t0, x, y, s=1.0, dens=1.0, yaw=0.0, col=DUST): st.add(el("dust"), (t - t0) * 30, place((x, y, gz(x, y) - .05), s, yaw), dens=dens, smoke=col)


def snort(st, shot, t, k=1.0):
    """Hot breath from the jaws."""
    b = skel(shot, t); st.add(el("trail"), (t * 26) % 150 + 40, along(b["mouth"] - b["dir"] * .6, b["dir"] + [0, 0, .75], .20, long=.8), dens=.9 * k, smoke=(.10, .08, .10))




def s09(F):
    t, g = F.t, F.t + 35.5; ember_sky(F, "sky_S09", t); s = sd.state("S09", t); gn = blaze(F, 1.0, .46); gn.update(violet=.26 * s["glow"] * (1 + .8 * s["press"]), maw=.02 + .10 * S(1.7, 2.6, t)); l, z, q = people(F, fire=.55); plate(F, "P9", gn, q); dragon(F, air=.5, fire=.075, maw=.32, violet=.95 + .55 * s["press"], melt=min(.0019, .25 * float(np.hypot(*F.sweep()[:2])) / F.H))
    if l is not None: F.layer(l, z, 0.0)
    st = Stage(); village_fire(st, "S09", t, houses=(2, 3, 4, 5, 6, 7), dens=.5, emis=.6); columns(st, g, ((-24, 205, .42, 40), (30, 200, .42, 110)), .55); dust_at(st, t, .28, -2.4, 154.4, .95, .42, col=SOOTY); dust_at(st, t, .98, 3.7, 151.4, .95, .42, 1.1, SOOTY); dragon_fire(st, "S09", t, T.WIND["S09"], size=.72, emis=.18, lamp=240, drop=(0,), blow=1.5); snort(st, "S09", t, S(1.5, 2.3, t)) if t > 1.5 else None; V = volumes(F, st); shimmer(F, V); c = loose("S09"); F.late = []; li = skylight(F) + FIRE * .7; Q.clods(F, c["clod1"], F.f, li); Q.clods(F, c["clod2"], F.f, li); Q.embers(F, c["ember"], F.f, gain=30); Q.embers(F, c["spark"], F.f, gain=16, violet=True); Q.embers(F, c["jet"], F.f, gain=24, violet=True) if "jet" in c else None; Q.flakes(F, c["ash"], F.f, li * .6)


IGNITE, HIT = 2.95, .33          # S10: the fire leaves the jaws; so many seconds later it reaches the lens
STARE = (50, 4.70, 5.12, 6.15)   # S10: frame whose pose stands in the dark when the fire has burnt out, from when, when its own fire bursts out, until when


def sheet(F, k, s, at, roll=0.0, flip=1, dens=.9, emis=.12, violet=False, seed=0, scale=.5):
    """Frame k of the breath that spreads over the lens, seen from the front around the point `at` (parts of the picture), premultiplied (H, W, 4). At s = 1 it just fills the picture."""
    D = 8.0; c, q = np.cos(roll), np.sin(roll); M = np.eye(4); M[1:3, 1:3] = np.array([[c, -q], [q, c]]) @ np.diag([flip, 1.0]); st = Stage(); st.add(el("glass"), k, M, dens=dens, emis=emis, ramp="violet" if violet else "fire", smoke=(.10, .07, .05))
    V = st.render((np.array([.96 + D, 0, 0]), np.array([[0, 1, 0], [0, 0, 1], [-1, 0, 0]], float), D * F.H / 5.86 * 1.08 * s, F.W * at[0], F.H * at[1]), F.W, F.H, scale, sky_rgb=(.02, .015, .012), seed=F.f * 16 + seed, cross=False)
    if not violet: r = V[..., 0]; V[..., 1] = r * (.10 + .66 * r / (r + 1.5)); V[..., 2] = r * (.010 + .42 * (r / (r + 5)) ** 1.5)          # black body: what glows weakly is deep red, the hottest parts are yellow to white
    return V


def polar(F, at, q=4):
    """Coarse polar coordinates around a point of the picture: distance (parts of the height) and direction."""
    h, w_ = F.H // q, F.W // q; x, y = np.meshgrid((np.arange(w_) + .5) / h - at[0] * F.W / F.H, (np.arange(h) + .5) / h - at[1]); d = np.hypot(x, y) + 1e-3; return d, x / d, y / d


def ragged(F, at, rad, k, rough=.35):
    """Round mask with a torn edge: 1 around `at`, 0 beyond rad (parts of the picture height)."""
    d, c, q = polar(F, at); n = fbm(np.stack([c * 1.3 + k * 3.1, q * 1.3 - k, np.log(d) * 1.4 - k * .7], -1), 4); return cv2.resize(S(1.0, .55, d / rad + rough * n).astype(np.float32), (F.W, F.H))[..., None]


def heart(F, at, t, size=1.0):
    """The hottest part of the fire deep in the throat: white violet, red at its rim, with flames that run outwards."""
    d, c, q = polar(F, at); n = fbm(np.stack([c * 1.7 + 3, q * 1.7, np.log(d) * 1.6 - t * 5], -1), 5); d = d * (1 + 1.0 * n) / size; g = lambda s: np.exp(-(d / s) ** 1.7)[..., None]
    return cv2.resize((g(.040) * np.array([1.5, .75, 3.2]) + g(.075) * np.array([1.1, .22, .75]) + g(.15) * np.array([.42, .06, .02])).astype(np.float32), (F.W, F.H))


def finale(F, t):
    """The breath that ends the film, t seconds after it leaves the jaws, from back to front: the heart of the fire in the throat, puffs that rush out of it and past the lens (every third one violet), the fire that has hit the lens and spreads over it, soft tongues close to the glass and sparks. The supply stops after 1.6 s; what is left burns out in scraps."""
    if t <= 0: return
    P = np.asarray(skel("S10", F.t)["mouth"]); d = (P - F.pos) @ F.R.T; m = np.array([(F.cam.cx + F.fpx * d[0] / d[2]) / F.W, (F.cam.cy - F.fpx * d[1] / d[2]) / F.H]); on = float(S(0, .05, t) * S(1.80, 1.40, t)); at = m + (np.array([.5, .43]) - m) * float(S(.05, .45, t)) + .006 * on * np.array([np.sin(61 * t) + np.sin(37 * t + 1), np.sin(53 * t + 2) + np.sin(41 * t)]); T_ = np.ones((F.H, F.W, 1), np.float32); fine = min(1.0, 1080 / F.W); fl = flick(t, 3.0) * (1 + .7 * np.exp(-((t - HIT - .05) / .10) ** 2))

    def over(V, w=1.0): nonlocal T_; V = V * np.float32(w); F.fb[..., :3] = V[..., :3] + F.fb[..., :3] * (1 - V[..., 3:]); T_ = T_ * (1 - V[..., 3:])
    F.fb[..., :3] += heart(F, at, t, .6 + .4 * float(S(0, .4, t))) * np.float32(on * fl); puffs = []
    for j in range(13):
        a = t - .115 * j; s = .20 * np.exp((5.6 if j == 0 else 4.2) * a)
        if 0 < a and s < 2.8: puffs.append((s, j, a))
    for s, j, a in sorted(puffs):
        far = 1 - float(S(.15, .9, s)); vio = j % 3 == 1; c = at + s * .16 * np.array([np.sin(j * 2.4), .6 * np.cos(j * 1.7)]); over(sheet(F, 1.5 + 2.3 * (1 - np.exp(-4 * a)), s, c, roll=1.9 * j, flip=1 if j % 2 else -1, dens=.5, emis=(.09 + .30 * far ** 1.5) * (1.3 if vio else 1) * fl, violet=vio, seed=j) * ragged(F, c, .36 * s, j), float(S(0, .04, a) * S(2.8, 1.7, s)))
    k = 30 * (t - HIT); kick = max(0.0, t + IGNITE - STARE[2])          # the last burst of violet fire throws the smoke off the lens
    if k > 0 and kick < .15:
        over(sheet(F, k, 1 + 7 * kick, at, emis=(.17 - .08 * float(S(1.3, 1.9, t))) * fl, seed=14, scale=fine), float(S(.15, 0, kick))); near = S(.20, .48, polar(F, at)[0]).astype(np.float32)
        if k > 6: V = sheet(F, k - 5, 1.9, at, roll=.4, flip=-1, dens=.6, emis=.10 * fl, seed=15, scale=.2); over(cv2.GaussianBlur(V, (0, 0), .014 * F.H) * cv2.resize(near, (F.W, F.H))[..., None], .55 * float(S(1.75, 1.35, t)))
    F.veil = T_[..., 0]
    F.settle()
    for s in F.late or ():
        if callable(s): continue
        k = T_[np.clip(s["y0"].astype(int), 0, F.H - 1), np.clip(s["x0"].astype(int), 0, F.W - 1), 0]; s["col"] *= k[:, None]; s["a"] *= k
    F.zb = np.full_like(F.zb, 1e6); sparks(F, F.pos + d[2] * np.array([(at[0] * F.W - F.cam.cx) / F.fpx, (F.cam.cy - at[1] * F.H) / F.fpx, 1.0]) @ F.R, t)


def sparks(F, P, t, n=1100):
    """Glowing grains that the last breath throws at the lens: they start in the heart of the fire at P and streak past the camera."""
    r = np.random.default_rng(4245); t0 = r.uniform(0, 1.6, n); a = t - t0; v = 9 * np.exp(r.uniform(0, 1.1, n)); e = np.stack([r.normal(0, .34, n), r.normal(0, .42, n), np.ones(n)], 1); hot = r.uniform(.35, 1.1, n); size = .0016 * np.exp(r.normal(0, .55, n)); vio = r.random(n) < .12; u = (F.pos - P) / np.linalg.norm(F.pos - P); R = np.stack([np.cross(u, [0, 0, 1.0]), [0, 0, 1.0], u]); m = (a > .03) & (a < .7)
    if not m.any(): return
    F.late = F.late or []; V = (e @ R) * (v * np.exp(-1.2 * np.maximum(a, 0)))[:, None]; X = P + V * a[:, None]; h = hot * (1 - np.clip(a / .75, 0, 1)) ** .6; c = np.where(vio[:, None], np.stack([.62 * h, .16 * h ** 2, h], 1), Q.heat(h)) * 60; Q.draw(F, X[m], V[m], size[m], c[m], soft=.9, fade=.5, haze=False)


def cinders(F, t, t0=4.45, t1=6.3, n=520):
    """Embers that drift in front of the lens when the fire has burnt out, most of them specks, a few close ones soft discs; they cool and go out one after the other."""
    r = np.random.default_rng(4505); b = r.uniform(t0, t1 - .55, n); a = t - b; life = r.uniform(.6, 1.9, n); z = .55 * np.exp(r.uniform(0, 1, n) ** .6 * 2.6); x, y = r.uniform(-.34, .34, n) * z, r.uniform(-.62, .50, n) * z; p1, p2, w1 = r.uniform(0, 6.3, n), r.uniform(0, 6.3, n), r.uniform(1.0, 3.5, n); hot = .25 + .85 * r.random(n) ** 1.8; vio = r.random(n) < .22; up = r.uniform(.03, .30, n) * z ** .6; size = .0008 * np.exp(np.minimum(r.exponential(.55, n), 1.9)) * z ** .5; m = (a > 0) & (a < life)
    if not m.any(): return
    F.late = F.late or []; pos = lambda q: np.stack([x + .05 * z ** .5 * np.sin(w1 * q + p1) + .05 * q, y + up * q + .03 * z ** .5 * np.sin(1.3 * w1 * q + p2), z + .05 * np.sin(w1 * q)], 1) @ F.R + F.pos; X = pos(a); V = (pos(a + .01) - X) / .01; u = np.clip(a / life, 0, 1); h = hot * (1 - u) ** .8 * (.75 + .25 * np.sin(8 * a * w1 + p1)) * np.minimum(1, np.maximum(a, 0) / .15) * float(S(T.BLACK - 39.5, T.BLACK - 39.5 - .25, t)); c = np.where(vio[:, None], np.stack([.55 * h ** 1.2, .10 * h ** 1.6, h], 1), Q.heat(h)) * 60; Q.draw(F, X[m], V[m], size[m], c[m], soft=.9, near=.2, fade=.4, haze=False)


def stare(F):
    """What the dying fire leaves: two eyes and a glowing throat in the dark. Then the violet fire bursts out of the whole body once more and shows how large the dragon is, and the light goes out."""
    i, t0, tb, t1 = STARE; t = F.t; k = float(S(t0, t0 + .5, t) * S(t1, t1 - .16, t)) * (1 + .10 * np.sin(19 * t) * np.sin(7 * t + 1) + .35 * float(S(t1 - .45, t1 - .25, t)))
    if k <= 0: return
    b = float(S(tb, tb + .16, t)); G = C.Frame("S10", i, F.S); G.fb[:] = 0; G.zb[:] = 1e6; dragon(G, air=0, base=0, fire=.035 + .16 * np.exp(-(t - t0) / .35), violet=1.9 + 2.3 * b, maw=.05); st = Stage(); dragon_fire(st, "S10", sd.BURSTS["S10"][-1] + t - tb + .10, T.WIND["S10"], size=.72, emis=.095, lamp=240, drop=(0,), smoke=0, dens=.4, blow=1.35, pose=i / 30, press=.95 * float(S(tb, tb + .10, t))); G.ksun = G.ksky = .004; volumes(G, st, haze=False)
    q = 1 + .06 * (t - t0) / (t1 - t0) + .035 * b; M = np.array([[q, 0, (1 - q) * F.W * .5], [0, q, (1 - q) * F.H * .42]], np.float32); F.fb[..., :3] += cv2.warpAffine(G.fb[..., :3], M, (F.W, F.H), flags=cv2.INTER_LINEAR) * k


def s10(F):
    t, g = F.t, F.t + 39.5; q = t - IGNITE; F.late = []
    if g >= T.BLACK - 1e-6: F.black = True; return
    if q < .60: s10_scene(F, t, g); F.fb[..., :3] *= float(S(.60, .44, q))          # the scene sinks behind the fire
    elif t > STARE[1]: stare(F)
    finale(F, q); cinders(F, t)


def s10_scene(F, t, g):
    s = sd.state("S10", t); boom = float(S(2.85, 3.15, t))
    ember_sky(F, "sky_S09", t + 4); gn = blaze(F, 2.0, .46); gn.update(violet=.26 * s["glow"] * (1 + .7 * s["press"]), maw=.10 * s["maw"] * flick(t, 5) + .50 * boom * flick(t, 7)); bg, zb = F.fb.copy(), F.zb.copy(); plate(F, "P10", gn); fade_top(F, "P10", bg, zb); dragon(F, air=.5, fire=.075, violet=.95 + .55 * s["press"], maw=.30 + .25 * boom); st = Stage(); village_fire(st, "S10", t, houses=(0, 1, 2, 3, 4, 5, 6, 7), dens=.5, emis=.6); columns(st, g, ((-24, 205, .42, 70), (30, 200, .42, 140)), .55); dust_at(st, t, .28, -1.95, 151.3, 1.0, .42, .5, SOOTY); dust_at(st, t, .29, 3.75, 150.3, 1.0, .42, 2.2, SOOTY); dragon_fire(st, "S10", t, T.WIND["S10"], size=.72, emis=.18, lamp=240, drop=(0,), blow=1.35); snort(st, "S10", t, S(2.2, 1.7, t)) if t < 2.2 else None
    V = volumes(F, st); shimmer(F, V); c = loose("S10"); li = skylight(F) + FIRE * (.7 + 6 * boom); Q.clods(F, c["clod1"], F.f, li); Q.clods(F, c["clod2"], F.f, li); Q.embers(F, c["ember"], F.f, gain=30); Q.embers(F, c["spark"], F.f, gain=16, violet=True); Q.embers(F, c["jet"], F.f, gain=24, violet=True) if "jet" in c else None; Q.flakes(F, c["ash"], F.f, li * .6)


SCENE = dict(S01=s01, S02=s02, S03=s03, S04=s04, S05=s05, S06=s06, S07=s07, S08=s08, S09=s09, S10=s10)


def picture(shot, f, S_=1.0, **kw):
    """Finished frame f of a shot, uint8 RGB."""
    F = C.Frame(shot, f, S_); F.black = False; SCENE[shot](F); return np.zeros((F.H, F.W, 3), np.uint8) if F.black else F.finish(**kw)


def main():
    a = argparse.ArgumentParser(); a.add_argument("shot"); a.add_argument("--frames", default="0"); a.add_argument("--scale", type=float, default=.5); a.add_argument("--people"); a.add_argument("--dragon"); a.add_argument("--out", default="/home/user/work/tests/scene"); a.add_argument("--mp4"); a.add_argument("--crf", type=int, default=18); a.add_argument("--preset", default="fast"); a.add_argument("--skip", action="store_true"); a = a.parse_args(); os.makedirs(a.out, exist_ok=True)
    if a.people: LAYERS["people"] = a.people
    if a.dragon: LAYERS["dragon"] = a.dragon
    fr = [int(v) for v in a.frames.split(",")] if ":" not in a.frames else list(range(*[int(v) for v in a.frames.split(":")])); e = C.encoder(a.mp4, a.scale, a.crf, a.preset) if a.mp4 else None
    for f in fr:
        p = f"{a.out}/{a.shot}_{f:04d}.jpg"
        if a.skip and not e and os.path.exists(p): continue
        t = time.time(); im = picture(a.shot, f, a.scale); print(a.shot, f, round(time.time() - t, 2), "s", flush=True)
        if e: e.stdin.write(im.tobytes())
        else: C.save_jpg(p, im, 94)
    if e: e.stdin.close(); sys.exit(e.wait())


if __name__ == "__main__": main()
