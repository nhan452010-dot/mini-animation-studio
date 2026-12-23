"""The dragon: a wyvern (two hind legs, arms that are the wings). Rest-pose modelling, bindings and per-frame deformation.
World units are metres; wingspan about 68 m. Rest pose: spine straight along x (tail tip -34, head joint 16.8), y left, z up, legs standing;
wings are generated from pose angles in flight, or from a wrist planted on the ground. Everything is numpy; Blender only receives vertex positions and velocities.
Proportions follow the owner's reference photo: arm 0.30, inner finger 0.55 and leg 0.33 of the half span, deep chest, lean waist, long heavy tail, mane of spikes."""
import numpy as np
from lib.geo import norm, fbm, smooth, tube, rot, grid_quads
from lib.sdf import SDF, vertex_normals, smooth_mesh, poisson_on_mesh
from assets import dragon_head as dh, dragon_skin as ds

SKIN, HORN, TOOTH, EYEM, FLESH, SCALE, MANE, MEMBRANE = range(8)
X0, X1 = -34.0, 16.8
SECT = np.array([[-34, 0, .06, .06], [-30, 0, .21, .23], [-26, 0, .41, .45], [-22, 0, .63, .69], [-18, 0, .85, .94], [-14, 0, 1.06, 1.18], [-11, 0, 1.24, 1.40], [-8.5, -.02, 1.44, 1.64], [-6.2, -.05, 1.62, 1.86], [-4.0, 0, 1.50, 1.78], [-1.8, -.02, 1.42, 1.76],
                 [.6, -.28, 1.70, 2.20], [2.8, -.58, 2.06, 2.68], [4.6, -.62, 2.10, 2.74], [6.3, -.34, 1.80, 2.28], [8.0, 0, 1.44, 1.74], [9.7, .10, 1.19, 1.38], [11.7, .10, 1.02, 1.16], [13.7, .05, .92, 1.04], [15.5, 0, .85, .96], [16.8, 0, .80, .90]])
HIND = np.array([[-5.0, 1.72, -.7], [-2.8, 2.55, -3.85], [-6.2, 2.65, -6.3], [-5.25, 2.65, -8.25]])          # hip, knee, hock, ankle
WS = np.array([4.3, 1.65, 1.40]); LH, LF = 4.9, 6.9; LFIN = (23.0, 22.6, 21.4, 18.6)                       # shoulder, upper arm, forearm, fingers
FAN = np.array([0., .60, 1.18, 1.92]); BEND = np.array([[.18, .28], [.30, .26], [.42, .16], [.10, -.08]])      # spread angles of the fingers; turn at their two joints
ROOT = np.array([-2.7, 1.28, .50]); NAPE = np.array([7.2, 1.10, .95])                                       # where the wing web leaves the flank and the neck
I3 = np.eye(3); _y = lambda a: rot((0, 1, 0), a)
WOUNDS = [  # centre, radii, axes, strength (rest space, asymmetrical on purpose)
    ((7.0, .55, -1.95), (.95, .85, .70), _y(.5), 1.0),
    ((2.6, 2.05, -.8), (.24, .55, 1.25), _y(.32), 1.0), ((1.35, 1.95, -.9), (.22, .55, 1.05), _y(.30), .95), ((.15, 1.70, -.7), (.19, .5, .80), _y(.34), .85),
    ((2.2, -2.05, -.6), (.70, .60, .62), I3, 1.0), ((.3, -1.75, -.9), (.20, .5, .95), _y(.3), .9), ((4.7, 2.35, -1.5), (.36, .55, .80), _y(-.25), .95), ((5.0, -2.25, -1.7), (.60, .55, .55), I3, .95),
    ((9.4, 1.08, .05), (.62, .4, .30), _y(-.3), .9), ((11.9, .92, -.10), (.42, .35, .22), _y(.3), .8), ((14.0, .80, .15), (.36, .3, .20), I3, .75), ((8.7, -1.28, -.2), (.50, .4, .42), I3, .95), ((11.2, -.92, .2), (.60, .35, .20), _y(.25), .85), ((13.6, -.80, -.1), (.34, .3, .24), I3, .75),
    ((-4.6, 3.05, -1.9), (.80, .6, .58), _y(.6), .9), ((-4.4, -3.05, -1.5), (.58, .6, .80), I3, .95), ((-10.3, 1.18, .1), (.7, .4, .26), I3, .8), ((-13.4, -1.02, .05), (.65, .35, .22), I3, .75), ((-17.8, .80, .1), (.65, .3, .18), I3, .7), ((-22.5, -.55, .05), (.6, .25, .15), I3, .65),
    ((4.8, .9, 1.75), (.5, .4, .3), I3, .7), ((-1.8, -.7, 1.45), (.6, .4, .3), I3, .75)]
ARMW = [((2.1, .35, .55), (.75, .5, .26), I3, .85), ((6.3, -.25, .50), (.65, .45, .22), I3, .75), ((9.3, .20, -.35), (.55, .4, .20), I3, .7)]


def zc(x): return np.interp(x, SECT[:, 0], SECT[:, 1])
def ry(x): return np.interp(x, SECT[:, 0], SECT[:, 2])
def rz(x): return np.interp(x, SECT[:, 0], SECT[:, 3])


# ---------------------------------------------------------------- implicit shapes
def trunk_sdf():
    s = SDF()
    for a, b in zip(SECT[:-1], SECT[1:]):
        q = .5 * (a[2] / a[3] + b[2] / b[3]); s.cone((a[0], 0, a[1]), (b[0], 0, b[1]), a[3], b[3], .25, s=(1, q, 1))
    s.ell((4.3, 1.15, -1.75), (2.7, 1.20, 1.45), .50); s.cone((6.3, 0, -2.28), (3.0, 0, -2.85), .50, .42, .45).cone((3.0, 0, -2.85), (-1.2, 0, -1.35), .42, .20, .50)      # breast muscles that beat the wings, keel
    s.cone((5.3, 1.45, .35), (3.2, 1.25, 1.55), .92, .70, .40); s.ell((4.2, 1.70, 1.15), (1.65, 1.0, 1.10), .45)                                                   # shoulder blade, shoulder
    s.cone((3.1, 1.60, .70), (-3.4, 1.22, .15), .86, .44, .40); s.ell((-5.3, 1.60, -.60), (2.1, 1.05, 2.0), .45)                                                   # back muscle, haunch
    s.cone((6.8, .92, -.45), (13.2, .56, -.25), .74, .40, .35); s.cone((7.4, 0, -1.30), (15.6, 0, -.70), .58, .30, .35)                                              # neck strands, throat
    s.cone((-34, 0, .05), (-18, 0, .80), .05, .20, .10).cone((-18, 0, .80), (-8, 0, 1.55), .20, .28, .14).cone((-8, 0, 1.55), (4, 0, 2.10), .28, .32, .16).cone((4, 0, 2.10), (9.5, 0, 1.42), .32, .24, .16).cone((9.5, 0, 1.42), (16.8, 0, .88), .24, .16, .12)      # spine ridge
    return s


def leg_sdf(s):
    H = HIND
    s.cone(H[0], H[1], 1.52, .90, .42).cone(H[1], H[2], .90, .46, .26).cone(H[2], H[3], .46, .54, .16)
    s.ell(H[0] * .52 + H[1] * .48 + [.55, .12, 0], (1.02, .88, 1.55), .32); s.ell(H[0] * .45 + H[1] * .55 + [-.72, .05, -.1], (.74, .74, 1.28), .32)       # thigh, front and back
    s.ell(H[1] * .74 + H[2] * .26 + [-.14, .05, -.1], (.86, .70, 1.02), .26); s.ell(H[1] + [.28, 0, .05], (.50, .50, .50), .2); s.ell(H[2] + [-.28, 0, .12], (.34, .30, .46), .16)       # calf, knee, heel
    s.cone(H[2] + [-.15, 0, -.3], H[3] + [-.12, 0, .3], .20, .22, .15)
    return s


