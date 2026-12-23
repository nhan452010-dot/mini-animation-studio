"""Bodies from the CC0 MakeHuman data: morph targets, skeleton, skin weights, hand poses, facial expressions, subdivision. Metres, z up, facing -y, left = +x."""
import functools, gzip, json, os
import numpy as np
import scipy.sparse as sp
from lib.geo import norm, rot, smooth, fbm

MH = os.environ.get("DRAGON_WORK", "/home/user/work/dragon") + "/mpfb"      # data folder of the MakeHuman community project mpfb2 (base mesh, rigs, targets, skin textures)
BONES = "Hips LHipJoint LeftUpLeg LeftLeg LeftFoot LeftToeBase RHipJoint RightUpLeg RightLeg RightFoot RightToeBase LowerBack Spine Spine1 Neck Neck1 Head LeftShoulder LeftArm LeftForeArm LeftHand LeftFingerBase LeftHandFinger1 LThumb RightShoulder RightArm RightForeArm RightHand RightFingerBase RightHandFinger1 RThumb".split()
B = {b: i for i, b in enumerate(BONES)}
GROUPS = ("body", "helper-tights", "helper-hair", "helper-l-eye", "helper-r-eye", "helper-upper-teeth", "helper-lower-teeth", "helper-tongue")


@functools.lru_cache(None)
def base():
    """Base mesh: vertices, faces per group, joint cube vertex lists, one uv per vertex, bone tables, skin weights (n, 31)."""
    V, VT, F, uv = [], [], {}, {}; g = None
    for l in open(f"{MH}/3dobjs/base.obj"):
        s = l.split()
        if not s: continue
        if s[0] == "v": V.append([float(x) for x in s[1:4]])
        elif s[0] == "vt": VT.append([float(x) for x in s[1:3]])
        elif s[0] == "g": g = s[1]
        elif s[0] == "f":
            q = [x.split("/") for x in s[1:]]; F.setdefault(g, []).append([int(x[0]) - 1 for x in q])
            for x in q: uv.setdefault(int(x[0]) - 1, VT[int(x[1]) - 1])
    V = np.array(V) * .1; V = np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1); cubes = {k: np.unique(np.array(v)) for k, v in F.items() if k.startswith("joint")}
    rig = json.load(open(f"{MH}/rigs/standard/rig.cmu_mb.json")); W = np.zeros((len(V), 31)); w = json.load(open(f"{MH}/rigs/standard/weights.cmu_mb.json"))["weights"]
    for b, l in w.items(): i, x = np.array(l).T; W[i.astype(int), B[b]] = x
    d = json.load(open(f"{MH}/rigs/standard/rig.default.json")); d = d.get("bones", d); dw = json.load(open(f"{MH}/rigs/standard/weights.default.json"))["weights"]
    return dict(V=V, F={k: np.array(v) for k, v in F.items() if k in GROUPS}, cubes=cubes, uv=np.array([uv.get(i, (0, 0)) for i in range(len(V))]), rig=rig, W=W / np.maximum(W.sum(1, keepdims=True), 1e-9),
                parent=np.array([B.get(rig[b]["parent"], -1) for b in BONES]), drig=d, dw={k: v for k, v in dw.items() if "finger" in k})


@functools.lru_cache(512)
def target(name):
    """Morph target as (indices, offsets) in metres."""
    a = np.array([l.split() for l in gzip.open(f"{MH}/targets/{name}.target.gz", "rt") if l.strip() and l[0] != "#"], float).reshape(-1, 4); d = a[:, 1:] * .1; return a[:, 0].astype(int), np.stack([d[:, 0], -d[:, 2], d[:, 1]], 1)


def morph(V, name, w):
    if abs(w) > 1e-4: i, d = target(name); V[i] += w * d
    return V


def _mix(x, names, knots):
    x = np.clip(x, knots[0], knots[-1]); return [(n, w) for n, w in ((n, float(np.interp(x, knots, np.eye(len(knots))[i]))) for i, n in enumerate(names)) if w > 1e-3]


