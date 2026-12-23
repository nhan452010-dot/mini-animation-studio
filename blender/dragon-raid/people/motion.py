"""Motion capture to villagers: BVH reading, loops, retargeting, path following, foot planting, arm IK, tools. All curves run at 120 Hz."""
import functools, os
import numpy as np
from scipy.ndimage import gaussian_filter1d as gauss, label, minimum_filter1d
from lib.geo import norm, rot, smooth
from people.body import B, BONES, base, cube, joints

MOCAP = os.environ.get("DRAGON_WORK", "/home/user/work/dragon") + "/cmu-mocap/data"      # clips of the free CMU motion capture database as bvh files
HZ, UNIT = 120, .056444
CHILD = [[j for j in range(31) if base()["parent"][j] == i] for i in range(31)]
LEG = dict(L=("LeftUpLeg", "LeftLeg", "LeftFoot", "LeftToeBase"), R=("RightUpLeg", "RightLeg", "RightFoot", "RightToeBase"))
ARM = dict(L=("LeftArm", "LeftForeArm", "LeftHand"), R=("RightArm", "RightForeArm", "RightHand"))
FING = dict(L=("LeftFingerBase", "LeftHandFinger1", "LThumb"), R=("RightFingerBase", "RightHandFinger1", "RThumb"))
Z = np.array([0, 0, 1.])


def arc(a, b):
    """Shortest rotation(s) taking direction a to b, broadcast."""
    a, b = np.broadcast_arrays(norm(a), norm(b)); v = np.cross(a, b); c = (a * b).sum(-1)[..., None, None]; K = np.zeros(a.shape + (3,)); K[..., 0, 1], K[..., 0, 2], K[..., 1, 2] = -v[..., 2], v[..., 1], -v[..., 0]; K = K - np.swapaxes(K, -1, -2); return np.eye(3) + K + K @ K / np.maximum(1 + c, 1e-6)


def axrot(axis, ang):
    """Rotation matrices about axis (…,3) by ang (…) radians."""
    axis, ang = norm(axis), np.asarray(ang, float); axis = np.broadcast_to(axis, ang.shape + (3,)); K = np.zeros(ang.shape + (3, 3)); K[..., 0, 1], K[..., 0, 2], K[..., 1, 2] = -axis[..., 2], axis[..., 1], -axis[..., 0]; K = K - np.swapaxes(K, -1, -2); s, c = np.sin(ang)[..., None, None], np.cos(ang)[..., None, None]; return np.eye(3) + s * K + (1 - c) * K @ K


def ortho(M): u, _, v = np.linalg.svd(M); d = np.sign(np.linalg.det(u @ v)); u = u.copy(); u[..., 2] *= d[..., None]; return u @ v
def blend(a, b, w): w = np.asarray(w, float); return ortho(a * (1 - w)[..., None, None] + b * w[..., None, None])
def mv(R, v): return np.einsum("...ij,...j->...i", R, v)
def basis(x, y):
    """Right-handed frames with first axis x and second axis close to y, as columns."""
    x = norm(x); y = norm(y - (y * x).sum(-1, keepdims=True) * x); return np.stack([x, y, np.cross(x, y)], -1)


@functools.lru_cache(64)
def bvh(name):
    """Clip as root positions (T,3) in metres and world rotations (T,31,3,3), z up, zero pose facing -y; plus zero-pose offsets."""
    par, off, names, order = [], [], [], []; st = []; end = False; L = open(f"{MOCAP}/{int(name.split('_')[0]):03d}/{name}.bvh").read().split("MOTION"); fix = dict(LeftHandIndex1="LeftHandFinger1", RightHandIndex1="RightHandFinger1")
    for l in L[0].split("\n"):
        s = l.split()
        if not s: continue
        if s[0] in ("ROOT", "JOINT"): par.append(st[-1] if st else -1); names.append(fix.get(s[1], s[1])); st.append(len(names) - 1)
        elif s[0] == "End": st.append(-9)
        elif s[0] == "OFFSET" and st[-1] != -9: off.append([float(x) for x in s[1:]])
        elif s[0] == "}": st.pop()
    D = np.array([l.split() for l in L[1].strip().split("\n")[3:]], float); a = np.radians(D[:, 3:].reshape(len(D), -1, 3)); I = np.eye(3); R = axrot(I[2], a[..., 0]) @ axrot(I[1], a[..., 1]) @ axrot(I[0], a[..., 2]); C = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0.]])
    for j, p in enumerate(par):
        if p >= 0: R[:, j] = R[:, p] @ R[:, j]
    ix = [names.index(b) for b in BONES]; o = np.array(off)[ix] @ C.T * UNIT; return D[:, :3] @ C.T * UNIT, (C @ R @ C.T)[:, ix], o