def _wounds(s, W, scale=.78):
    s.mirror = False
    for c, r, R, st in W: s.ell(c, np.array(r) * scale * np.array([1, .72, 1]), .12, op=-1, R=np.asarray(R))
    return s


# ---------------------------------------------------------------- binding
def seg_param(p, a, b):
    d = b - a; return ((p - a) @ d) / (d @ d)


NB = 1 + 2 * 3          # spine, then left and right x (thigh, shank, foot shank)


def leg_id(side, i): return 1 + (0 if side > 0 else 3) + i


def bind(P):
    """Skin weights (n, NB) for points of the trunk mesh."""
    n = len(P); W = np.zeros((n, NB)); W[:, 0] = 1; J = HIND; Q = np.stack([P[:, 0], np.abs(P[:, 1]), P[:, 2]], 1); st = trunk_sdf().eval(Q); s = SDF(); s.cone(J[0], J[1], 1.50, .90, .2).cone(J[1], J[2], .90, .46, .2).cone(J[2], J[3], .46, .54, .2); sl = s.eval(Q); far = np.abs(Q[:, 0] - J[0, 0]) < 4.8
    wl = smooth(-.60, .80, st - sl) * far; t0 = seg_param(Q, J[0], J[1]); wl = np.maximum(wl, smooth(.70, .95, t0) * far * smooth(.60, .12, sl) * smooth(.12, .60, st)) * smooth(-.25, .35, t0) * smooth(.05, .75, Q[:, 1])      # the belly itself never follows a leg
    bis1 = norm(norm(J[2] - J[1]) + norm(J[1] - J[0])); a = smooth(-.65, .65, (Q - J[1]) @ bis1); bis2 = norm(norm(J[3] - J[2]) + norm(J[2] - J[1])); b = smooth(-.36, .36, (Q - J[2]) @ bis2) * a
    for side in (1, -1):
        w = wl * (np.sign(P[:, 1]) == side)
        for i, ww in enumerate(((1 - a), a - b, b)): W[:, leg_id(side, i)] = w * ww
        W[:, 0] -= w
    return np.clip(W, 0, 1)


# ---------------------------------------------------------------- rest-pose build
FOOT = [(a, (.55, .82, .66), (.31, .25, .21, .175), 1.16, .160) for a in (-.46, -.02, .44)] + [(2.95, (.30, .52, .44), (.25, .21, .18, .145), .80, .125)]      # toes: direction, lengths, radii, claw length and radius
HAND = [(-.52, (.46, .42, .34), (.27, .22, .19, .16), 1.02, .140), (.02, (.55, .52, .40), (.33, .27, .23, .20), 1.55, .190), (.60, (.46, .42, .34), (.27, .22, .19, .16), 1.02, .140)]


def paw(spec, h=.034, palm=(.60, .55, .44), k=1.24, hook=.52, shank=.42):
    """Clawed foot in its own frame: joint at the origin, toes along +x, sole at z=-.62. Bones: 0 palm, then 2 per toe."""
    T = []; s = SDF(mirror=False); s.ell((.12, 0, -.12), palm, .1); s.cone((0, 0, .55), (.05, 0, -.1), shank, shank, .2)
    for a, L, r, cl, cr in spec:
        d = np.array([np.cos(a), np.sin(a), 0]); p0 = d * L[0] + [.10, 0, -.16]; p1 = p0 + d * L[1] * .92 + [0, 0, -.06]; p2 = p1 + d * L[2] * .9 + [0, 0, -.18]; s.cone((.1, 0, -.12), p0, .36, r[0], .14); s.cone(p0, p1, r[0], r[2], .08); s.cone(p1, p2, r[2], r[3], .06); s.ell(p1 + [0, 0, .05], (r[2] * 1.18,) * 3, .05); s.ell(p0 + [0, 0, .06], (r[0] * 1.12,) * 3, .05); T.append((p0, p1, p2, d, cl, cr))
    V, F = s.mesh((-1.4, -1.45, -.75), (2.6, 1.45, .75), h, lambda p: .022 * fbm(p * 5, 3)); V = smooth_mesh(V, F, 1); V[:, 2] = np.maximum(V[:, 2], -.60); nb = 1 + 2 * len(spec); W = np.zeros((len(V), nb)); W[:, 0] = 1
    for i, (p0, p1, p2, d, cl, cr) in enumerate(T):
        lat = np.linalg.norm(np.cross(V - p0, d)[:, 2:], axis=1); near = smooth(.36, .24, lat) * ((V - p0) @ d > -.35); a = smooth(-.22, .22, (V - p0) @ d) * near; b = smooth(-.16, .16, (V - p1) @ d) * near; W[:, 1 + 2 * i] += a - b; W[:, 2 + 2 * i] += b; W[:, 0] -= a
    W = np.clip(W, 0, 1); W /= W.sum(1, keepdims=True); C = []
    for i, (p0, p1, p2, d, cl, cr) in enumerate(T):
        sg = np.linspace(0, 1, 16); pt = p2 - d * .10 + np.outer(sg * cl * .92, d) + np.outer((.16 * np.sin(sg * 2.2) - hook * sg ** 2.1) * cl, [0, 0, 1.]); R = cr * (1 - sg) ** .72 + .006; v, t, q = tube(pt, np.stack([R * .72, R * 1.15], 1), 12, ref=(0, 0, 1)); C.append((v * k, t, q, np.concatenate([np.repeat(sg, 12), [0, 1]]), 2 + 2 * i))
    return dict(V=V * k, F=F, W=W, claws=C, joints=np.array([[t[0], t[1]] for t in T]) * k, axis=np.array([norm(np.cross(t[3], [0, 0, 1.])) for t in T]))


def scale_block(P, M, S, flow, rng, hp, aspect=None, sink=.015, lift0=(-.02, .08), tmpl=None, belly=0., dors=0.):
    TV, TQ, te, ta, tc = tmpl or ds.template(); n, m = len(P), len(TV); X, Y, Z = ds.frames_on(P, M, flow, rng); sz = S * (1 - .30 * hp); a = rng.uniform(.86, 1.14, n) if aspect is None else aspect * rng.uniform(.90, 1.10, n); L = ds.place(TV, np.zeros((n, 3)), np.tile([1., 0, 0], (n, 1)), np.tile([0, 1., 0], (n, 1)), np.tile([0, 0, 1.], (n, 1)), sz, a, rng.uniform(*lift0, n) + .38 * hp).reshape(n, m, 3)
    rep = lambda v: np.repeat(np.broadcast_to(np.asarray(v, float), n), m)
    return dict(P=P - M * sink, X=X, Y=Y, Z=Z, L=L, Q=ds.tile(TQ, n, m), rnd=rep(rng.uniform(0, 1, n)), edge=np.tile(te, n), along=np.tile(ta, n), acr=np.tile(tc, n), heat=rep(hp), belly=rep(belly), dors=rep(dors), rest=(P[:, None] + L[..., :1] * X[:, None] + L[..., 1:2] * Y[:, None] + L[..., 2:] * Z[:, None]).reshape(-1, 3))