def shape(gender=1., age=.5, muscle=.5, weight=.5, height=.5, race=(("caucasian", 1.),), proportions=.7, details=(), stature=None):
    """Vertices of one person. details: (target path without suffix, weight) pairs; 'l-'/'r-' pairs are given once with '*-'."""
    V = base()["V"].copy(); G = _mix(gender, ("female", "male"), (0, 1)); A = _mix(age, ("baby", "child", "young", "old"), (0, .1875, .5, 1)); M = _mix(muscle, ("minmuscle", "averagemuscle", "maxmuscle"), (0, .5, 1)); K = _mix(weight, ("minweight", "averageweight", "maxweight"), (0, .5, 1))
    for g, wg in G:
        for a, wa in A:
            for r, wr in race: morph(V, f"macrodetails/{r}-{g}-{a}", wg * wa * wr)
            for m, wm in M:
                for k, wk in K:
                    w = wg * wa * wm * wk; morph(V, f"macrodetails/universal-{g}-{a}-{m}-{k}", w); hw = abs(height - .5) * 2
                    if hw > .01: morph(V, f"macrodetails/height/{g}-{a}-{m}-{k}-{'max' if height > .5 else 'min'}height", w * hw)
                    if proportions > .5 and a != "baby": morph(V, f"macrodetails/proportions/{g}-{a}-{m}-{k}-idealproportions", w * (proportions - .5) * 2)
    for n, w in details:
        for k in ((n.replace("*-", "l-"), n.replace("*-", "r-")) if "*-" in n else (n,)): morph(V, k, w)
    F = base()["F"]["body"]; lo, hi = V[np.unique(F), 2].min(), V[np.unique(F), 2].max()
    if stature: V *= stature / (hi - lo)
    V[:, 2] -= V[np.unique(F), 2].min(); return V


def joints(V):
    """Head and tail position of the 31 bones."""
    b = base(); H, T = np.zeros((31, 3)), np.zeros((31, 3))
    def at(e): return V[b["cubes"][e["cube_name"]]].mean(0) if e["strategy"] == "CUBE" else V[e["vertex_indices"]].mean(0)
    for n, i in B.items(): H[i] = at(b["rig"][n]["head"]); T[i] = at(b["rig"][n]["tail"])
    return H, T


def cube(V, name): return V[base()["cubes"][name]].mean(0)


HANDS = dict(relax=dict(curl=(18, 26, 16), fan=0, spread=.35, thumb=(10, 8, 10)), grip=dict(curl=(62, 82, 48), fan=5, spread=.1, thumb=(38, 28, 40)), fist=dict(curl=(78, 95, 62), fan=3, spread=0, thumb=(42, 35, 45)), open=dict(curl=(4, 6, 4), fan=2, spread=1., thumb=(-8, 2, 4)), hold=dict(curl=(34, 40, 26), fan=3, spread=.4, thumb=(22, 14, 16)))


def hand_delta(V, side, pose):
    """Rest-space vertex offsets that bend the fingers of one hand into a named pose."""
    b = base(); p = HANDS[pose]; s = "l" if side == "L" else "r"; J = lambda f, k: cube(V, f"joint-{s}-finger-{f}-{k}"); U = V.copy(); wr = cube(V, f"joint-{s}-hand"); across = norm(J(2, 1) - J(5, 1)); mid = norm(J(3, 1) - wr); palm = norm(np.cross(mid, across)) * (-1 if side == "R" else 1)
    for f in range(1, 6):
        X = V.copy(); M = np.eye(4); P = [J(f, k) for k in (1, 2, 3)] + [J(f, 4)]; d = norm(P[1] - P[0])
        for k in range(3):
            if f == 1: ax = norm(np.cross(d, norm(palm * .55 + (J(4, 1) - J(1, 1)) / np.linalg.norm(J(4, 1) - J(1, 1)) * .85))); a = p["thumb"][k]
            else: ax = norm(np.cross(norm(P[k + 1] - P[k]), palm)); a = p["curl"][k] * (1 + .04 * (f - 2)) + p["fan"] * (f - 2) * (k == 0)
            R = rot(ax, np.radians(a))
            if k == 0 and f > 1: R = R @ rot(palm, np.radians((p["spread"] - .4) * 9 * (f - 3.3)) * (-1 if side == "L" else 1))
            m = np.eye(4); m[:3, :3] = R; m[:3, 3] = P[k] - R @ P[k]; M = M @ m; l = b["dw"].get(f"finger{f}-{k + 1}.{side}")
            i, w = np.array(l).T; i = i.astype(int); q = V[i] @ M[:3, :3].T + M[:3, 3]; U[i] += w[:, None] * (q - V[i])
    return U - V


EXPR = dict(smile=(("mouth-corner-puller", .75), ("eye-left-slit", .12), ("eye-right-slit", .12), ("mouth-part-later", .10)), grin=(("mouth-corner-puller", .95), ("mouth-upward-retraction", .35), ("mouth-open", .10), ("eye-left-slit", .16), ("eye-right-slit", .16)),
            fear=(("mouth-open", .55), ("mouth-retraction", .5), ("eye-left-opened-up", .9), ("eye-right-opened-up", .9), ("eyebrows-left-inner-up", .9), ("eyebrows-right-inner-up", .9)), shout=(("mouth-open", 1.), ("mouth-depression-retraction", .5), ("eye-left-opened-up", .6), ("eye-right-opened-up", .6), ("eyebrows-left-up", .5), ("eyebrows-right-up", .5)),
            talk=(("mouth-open", .28),), blink=(("eye-left-closure", 1.), ("eye-right-closure", 1.)), squint=(("eye-left-slit", .6), ("eye-right-slit", .6), ("eyebrows-left-down", .5), ("eyebrows-right-down", .5)))


