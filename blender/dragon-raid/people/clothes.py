"""Wardrobe: every garment, shoe, hat, head of hair and tool of the villagers as arrays, built around one Actor's rest body."""
import numpy as np
import scipy.sparse as sp
from scipy.spatial import cKDTree
from lib.geo import Geo, norm, rot, smooth, fbm, grid_quads, tube, sweep, rect_section, catmull, xform
from assets import props
from assets.house import beam, WOOD, IRON, STRAW, DARK
from people import body as bd, cloth
from people.body import B, base

COL = dict(undyed=(.40, .32, .22), ochre=(.36, .215, .075), madder=(.215, .056, .034), woad=(.085, .135, .235), moss=(.125, .130, .065), linen=(.56, .49, .38), brown=(.155, .095, .055), grey=(.20, .185, .165), dark=(.075, .058, .046), rust=(.32, .135, .06), white=(.66, .61, .52), teal=(.105, .145, .140), leather=(.13, .070, .036), straw=(.50, .36, .15))
Z = np.array([0, 0, 1.])


def loops(F):
    """Boundary edges of a quad mesh in face order: (m,2)."""
    e = np.stack([F, np.roll(F, -1, 1)], -1).reshape(-1, 2); k = np.sort(e, 1); u, inv, c = np.unique(k, axis=0, return_inverse=True, return_counts=True); return e[c[inv.reshape(-1)] == 1]


class Part:
    """One mesh piece. mode: skin (follows the bones), sim (follows the solver), head (rigid with the head)."""

    def __init__(s, name, mat, V, F, mode="skin", W=None, sub=1, hem=0., deep=2, **attrs):
        s.name, s.mat, s.V, s.F, s.mode = name, mat, np.asarray(V, float), np.asarray(F), mode; s.attrs = {k: np.asarray(v, float) for k, v in attrs.items()}; s.attrs.setdefault("rp", s.V)
        if W is not None: s.idx, s.wt = bd.sparse4(W, 4)
        S, f = sp.identity(len(s.V), format="csr", dtype=np.float32), s.F
        for _ in range(sub): A, f = bd.subdivide(f, S.shape[0]); S = (A @ S).tocsr()
        s.S, s.f = S, f; s.hem = None
        if hem > 0:
            e = loops(f); n = S.shape[0]; b, inv = np.unique(e, return_inverse=True); inv = inv.reshape(e.shape); isb = np.zeros(n, bool); isb[b] = True; nxt = np.full(n, -1); E = np.stack([f, np.roll(f, -1, 1)], -1).reshape(-1, 2); E = np.concatenate([E, E[:, ::-1]]); m = isb[E[:, 0]] & ~isb[E[:, 1]]; nxt[E[m, 0]] = E[m, 1]; ok = nxt[b] >= 0; i1 = np.where(ok, nxt[b], b)
            lev = np.zeros(n, int); lev[:] = 9; lev[b] = 0; lev[i1] = np.where(i1 == b, 0, 1); q = np.full(n, -1); m = (lev[E[:, 0]] == 1) & (lev[E[:, 1]] == 9); q[E[m, 0]] = E[m, 1]; i2 = np.where(q[i1] >= 0, q[i1], i1); k = len(b)
            s.hem = (b, i2, hem); s.f = np.concatenate([f, np.concatenate([np.stack([e[:, 1], e[:, 0], inv[:, 0] + n, inv[:, 1] + n], 1), np.stack([inv[:, 1] + n, inv[:, 0] + n, inv[:, 0] + n + k, inv[:, 1] + n + k], 1)])]); s.f0 = f
        s.n = S.shape[0]

    def final(s, X):
        """Render vertices from control vertices: subdivision plus the turned-in hem that gives cloth its thickness."""
        Y = np.asarray(s.S @ X.astype(np.float32)); c = getattr(s, "crease", None)
        if c is not None: Y = Y + bd.normals(Y, s.f0 if s.hem else s.f) * c[: len(Y), None].astype(np.float32)
        if s.hem is None: return Y
        b, i2, h = s.hem; N = bd.normals(Y, s.f0); T = norm(Y[b] - Y[i2]); return np.concatenate([Y, Y[b] - N[b] * h - T * h * .3, Y[i2] - N[i2] * h])

    def final_attr(s, a):
        Y = np.asarray(s.S @ a.astype(np.float32)); return Y if s.hem is None else np.concatenate([Y, Y[s.hem[0]], Y[s.hem[1]]])