def belly_plates(V, N, W, heat, rng):
    """Broad overlapping plates across throat, chest, belly and the underside of the tail, laid in staggered rows like brickwork. Returns the scale block and a function that tells which part of the ventral arc (x, angle from straight down) they cover."""
    from scipy.spatial import cKDTree
    R = lambda x: .5 * (ry(x) + rz(x)); pitch = lambda x: .105 + .082 * rz(x); half = lambda x: np.interp(x, [-34, -12, -7, -1.5, 1.5, 7, 12, 16.8], [.95, .92, .55, .60, .84, .92, .98, .98]) * R(x); x, y, z = V.T; ang = np.arctan2(np.abs(y), -(z - zc(x))); k = np.nonzero((ang < 1.3) & (W[:, 0] > .6))[0]; tree = cKDTree(np.stack([x[k], np.sign(y[k]) * ang[k] * R(x[k])], 1)); pts, i, q = [], 0, 16.3
    while q > -33.2:
        p, h = float(pitch(q)), float(half(q)); n = max(2, int(round(2 * h / (2.45 * p)))) + i % 2; w = 2 * h / (n - i % 2)
        for j in range(n): c = (j - (n - 1) / 2) * w; pts.append((q + rng.normal(0, .05) * p, c + rng.normal(0, .03) * w, p, w * (1. if abs(c) < h - .3 * w else .62)))
        q -= p; i += 1
    pts = np.array(pts); d, m = tree.query(pts[:, :2], k=6); ok = (d[:, 0] < .16) & (heat[k[m[:, 0]]] < .88); pts, m = pts[ok], k[m[ok]]; P = V[m].mean(1); M = norm(N[m].mean(1)); S = pts[:, 2] / .92 * rng.uniform(.94, 1.06, len(pts)); hp = heat[m].mean(1); B = scale_block(P, M, S, np.tile([-1., 0, 0], (len(P), 1)), rng, hp, aspect=pts[:, 3] * 1.10 / (1.2 * S), lift0=(-.03, .03), belly=.75, tmpl=ds.template(crown=.07, keel=.0, tip=.50, width=(.84, .96, 1.0, .97, .84)))
    B["L"][..., 2] -= B["L"][..., 0] ** 2 / (2 * R(P[:, 0]))[:, None] * .9; B["rest"] = (B["P"][:, None] + B["L"][..., :1] * B["X"][:, None] + B["L"][..., 1:2] * B["Y"][:, None] + B["L"][..., 2:] * B["Z"][:, None]).reshape(-1, 3); return B, lambda x, a: a * R(x) < half(x) - .30 * pitch(x)


def join(A, B):
    """Two scale blocks with the same template size as one."""
    n = A["L"].shape[0] * A["L"].shape[1]; return {k: np.concatenate([A[k], B[k] + n if k == "Q" else B[k]]) for k in A}


class Spikes:
    """Rigid horns and thorns: anchor point plus local mesh, moved with the frame of the skin below them."""

    def __init__(self): self.P, self.L, self.T, self.Q, self.u, self.mat, self.pale = [], [], [], [], [], [], []

    def add(self, p, d, L, r, curve=(-.35, 0, .05), flat=.42, side=(0, 0, 1), n=10, seg=12, mat=HORN, pale=0.):
        v, t, q, u = dh.spike((0, 0, 0), d, L, r, n, seg, curve, flat, side); self.P.append(np.asarray(p, float)); self.L.append(v); self.T.append(t); self.Q.append(q); self.u.append(u); self.mat.append(mat); self.pale.append(pale)

    def dict(self): return dict(P=np.array(self.P), L=self.L, T=self.T, Q=self.Q, u=self.u, mat=self.mat, pale=self.pale)


def trunk_spikes(rng):
    S = Spikes(); x = 8.2; f_ = lambda x: np.interp(x, [-33, -24, -10, 0, 5, 9], [.24, .62, 1.05, 1.35, 1.50, 1.45])
    while x > -31.5:      # ridge along the back, paired side rows, and saw-like spines on both edges of the tail
        f = f_(x); S.add((x, 0, zc(x) + rz(x)), (-.66, 0, 1), f * rng.uniform(.90, 1.10), .16 * f + .05)
        for sg in (1, -1):
            a = .58; S.add((x - .35, sg * np.sin(a) * ry(x) * 1.03, zc(x) + np.cos(a) * rz(x)), (-.75, sg * .65, .75), f * .55 * rng.uniform(.85, 1.15), .075 * f + .03, flat=.6)
            if x < -7: a = 1.50 + rng.normal(0, .06); S.add((x - .2, sg * np.sin(a) * ry(x) * .98, zc(x) + np.cos(a) * rz(x)), (-.95, sg * 1.0, .10), (.35 + .62 * f) * rng.uniform(.85, 1.15), .085 * f + .035, curve=(-.35, 0, .06), flat=.55)
        x -= .50 + .42 * f
    for x in np.arange(16.3, 8.3, -.47):      # mane: rings of long swept spikes, longest behind the head
        k = (x - 8.3) / 8.0; n = 7 if k > .45 else 5
        for j, a in enumerate(np.linspace(-1.22, 1.22, n)):
            a = a + rng.normal(0, .07); L = (1.15 + 1.30 * k ** .7) * (1 - .42 * abs(a) / 1.22) * rng.uniform(.85, 1.15); q = (x + rng.normal(0, .08), np.sin(a) * ry(x) * .98, zc(x) + np.cos(a) * rz(x) * .98); S.add(q, (-.92, .62 * np.sin(a), .60 * np.cos(a) + .06), L, .050 + .036 * L, curve=(-.30, 0, -.06), flat=.60, n=8, seg=10, mat=MANE)
    for sg in (1, -1):
        m = np.array([1, sg, 1.])
        for p, d, L, r in (((5.7, 2.55, .75), (-.5, .9, .6), 1.55, .25), ((5.0, 2.70, .1), (-.6, .95, .2), 1.15, .20), ((6.4, 2.15, .55), (-.4, .8, .8), 1.05, .18), ((3.4, 2.35, 1.6), (-.7, .6, .8), 1.2, .19), ((-5.6, 2.95, -.3), (-.7, .85, .45), 1.25, .22), ((-6.3, 2.70, -.9), (-.8, .75, .25), .95, .17), ((-4.6, 3.15, -1.0), (-.6, .9, .3), .9, .16),
                           ((-2.15, 2.65, -3.6), (.80, .45, .40), 1.10, .20), ((-2.4, 2.95, -3.1), (.5, .8, .5), .75, .14), ((-6.75, 2.65, -6.1), (-1, .1, .30), 1.20, .18), ((-6.35, 2.70, -5.4), (-1, .2, .35), .8, .14), ((-6.1, 2.70, -7.0), (-1, .1, .1), .6, .11)):
            S.add(np.array(p) * m, np.array(d) * m, L, r, curve=(-.25, 0, .15), flat=.7)
        for i in range(9): x = 5.4 - 1.05 * i; a = 1.75 + .25 * np.sin(2.3 * i); S.add((x, sg * np.sin(a) * ry(x) * 1.04, zc(x) + np.cos(a) * rz(x)), (-.9, sg * .8, .1), rng.uniform(.45, .8), .10, flat=.65)
    for i, (dy, dz) in enumerate(((0, .9), (.85, .2), (-.85, .2), (0, -.8), (.55, .75), (-.55, .75))): S.add((-32.6 - .12 * i, 0, 0), (-.85, dy, dz), 1.7 - .12 * i, .16, curve=(-.3, 0, 0), flat=.55)
    return S