def expr_delta(name, scale=1.):
    """Whole-mesh offsets of a facial expression."""
    D = np.zeros_like(base()["V"])
    for t, w in EXPR[name]: i, d = target("expression/units/caucasian/" + t); D[i] += w * d
    return D * scale


def subdivide(F, n):
    """Catmull-Clark step for a quad mesh of n vertices: sparse matrix (new x old) and new quads. Boundaries stay sharp curves."""
    F = np.asarray(F); nf = len(F); E = np.sort(np.stack([F, np.roll(F, -1, 1)], -1).reshape(-1, 2), 1); U, inv, cnt = np.unique(E, axis=0, return_inverse=True, return_counts=True); inv = inv.reshape(-1); ne = len(U); fi = np.repeat(np.arange(nf), 4)
    Fp = sp.csr_matrix((np.full(nf * 4, .25), (fi, F.ravel())), (nf, n)); Em = sp.csr_matrix((np.full(ne * 2, .5), (np.repeat(np.arange(ne), 2), U.ravel())), (ne, n)); EF = sp.csr_matrix((np.ones(nf * 4), (inv, fi)), (ne, nf)); inner = (cnt == 2).astype(float)
    Ep = sp.diags(1 - inner * .5) @ Em + sp.diags(inner * .25) @ EF @ Fp; val = np.bincount(U.ravel(), minlength=n).astype(float); bd = np.zeros(n, bool); be = U[cnt != 2]; bd[be.ravel()] = True; used = val > 0; v = np.where(used, val, 1)
    VF = sp.csr_matrix((np.ones(nf * 4), (F.ravel(), fi)), (n, nf)); VE = sp.csr_matrix((np.ones(ne * 2), (U.ravel(), np.repeat(np.arange(ne), 2))), (n, ne)); I = sp.identity(n, format="csr"); Vi = sp.diags(1 / v ** 2) @ VF @ Fp + sp.diags(2 / v ** 2) @ VE @ Em + sp.diags((v - 3) / v)
    nb = np.maximum(np.bincount(be.ravel(), minlength=n), 1); Vb = I * .5 + sp.diags(.5 / nb) @ sp.csr_matrix((np.ones(len(be) * 2), (be.ravel(), np.repeat(np.arange(len(be)), 2))), (n, len(be))) @ Em[np.flatnonzero(cnt != 2)] if len(be) else I
    m = (bd | ~used).astype(float); Vp = sp.diags(1 - m) @ Vi + sp.diags(m) @ Vb; S = sp.vstack([Vp, Ep, Fp]).tocsr().astype(np.float32); e = inv.reshape(nf, 4) + n; f = np.arange(nf) + n + ne
    Q = np.stack([np.stack([F[:, k], e[:, k], f, e[:, k - 1]], 1) for k in range(4)], 1).reshape(-1, 4); return S, Q


def compact(F, keep_faces=None):
    """Re-index faces to the vertices they use: (vertex ids, new faces)."""
    F = np.asarray(F) if keep_faces is None else np.asarray(F)[keep_faces]; ids, inv = np.unique(F, return_inverse=True); return ids, inv.reshape(F.shape)


def normals(V, F):
    """Area-weighted vertex normals of a quad (or triangle) mesh; V may have leading axes."""
    F = np.asarray(F); a, b, c, d = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]], V[F[:, -1]]; n = np.cross(c - a, d - b) if F.shape[1] == 4 else np.cross(b - a, c - a); N = np.zeros_like(V)
    for k in range(3): N[:, k] = np.bincount(F.ravel(), np.repeat(n[:, k], F.shape[1]), minlength=len(V))
    return norm(N)


def skin(V, W, R, P, H):
    """Linear blend skinning: rest vertices, weights (n, 31), world rotations (31,3,3) and positions (31,3), rest heads."""
    A = np.einsum("nb,bij->nij", W, R); t = W @ (P - np.einsum("bij,bj->bi", R, H)); return np.einsum("nij,nj->ni", A, V) + t


def sparse4(W, k=5):
    """Keep the k strongest weights: (n,k) indices, (n,k) values."""
    i = np.argsort(-W, 1)[:, :k]; w = np.take_along_axis(W, i, 1); return i, w / w.sum(1, keepdims=True)


def mask_uv(name, uv):
    """Sample a MakeHuman grey mask at the vertices."""
    from PIL import Image
    im = np.asarray(Image.open(f"{MH}/textures/mpfb_{name}.jpg").convert("L"), float) / 255; h, w = im.shape; return im[np.clip(((1 - uv[:, 1]) * h).astype(int), 0, h - 1), np.clip((uv[:, 0] * w).astype(int), 0, w - 1)]
