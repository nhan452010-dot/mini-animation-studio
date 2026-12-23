"""Ripe two-row barley (Hordeum vulgare): stalks with nodding ears, overlapping kernels, long awns, dry leaves."""
import numpy as np
from lib.geo import Geo, multi_tubes, multi_ribbons, norm, grid_quads

STEM, KERNEL, AWN, LEAF = 0, 1, 2, 3


def stalks(rng, base, height, lean_dir, lean, nod, n_leaf=3, detail=1.0, burnt=0.0):
    """Vectorised stalks. base (m,2|3), height (m,), lean_dir (m,) azimuth, lean (m,) metres at the neck, nod (m,) ear bend in rad."""
    g = Geo(); m = len(base)
    base = np.asarray(base, float); base = np.concatenate([base, np.zeros((m, 3 - base.shape[1]))], 1)
    d = np.stack([np.cos(lean_dir), np.sin(lean_dir), np.zeros(m)], 1); up = np.array([0, 0, 1.0])
    K = max(6, int(12 * detail)); s = np.linspace(0, 1, K)
    tint = rng.uniform(0, 1, m); ripe = rng.uniform(0, 1, m)
    # stem: inclination grows towards the neck, then the nodding part carries the ear
    th = (lean / height)[:, None] * 2.2 * s[None] ** 1.6 + nod[:, None] * 0.45 * np.clip((s[None] - 0.80) / 0.20, 0, 1) ** 2
    wob = rng.normal(0, 0.03, (m, 1)) * np.sin(s[None] * 5 + rng.uniform(0, 6, (m, 1)))
    side = np.cross(d, up)
    seg = height[:, None] / (K - 1)
    dirs = np.sin(th)[..., None] * d[:, None] + np.cos(th)[..., None] * up + wob[..., None] * side[:, None]
    P = np.concatenate([np.zeros((m, 1, 3)), np.cumsum(0.5 * (dirs[:, 1:] + dirs[:, :-1]) * seg[..., None], 1)], 1) + base[:, None]
    r = (0.0021 - 0.0008 * s)[None] * rng.uniform(0.85, 1.15, (m, 1))
    r = r * (1 + 0.45 * np.exp(-((s[None] - 0.33) / 0.012) ** 2) + 0.45 * np.exp(-((s[None] - 0.62) / 0.012) ** 2))
    V, Q = multi_tubes(P, r, 5 if detail >= 1 else 3)
    nv = V.shape[0] // m
    zz = (P[..., 2] - base[:, None, 2])
    g.add(V, quads=Q, mat=STEM, tint=np.repeat(tint, nv), ripe=np.repeat(ripe, nv), hgt=np.repeat(zz.ravel(), nv // K))
    # ear axis
    nk = 13; L = rng.uniform(0.072, 0.098, m); E = 15
    se = np.linspace(0, 1, E)
    th_e = th[:, -1:] + nod[:, None] * 0.62 * se[None] ** 0.9
    ed = np.sin(th_e)[..., None] * d[:, None] + np.cos(th_e)[..., None] * up
    A = np.concatenate([np.zeros((m, 1, 3)), np.cumsum(ed[:, 1:] * (L / (E - 1))[:, None, None], 1)], 1) + P[:, -1:]
    V, Q = multi_tubes(A, np.linspace(0.0011, 0.0006, E)[None].repeat(m, 0), 4)
    g.add(V, quads=Q, mat=STEM, tint=np.repeat(tint, len(V) // m), ripe=np.repeat(ripe, len(V) // m), hgt=np.repeat(zz[:, -1], len(V) // m))
    # flat side of the ear: random rotation about its axis
    phi = rng.uniform(0, np.pi, m); e_t = ed; e_n = norm(np.cross(e_t, side[:, None])); e_b = side[:, None] * np.ones_like(e_t)
    w = np.cos(phi)[:, None, None] * e_b + np.sin(phi)[:, None, None] * e_n      # row direction
    q = np.cross(e_t, w)
    sk = (np.arange(2 * nk) + 0.4) / (2 * nk + 0.6) * (E - 1); i0 = np.floor(sk).astype(int); f = (sk - i0)[None, :, None]
    def at(X): return X[:, i0] * (1 - f) + X[:, np.minimum(i0 + 1, E - 1)] * f
    c = at(A); t = norm(at(e_t)); wr = norm(at(w)); qr = norm(at(q)); sgn = np.where(np.arange(2 * nk) % 2 == 0, 1.0, -1.0)[None, :, None]
    M = m * 2 * nk; jit = lambda s_: rng.normal(0, s_, (m, 2 * nk, 1))
    env = np.sin(np.pi * np.clip((np.arange(2 * nk) + 1.5) / (2 * nk + 2), 0, 1)) ** 0.45
    kd = norm(t + sgn * wr * (0.24 + jit(0.03)) + qr * jit(0.05)); kl = (0.0112 * (0.72 + 0.28 * env))[None, :, None] * (1 + jit(0.05))
    kc0 = c + sgn * wr * 0.0012; kn = 6
    prof = np.array([0.30, 0.86, 1.0, 0.80, 0.42, 0.12]); st = np.linspace(0, 1, kn)
    kp = kc0[:, :, None] + kd[:, :, None] * (kl[:, :, None] * st[None, None, :, None]) + sgn[:, :, None] * wr[:, :, None] * (0.0009 * np.sin(np.pi * st))[None, None, :, None]
    # elliptical kernels: build ring manually
    ns = 6 if detail >= 1 else 4; a = np.arange(ns) * 2 * np.pi / ns
    kb = norm(np.cross(kd, qr)); kq = np.cross(kd, kb)
    rad = 0.00215 * env[None, :, None, None] * prof[None, None, :, None]
    ring = kp[:, :, :, None] + (np.cos(a)[None, None, None, :] * rad * 0.92)[..., None] * kb[:, :, None, None] + (np.sin(a)[None, None, None, :] * rad * 1.18)[..., None] * kq[:, :, None, None]
    V = ring.reshape(-1, 3); q0 = grid_quads(kn, ns); Q = (q0[None] + (np.arange(M) * kn * ns)[:, None, None]).reshape(-1, 4)
    rep = 2 * nk * kn * ns
    g.add(V, quads=Q, mat=KERNEL, tint=np.repeat(tint, rep), ripe=np.repeat(ripe, rep), hgt=np.tile(np.repeat(st, ns), M))
    # awns: long, stiff, narrow fan that follows the ear
    KA = 7; sa = np.linspace(0, 1, KA)
    tip = kp[:, :, -1]
    al = (0.150 - 0.045 * np.linspace(0, 1, 2 * nk))[None, :, None] * (1 + jit(0.10)) * rng.uniform(0.85, 1.1, (m, 1, 1))
    if burnt > 0: al = al * 0.25
    adir = norm(t + sgn * wr * (0.17 + jit(0.045)) + qr * jit(0.085)); curl = sgn * wr * (0.055 + jit(0.03)) + qr * jit(0.05) - up * 0.05
    ap = tip[:, :, None] + adir[:, :, None] * al[:, :, None] * sa[None, None, :, None] + curl[:, :, None] * al[:, :, None] * (sa ** 2)[None, None, :, None]
    ar = 0.00036 * (1 - 0.86 * sa)
    V, Q = multi_tubes(ap.reshape(M, KA, 3), np.broadcast_to(ar, (M, KA)), 3)
    rep = 2 * nk * KA * 3
    g.add(V, quads=Q, mat=AWN, tint=np.repeat(tint, rep), ripe=np.repeat(ripe, rep), hgt=np.tile(np.repeat(sa, 3), M))
    # leaves: papery, twisted, drooping
    if n_leaf:
        KL = 9; sl = np.linspace(0, 1, KL); ml = m * n_leaf
        at_ = rng.choice([0.18, 0.33, 0.62, 0.78], (m, n_leaf)) + rng.normal(0, 0.03, (m, n_leaf)); ii = np.clip(at_ * (K - 1), 0, K - 1.001)
        a0 = np.floor(ii).astype(int); ff = (ii - a0)[..., None]; rows = np.arange(m)[:, None]
        b0 = P[rows, a0] * (1 - ff) + P[rows, a0 + 1] * ff
        az = rng.uniform(0, 2 * np.pi, (m, n_leaf)); u = np.stack([np.cos(az), np.sin(az), np.zeros_like(az)], -1)
        ll = rng.uniform(0.10, 0.24, (m, n_leaf))[..., None]
        el = rng.uniform(0.5, 1.2, (m, n_leaf))[..., None] - rng.uniform(1.6, 3.2, (m, n_leaf))[..., None] * sl[None, None] ** 1.2
        dl = np.cos(el)[..., None] * u[:, :, None] + np.sin(el)[..., None] * up
        C = b0[:, :, None] + np.concatenate([np.zeros((m, n_leaf, 1, 3)), np.cumsum(dl[:, :, 1:] * (ll / (KL - 1))[..., None], 2)], 2)
        tw = rng.uniform(-2.5, 2.5, (m, n_leaf, 1)) * sl; wv = np.stack([-np.sin(az), np.cos(az), np.zeros_like(az)], -1)[:, :, None]
        nn = np.cross(dl, wv * np.ones_like(dl)); wd = (0.0042 * np.sin(np.pi * np.clip(0.12 + 0.88 * sl, 0, 1)) ** 0.7)[None, None, :, None]
        W = (np.cos(tw)[..., None] * wv + np.sin(tw)[..., None] * nn) * wd * rng.uniform(0.7, 1.2, (m, n_leaf, 1, 1))
        V, Q = multi_ribbons(C.reshape(ml, KL, 3), W.reshape(ml, KL, 3)); rep = n_leaf * KL * 2
        g.add(V, quads=Q, mat=LEAF, tint=np.repeat(tint, rep), ripe=np.repeat(ripe, rep), hgt=np.tile(np.repeat(sl, 2), ml))
    return g


def patch(rng, w, d, density=330, tile=True, wind_az=0.0, x0=None, y0=0.0, hmean=0.86, detail=1.0, burnt=0.0):
    """Rectangular stand of barley of width w (x, optionally tileable) and depth d (y)."""
    n = int(w * d * density); base = np.stack([rng.uniform(-w / 2, w / 2, n), rng.uniform(0, d, n) + y0], 1)
    h = np.clip(rng.normal(hmean, 0.055, n), hmean - 0.17, hmean + 0.13)
    az = np.where(rng.random(n) < 0.72, wind_az + rng.normal(0, 0.7, n), rng.uniform(0, 2 * np.pi, n))
    lean = np.abs(rng.normal(0.07, 0.05, n)); nod = np.clip(rng.normal(1.55, 0.42, n), 0.35, 2.5)
    if burnt > 0:
        h = h * rng.uniform(0.25, 0.75, n); lean = lean * 2.5; nod = nod * 1.2
    g = stalks(rng, base, h, az, lean, nod, detail=detail, burnt=burnt)
    if tile:
        out = Geo()
        for k in (-1, 0, 1):
            M = np.eye(4); M[0, 3] = k * w; out.merge(g, M)
        return out
    return g


def materials(bl, burnt=0.0):
    """Four materials sharing one straw palette; thin parts let light through."""
    def straw(n, base, alt, trans, rough, spec=0.35, tr_amt=0.35):
        t = n.attr("tint"); rp = n.attr("ripe"); h = n.attr("hgt")
        col = n.mix(t, base, alt)
        col = n.mix(n.mul(n.mr(rp, 0.86, 1.0), 0.55), col, (0.34, 0.36, 0.10, 1))
        nz = n.noise(n.geo(), 260.0, 2.0); col = n.mix(n.mr(nz, 0.35, 0.75, 0, 0.5), col, tuple(0.55 * c for c in base[:3]) + (1,))
        if burnt > 0:
            b = n.noise(n.geo(), 34.0, 3.0); col = n.mix(n.mr(b, 0.30, 0.62), col, (0.012, 0.010, 0.009, 1)); col = n.mix(burnt * 0.86, col, (0.010, 0.008, 0.007, 1))
        p = n.principled(Base_Color=col, Roughness=rough, Specular_IOR_Level=spec)
        tl = n.bsdf("trans", n.mix(1.0, col, trans, "MULTIPLY"))
        n.out(n.mixs(tr_amt * (1 - burnt), p, tl))
    return [
        bl.material("b_stem", straw, base=(0.66, 0.44, 0.150, 1), alt=(0.78, 0.58, 0.25, 1), trans=(1, 0.88, 0.56, 1), rough=0.42, tr_amt=0.18),
        bl.material("b_kernel", straw, base=(0.72, 0.44, 0.125, 1), alt=(0.84, 0.58, 0.22, 1), trans=(1, 0.84, 0.50, 1), rough=0.46, tr_amt=0.30),
        bl.material("b_awn", straw, base=(0.86, 0.62, 0.25, 1), alt=(0.95, 0.78, 0.42, 1), trans=(1, 0.95, 0.75, 1), rough=0.30, spec=0.5, tr_amt=0.55),
        bl.material("b_leaf", straw, base=(0.66, 0.49, 0.22, 1), alt=(0.82, 0.67, 0.38, 1), trans=(1, 0.90, 0.60, 1), rough=0.55, tr_amt=0.50),
    ]