def arm(rng, dens, h):
    """The arm in its own rest frame: shoulder at x=0, elbow at LH, wrist at LH+LF; y towards the leading edge, z dorsal."""
    s = SDF(mirror=False); e, w = LH, LH + LF; s.chain([(-.9, 0, 0), (1.5, -.02, 0), (3.6, -.04, 0), (e, 0, 0), (e + 1.8, 0, 0), (e + 4.6, 0, 0), (w + .2, 0, 0)], [.94, .92, .68, .60, .64, .45, .45], .25); s.ell((1.9, -.38, .05), (1.7, .70, .74), .35); s.ell((1.9, .34, -.10), (1.5, .54, .62), .35); s.ell((e, -.52, 0), (.52, .48, .46), .22); s.ell((e + 1.9, .08, -.05), (1.7, .66, .68), .35); s.cone((e + .4, .46, .12), (w - .3, .40, .10), .20, .17, .18); s.ell((w, .02, 0), (.72, .62, .56), .25)
    s = _wounds(s, ARMW, .7); v, f = s.mesh((-2.1, -1.55, -1.35), (w + 1.2, 1.35, 1.35), h, lambda p: .045 * fbm(p * 1.5, 3) + .02 * fbm(p * 5 + 3, 2)); v = smooth_mesh(v, f, 1); n = vertex_normals(v, f); ht = ds.heat_field(v, ARMW, 4.0); size = np.interp(v[:, 0], [0, 3, e, w], [.225, .20, .17, .15]) / np.sqrt(dens)
    P, M, S, tt, bb = poisson_on_mesh(v, f, n, size, rng, mask=((ht < .88) & (v[:, 0] > -.6)).astype(float)); hp = (ht[f[tt]] * bb).sum(1); B = scale_block(P, M, S, np.tile([1., -.12, 0], (len(P), 1)), rng, hp, dors=.55 * smooth(-.1, .5, M[:, 2])); K = Spikes()
    for p, d, L, r in (((e - .1, -.85, .1), (-.1, -1, .25), 1.45, .23), ((e - .75, -.80, .2), (-.3, -1, .4), .85, .15), ((e + .1, -.60, .45), (.1, -.7, .8), .75, .14), ((w - .3, -.1, .50), (-.5, -.2, 1), .80, .15), ((w - 1.2, .1, .50), (-.5, .1, 1), .55, .11)): K.add(p, d, L, r, curve=(-.1, 0, .1), flat=.7)
    for i in range(9): x = .9 + 1.18 * i; K.add((x, .62 - .015 * x, .42), (-.55, .75, .55), rng.uniform(.40, .72), .095, curve=(-.3, 0, 0), flat=.65)
    return dict(V=v, F=f, heat=ht, scales=B, spikes=K.dict())


def build(h=.06, seed=3, dens=1.0, log=print):
    rng = np.random.default_rng(seed); D = {}
    s = leg_sdf(trunk_sdf()); s.mirror = True; P = np.array(s.p); body = _wounds(s, WOUNDS); full = SDF(mirror=False)
    for q in P:      # fold legs and muscles by hand because the wounds are not mirrored
        full.p.append(q.copy())
        if abs(q[3]) > .02 or abs(q[18]) > 1e-3 or abs(q[21]) > 1e-3: r = q.copy(); r[3] *= -1; r[18] *= -1; r[21] *= -1; full.p.append(r)
    full.p += body.p[len(P):]

    def disp(p):
        x, y, z = p[:, 0], np.abs(p[:, 1]), p[:, 2]; rib = np.sin(3.1 * x + .9 * z) * smooth(-2.8, -1.2, x) * smooth(3.6, 2.2, x) * smooth(1.0, 1.5, y) * smooth(-2.6, -1.8, z); fold = np.sin(4.2 * x + 1.5 * fbm(p * .8, 2)) * smooth(6.5, 9.0, x) * smooth(.2, -.5, z - zc(x)); return .055 * fbm(p * 1.1, 4) + .050 * rib + .028 * fold + .03 * fbm(p * 4.0 + 5, 3)
    V, T = full.mesh((-34.3, -4.1, -8.7), (17.1, 4.1, 2.9), h, disp); V = smooth_mesh(V, T, 1); N = vertex_normals(V, T); log("trunk", len(V), len(T)); heat = ds.heat_field(V, WOUNDS); W = bind(V); D["trunk"] = dict(V=V, T=T, W=W, heat=heat)
    # scales over the whole body; the belly carries broader ones that overlap like roof tiles
    y, z, x = np.abs(V[:, 1]), V[:, 2], V[:, 0]; ang = np.arctan2(y, -(z - zc(x))); legz = 1 - W[:, 0]; belly = smooth(1.05, .75, ang) * (legz < .4); size = (.092 + .070 * rz(x)) * (1 + .40 * smooth(.35, 1.0, (z - zc(x)) / rz(x))) * (1 + .06 * belly); size = np.where(legz > .5, .200 - .070 * smooth(-3.0, -8.5, z), size); joint = np.minimum(np.linalg.norm(np.stack([x, y, z], 1) - HIND[1], axis=1), np.linalg.norm(np.stack([x, y, z], 1) - HIND[2], axis=1)); size = np.clip(size, .080, .44) / np.sqrt(dens) * (.76 + .24 * smooth(.4, 1.3, joint))
    plates, covered = belly_plates(V, N, W, heat, rng); mask = (heat < .88) & (z > -8.15) & (x < 16.6) & ~(covered(x, ang) & (legz < .4)); Ps, Ms, Ss, t, b = poisson_on_mesh(V, T, N, size, rng, mask=mask.astype(float)); at = lambda a: (a[T[t]] * b).sum(1); hp = at(heat); wl = at(W[:, 0]); bl = at(belly.astype(float)); flow = np.tile([-1., 0, 0], (len(Ps), 1)); down = np.tile([-.25, 0, -1.], (len(Ps), 1)); k = (1 - wl)[:, None]; flow = flow * (1 - k) + down * k
    B = scale_block(Ps, Ms, Ss, flow, rng, hp, aspect=1 + .16 * bl, belly=bl, dors=smooth(-.2, .9, Ms[:, 2]) * (wl > .5)); B = join(B, plates); B["W"] = bind(B["P"]); D["scales"] = B; log("body scales", len(Ps), "plates", len(plates["P"]))
    K = trunk_spikes(rng).dict(); K["W"] = bind(K["P"]); D["spikes"] = K; log("spikes", len(K["P"]))
    for nm, sp, kw in (("hfoot", FOOT, {}), ("hand", HAND, dict(palm=(.72, .62, .50), k=1.16, hook=.60, shank=.40))):
        f = paw(sp, **kw); Nf = vertex_normals(f["V"], f["F"]); sz = (.150 - .055 * smooth(.6, 2.0, np.abs(f["V"][:, 0]))) / np.sqrt(dens); Pf, Mf, Sf, tt, bb = poisson_on_mesh(f["V"], f["F"], Nf, sz, rng, mask=(Nf[:, 2] > -.55).astype(float) * (f["V"][:, 2] < .62)); d = norm(Pf * [1, 1, 0] + [1e-3, 0, 0]) * [1, 1, 0] + np.array([0, 0, -.8]) * smooth(.1, .5, Pf[:, 2:]); f["scales"] = scale_block(Pf, Mf, Sf, d, rng, np.zeros(len(Pf))); f["scales"]["W"] = (f["W"][f["F"][tt]] * bb[..., None]).sum(1); D[nm] = f
    D["arm"] = arm(rng, dens, .055 if h < .1 else .09); log("arm scales", len(D["arm"]["scales"]["P"]))
    H, J = dh.build(.026 if h > .05 else .020)
    HW = [((.42, .82, -.30), (.27, .30, .20), _y(.35), .92), ((.42, -.82, -.30), (.27, .30, .20), _y(.35), .92), ((-.95, .5, .30), (.42, .5, .20), I3, .85), ((-.95, -.45, .45), (.42, .5, .20), I3, .85), ((2.72, .42, .09), (.36, .16, .045), _y(.06), .66), ((2.60, -.42, .10), (.42, .16, .045), _y(.06), .66), ((.75, .60, .74), (.30, .2, .08), _y(.25), .55), ((1.1, -.62, .72), (.28, .2, .08), _y(.25), .55)]
    for G, site in zip((H, J), dh.scale_sites(H, J, rng)):
        nm, v, t_, n_, sz, mk = site; ht = ds.heat_field(v, HW); G.A["heat"][0] = np.maximum(G.A["heat"][0], ht * mk); Pf, Mf, Sf, tt, bb = poisson_on_mesh(v, t_, n_, sz * .70 / np.sqrt(dens), rng, mask=mk * (ht < .88)); hp = (ht[t_[tt]] * bb).sum(1); b = scale_block(Pf, Mf, Sf, np.tile([-1., 0, .10], (len(Pf), 1)), rng, hp, sink=.010, dors=.7 * smooth(.2, .9, Mf[:, 2])); log(nm, "scales", len(Pf)); G.add(b["rest"], quads=b["Q"], mat=SCALE, rnd=b["rnd"], edge=b["edge"], along=b["along"], acr=b["acr"], heat=b["heat"], dors=b["dors"])
        v_, T_, Q_, TM, QM, A = G.arrays(); v_ = v_ * [1, dh.NARROW, 1]; D[nm] = dict(V=v_, T=T_, Q=Q_, TM=TM, QM=QM, A=A)
    return D