class Body:
    """Rest body of one villager with the measurements that tailoring needs."""

    def __init__(s, act):
        s.a = act; s.V = act.V; s.W = base()["W"]; F = base()["F"]; s.Ft = F["helper-tights"]; w = lambda *n: sum(s.W[:, B[k]] for k in n); s.arm = {"L": w("LeftArm", "LeftForeArm", "LeftHand", "LeftFingerBase", "LeftHandFinger1", "LThumb"), "R": w("RightArm", "RightForeArm", "RightHand", "RightFingerBase", "RightHandFinger1", "RThumb")}; s.leg = w("LeftUpLeg", "LeftLeg", "LeftFoot", "LeftToeBase", "RightUpLeg", "RightLeg", "RightFoot", "RightToeBase"); s.N = bd.normals(s.V, np.concatenate([F["body"], s.Ft])); H = act.H
        s.u = np.full(len(s.V), -9.)
        for sd, (e, h) in dict(L=("LeftForeArm", "LeftHand"), R=("RightForeArm", "RightHand")).items(): d = H[B[h]] - H[B[e]]; q = ((s.V - H[B[e]]) @ d) / (d @ d); m = s.arm[sd] > .5; s.u[m] = q[m]
        s.zneck = H[B["Neck"], 2]; s.zw = lambda k: H[B["LowerBack"], 2] * (1 - k) + H[B["Spine"], 2] * k; s.head = (s.W[:, B["Head"]] > .5) & (np.arange(len(s.V)) < 13380); s.scale = (act.T[B["Head"], 2]) / 1.767

    def contour(s, z, n, band=.035, off=0., legs=False, front=1.):
        """Outline radius of the trunk (or both legs) at height z for n directions, angle 0 = +x, counter-clockwise, around the axis."""
        t = np.unique(s.Ft); m = t[(np.abs(s.V[t, 2] - z) < band * s.scale) & (s.u[t] < -5)]; c = s.axis(); p = s.V[m, :2] - c; a = np.arctan2(p[:, 1], p[:, 0]); r = np.linalg.norm(p, axis=1); th = np.arange(n) * 2 * np.pi / n; d = np.stack([np.cos(th), np.sin(th)], 1); h = (p @ d.T).max(0); k = max(1, n // 18)      # support function of the outline, then the hull radius
        hull = np.array([min(h[j] / max(1e-3, np.cos(th[j] - x)) for j in range(n) if np.cos(th[j] - x) > .25) for x in th]); return hull + off

    def axis(s): return np.array([0, s.a.H[B["LowerBack"], 1] * .5 + s.a.H[B["Spine"], 1] * .5 - .012])


def tights(b, keep, sub=1, relax=0):
    """Cut a region out of the body-hugging helper suit: control verts, faces, weights, source normals. keep: face mask function(face mean of per-vertex value)."""
    ids, F = bd.compact(b.Ft, keep); V, N, W = b.V[ids], b.N[ids], b.W[ids]; u = b.u[ids]
    for _ in range(sub): S, F2 = bd.subdivide(F, len(V)); V, N, W, u, F = S @ V, norm(S @ N), S @ W, S @ u, F2
    e = loops(F); on = np.zeros(len(V), bool); on[e.ravel()] = True; A = sp.csr_matrix((np.ones(len(e) * 2), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (len(V),) * 2); d = np.maximum(np.asarray(A.sum(1)).ravel(), 1)
    for _ in range(10): V = np.where(on[:, None], .5 * V + .5 * (A @ V) / d[:, None], V)                 # smooth cut lines
    if relax:
        e = np.stack([F, np.roll(F, -1, 1)], -1).reshape(-1, 2); A = sp.csr_matrix((np.ones(len(e) * 2), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (len(V),) * 2); d = np.asarray(A.sum(1)).ravel()
        for _ in range(relax): V = np.where(on[:, None], V, .5 * V + .5 * (A @ V) / d[:, None])
    return V, F, W, N, u, on


def wear(b, zw, sleeve=.95, collar=0., ease=.016, arm_ease=.020, mat=None, name="bodice", seed=0, torso_only=False, free=1.):
    """Tunic or dress top: loose shell from belt to neck with sleeves up to the forearm fraction `sleeve`; solved as cloth close to the skin."""
    fm = lambda a: a[b.Ft].mean(1); a = b.arm["L"] + b.arm["R"]; zc = b.zneck + .012 * b.scale + collar; tilt = lambda V: V[:, 2] + .38 * (-V[:, 1] + b.a.H[B["Neck"], 1]); z = tilt(b.V)
    keep = ((fm(b.V[:, 2]) > zw - .012) | (fm(a) > .5)) & (fm(z) < zc) & (fm(b.u) < sleeve)
    if torso_only: keep &= fm(a) < .55
    V, F, W, N, u, on = tights(b, keep, 1, 6); arm = np.clip((W[:, [B["LeftArm"], B["LeftForeArm"], B["LeftHand"], B["RightArm"], B["RightForeArm"], B["RightHand"]]]).sum(1), 0, 1); zr = np.clip((V[:, 2] - zw) / (zc - zw), 0, 1); nz = fbm(V * 9 + seed * 7.7, 3)
    e = ease * (1 - .55 * smooth(.72, 1., zr)) * (1 - arm) + arm_ease * arm * (1 + .35 * np.clip(u, 0, 1)); cuff = (u > sleeve - .10) & (arm > .5); e = np.where(cuff & (sleeve > .85), arm_ease * .55, e); e = e * (1 + .35 * nz); waist = (V[:, 2] < zw + .022) & (arm < .5); e[waist] = .004; blouse = smooth(.0, .10, zr) * smooth(.40, .16, zr) * (1 - arm); X = V + N * (e + .012 * blouse)[:, None]; X[:, 2] -= .014 * blouse
    md = np.where(arm > .5, .034, .020) * free; md = md * (1 - .75 * smooth(.80, 1., zr) * (1 - arm)); md[waist] = 0; md[on & (zr > .6) & (arm < .4)] = 0; md[on & (arm > .5)] = .012
    if torso_only: md[on & (arm > .25)] = .004
    E, L, al = cloth.links(F, X, 1.045, .10, .22); hemv = np.where(arm > .5, smooth(.4, 1, u / max(sleeve, .1)), 0)
    p = Part(name, mat, X, F, "sim", W, 1, .0035, rp=X + seed * 3.1, dirt=hemv); p.sim = dict(md=md, E=E, L=L, al=al, th=np.full(len(X), -1), tl=np.zeros(len(X)), thick=np.where(waist, .002, .0055), gain=.55, damp=1.6, fr=.35); return p


def skirt(b, zw, length, hem, mat, name="skirt", cols=112, step=.021, gather=1.5, seed=0, gain=.9, off=.004):
    """Gathered skirt hanging from the belt line; hem = circumference at the bottom (m)."""
    rows = int(length / step) + 1; k = np.arange(rows) / (rows - 1); th = np.arange(cols) * 2 * np.pi / cols; c = b.axis(); r0 = b.contour(zw, cols, off=off); C0 = np.linalg.norm(np.diff(np.c_[r0 * np.cos(th), r0 * np.sin(th)][list(range(cols)) + [0]], axis=0), axis=1).sum(); C = C0 * gather + (hem - C0 * gather) * k ** .85; z = zw + .012 - length * k; rng = np.random.default_rng(seed + 50)
    R = np.stack([np.maximum(b.contour(zz, cols, .05, off=.012) if zz > b.V[:, 2].min() + .02 else 0, 0) for zz in z]); R = np.maximum.accumulate(R * .985, 0); R[0] = r0; R = np.maximum(R, r0 + (C / 2 / np.pi * .80 - r0.mean())[:, None] * k[:, None] * .75); ph = rng.uniform(0, 6.28, 4); m = np.array([11, 17, 23, 7]) + rng.integers(0, 3, 4); wob = sum(np.sin(m[i] * th + ph[i] + 1.1 * np.sin(th * 2 + ph[i])) for i in range(4)) / 2.2; R = R + (.010 * smooth(0, .12, k) + .016 * k)[:, None] * wob
    X = np.stack([c[0] + R * np.cos(th), c[1] + R * np.sin(th), np.repeat(z[:, None], cols, 1)], -1).reshape(-1, 3); rc = C / 2 / np.pi; rest = np.stack([rc[:, None] * np.cos(th), rc[:, None] * np.sin(th), np.repeat((-np.cumsum(np.r_[0, np.sqrt(np.maximum((length / (rows - 1)) ** 2 - np.diff(rc) ** 2, 1e-6))]))[:, None], cols, 1)], -1).reshape(-1, 3)
    F = grid_quads(rows, cols)[:, ::-1]; row = np.repeat(np.arange(rows), cols); col = np.tile(np.arange(cols), rows); E, L, al = cloth.links(F, rest, 1., .07, .18, row); t = np.unique(b.Ft); t = t[(b.u[t] < -5)]; j = cKDTree(b.V[t]).query(X[:cols])[1]; W = np.tile(b.W[t][j], (rows, 1)); W[:, :] = W; md = np.where(row <= 1, 0., 9.); slant = np.r_[0, np.cumsum(np.full(rows - 1, length / (rows - 1)))]
    p = Part(name, mat, X, F, "sim", W, 1, .004, rp=np.stack([col / cols * hem, np.zeros(len(X)), row * step], 1) + seed * 2.3, dirt=k[row]); p.sim = dict(md=md, E=E, L=L, al=al, th=np.where(row > 1, cols + col, -1), tl=slant[row] * 1.012, thick=np.full(len(X), .009), gain=gain, damp=.9, fr=.18); return p


def apron(b, zw, length, width, mat, seed=0, cols=34, step=.021):
    """Front apron gathered on the belt; lies over the skirt."""
    rows = int(length / step) + 1; t = np.linspace(-1, 1, cols); k = np.arange(rows) / (rows - 1); n = 144; r = b.contour(zw, n, off=.009); th = np.arange(n) * 2 * np.pi / n; c = b.axis(); a = -np.pi / 2 + t * .92; r0 = np.interp(a % (2 * np.pi), th, r, period=2 * np.pi); rb = np.interp(a % (2 * np.pi), th, b.contour(zw - .16, n, off=.05), period=2 * np.pi); R = np.maximum(r0[None], r0 + (rb - r0) * smooth(0, .3, k)[:, None]) + .11 * k[:, None] + .008 * np.sin(9 * t + seed) * smooth(0, .2, k)[:, None]; X = np.stack([c[0] + R * np.cos(a), c[1] + R * np.sin(a), np.repeat((zw + .012 - length * k)[:, None], cols, 1)], -1).reshape(-1, 3)
    wd = np.linalg.norm(np.diff(X[:cols], axis=0), axis=1).sum(); w = wd * 1.12 + (width - wd * 1.12) * smooth(0, .25, k); rest = np.stack([np.outer(w / 2, t), np.zeros((rows, cols)), np.repeat((-length * k)[:, None], cols, 1)], -1).reshape(-1, 3); F = grid_quads(rows, cols, wrap_b=False)[:, ::-1]; row = np.repeat(np.arange(rows), cols); col = np.tile(np.arange(cols), rows); E, L, al = cloth.links(F, rest, 1., .06, .18, row); tt = np.unique(b.Ft); tt = tt[b.u[tt] < -5]; j = cKDTree(b.V[tt]).query(X[:cols])[1]; W = np.tile(b.W[tt][j], (rows, 1))
    p = Part("apron", mat, X, F, "sim", W, 1, .003, rp=rest + seed, dirt=k[row]); p.sim = dict(md=np.where(row <= 1, 0., 9.), E=E, L=L, al=al, th=np.where(row > 1, cols + col, -1), tl=row * length / (rows - 1) * 1.01, thick=np.full(len(X), .014), gain=1.1, damp=1.0, fr=.2, over="skirt", thick2=.010); return p


def skinned(b, lo, hi, mat, name, off=.005, field="leg", wrap=0., seed=0, hem=.003, wr=.35):
    """Hose, shirt cuffs, shoes, boots: skin-tight parts of the suit between two heights (leg) or forearm fractions (arm)."""
    fm = lambda a: a[b.Ft].mean(1)
    if field == "leg": keep = (fm(b.leg) > .3) & (fm(b.V[:, 2]) < hi) & (fm(b.V[:, 2]) >= lo) & (fm(b.u) < -5)
    elif field == "arm": keep = (fm(b.u) > lo) & (fm(b.u) < hi)
    else: z = b.V[:, 2] + .38 * (-b.V[:, 1] + b.a.H[B["Neck"], 1]); keep = (fm(z) > lo) & (fm(b.arm["L"] + b.arm["R"]) < .5)
    V, F, W, N, u, on = tights(b, keep, 1, 1); o = off * (1 + wr * fbm(V * np.array([14, 14, 34.]) + seed, 3))
    if wrap: k = np.arctan2(V[:, 1] - .0, V[:, 0] - np.sign(V[:, 0]) * abs(b.a.H[B["LeftLeg"], 0])); s_ = (V[:, 2] / .055 + np.sign(V[:, 0]) * k / 2 / np.pi) % 1; o = o + wrap * (s_ - .35)
    X = V + N * np.asarray(o)[:, None]; return Part(name, mat, X, F, "skin", W, 1, hem, rp=X + seed * 1.7, dirt=smooth(.5, .02, X[:, 2]) if field == "leg" else np.zeros(len(X)))


def shoes(b, top, mat, seed=0):
    """Turnshoes or boots with a flat sole."""
    p = skinned(b, -1, top, mat, "shoes", .0135 if top > .2 * b.scale else .0075, seed=seed, hem=.004, wr=.25); V = p.V; s = smooth(.030, .008, V[:, 2]); V[:, 2] = V[:, 2] * (1 - s) + s * -.004; ft = V[:, 2] < .05; f = b.a.H[B["LeftFoot"]]; c = np.stack([np.sign(V[:, 0]) * abs(f[0]) * 1.04, 0 * V[:, 0]], 1); V[ft, 0] = c[ft, 0] + (V[ft, 0] - c[ft, 0]) * 1.06; p.V = V; p.attrs["dirt"] = smooth(.10, .0, V[:, 2]); return p


def belt(b, zw, mat, h=.042, off=.0125, tail=.22, seed=0):
    """Leather belt or cord with buckle and hanging end."""
    n = 72; r = b.contour(zw, n, off=off); th = np.arange(n) * 2 * np.pi / n; c = b.axis(); prof = np.array([(-.5, -.004), (-.5, .002), (-.25, .0035), (.25, .0035), (.5, .002), (.5, -.004)]); X = np.array([[(c[0] + (r[i] + q) * np.cos(th[i]), c[1] + (r[i] + q) * np.sin(th[i]), zw + .004 * np.sin(2 * th[i] + seed) + p * h) for p, q in prof] for i in range(n)]).reshape(-1, 3); m = len(prof); F = [[i * m + j, ((i + 1) % n) * m + j, ((i + 1) % n) * m + j + 1, i * m + j + 1] for i in range(n) for j in range(m - 1)]
    a0 = -np.pi / 2 + .10; k = 9; o = len(X); rr = np.interp(a0 % (2 * np.pi), th, r, period=2 * np.pi) + .008; u = np.array([-np.sin(a0), np.cos(a0), 0]); q = np.array([c[0] + rr * np.cos(a0), c[1] + rr * np.sin(a0), zw]); d = np.array([np.cos(a0), np.sin(a0), 0]); T = np.concatenate([[q + u * s * h * .34 - Z * tail * t + d * (.035 * np.sin(1.6 * t) + e) for s, e in ((-1, 0), (1, 0), (1, .003), (-1, .003))] for t in np.linspace(0, 1, k)]); F += [[o + i * 4 + j, o + i * 4 + (j + 1) % 4, o + i * 4 + 4 + (j + 1) % 4, o + i * 4 + 4 + j] for i in range(k - 1) for j in range(4)]; X = np.concatenate([X, T])
    tt = np.unique(b.Ft); tt = tt[b.u[tt] < -5]; j = cKDTree(b.V[tt]).query(X)[1]; W = b.W[tt][j]; jj = cKDTree(b.V[tt]).query(q[None])[1][0]; W[o:] = b.W[tt][jj]; return Part("belt", mat, X, np.array(F), "skin", W, 1, 0., dirt=np.zeros(len(X)))


def head_radius(b, hair=.0):
    """Function direction(s) -> radius of the skull/face surface around the head centre, smoothed."""
    V = b.V[b.head]; c = b.a.H[B["Head"]] + np.array([0, -.022, .068]) * b.scale; d = V - c; r = np.linalg.norm(d, axis=1); t = cKDTree(d / r[:, None])
    def f(q): q = norm(q); dist, j = t.query(q, 24); w = np.exp(-(dist / .16) ** 2) + 1e-9; m = r[j]; return (np.sort(m, -1)[..., -8:].mean(-1) * .6 + (m * w).sum(-1) / w.sum(-1) * .4) + hair
    return c, f


def coif(b, mat, off=.010, open_=1.0, name="coif", seed=0, tilt=-.10, neck=1.):
    """Close linen cap or, with a larger offset, a hood: rings from the face opening to the back of the head."""
    c, f = head_radius(b); n, m = 64, 34; ax = norm(np.array([0, -np.cos(tilt), np.sin(tilt)])); sd = np.array([1., 0, 0]); up = np.cross(sd, ax) * -1; up = up if up[2] > 0 else -up; th = np.arange(n) * 2 * np.pi / n; X = []
    for i, k in enumerate(np.linspace(0, 1, m)):
        be = open_ * (1 - .13 * np.cos(2 * th)) * (1 - k) + (np.pi - .06) * k; d = np.cos(be)[:, None] * ax + np.sin(be)[:, None] * (np.sin(th)[:, None] * up + np.cos(th)[:, None] * sd); r = np.minimum(f(d) + off * (1 + .25 * fbm(d * 5 + seed, 3)), .150 * b.scale * neck); X.append(c + d * r[:, None])
    X = np.array(X).reshape(-1, 3); W = np.zeros((len(X), 31)); lowz = smooth(b.a.H[B["Head"], 2] - .01, b.a.H[B["Neck"], 2] - .02, X[:, 2]); W[:, B["Head"]] = 1 - lowz; W[:, B["Neck1"]] = lowz * .5; W[:, B["Neck"]] = lowz * .5; F = grid_quads(m, n); g = F[: n]; return Part(name, mat, X, F, "skin", W, 1, .003, rp=X + seed, dirt=np.zeros(len(X)))


def veil(b, mat, size=.56, seed=0, elev=.74, off=.013, spread=1.72, gain=1.3, pinr=.135):
    """Half-round headscarf: polar cloth from the hairline over the crown, falling to the shoulders; solved as cloth."""
    c, f = head_radius(b); cols, rows = 72, 27; th = np.linspace(-spread, spread, cols); rho = np.linspace(.004, size * b.scale, rows); p = norm(np.array([0, -np.cos(elev), np.sin(elev)])); bk = norm(np.cross(np.array([1., 0, 0]), p)); bk = bk if bk[1] > 0 else -bk; X = np.zeros((rows, cols, 3))
    for j, a in enumerate(th):
        t = np.cos(a) * bk + np.sin(a) * np.array([1., 0, 0]); q, al, s = c + p * (f(p[None])[0] + off), 0., 0.; path = [q]; ds = .004
        for _ in range(int(rho[-1] / ds) + 2):
            d = np.cos(al) * p + np.sin(al) * t; r = f(d[None])[0] + off; pos = c + d * r; e = np.cos(al + .05) * p + np.sin(al + .05) * t; tg = c + e * (f(e[None])[0] + off) - pos; tg /= np.linalg.norm(tg)
            if tg[2] < -.90 or al > 2.0 or len(path) > 1 and path[-1][2] < c[2] - .02: tg = norm(np.array([.10 * d[0], .10 * d[1], -1.])); path.append(path[-1] + tg * ds); al = 9
            else: al += ds / r; path.append(path[-1] + tg * ds)
        X[:, j] = np.array(path)[np.clip((rho / ds).astype(int), 0, len(path) - 1)]
    rest = np.stack([rho[:, None] * np.sin(th), rho[:, None] * np.cos(th), np.zeros((rows, cols))], -1).reshape(-1, 3); X = X.reshape(-1, 3); F = grid_quads(rows, cols, wrap_b=False)[:, ::-1]; row = np.repeat(np.arange(rows), cols); col = np.tile(np.arange(cols), rows); E, L, al = cloth.links(F, rest, 1., .05, .16, row); W = np.zeros((len(X), 31)); W[:, B["Head"]] = 1; r = rho[row]; md = np.where(r < pinr * b.scale, 0., np.where((r < .20) & (np.abs(th[col]) > 1.35), .006, 9.)); md = np.where((md > 1) & (X[:, 2] > c[2] + .03), .02, md)
    p_ = Part("veil", mat, X, F, "sim", W, 1, .0025, rp=rest + seed, dirt=smooth(.3, 1, row / rows) * .3); p_.sim = dict(md=md, E=E, L=L, al=al, th=np.where(md > 1, np.maximum(0, (rho < pinr * b.scale).sum() - 1) * cols + col, -1), tl=np.maximum(r - rho[max(0, (rho < pinr * b.scale).sum() - 1)], 0) * 1.02 + .004, thick=np.full(len(X), .012), gain=gain, damp=1.4, fr=.25, over="bodice", thick2=.008); return p_


def cape(b, mat, length=.30, seed=0, cols=88, hem=1.75, name="cape", off=.012):
    """Shoulder cape of a hood, solved as cloth on the shoulders."""
    rows = int(length / .017) + 1; k = np.arange(rows) / (rows - 1); th = np.arange(cols) * 2 * np.pi / cols; H = b.a.H; c = H[B["Neck"]] * [0, 1, 1] + [0, -.008, .012]; r0 = .088 * b.scale; out = np.stack([np.cos(th), np.sin(th)], 1); X = []; T = np.unique(b.Ft); tr = cKDTree(b.V[T]); q = np.c_[c[:2] + out * r0 * [1, 1.08], np.full(cols, c[2])]; X.append(q); st = length / (rows - 1)
    for i in range(1, rows):
        sl = smooth(0, .75, k[i]); d = np.c_[out * (1.0 - .62 * sl), np.full(cols, -(.45 + .9 * sl))]; q = q + norm(d) * st
        for _ in range(3): dd, j = tr.query(q); n = b.N[T[j]]; h = ((q - b.V[T[j]]) * n).sum(1); q = q + n * np.maximum(off + .012 - h, 0)[:, None]
        X.append(q)
    X = np.array(X).reshape(-1, 3); C = 2 * np.pi * r0 * 1.04 * (1 - k) + hem * b.scale * k ** .8; rc = np.maximum.accumulate(C) / 2 / np.pi; rest = np.stack([rc[:, None] * np.cos(th), rc[:, None] * np.sin(th), np.repeat(np.r_[0, -np.cumsum(np.sqrt(np.maximum(st ** 2 - np.diff(rc) ** 2, 1e-6)))][:, None], cols, 1)], -1).reshape(-1, 3); F = grid_quads(rows, cols)[:, ::-1]; row = np.repeat(np.arange(rows), cols); E, L, al = cloth.links(F, rest, 1., .08, .18, row); W = np.zeros((len(X), 31)); W[:, B["Neck"]] = .5; W[:, B["Spine1"]] = .5
    p = Part(name, mat, X, F, "sim", W, 1, .004, rp=rest + seed, dirt=.3 * k[row]); p.sim = dict(md=np.where(row <= 1, 0, 9.), E=E, L=L, al=al, th=np.where(row > 1, cols + np.tile(np.arange(cols), rows), -1), tl=row * st * 1.02, thick=np.full(len(X), off), gain=.7, damp=1.5, fr=.35, over="bodice", thick2=.007); return p


def straw_hat(b, seed=0, brim=.118, crown=.095, tilt=-.13):
    """Plaited straw hat, rigid on the head."""
    rng = np.random.default_rng(seed); c, f = head_radius(b); a = np.linspace(0, 2 * np.pi, 97)[:-1]; dirs = np.stack([np.cos(a), np.sin(a), 0 * a + .42], 1); rr = f(dirs) * np.linalg.norm(dirs[:, :2], axis=1) / np.linalg.norm(dirs, axis=1) + .010; z0 = .055 * b.scale; P = []; prof = [(0., crown + .004)] + [(t, crown * (1 - .10 * t ** 3) + .004) for t in np.linspace(.12, .78, 8)] + [(.90, crown * .82), (.97, crown * .60), (1.0, crown * .3), (1.02, .012)]; prof = [(p, q, 0) for p, q in prof] + [(1.04, 0, t) for t in np.linspace(.03, 1, 15)]
    for i, (k, h, t) in enumerate(prof):
        w = .014 * np.sin(2 * a + seed) * t + .010 * np.sin(5 * a + 2 * seed) * t * t + .006 * fbm(np.stack([np.cos(a) * 2, np.sin(a) * 2, 0 * a + seed], 1), 2) * t; r = rr * k + brim * t * (1 + .05 * np.sin(3 * a + seed)); P.append(np.stack([r * np.cos(a), r * np.sin(a), z0 + h - .030 * t ** 1.6 + w + .0016 * (i % 2)], 1))
    P = np.array(P); m, n = P.shape[:2]; X = P.reshape(-1, 3) @ rot((1, 0, 0), tilt).T + c; F = grid_quads(m, n)[:, ::-1]; F = F[n * 0:]; v = np.repeat(np.array([t + k for k, h, t in prof]), n); hat = Part("hat", "straw", X, F, "head", None, 1, .004, rp=np.stack([np.tile(a, m), v, 0 * v], 1), dirt=0 * v); band = P[9:12].mean(1).mean(0); g = Geo(); nb = 700; i = rng.integers(0, n, nb); e = P[-1][i] + rng.normal(0, .002, (nb, 3)); d = norm(e * [1, 1, 0]) * rng.uniform(.006, .026, nb)[:, None] + rng.normal(0, .005, (nb, 3)); C = np.stack([e - d * .3, e + d * .5, e + d], 1); W = np.cross(d, Z); W = norm(W)[:, None] * rng.uniform(.0006, .0013, nb)[:, None, None] * np.ones((1, 3, 1)); props.ribbons(g, C, W, 0, rng.uniform(0, 1, nb)); V, T, Q, *_ = g.arrays(); fr = Part("fringe", "straw", V @ rot((1, 0, 0), tilt).T + c, Q, "head", None, 0, 0., rp=V * 30, dirt=np.zeros(len(V)))
    q = np.concatenate([rr[:, None] * k * np.stack([np.cos(a), np.sin(a)], 1) for k in (1.035, 1.035)]); zz = np.r_[np.full(n, z0 + .006), np.full(n, z0 + .034)]; V = np.c_[q, zz] @ rot((1, 0, 0), tilt).T + c; return [hat, fr, Part("hatband", "band", V, grid_quads(2, n), "head", None, 1, .002, dirt=np.zeros(len(V)))]


def skin_colors(b, tone, v, seed=0, stubble=0., red=1., age=0.):
    """Per-vertex skin colour: lips, cheeks, nose, ears, knuckles, beard shadow, age spots."""
    V = b.V; uv = base()["uv"]; J = lambda n: bd.cube(V, n); C = np.tile(np.array(tone, float), (len(V), 1)); k = b.scale; e = J("joint-l-eye"); m = J("joint-mouth"); lips = bd.mask_uv("lips", uv); ears = bd.mask_uv("ears", uv); G = lambda c, r: np.exp(-(((V - c) / r) ** 2).sum(1)); nose = np.array([0, V[b.head, 1].min(), e[2] - .040 * k]); mix = lambda C, w, t: C * (1 - w[:, None]) + C * np.array(t) * w[:, None]
    bl = sum(G([s * .040 * k, -.128 * k + (e[1] + .131 * k), e[2] - .040 * k], np.array([.022, .03, .018]) * k) for s in (-1, 1)); C = mix(C, np.clip(bl * .75 * red, 0, 1), (1.12, .72, .66)); C = mix(C, np.clip(G(nose, np.array([.016, .025, .016]) * k) * .8 * red, 0, 1), (1.12, .74, .68)); C = mix(C, ears * .6, (1.1, .72, .66)); C = mix(C, np.clip(sum(G([s * e[0], V[b.head, 1].min() + .03 * k, e[2] - .018 * k], np.array([.017, .03, .008]) * k) for s in (-1, 1)), 0, 1) * (.5 + .4 * age), (.80, .72, .76)); C = mix(C, lips * .9, (.92, .52, .50)); C = mix(C, sum(G([s * e[0], V[b.head, 1].min() + .03 * k, e[2] + .006 * k], np.array([.020, .03, .008]) * k) for s in (-1, 1)) * .4, (.86, .74, .72))
    jaw = (V[:, 2] < e[2] - .055 * k) & b.head; d = smooth(e[2] - .045 * k, e[2] - .060 * k, V[:, 2]) * smooth(-.045 * k, -.085 * k, V[:, 1]) * b.head * (1 - lips); C = mix(C, d * stubble, (.55, .58, .66)); fin = (b.W[:, [B["LeftHandFinger1"], B["RightHandFinger1"]]].sum(1)); C = mix(C, np.clip(fin, 0, 1) * .5, (1.05, .80, .74)); C *= (1 + .10 * fbm(V * 38 + seed, 3) + .06 * fbm(V * 160 + seed, 2))[:, None]; C = mix(C, bd.mask_uv("fingernails", uv) * .5, (1.15, 1.0, .95)); C = mix(C, (V[:, 2] < .08) * .5, (.6, .5, .45)); return C


def skin_part(b, colors, zcut=None, ucut=.3, legs=None):
    """Visible skin: head with neck, hands with wrists, optionally bare lower legs and feet."""
    F = base()["F"]["body"]; fm = lambda a: a[F].mean(1); zc = b.zneck - .075 * b.scale if zcut is None else zcut; keep = (fm(b.V[:, 2]) > zc) & (fm(b.u) < -5) & (fm(np.abs(b.V[:, 0])) < .11 * b.scale) | (fm(b.u) > ucut)
    if legs: keep |= (fm(b.leg) > .5) & (fm(b.V[:, 2]) < legs)
    ids, f = bd.compact(F, keep); p = Part("skin", "skin", b.V[ids], f, "skin", b.W[ids], 1, 0., col=colors[ids]); p.ids = ids; t = np.concatenate([base()["F"]["helper-upper-teeth"], base()["F"]["helper-lower-teeth"], base()["F"]["helper-tongue"]]); i2, f2 = bd.compact(t); q = Part("teeth", "teeth", b.V[i2], f2, "skin", b.W[i2], 0, 0.); q.ids = i2; return [p, q]


def eyes(b):
    """Two eyeballs with a polar layout around the gaze axis (-y): vertices relative to each centre, centres, quads, angle attribute."""
    n, m = 28, 22; be = np.pi * (np.linspace(0, 1, m) ** 1.35); th = np.arange(n) * 2 * np.pi / n; r = .01495 * b.scale; bulge = 1 + .055 * smooth(.50, .15, be); X = np.stack([np.outer(np.sin(be) * bulge, np.cos(th)), np.repeat((-np.cos(be) * bulge)[:, None], n, 1), np.outer(np.sin(be) * bulge, np.sin(th))], -1).reshape(-1, 3) * r; F = grid_quads(m, n)[:, ::-1]; c = [np.append(np.ptp(b.V[np.unique(base()["F"][g])], axis=0) / 2 + b.V[np.unique(base()["F"][g])].min(0), 0)[:3] for g in ("helper-l-eye", "helper-r-eye")]; c = [q + np.array([0, .0008 * b.scale, 0]) for q in c]; return X, np.array(c), F, np.repeat(be, n)


def _roots(b, mask, n, rng):
    """Random points on the outer head surface weighted by area and a per-vertex mask."""
    F = base()["F"]["body"]; F = F[mask[F].mean(1) > .02]; a, u, v = b.V[F[:, 0]], b.V[F[:, 1]], b.V[F[:, 3]]; w = np.linalg.norm(np.cross(u - a, v - a), axis=1) * mask[F].mean(1); i = rng.choice(len(F), n, p=w / w.sum()); s, t = rng.uniform(0, 1, (2, n, 1)); q = F[i]; f = lambda X: (X[q[:, 0]] * (1 - s) + X[q[:, 1]] * s) * (1 - t) + (X[q[:, 3]] * (1 - s) + X[q[:, 2]] * s) * t; k = rng.uniform(0, 1, n) < f(np.repeat(mask[:, None], 1, 1))[:, 0]; return f(b.V)[k], norm(f(b.N))[k]


def strands(b, P, N, comb, length, rng, k=9, grav=1.0, lift=.0035, clump=.55, clumps=260, wave=.0, rmin=.0015):
    """Grow hair from roots P along a combing field, over the skull, in tapering clumps. Returns (n, k, 3)."""
    ids = np.flatnonzero(b.head); t = cKDTree(b.V[ids]); n = len(P); L = length * rng.uniform(.75, 1.1, n); ds = L / (k - 1); d = norm(N * .55 + comb(P, N)); X = [P - N * .001]; lay = rmin + lift * rng.uniform(0, 1, n) ** .8
    for i in range(1, k):
        q = X[-1] + d * ds[:, None]; dist, j = t.query(q); nn = b.N[ids[j]]; h = ((q - b.V[ids[j]]) * nn).sum(1); near = dist < .035; q = q + nn * (np.where(near, np.maximum(lay * min(1, i / 2) - h, 0), 0))[:, None]; X.append(q); d = norm(d * .62 + comb(q, nn) * .38 * 1.4 + np.array([0, 0, -1.]) * (grav * ds * 9)[:, None])
    X = np.stack(X, 1)
    if clump: g = rng.choice(n, min(clumps, n), replace=False); j = cKDTree(P[g]).query(P)[1]; w = clump * (np.linspace(0, 1, k) ** 1.2)[None, :, None] * rng.uniform(.6, 1, (n, 1, 1)); X = X * (1 - w) + (X[g][j] - P[g][j][:, None] * 0 + (P - P[g][j])[:, None] * .25) * w
    if wave: s = np.linspace(0, 1, k); ph = cKDTree(P[g]).query(P)[1] * 1.7; X += (wave * s)[None, :, None] * np.stack([np.sin(s * 14 + ph[:, None]), np.cos(s * 11 + ph[:, None] * 1.3), 0 * s + 0 * ph[:, None]], -1)
    return X


def hair(b, style, seed=0, beard=None, brow=1., under=False):
    """Hair, beard, brows, lashes as strand sets in rest space: list of (points (n,k,3), root radius)."""
    rng = np.random.default_rng(seed + 77); V, k = b.V, b.scale; uv = base()["uv"]; J = lambda n: bd.cube(V, n); e, mo = J("joint-l-eye"), J("joint-mouth"); face, ears, lips, inn = (bd.mask_uv(n, uv) for n in ("face", "ears", "lips", "inside-mouth")); fy = V[b.head, 1].min(); out = []; ax = np.abs(V[:, 0]); hd = b.head * (inn < .5); top = V[b.head, 2].max(); c = np.array([0, (V[b.head, 1].min() + V[b.head, 1].max()) / 2 + .01 * k, e[2] + .02 * k])
    scalp = hd * smooth(.45, .15, face) * (ears < .2) * smooth(mo[2] - .012 * k, mo[2] + .008 * k, V[:, 2] + .22 * np.clip(V[:, 1] - c[1], -.02, .1)) * np.where(V[:, 1] < c[1] - .035 * k, V[:, 2] > e[2] + .050 * k, 1) * (V[:, 2] > e[2] - .075 * k); scalp = np.where((V[:, 1] < c[1] - .005 * k) & (V[:, 2] < e[2] - .02 * k), 0, scalp)
    if style in ("bald",): scalp = scalp * smooth(top - .045 * k, top - .075 * k, V[:, 2])
    if under: scalp = scalp * (V[:, 2] < e[2] + .055 * k) * (V[:, 1] < c[1] - .012 * k)      # only the locks beside the face, the rest would pierce the cloth
    fwd = np.array([0, -1., 0]); down = np.array([0, 0, -1.])
    def comb(P, N): r = P - c; side = np.sign(r[:, :1]) * np.array([[1., 0, 0]]); f = smooth(.02 * k, .09 * k, P[:, 2:3] - e[2]); q = f * (.55 * side * smooth(0, .03, np.abs(r[:, :1])) + (.35 * fwd if style != "back" else -.9 * fwd)) + down * (1.1 - .75 * f); q = q - (q * N).sum(1, keepdims=True) * N * .9; return norm(q)
    if style and style != "none":
        ln, n, lf = dict(short=(.045, 11000, .008), crop=(.022, 11000, .004), medium=(.10, 13000, .011), bald=(.05, 5000, .006), back=(.12, 12000, .010), long=(.26, 13000, .012), child=(.075, 11000, .011))[style]; lf = min(lf, .0035) if under else lf; P, N = _roots(b, scalp, n, rng); X = strands(b, P, N, comb, ln * k, rng, k=9 if ln < .15 else 14, lift=lf, wave=.004 if ln > .06 else .0015, clump=.6, clumps=int(n / 34)); out.append((X, .00028 if ln > .03 else .00022))
    if beard:
        ln, n = beard; low = hd * (lips < .25) * smooth(e[2] - .050 * k, e[2] - .058 * k, V[:, 2]) * smooth(c[1] + .012 * k, c[1] - .006 * k, V[:, 1]) * (V[:, 2] > mo[2] - .088 * k); cheek = smooth(.052 * k, .066 * k, ax) * 0 + (V[:, 2] < mo[2] - .012 * k + smooth(.030 * k, .062 * k, ax) * .050 * k); mus = (ax < .030 * k) & (V[:, 2] > mo[2] - .037 * k) & (V[:, 2] < e[2] - .054 * k); m = low * np.clip(cheek + mus, 0, 1) * (ears < .2); P, N = _roots(b, m, n, rng)
        def bc(P, N): q = down * 1. + np.array([1., 0, 0]) * np.sign(P[:, :1]) * .25 * (P[:, 2:3] > mo[2] - .035 * k) + fwd * .12 - np.array([1., 0, 0]) * P[:, :1] * 6 * (ln > .05) * (P[:, 2:3] < mo[2] - .05 * k); return norm(q - (q * N).sum(1, keepdims=True) * N * .6)
        lf = np.interp(P[:, 2], [mo[2] - .085 * k, mo[2] - .04 * k], [1., .35]); X = strands(b, P, N, bc, ln * k, rng, k=7, lift=.006 + .06 * ln, clump=.5, clumps=int(n / 26), wave=.003 if ln > .03 else .0006); root = X[:, :1]; X = root + (X - root) * lf[:, None, None] ** .7; out.append((X, .00026))
    H = b.V[b.head]; tr = cKDTree(H); hn = b.N[b.head]
    for sd in (-1, 1):
        s = rng.uniform(0, 1, 420); a = e[0] - .017 * k + s * .040 * k; z = e[2] + (.0172 + .0036 * np.sin(np.pi * np.clip(s * 1.05, 0, 1) ** 1.35) - .0022 * s) * k + rng.normal(0, .0021 * k * brow, 420) * (1 - .6 * s); q = np.stack([sd * a, np.full(420, fy - .0), z], 1)
        for _ in range(4): j = tr.query(q)[1]; q[:, 1] = H[j, 1] + (((H[j] - q) * hn[j])[:, [0, 2]].sum(1) / np.minimum(hn[j, 1], -.3)) * 0
        n_ = hn[j]; q = q + n_ * .0006; d = norm(np.stack([sd * (.55 + .5 * s), 0 * s - .15, .55 - 1.0 * s], 1) + rng.normal(0, .15, (420, 3))); d = norm(d - (d * n_).sum(1, keepdims=True) * n_ * .8); l = .0085 * k * brow * rng.uniform(.6, 1.1, 420); out.append((q[:, None] + (d * l[:, None])[:, None] * np.linspace(0, 1, 4)[None, :, None] + n_[:, None] * .0006 * np.linspace(0, 1, 4)[None, :, None], .00017 * brow))
    return out


def tool(kind, seed=3):
    """Hand tools as (Geo, dict of grips). Axis: the handle runs along +z from the working end at z = 0 (scythe: snath leans as in mid-stroke, blade flat towards +x)."""
    rng = np.random.default_rng(seed); g = Geo(); kw = dict(mat=WOOD, rnd=.4)
    def pole(P, r, n=10): V, T, Q = tube(np.asarray(P, float), r, n); L = np.linspace(0, 1, len(P)); g.add(V, T, Q, WOOD, rnd=.35, wuv=np.concatenate([np.stack([np.repeat(L * 2, n), np.tile(np.arange(n) * .02, len(P)), 0 * np.repeat(L, n)], 1), np.zeros((2, 3))]))
    if kind == "scythe":                                                                           
        d = norm(np.array([.26, .60, .76])); sd = norm(np.cross(d, Z)); up = np.cross(sd, d) * -1; P = catmull([d * 0, d * .25 + up * .012, d * .75 - up * .02, d * 1.2 + up * .012, d * 1.58], 30); pole(P, .0160); k = 26; t = np.linspace(0, 1, k); c = np.stack([.02 + .78 * t, -.03 - .13 * np.sin(t * 2.2) + .06 * t, .010 + .012 * t * t], 1); w_ = .058 * (1 - t ** 3) * (1 - .25 * t) + .002; q = np.stack([c, c + np.stack([.1 * w_, w_, 0 * t], 1), c + np.stack([.1 * w_, w_, 0 * t + .0015], 1), c + np.array([0, -.003, .012])], 1).reshape(-1, 3)
        g.add(q, quads=grid_quads(k, 4), mat=IRON, rnd=.5); beam(g, rng, -d * .02, (.10, -.05, .012), .022, .022, mat=IRON, wob=0); return g, {}
    if kind == "rake":
        pole([(0, 0, .02), (.004, 0, .6), (-.004, 0, 1.2), (0, 0, 1.78)], .0145); beam(g, rng, (-.33, 0, .02), (.33, 0, .02), .035, .045, **kw)
        for x in np.linspace(-.30, .30, 11): beam(g, rng, (x, 0, .02), (x, -.085, -.012), .011, .011, wob=0, bev=.002, **kw)
        for s in (-1, 1): beam(g, rng, (s * .20, 0, .03), (0, 0, .30), .014, .014, wob=.002, **kw)
        return g, dict(low=.62, high=1.22)
    if kind == "broom":
        pole([(0, 0, .30), (.006, 0, .7), (-.003, .004, 1.1), (0, 0, 1.52)], .0140); n = 520; a = rng.uniform(0, 6.28, n); q = np.sqrt(rng.uniform(0, 1, n)); C = np.stack([np.stack([.030 * q * np.cos(a), .022 * q * np.sin(a), np.full(n, .56)], 1), np.stack([.045 * q * np.cos(a), .030 * q * np.sin(a), np.full(n, .38)], 1), np.stack([.095 * q * np.cos(a), .060 * q * np.sin(a), rng.uniform(.0, .06, n)], 1)], 1); C[:, 2] += rng.normal(0, .008, (n, 3)) * [1, 1, .3]; d = norm(np.stack([-np.sin(a), np.cos(a), 0 * a], 1))[:, None] * np.array([.0022, .002, .0011])[None, :, None]; props.ribbons(g, C, d, DARK, rng.uniform(0, 1, n))
        for z in (.40, .50): t = np.linspace(0, 2 * np.pi, 20); V, T, Q = tube(np.stack([.040 * np.cos(t), .028 * np.sin(t), 0 * t + z], 1), .005, 6); g.add(V, T, Q, STRAW, rnd=.6)
        return g, dict(low=.78, high=1.28)
    if kind == "hoe": pole([(0, 0, .02), (.003, 0, .7), (0, 0, 1.45)], .0150); beam(g, rng, (0, .02, .03), (0, -.17, -.02), .13, .008, ref=(0, 0, 1), mat=IRON, wob=0); return g, dict(low=.60, high=1.12)
    if kind == "basket":
        k, r, h = 40, .19, .20; a = np.arange(k + 1) * 2 * np.pi / k; el = 1.25
        for i, z in enumerate(np.linspace(.008, h, 17)): q = r * (.74 + .26 * (z / h) ** .7) + .004 * np.cos(a * k / 2 + np.pi * i); V, T, Q = tube(np.stack([q * el * np.cos(a), q * np.sin(a), 0 * a + z], 1), .0072, 5); g.add(V, T, Q, STRAW, rnd=.25 + .3 * rng.uniform(), wuv=V)
        for i in range(k // 2): t = i * 4 * np.pi / k; q = [np.array([np.cos(t) * el * f, np.sin(t) * f, z]) for f, z in ((r * .72, .0), (r * .90, h * .5), (r * 1.0, h + .012))]; beam(g, rng, q[0], q[2], .010, .010, ref=(np.cos(t), np.sin(t), 0), wob=0, mat=STRAW, rnd=.3)
        m = 60; q = rng.uniform(0, 1, (m, 2)); C = np.stack([r * .85 * np.sqrt(q[:, 0]) * np.cos(q[:, 1] * 6.28) * el, r * .85 * np.sqrt(q[:, 0]) * np.sin(q[:, 1] * 6.28), .15 + .05 * rng.uniform(0, 1, m)], 1)
        from lib.geo import icosphere
        S, sf = icosphere(1)
        for i in range(m): g.add(S * rng.uniform(.022, .032) * [1, 1, .85] + C[i], sf, mat=8, rnd=rng.uniform())
        return g, dict(top=h)
    if kind == "sheaf": return props.sheaf(seed, 900, .95, .15), {}
    if kind == "sheaf_small": return props.sheaf(seed, 500, .72, .10), {}
    if kind == "bucket": return props.bucket(seed), {}
    raise KeyError(kind)