def yaw_of(R): f = -R[..., 1]; return np.arctan2(f[..., 0], -f[..., 1])                      # 0 = facing -y, positive turns towards +x
def rz(a): a = np.asarray(a, float); return axrot(Z, a)


@functools.lru_cache(64)
def loop(name, lo=.6, hi=1.35, t0=.15, t1=None, vmin=.3):
    """One seamless gait cycle: residual root (n,3) and rotations in a frame that glides at constant speed v towards -y."""
    P, G, _ = bvh(name); P, G = P[1:], G[1:]; n = len(P); a, b = int(t0 * HZ), int((t1 or 1e9) * HZ); b = min(b, n - int(t0 * HZ * .5)); key = [B[k] for k in ("Hips", "LeftUpLeg", "LeftLeg", "RightUpLeg", "RightLeg", "Spine1", "LeftArm", "RightArm", "LeftFoot", "RightFoot")]; X = G[:, key].reshape(n, -1); dX = np.gradient(X, axis=0) * 12; F = np.concatenate([X, dX, P[:, 2:] * 6], 1); best = (1e9,)
    for i in range(a, b - int(lo * HZ), 3):
        j = np.arange(i + int(lo * HZ), min(b, i + int(hi * HZ))); d = P[j, :2] - P[i, :2]; v = np.linalg.norm(d, axis=1) / (j - i) * HZ; mid = P[(i + j) // 2, :2] - (P[i, :2] + P[j, :2]) / 2; c = ((F[j] - F[i]) ** 2).sum(1) + 60 * (mid ** 2).sum(1) + 1e3 * (v < vmin); k = c.argmin(); best = min(best, (c[k], i, int(j[k])))
    c, i, j = best; m = j - i; d = (P[j] - P[i]) * [1, 1, 0]; v = np.linalg.norm(d) / m * HZ; Y = rz(-np.arctan2(d[0], -d[1])); w = m // 5; t = np.arange(m); r = P[i:j] - P[i] * [1, 1, 0] - d * (t / m)[:, None]; g = G[i:j].copy(); k = smooth(0, 1, np.maximum(0, t - (m - w)) / w); q = np.maximum(i - m + t, 0); s = (q >= max(0, i - w)) & (k > 0)
    if s.any(): g[s] = blend(g[s], G[q[s]], np.repeat(k[s][:, None], 31, 1)); r[s] = r[s] * (1 - k[s, None]) + (P[q[s]] - P[i] * [1, 1, 0] - d * ((t[s] - m) / m)[:, None]) * k[s, None]
    r = r @ Y.T; r[:, :2] -= r[:, :2].mean(0); return dict(r=r, G=Y @ g, v=v, n=m, cost=c)


class Actor:
    """Skeleton proportions of one villager and the maps from mocap pose to skin pose."""

    def __init__(s, V):
        s.V = V; s.H, s.T = joints(V); d = s.T - s.H; s.A = np.tile(np.eye(3), (31, 1, 1)); off = lambda b: norm(bvh("104_02")[2][B[b]]); s.off = s.H - np.where((base()["parent"] >= 0)[:, None], s.H[base()["parent"]], 0); s.leg = np.linalg.norm(s.H[B["LeftLeg"]] - s.H[B["LeftUpLeg"]]) + np.linalg.norm(s.H[B["LeftFoot"]] - s.H[B["LeftLeg"]])
        for b, c in (("LeftUpLeg", "LeftLeg"), ("LeftLeg", "LeftFoot"), ("RightUpLeg", "RightLeg"), ("RightLeg", "RightFoot")): s.A[B[b]] = arc(d[B[b]], off(c))
        for sd, x in (("L", 1.), ("R", -1.)):
            for b in ARM[sd]: s.A[B[b]] = arc(d[B[b]], np.array([x, 0, 0]))
            for b in FING[sd]: s.A[B[b]] = s.A[B[ARM[sd][2]]]
        s.palm, s.grip = {}, {}
        for sd in "LR":
            l = sd.lower(); J = lambda f, k=1: cube(V, f"joint-{l}-finger-{f}-{k}"); wr = s.H[B[ARM[sd][2]]]; ac = norm(J(2) - J(5)); mid = norm(J(3) - wr); pl = norm(np.cross(mid, ac)) * (1 if sd == "L" else -1); s.palm[sd] = basis(ac, mid); s.grip[sd] = (J(3) + J(4)) / 2 - wr - mid * .012 + pl * .030 * np.linalg.norm(J(3) - wr) / .085
        s.ball = {k: s.H[B[LEG[k][3]]] for k in "LR"}

    def leg_ratio(s, name): o = bvh(name)[2]; return s.leg / (np.linalg.norm(o[B["LeftLeg"]]) + np.linalg.norm(o[B["LeftFoot"]]))

    def fk(s, root, R):
        """World positions of all joints from the pelvis position and world rotations."""
        P = np.zeros(R.shape[:2] + (3,)); P[:, 0] = root
        for i, p in enumerate(base()["parent"]):
            if p >= 0: P[:, i] = P[:, p] + mv(R[:, p], s.off[i])
        return P


class Move:
    """A performance on the 120 Hz clock t: pelvis path and world skin rotations of an Actor."""

    def __init__(s, act, t, root, R): s.a, s.t, s.root, s.R = act, t, root, R; s.hand = {k: [("relax", np.ones(len(t)))] for k in "LR"}; s.expr = []; s.gaze = None; s.tools = []; s.slide = None; s.stride = None

    @property
    def P(s): return s.a.fk(s.root, s.R)

    def rot(s, bone, M, chain=True):
        """Pre-multiply a world rotation on a bone and everything below it."""
        todo = [B[bone]]
        while todo: i = todo.pop(); s.R[:, i] = M @ s.R[:, i]; todo += CHILD[i] if chain else []

    def mix(s, o, w):
        """Cross-fade to another Move with weight curve w."""
        s.root = s.root * (1 - w[:, None]) + o.root * w[:, None]; s.R = blend(s.R, o.R, np.repeat(w[:, None], 31, 1)); return s

    def arm_from(s, side, C, i, w, mirror=False):
        """Overlay the arm of clip frames i (relative to the chest) with weight w."""
        _, G, _ = bvh(C); i = np.clip(i, 1, len(G) - 1); src = side if not mirror else "LR"[side == "L"]; X = np.diag([-1., 1, 1]) if mirror else np.eye(3); ch = X @ G[i, B["Spine1"]] @ X; k = max(range(31), key=lambda q: BONES[q] == "Spine1")
        for b, c in zip(ARM[side] + FING[side], ARM[src] + FING[src]): c = ARM[src][2] if b in FING[side] else c; R = s.R[:, k] @ np.swapaxes(ch, -1, -2) @ X @ G[i, B[c]] @ X @ s.a.A[B[b]]; s.R[:, B[b]] = blend(s.R[:, B[b]], R, w)
        return s

    def look(s, target, w, body=.25, eyes=True):
        """Turn chest, neck and head towards world point(s) with weight w, inside anatomical limits."""
        w = np.asarray(w); H = s.P[:, B["Head"]] + [0, 0, .08]; d = norm(np.asarray(target, float) - H); f = -s.R[:, B["Head"], :, 1]; up = s.R[:, B["Spine1"], :, 2]
        ya = lambda q: np.arctan2(q[..., 0], -q[..., 1]); cy = yaw_of(s.R[:, B["Spine1"]]); dy = (ya(d) - ya(f) + np.pi) % (2 * np.pi) - np.pi; base_ = (ya(f) - cy + np.pi) % (2 * np.pi) - np.pi; dy = np.clip(dy, -1.35 - base_, 1.35 - base_); dp = np.clip(np.arcsin(np.clip(d[:, 2], -1, 1)) - np.arcsin(np.clip(f[:, 2], -1, 1)), -.7, .95); dy, dp = gauss(dy * w, 8), gauss(dp * w, 8)
        for b, k in (("Spine", body * .5), ("Spine1", body * .5), ("Neck", .3 * (1 - body)), ("Neck1", .3 * (1 - body)), ("Head", .4 * (1 - body))): fwd = -s.R[:, B[b], :, 1]; side = norm(np.cross(fwd, Z)); s.rot(b, rz(dy * k) @ axrot(side, dp * k))
        if eyes: s.gaze = (np.asarray(target, float), w)
        return s

    def ik(s, chain, tgt, pole=None, w=None, soft=.999):
        """Two-bone IK: put the third bone's head of chain on tgt (T,3); the mid joint keeps its side (or bends towards pole)."""
        a, b, c = (B[k] for k in chain[:3]); P = s.P; l1, l2 = np.linalg.norm(s.a.off[b]), np.linalg.norm(s.a.off[c]); tgt = tgt if w is None else P[:, c] * (1 - w[:, None]) + tgt * w[:, None]; v = tgt - P[:, a]; D = np.linalg.norm(v, axis=1); D2 = np.clip(D, abs(l1 - l2) + .01, (l1 + l2) * soft); n = v / D[:, None]
        kn = (P[:, b] - P[:, a]) if pole is None else np.broadcast_to(pole, v.shape); kn = norm(kn - (kn * n).sum(1, keepdims=True) * n); x = (l1 ** 2 + D2 ** 2 - l2 ** 2) / (2 * D2); h = np.sqrt(np.maximum(l1 ** 2 - x ** 2, 0)); K = P[:, a] + n * x[:, None] + kn * h[:, None]; E = P[:, a] + n * D2[:, None]; keep = s.R[:, c].copy()
        s.rot(chain[0], arc(P[:, b] - P[:, a], K - P[:, a])); P2 = s.P; s.rot(chain[1], arc(P2[:, c] - P2[:, b], E - P2[:, b])); s.rot(chain[2], keep @ np.swapaxes(s.R[:, c], -1, -2)); return s

    def hold(s, side, point, axis, w=None, pole=None, fwd=None):
        """Close a hand around a handle: point (T,3) on the handle, axis (T,3) pointing out on the thumb side."""
        a = s.a; w = np.ones(len(s.t)) if w is None else w; f0 = None; h = B[ARM[side][2]]; axis = np.broadcast_to(axis, s.root.shape)
        for _ in range(3):
            P = s.P; f = norm(point - P[:, B[ARM[side][1]]]) if fwd is None else np.broadcast_to(fwd, axis.shape); R = basis(axis, f) @ a.palm[side].T; R = blend(s.R[:, h], R, w); s.ik(ARM[side], point - mv(R, a.grip[side]), pole=pole, w=w); s.rot(ARM[side][2], R @ np.swapaxes(s.R[:, h], -1, -2))
        return s

    def plant(s, ground, lock=True, thr=.6, hz=.05):
        """Fix the soles on the ground while they carry weight, bend the knees by IK and lower the pelvis where a leg would overstretch."""
        a = s.a; T = len(s.t)
        for sd in "LR":                                                                                  # mean standing foot is flat
            f = B[LEG[sd][2]]; P = s.P; b = P[:, B[LEG[sd][3]]]; sp = np.linalg.norm(gauss(np.gradient(b, axis=0) * HZ, 3, axis=0), axis=1); an = P[:, f, 2] - ground(P[:, f, 0], P[:, f, 1]); st = (sp < thr) & (an < np.quantile(an, .35) + .012); u = norm(np.swapaxes(s.R[st, f], -1, -2)[..., 2].mean(0)) if st.sum() > 6 else Z; s.R[:, f] = s.R[:, f] @ arc(Z, u); s.R[:, B[LEG[sd][3]]] = s.R[:, f]
        P = s.P; goal = {}; s.contact = {}
        for sd in "LR":
            f, tb = B[LEG[sd][2]], B[LEG[sd][3]]; b = P[:, tb].copy()
            if s.stride: c0, fw, ex = s.stride; b[:, :2] += fw * (((b[:, :2] - c0) * fw).sum(1) * ex)[:, None]                 # longer or shorter steps than the captured ones
            r0 = a.ball[sd][2]; hgt = b[:, 2] - ground(b[:, 0], b[:, 1]); low = np.quantile(hgt, .12); sp = np.linalg.norm(gauss(np.gradient(b[:, :2], axis=0) * HZ, 2, axis=0), axis=1); c = (sp < thr) & (hgt < low + hz) if lock else np.zeros(T, bool); lab, m = label(c); off = np.full((T, 3), np.nan); lift = np.maximum(hgt - low, 0)
            for k in range(1, m + 1):
                q = np.flatnonzero(lab == k)
                if len(q) < 7: c[q] = False; continue
                w = np.hanning(len(q) + 2)[1:-1] + 1e-3; p = (b[q, :2] * w[:, None]).sum(0) / w.sum(); off[q, :2] = p - b[q, :2]; off[q, 2] = float(ground(*p)) + r0 - b[q, 2]
            free = np.isnan(off[:, 0]); g = ground(b[:, 0], b[:, 1]) + r0 + lift
            if free.all(): off[:] = 0; off[:, 2] = g - b[:, 2]
            else:
                x = np.arange(T)
                for k in range(3): off[free, k] = np.interp(x[free], x[~free], off[~free, k])
                e = np.minimum(np.abs(x[:, None] - x[~free][None, ::4]).min(1) / 14., 1); off[:, 2] = np.where(free, off[:, 2] * (1 - e) + (g - b[:, 2]) * e, off[:, 2]); off = np.where(c[:, None], off, gauss(off, 2.5, axis=0))
                off[:, 2] = np.maximum(off[:, 2], ground(*(b[:, :2] + off[:, :2]).T) + r0 - b[:, 2])
            s.contact[sd] = c; R = s.R[:, f]; fw = -R[:, :, 1]; pitch = np.arcsin(np.clip(fw[:, 2], -1, 1)); hx = b[:, :2] + off[:, :2]; e = .12; sl = np.arctan((ground(hx[:, 0] + fw[:, 0] * e, hx[:, 1] + fw[:, 1] * e) - ground(hx[:, 0] - fw[:, 0] * e, hx[:, 1] - fw[:, 1] * e)) / (2 * e)); gap = np.maximum(b[:, 2] + off[:, 2] - ground(hx[:, 0], hx[:, 1]) - r0, 0); k = a.leg / .88; up = np.maximum(pitch - sl - np.arcsin(np.clip(gap / (.15 * k), 0, .5)), 0); side = norm(np.cross(fw, Z)); s.rot(LEG[sd][2], axrot(side, -gauss(up, 1.5)))        # heel stays above the ground
            pitch = np.minimum(pitch, pitch - gauss(up, 1.5)); lo = sl - np.arcsin(np.clip(gap / (.075 * k), 0, .95)); s.R[:, tb] = axrot(side, np.maximum(lo - pitch, 0)) @ s.R[:, f]; goal[sd] = b + off - mv(s.R[:, f], a.off[tb])          # toes bend instead of digging in
        hip = {k: P[:, B[LEG[k][0]]] for k in "LR"}; mx = a.leg * .992; need = np.zeros(T)
        for sd in "LR": d = goal[sd] - hip[sd]; h2 = (d[:, :2] ** 2).sum(1); vz = np.sqrt(np.maximum(mx ** 2 - h2, .04)); need = np.minimum(need, goal[sd][:, 2] + vz - hip[sd][:, 2])
        need = gauss(minimum_filter1d(need, 25), 6); s.root = s.root + np.stack([0 * need, 0 * need, need], 1); feet = {k: s.R[:, B[LEG[k][2]]].copy() for k in "LR"}; toes = {k: s.R[:, B[LEG[k][3]]].copy() for k in "LR"}
        for sd in "LR": s.ik(LEG[sd], goal[sd], soft=.9985); s.R[:, B[LEG[sd][2]]] = feet[sd]; s.R[:, B[LEG[sd][3]]] = toes[sd]
        P = s.P; v = [np.linalg.norm(np.diff(P[:, B[LEG[k][3]], :2], axis=0), axis=1)[s.contact[k][1:] & s.contact[k][:-1]] for k in "LR"]; seg = []
        for k in "LR":
            lab, m = label(s.contact[k]); b = P[:, B[LEG[k][3]]]; seg += [np.linalg.norm(b[lab == i] - b[lab == i].mean(0), axis=1).max() for i in range(1, m + 1)]
        s.slide = (100 * float(np.mean(seg)) if seg else 0., 100 * float(np.max(seg)) if seg else 0.); return s


def tidy(m, hands=.55):
    """Calm noisy mocap wrists: hands partly follow the forearm; fingers follow the hand."""
    for sd in "LR":
        h, f = B[ARM[sd][2]], B[ARM[sd][1]]; m.R[:, h] = blend(m.R[:, h], m.R[:, f] @ m.a.A[f].T @ m.a.A[h], np.full(len(m.t), hands))
        for k in FING[sd]: m.R[:, B[k]] = m.R[:, h]
    return m


def gait(act, t, name, path, ground, speed=None, phase=0., rate=1., **kw):
    """Loop a gait along path(s) -> (x, y) (s = metres travelled at t); speed (m/s, scalar or curve) sets the cadence through rate."""
    L = loop(name, **kw); k = act.leg_ratio(name); v = L["v"] * k; sp = np.broadcast_to(np.asarray(v * rate if speed is None else speed, float), t.shape); ra = np.clip(np.abs(sp) / v, .25, 1.9); sc = np.clip(ra ** .42, .62, 1.3); s = np.cumsum(sp) / HZ; i0 = np.argmin(np.abs(t)); s = s - s[i0]; cyc = phase + np.cumsum(sp / (v * sc)) / L["n"]; u = (cyc % 1) * L["n"]; i = u.astype(int) % L["n"]; j = (i + 1) % L["n"]; f = u - np.floor(u)
    r = (L["r"][i] * (1 - f[:, None]) + L["r"][j] * f[:, None]) * k; G = blend(L["G"][i], L["G"][j], np.repeat(f[:, None], 31, 1)); q = path(s); e = .05; d = path(s + e) - path(s - e); yaw = gauss(np.unwrap(np.arctan2(d[:, 0], -d[:, 1])), 10); Y = rz(yaw); r = mv(Y, r); gz = gauss(np.asarray(ground(q[:, 0], q[:, 1]), float), 14)
    m = tidy(Move(act, t, np.column_stack([q[:, 0] + r[:, 0], q[:, 1] + r[:, 1], gz + r[:, 2]]), Y[:, None] @ G @ act.A)); m.stride = (q - r[:, :2] * 0, -Y[:, :2, 1], sc - 1); return m


def clip(act, t, name, at, yaw, ground, start=0., rate=1., anchor=None, end=None):
    """Play a clip in place: at t = 0 clip time is start (s), pelvis at (x, y), facing yaw (radians, 0 = -y towards the camera)."""
    P, G, _ = bvh(name); k = act.leg_ratio(name); n = len(P) - 1; c = start * HZ + np.asarray(np.cumsum(np.broadcast_to(rate, t.shape)) - np.cumsum(np.broadcast_to(rate, t.shape))[np.argmin(np.abs(t))]) + 1; hi = n - 1 if end is None else min(n - 1, end * HZ); c = np.clip(c, 1, hi - 1e-3); i = c.astype(int); f = c - i; j = np.minimum(i + 1, n)
    p = P[i] * (1 - f[:, None]) + P[j] * f[:, None]; g = blend(G[i], G[j], np.repeat(f[:, None], 31, 1)); a0 = int(np.clip((start if anchor is None else anchor) * HZ + 1, 1, n)); fl = np.minimum(P[1:, 2].min(), 0); Y = rz(yaw - np.median(yaw_of(G[max(1, a0 - 12):a0 + 13, 0]))); q = mv(Y, (p - P[a0] * [1, 1, 0]) * k); x, y = at[0] + q[:, 0], at[1] + q[:, 1]
    return tidy(Move(act, t, np.column_stack([x, y, gauss(np.asarray(ground(x, y), float), 14) + q[:, 2]]), Y @ g @ act.A))


def line(p0, p1, bend=0.):
    """Path function through two points (metres travelled from p0), optionally bowed sideways; continues straight at both ends."""
    p0, p1 = np.array(p0, float), np.array(p1, float); d = p1 - p0; L = np.linalg.norm(d); d /= L; n = np.array([-d[1], d[0]]); return lambda s: p0 + d * np.asarray(s)[:, None] + n * (bend * np.sin(np.pi * np.clip(np.asarray(s) / L, 0, 1)) ** 2)[:, None]


def bump(t, a, b, r=.25, r2=None): return smooth(a - r, a, t) * (1 - smooth(b, b + (r2 or r), t))