# ---------------------------------------------------------------- posing
def Rz(a): c, s = np.cos(a), np.sin(a); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.]])
def Ry(a): c, s = np.cos(a), np.sin(a); return np.array([[c, 0, s], [0, 1., 0], [-s, 0, c]])
def Rx(a): c, s = np.cos(a), np.sin(a); return np.array([[1., 0, 0], [0, c, -s], [0, s, c]])


class Spine:
    """Curve through local pitch (nose up +), yaw (left +) and roll stations; exact arc length."""

    def __init__(self, pos, R, stations, anchor=1.0, n=260):
        from scipy.interpolate import PchipInterpolator
        st = np.array(sorted(stations)); x = np.linspace(X0 - .5, X1 + .5, n); f = PchipInterpolator(st[:, 0], st[:, 1:], extrapolate=True)(np.clip(x, st[0, 0], st[-1, 0])); cp, sp, cy, sy, cr, sr = np.cos(f[:, 0]), np.sin(f[:, 0]), np.cos(f[:, 1]), np.sin(f[:, 1]), np.cos(f[:, 2]), np.sin(f[:, 2]); M = np.empty((n, 3, 3)); t = np.stack([cp * cy, cp * sy, sp], 1); l = np.stack([-sy, cy, 0 * cy], 1); u = np.cross(t, l); M[:, :, 0] = t; M[:, :, 1] = l * cr[:, None] + u * sr[:, None]; M[:, :, 2] = -l * sr[:, None] + u * cr[:, None]; M = np.asarray(R)[None] @ M
        dx = x[1] - x[0]; C = np.concatenate([np.zeros((1, 3)), np.cumsum(.5 * (M[1:, :, 0] + M[:-1, :, 0]) * dx, 0)]); i = np.interp(anchor, x, np.arange(n)); k = int(i); C = C - (C[k] * (1 - i + k) + C[k + 1] * (i - k)) + pos; self.x, self.C, self.M, self.dx = x, C, M, dx

    def frame(self, s):
        i = np.clip((np.asarray(s, float) - self.x[0]) / self.dx, 0, len(self.x) - 1.001); k = i.astype(int); f = i - k; C = self.C[k] * (1 - f)[..., None] + self.C[k + 1] * f[..., None]; M = self.M[k] * (1 - f)[..., None, None] + self.M[k + 1] * f[..., None, None]; return C, M

    def map(self, P):
        C, M = self.frame(P[:, 0]); return C + M[:, :, 1] * P[:, 1:2] + M[:, :, 2] * P[:, 2:]


def bone_rot(a0, b0, a1, b1, pole0, pole1):
    """Rotation taking segment a0->b0 with pole vector to a1->b1."""
    def fr(a, b, p): x = norm(b - a); y = p - x * (p @ x); y = y / (np.linalg.norm(y) + 1e-9); return np.stack([x, y, np.cross(x, y)], 1)
    return fr(a1, b1, pole1) @ fr(a0, b0, pole0).T


def ik2(a, target, l1, l2, pole):
    d = target - a; L = np.clip(np.linalg.norm(d), abs(l1 - l2) + .05, l1 + l2 - .02); x = norm(d); y = pole - x * (pole @ x); y = y / (np.linalg.norm(y) + 1e-9); c = (l1 * l1 + L * L - l2 * l2) / (2 * l1 * L); s = np.sqrt(max(0, 1 - c * c)); return a + x * l1 * c + y * l1 * s, a + x * L


NF = 36


def finger(W, d, s, n, L, beta, curl):
    """Centre line of a wing finger: d its chord, s the side of the trailing edge, n the normal; two joints that turn by beta, bent up by the air load (curl: a number or one per point)."""
    r = np.linspace(0, 1, NF); a = beta[0] * smooth(.29, .45, r) + beta[1] * smooth(.62, .80, r); dr = r[1]; ca, sa = np.cos(a), np.sin(a); x = np.concatenate([[0], np.cumsum(.5 * (ca[1:] + ca[:-1]) * dr)]); y = np.concatenate([[0], np.cumsum(.5 * (sa[1:] + sa[:-1]) * dr)]); th = np.arctan2(y[-1], x[-1]); c, q = np.cos(th), np.sin(th); x, y = x * c + y * q, y * c - x * q
    return W + (L * (1 - .25 * abs(curl) * r ** 2))[:, None] * (np.outer(x, d) + np.outer(y, s) + np.outer(curl * r ** 2, n))


def wing(pose, side, S, B):
    """Joint positions and finger rays of one wing. S shoulder point, B 3x3 body axes (columns fwd, left, up).
    Flight: phi (stroke, rad), phi_f, phi_h (forearm / hand lag), sweep, elbow, wrist, spread 0..1, twist (rear edge down), trail (the same per finger), curl (finger bend by air load: one number, or per finger and point).
    Planted: plant = wrist position (world), pole = where the elbow points, up = direction of the leading finger, fan = direction and angle towards the trailing finger."""
    f, l, u = B[:, 0], B[:, 1] * side, B[:, 2]
    if "plant" in pose:
        E, Wp = ik2(S, np.asarray(pose["plant"], float), LH, LF, np.asarray(pose["pole"], float)); d0 = norm(np.asarray(pose["up"], float)); q = np.asarray(pose["fan"][0], float); q = norm(q - d0 * (q @ d0)); n3 = np.cross(q, d0) * side; rays = []
        for i, L in enumerate(LFIN): g = pose["fan"][1] * FAN[i] / FAN[3]; d = d0 * np.cos(g) + q * np.sin(g); s = q * np.cos(g) - d0 * np.sin(g); rays.append(finger(Wp, d, s, n3, L, BEND[i] * pose.get("bend", .8), pose.get("curl", .05)))
        ax = lambda a, b: norm(-f - norm(b - a) * (-f @ norm(b - a))); b1, b2 = ax(S, E), ax(E, Wp); n1, n2 = np.cross(b1, norm(E - S)) * side, np.cross(b2, norm(Wp - E)) * side; return dict(S=S, E=E, W=Wp, rays=rays, n=(n1, n2, n3), back=(b1, b2, q), planted=True)
    tw0 = pose.get("twist", 0.); tr = np.asarray(pose.get("trail", np.zeros(4)), float) * 1.; curl = pose["curl"] if np.ndim(pose["curl"]) else [pose["curl"] * (1 - .12 * i) for i in range(4)]
    def axes(ph, tw): o = l * np.cos(ph) + u * np.sin(ph); n = -l * np.sin(ph) + u * np.cos(ph); bk = -f * np.cos(tw) - n * np.sin(tw); n2 = n * np.cos(tw) - f * np.sin(tw); return o, bk, n2
    o, b, n = axes(pose["phi"], tw0 + .12 * tr[3]); a = pose["sweep"]; E = S + (o * np.cos(a) + b * np.sin(a)) * LH; o2, b2, n2 = axes(pose["phi_f"], tw0 + .30 * tr[3]); a2 = pose["sweep"] - pose["elbow"]; Wp = E + (o2 * np.cos(a2) + b2 * np.sin(a2)) * LF; o3, b3, n3 = axes(pose["phi_h"], tw0 + tr.mean()); sp = pose["spread"]; base = a2 + pose["wrist"]; rays = []
    for i, L in enumerate(LFIN): _, bi, ni = axes(pose["phi_h"], tw0 + tr[i]); g = base + FAN[i] * (.22 + .78 * sp); rays.append(finger(Wp, o3 * np.cos(g) + bi * np.sin(g), bi * np.cos(g) - o3 * np.sin(g), ni, L, BEND[i] * (.55 + .45 * sp), curl[i]))
    return dict(S=S, E=E, W=Wp, rays=rays, n=(n, n2, n3), back=(b * np.cos(a) - o * np.sin(a), b2 * np.cos(a2) - o2 * np.sin(a2), b3), planted=False)


NU, NV = 27, 33
SCALLOP = (.27, .30, .30)


def membranes(w, hip, neck, sag, t, flutter, side, seed=0., pleat=0.):
    """Panels as (NV,NU,3) grids: three between fingers, the inner arm wing and the leading-edge web. Trailing edges are deeply scalloped between pointed finger tips."""
    out = []; v = np.linspace(0, 1, NV)[:, None]; u = np.linspace(0, 1, NU)[None]; n = w["n"][2]
    def ray(r, vv): k = np.clip(vv, 0, 1) * (len(r) - 1); i = np.minimum(k.astype(int), len(r) - 2); f = (k - i)[..., None]; return r[i] * (1 - f) + r[i + 1] * f
    for i in range(3):
        a, c = w["rays"][i], w["rays"][i + 1]; vm = v * (1 - SCALLOP[i] * np.sin(np.pi * u ** 1.12) ** .74); P = ray(a, vm) * (1 - u[..., None]) + ray(c, vm) * u[..., None]; W_ = np.linalg.norm(a[-1] - c[-1]); b = np.sin(np.pi * u) * v ** .9; fl = flutter * b * v * np.sin(7 * v + 3 * u - 9.5 * t + 1.7 * i + seed); fold = (.10 + .9 * pleat) * np.sin(2 * np.pi * (3 + (i == 1)) * u + .8 * np.sin(2.1 * v + i)) * np.sin(np.pi * u) * v ** .7 * (1 - .55 * v); P = P + n * ((sag * W_ * .16 * b) + fl + fold)[..., None]; out.append(P)
    ts = np.linspace(0, 1, NU); arm_ = np.where((ts < .55)[:, None], w["W"] + (w["E"] - w["W"]) * (ts / .55)[:, None], w["E"] + (w["S"] - w["E"]) * ((ts - .55) / .45)[:, None]); arm_ = arm_ + np.exp(-((ts - .55) / .10) ** 2)[:, None] * ((w["W"] + w["S"]) / 2 - w["E"]) * .10; r4 = w["rays"][3]; body = w["S"] + (hip - w["S"]) * v; tip = r4[-1]; tr = tip * (1 - ts[:, None]) + hip * ts[:, None]; mid = (w["E"] + w["S"]) / 2; tr = tr + (mid - tr) * (.35 * np.sin(np.pi * ts ** .82) ** .80)[:, None]
    A, Bm = arm_[None], tr[None]; U, Vv = u[..., None], v[..., None]; P = (1 - Vv) * A + Vv * Bm + (1 - U) * (ray(r4, v) - ((1 - Vv) * arm_[0] + Vv * tr[0])) + U * (body[:, None] - ((1 - Vv) * arm_[-1] + Vv * tr[-1])); n1 = norm(w["n"][0] + w["n"][1]); b = np.sin(np.pi * u) * np.sin(np.pi * np.clip(v * .8, 0, 1)); fold = (.12 + .8 * pleat) * np.sin(2 * np.pi * 4 * u + 1.2 * np.sin(2 * v)) * np.sin(np.pi * u) * np.sin(np.pi * np.clip(v * .9, 0, 1)); P = P + n1 * ((sag * 1.7 * b) + fold + flutter * np.sin(np.pi * u) * v ** 2 * np.sin(6 * v + 4 * u - 8.3 * t + seed))[..., None]; out.append(P)
    lead = w["W"] * (1 - ts[:, None]) + neck * ts[:, None]; lead = lead + (arm_ - lead) * (.62 * np.sin(np.pi * ts) ** .6)[:, None]; P = arm_[None] * (1 - Vv) + lead[None] * Vv; out.append(P + n1 * (sag * .4 * np.sin(np.pi * u) * np.sin(np.pi * v))[..., None])
    return out


class ArmMap:
    """Maps arm rest space to the world along the shoulder-elbow-wrist line with a rounded elbow."""

    def __init__(self, w, side, c=1.15, n=90):
        S, E, W = w["S"], w["E"], w["W"]; s = np.linspace(-2.2, LH + LF + 1.4, n); t1, t2 = norm(E - S), norm(W - E); k = np.clip((s - LH + c) / (2 * c), 0, 1)[:, None]; A, B = S + t1 * (LH - c), E + t2 * c; arc = A * (1 - k) ** 2 + E * 2 * k * (1 - k) + B * k ** 2; s_ = s[:, None]; self.C = np.where(s_ < LH - c, S + t1 * s_, np.where(s_ > LH + c, E + t2 * (s_ - LH), arc)); X = norm(t1 * (1 - k) + t2 * k); q = k * k * (3 - 2 * k); Y = -(w["back"][0] * (1 - q) + w["back"][1] * q); Y = norm(Y - X * (Y * X).sum(1, keepdims=True)); self.X, self.Y, self.Z = X, Y, np.cross(X, Y) * (-side); self.s0, self.ds = s[0], s[1] - s[0]

    def __call__(self, P):
        i = np.clip((P[:, 0] - self.s0) / self.ds, 0, len(self.C) - 1.001); k = i.astype(int); f = (i - k)[:, None]; g = lambda a: a[k] * (1 - f) + a[k + 1] * f; return g(self.C) + g(self.Y) * P[:, 1:2] + g(self.Z) * P[:, 2:]


def rigid(K, f, flip=1.0, e=.05):
    """Move spikes with the skin map f: rebuild a frame from three mapped points."""
    p0, px, pz = f(K["P"]), f(K["P"] + [e, 0, 0]), f(K["P"] + [0, 0, e]); X = norm(px - p0); Z = pz - p0; Z = norm(Z - X * (Z * X).sum(1, keepdims=True)); Y = np.cross(Z, X) * flip; return np.concatenate([p0[i] + l[:, :1] * X[i] + l[:, 1:2] * Y[i] + l[:, 2:] * Z[i] for i, l in enumerate(K["L"])])


class Rig:
    """Holds the built dragon and produces world-space vertex arrays for a pose."""

    def __init__(self, D): self.D = D; self.head_frame = None

    def bones(self, pose):
        sp = Spine(pose["pos"], pose["R"], pose["spine"]); M = [None] * NB; info = {}
        for side in (1, -1):
            m = np.array([1, side, 1.]); j = HIND * m; root = sp.map(j[:1])[0]; C, A = sp.frame(np.array([j[0, 0]])); A = A[0]; key = "H" + ("L" if side > 0 else "R"); leg = pose["legs"][key]; l1, l2, l3 = [np.linalg.norm(j[i + 1] - j[i]) for i in range(3)]
            ank = leg["ankle"] if leg.get("world") else sp.map((leg["ankle"] * m)[None])[0]; Rf = leg["R"] if leg.get("world") else A @ (np.diag(m) @ leg["R"] @ np.diag(m)); shin = ank + norm(Rf @ (np.asarray(leg.get("shin", (-.85, 0, 2.2)), float) * m)) * l3
            pole = A @ (np.array([1., .25, .1]) * m); knee, sh = ik2(root, shin, l1, l2, pole); ank = sh + norm(ank - sh) * l3 if np.linalg.norm(ank - sh) > l3 * 1.02 else ank; p0 = np.array([1., .25, .1]) * m
            for i, (a0, b0, a1, b1) in enumerate(((j[0], j[1], root, knee), (j[1], j[2], knee, sh), (j[2], j[3], sh, ank))): R = bone_rot(a0, b0, a1, b1, p0, pole); M[leg_id(side, i)] = (R, a1 - R @ a0)
            info[key] = (Rf, ank, leg.get("curl", 0.), side)
        return sp, M, info

    def skin(self, P, W, sp, M):
        out = sp.map(P) * W[:, :1]
        for b in range(1, NB):
            w = W[:, b]; k = np.nonzero(w > 1e-4)[0]
            if len(k): R, t = M[b]; out[k] += (P[k] @ R.T + t) * w[k, None]
        return out / W.sum(1, keepdims=True)

    def blocks(self, B, fn, flip=1.0):
        """Deform scales: map the anchor and two tangent points, rebuild the frame. They follow part of the stretch of the skin, so that no gaps open where the neck or a joint bends."""
        e = .05; P0, P1, P2 = fn(B["P"]), fn(B["P"] + B["X"] * e), fn(B["P"] + B["Y"] * e); Y = P2 - P0; X = P1 - P0; sx, sy = np.clip(np.linalg.norm(X, axis=1) / e, .85, 1.35), np.clip(np.linalg.norm(Y, axis=1) / e, .80, 1.90); Y = norm(Y); X = norm(X - Y * (X * Y).sum(1, keepdims=True)); Z = np.cross(X, Y) * flip; L = B["L"] * np.stack([sx, sy, np.ones_like(sx)], 1)[:, None]; return (P0[:, None] + L[..., :1] * X[:, None] + L[..., 1:2] * Y[:, None] + L[..., 2:] * Z[:, None]).reshape(-1, 3)

    def paw(self, F, Rf, pos, curl, m):
        nb = F["W"].shape[1]; B = [(I3, np.zeros(3))]; m = np.array([1, m, 1.])
        for i in range((nb - 1) // 2):
            p0, p1 = F["joints"][i]; ax = F["axis"][i]; c = curl * (1.0 + .1 * ((i * 7) % 3 - 1)); R1 = rot(ax, -c * .55); t1 = p0 - R1 @ p0; R2 = R1 @ rot(ax, -c * .95); t2 = R1 @ p1 + t1 - R2 @ p1; B += [(R1, t1), (R2, t2)]
        def ff(P, W): return sum(W[:, k:k + 1] * (P @ R.T + tt) for k, (R, tt) in enumerate(B))
        g = lambda P: (P * m) @ Rf.T + pos; sc = F["scales"]; return np.concatenate([g(ff(F["V"], F["W"])), g(self.blocks(sc, lambda P: ff(P, sc["W"])))] + [g(c[0] @ B[c[4]][0].T + B[c[4]][1]) for c in F["claws"]])

    def pose(self, pose, t=0.):
        """Returns {part: vertices} in world space for all parts."""
        D = self.D; sp, M, info = self.bones(pose); out = {}; fn = lambda W: (lambda P: self.skin(P, W, sp, M)); out["trunk"] = self.skin(D["trunk"]["V"], D["trunk"]["W"], sp, M); out["scales"] = self.blocks(D["scales"], fn(D["scales"]["W"])); out["spikes"] = rigid(D["spikes"], fn(D["spikes"]["W"])); self.wings = {}
        for key, (Rf, ank, curl, side) in info.items(): out["foot" + key] = self.paw(D["hfoot"], Rf, ank, curl, side)
        for side, nm in ((1, "L"), (-1, "R")):
            pw = pose["wing" + nm]; S0 = sp.map((WS * [1, side, 1])[None])[0]; C, A = sp.frame(np.array([WS[0]])); w = wing(pw, side, S0, A[0]); self.wings[nm] = w; hip = sp.map((ROOT * [1, side, 1])[None])[0]; nk = sp.map((NAPE * [1, side, 1])[None])[0]; am = ArmMap(w, side); q = D["arm"]; out["arm" + nm] = np.concatenate([am(q["V"]), self.blocks(q["scales"], am, -side), rigid(q["spikes"], am, -side)])
            fv = []; r = np.linspace(0, 1, NF)
            for i, c in enumerate(w["rays"]): rad = (.285 - .025 * i) * (1 - r) ** .62 + .050; rad = rad * (1 + .42 * np.exp(-((r - .37) / .028) ** 2) + .36 * np.exp(-((r - .71) / .024) ** 2)); fv.append(tube(c, np.stack([rad * .92, rad * 1.12], 1), 12, ref=w["n"][2])[0]); d = norm(c[-1] - c[-3]); s = np.linspace(0, 1, 10); fv.append(tube(c[-1] - d * .25 + np.outer(s * 1.25, d) + np.outer(s ** 2 * .22, w["back"][2] if i < 3 else -w["back"][2]), .115 * (1 - s) ** .7 + .006, 8, ref=w["n"][2])[0])
            out["fing" + nm] = np.concatenate(fv); arm_d = norm(w["W"] - w["E"])
            d = norm(-w["back"][1] * .80 + arm_d * .50 + w["n"][1] * .20); z = w["n"][1] - d * (w["n"][1] @ d); z = norm(z); Rh, hc = np.stack([d, np.cross(z, d), z], 1), pw.get("claw", .75); free = 1.0
            if w["planted"]: free = pw.get("free", 0.); U, _, Vt = np.linalg.svd(np.asarray(pw["hand"], float) * (1 - free) + Rh * free); Rh = U @ np.diag([1, 1, np.linalg.det(U @ Vt)]) @ Vt      # between the planted palm and the one that follows the arm
            out["hand" + nm] = self.paw(D["hand"], Rh, w["W"] + Rh[:, 2] * .10 * (1 - free), hc, 1); out["memb" + nm] = np.concatenate([p.reshape(-1, 3) for p in membranes(w, hip, nk, pw["sag"], t, pw.get("flutter", .12), side, pleat=pw.get("pleat", .35 * (1 - pw.get("spread", 1.))))])
        C, A = sp.frame(np.array([X1 - .55])); Rh = A[0] @ Rz(pose["head"][1]) @ Ry(-pose["head"][0]) @ Rx(pose["head"][2]); hp = C[0] + A[0] @ np.array([1.25, 0, .02]); out["head"] = D["head"]["V"] @ Rh.T + hp; Rj = Ry(pose["jaw"]); out["jaw"] = ((D["jaw"]["V"] - dh.HINGE) @ Rj.T + dh.HINGE) @ Rh.T + hp; self.head_frame = (Rh, hp); self.spine = sp; return out


def topology(D):
    """Static faces, materials and attributes for each part, matching Rig.pose order."""
    T = {}
    def cat(blocks):
        o = 0; tr, qu, tm, qm, at = [], [], [], [], {}
        n = sum(b["n"] for b in blocks)
        for b in blocks:
            if b.get("T") is not None and len(b["T"]): tr.append(b["T"] + o); tm.append(np.full(len(b["T"]), b["m"]))
            if b.get("Q") is not None and len(b["Q"]): qu.append(b["Q"] + o); qm.append(np.full(len(b["Q"]), b["m"]))
            for k, v in b.get("a", {}).items(): a = at.setdefault(k, np.zeros((n, 3) if k == "rest" else n)); a[o:o + b["n"]] = v
            o += b["n"]
        return dict(T=np.concatenate(tr) if tr else np.zeros((0, 3), int), Q=np.concatenate(qu) if qu else np.zeros((0, 4), int), TM=np.concatenate(tm) if tm else np.zeros(0, int), QM=np.concatenate(qm) if qm else np.zeros(0, int), A=at)
    def flip(b): b["T"] = b["T"][:, ::-1]; b["Q"] = b["Q"][:, ::-1]; return b
    def sb(s, off=(0, 0, 0)): return dict(n=len(s["rest"]), Q=s["Q"], m=SCALE, a=dict(heat=s["heat"], along=s["along"], rnd=s["rnd"], edge=s["edge"], acr=s["acr"], belly=s["belly"], dors=s["dors"], rest=s["rest"] + np.asarray(off)))
    def sk(S, off=0): return [dict(n=len(l), T=t, Q=q, m=m, a=dict(u=u, pale=p, rest=l + c + off)) for l, t, q, u, c, m, p in zip(S["L"], S["T"], S["Q"], S["u"], S["P"], S["mat"], S["pale"])]
    def pw(F, off): return cat([dict(n=len(F["V"]), T=F["F"], m=SKIN, a=dict(rest=F["V"] + off)), sb(F["scales"], (off,) * 3)] + [dict(n=len(c[0]), T=c[1], Q=c[2], m=HORN, a=dict(u=c[3], rest=c[0] + off)) for c in F["claws"]])
    d = D["trunk"]; T["trunk"] = cat([dict(n=len(d["V"]), T=d["T"], m=SKIN, a=dict(heat=d["heat"], rest=d["V"]))]); T["scales"] = cat([sb(D["scales"])]); T["spikes"] = cat(sk(D["spikes"])); T["footHL"] = pw(D["hfoot"], 40); T["footHR"] = flip(pw(D["hfoot"], 40))
    for nm in "LR":
        q = D["arm"]; b = cat([dict(n=len(q["V"]), T=q["F"], m=SKIN, a=dict(heat=q["heat"], rest=q["V"] + 60)), sb(q["scales"], (60,) * 3)] + sk(q["spikes"], 60)); T["arm" + nm] = flip(b) if nm == "L" else b; T["hand" + nm] = pw(D["hand"], 50); blk = []
        for i in range(4):
            P = np.zeros((NF, 3)); P[:, 0] = np.linspace(0, 1, NF); v, t, q = tube(P, np.ones(NF), 12); r = np.concatenate([np.repeat(np.linspace(0, 1, NF), 12), [0, 1]]); blk.append(dict(n=len(v), T=t, Q=q, m=SKIN, a=dict(rest=np.stack([r * 20, v[:, 1] * .28 + 100 + 7 * i, v[:, 2] * .28], 1)))); P = np.zeros((10, 3)); P[:, 0] = np.linspace(0, 1, 10); v, t, q = tube(P, np.ones(10), 8); blk.append(dict(n=len(v), T=t, Q=q, m=HORN, a=dict(u=np.concatenate([np.repeat(np.linspace(0, 1, 10), 8), [0, 1]]), rest=v)))
        T["fing" + nm] = cat(blk); q = grid_quads(NV, NU, wrap_b=False); u, v = np.meshgrid(np.linspace(0, 1, NU), np.linspace(0, 1, NV)); blk = []
        for i, (wd, ln) in enumerate(((10, 22), (11, 21), (13, 19), (13, 12), (11, 2.5))): blk.append(dict(n=NU * NV, Q=q, m=MEMBRANE, a=dict(mu=u.ravel(), mv=v.ravel(), rest=np.stack([u.ravel() * wd + 30 * i + (200 if nm == "R" else 0), v.ravel() * ln, 0 * u.ravel()], 1), web=np.full(NU * NV, float(i)))))
        T["memb" + nm] = cat(blk)
    for nm in ("head", "jaw"): d = D[nm]; A = dict(d["A"]); A["rest"] = d["V"] + 20; T[nm] = dict(T=d["T"], Q=d["Q"], TM=d["TM"], QM=d["QM"], A=A)
    return T


DOWN = .52      # share of a wing beat that the down-stroke takes


def beat(p):
    """Stroke of one part of the wing at phase p: height (1 top .. -1 bottom) and speed (1 fastest down .. -1 fastest up)."""
    p = np.asarray(p, float) % 1.0; w = np.where(p < DOWN, p / DOWN, 1 + (p - DOWN) / (1 - DOWN)); return np.cos(np.pi * w), np.sin(np.pi * w)


def flap(phase, amp=1.0, glide=0.0, fold=1.0, soft=1.0, **base):
    """One wing beat, phase 0..1 from the top of the down-stroke. A wave runs through the wing as in large birds and fruit bats: the shoulder leads, forearm, hand and finger tips follow up to a fifth of a beat later, and the front edge leads the rear edge, so that the web always trails the motion. Elbow, wrist and fingers fold one after the other on the way up and open late, with a flick of the hand. base: other resting angles."""
    a = amp * (1 - glide); h = lambda lag: beat(phase - soft * lag)[0]; v = lambda lag: a * soft * beat(phase - soft * lag)[1]; f = lambda lag: a * fold * np.exp(2.3 * (np.cos(2 * np.pi * (phase - lag - .74)) - 1)); A = .80 * a; i = np.arange(4); r = np.linspace(0, 1, NF); q = dict(dict(lift=.15, sweep=.08, elbow=.60, wrist=.42, twist=0.), **base)
    return dict(phi=q["lift"] + A * h(0), phi_f=q["lift"] - .03 + .97 * A * h(.055) - .10 * f(.02), phi_h=q["lift"] - .07 + .95 * A * h(.12) - .22 * f(.05), sweep=q["sweep"] + .40 * f(0) - .13 * v(.06), elbow=q["elbow"] + .80 * f(0), wrist=q["wrist"] + .95 * f(.045), spread=1 - .46 * f(.08), twist=q["twist"], trail=-.36 * np.array([.10, .42, .78, 1.0]) * v(.09 + .035 * i), curl=np.array([.04 + .31 * v(.14 + .03 * k + .09 * r) for k in i]), sag=.12 + .30 * glide + .90 * v(.08), flutter=.30 + .14 * abs(v(.05)))
