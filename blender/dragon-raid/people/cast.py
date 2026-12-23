"""The villagers: faces, builds, wardrobe; and the baking of a performance (skeleton + cloth) into per-frame arrays."""
import os, pickle, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from lib.geo import norm, smooth
from people import body as bd, cloth, clothes as cl, motion as mo
from people.body import B, base

WORK = os.environ.get("DRAGON_WORK", "/home/user/work/dragon") + "/people"
FAIR, TAN, WARM, DEEP = (.56, .33, .225), (.43, .235, .145), (.50, .285, .185), (.33, .175, .10)
EUR = (("caucasian", 1.),); MIXA = (("caucasian", .7), ("african", .3)); MIXB = (("caucasian", .7), ("asian", .3))
# shape: macro body; face: detail morphs; wear: garment recipe (see dress)
CAST = dict(
    A=dict(shape=dict(gender=1, age=.60, muscle=.72, weight=.50, stature=1.78, race=EUR), face=(("nose/nose-hump-incr", .5), ("nose/nose-scale-vert-incr", .35), ("chin/chin-width-incr", .5), ("head/head-rectangular", .5), ("cheek/*-cheek-bones-incr", .5), ("eyes/*-eye-bag-incr", .3)), tone=TAN, stubble=.8, hair="short", haircol=(.085, .045, .022), beard=(.026, 9000), hat="straw", age=.3, eye=(.16, .26, .30),
           wear=dict(kind="tunic", top="linen", zw=.12, length=.56, hem=2.0, vest="brown", hose="grey", shoes="boot", sleeve=.42)),
    B=dict(shape=dict(gender=0, age=.47, muscle=.5, weight=.52, stature=1.66, race=EUR), face=(("nose/nose-scale-depth-decr", .3), ("cheek/*-cheek-volume-incr", .5), ("head/head-oval", .6), ("mouth/mouth-lowerlip-volume-incr", .4)), tone=FAIR, red=1.1, hair="long", under=True, haircol=(.16, .075, .028), veil="white", eye=(.10, .17, .10),
           wear=dict(kind="dress", top="madder", zw=.62, length=1.0, hem=3.0, apron="linen", hose="dark", shoes="shoe", sleeve=.90)),
    C=dict(shape=dict(gender=0, age=.66, muscle=.55, weight=.68, stature=1.60, race=EUR), face=(("nose/nose-width2-incr", .5), ("head/head-round", .7), ("chin/chin-height-decr", .4), ("eyes/*-eye-bag-incr", .5)), tone=WARM, red=1.3, age=.6, hair="back", haircol=(.12, .09, .07), coif="linen", eye=(.12, .08, .04),
           wear=dict(kind="dress", top="woad", zw=.60, length=.95, hem=2.9, apron="undyed", hose="dark", shoes="shoe", sleeve=.48)),
    D=dict(shape=dict(gender=.45, age=.155, muscle=.5, weight=.5, stature=1.21, race=EUR, proportions=.5), face=(("cheek/*-cheek-volume-incr", .4),), tone=FAIR, red=1.4, hair="child", haircol=(.30, .17, .065), eye=(.14, .22, .28), wear=dict(kind="tunic", top="ochre", zw=.12, length=.36, hem=1.35, hose="undyed", shoes="shoe", sleeve=.88)),
    E=dict(shape=dict(gender=0, age=.16, muscle=.5, weight=.48, stature=1.28, race=MIXB, proportions=.5), face=(("eyes/*-eye-scale-incr", .2),), tone=WARM, red=1.2, hair="long", haircol=(.10, .05, .025), eye=(.10, .06, .03), wear=dict(kind="dress", top="moss", zw=.62, length=.62, hem=1.8, hose="undyed", shoes="shoe", sleeve=.90)),
    F=dict(shape=dict(gender=1, age=.52, muscle=.62, weight=.44, stature=1.74, race=MIXB), face=(("nose/nose-scale-horiz-decr", .3), ("head/head-invertedtriangular", .5)), tone=WARM, stubble=.6, hair="medium", haircol=(.05, .028, .016), eye=(.050, .030, .014), beard=(.010, 7000), wear=dict(kind="tunic", top="moss", zw=.10, length=.56, hem=2.05, hose="undyed", shoes="wrap", sleeve=.92, shirt=True)),
    G=dict(shape=dict(gender=1, age=.60, muscle=.70, weight=.66, stature=1.72, race=EUR), face=(("nose/nose-volume-incr", .5), ("head/head-square", .6), ("neck/neck-double-incr", .3)), tone=TAN, stubble=.5, hair="crop", hood="rust", haircol=(.11, .055, .025), eye=(.10, .07, .04), beard=(.045, 11000), wear=dict(kind="tunic", top="undyed", zw=.10, length=.54, hem=2.0, hose="dark", shoes="boot", sleeve=.92)),
    H=dict(shape=dict(gender=0, age=.50, muscle=.45, weight=.42, stature=1.70, race=MIXA), face=(("nose/nose-width3-incr", .3), ("mouth/mouth-upperlip-volume-incr", .4), ("cheek/*-cheek-bones-incr", .6)), tone=DEEP, hair="long", under=True, haircol=(.030, .018, .012), veil="ochre", eye=(.07, .04, .02), wear=dict(kind="dress", top="teal", zw=.62, length=1.02, hem=2.9, hose="dark", shoes="shoe", sleeve=.92, sash="undyed")),
    O=dict(shape=dict(gender=1, age=.95, muscle=.35, weight=.42, stature=1.68, race=EUR), face=(("nose/nose-scale-vert-incr", .5), ("nose/nose-hump-incr", .5), ("eyes/*-eye-bag-incr", .8), ("head/head-age-incr", .6)), tone=FAIR, red=1.4, age=1., hair="bald", haircol=(.55, .52, .47), beard=(.10, 12000), eye=(.18, .26, .32), wear=dict(kind="tunic", top="grey", zw=.10, length=.70, hem=2.1, hose="brown", shoes="shoe", sleeve=.92)),
    I=dict(shape=dict(gender=1, age=.46, muscle=.60, weight=.46, stature=1.80, race=MIXA), face=(("chin/chin-jaw-drop-incr", .3), ("nose/nose-point-up", .3)), tone=DEEP, hair="crop", haircol=(.022, .014, .010), stubble=.5, eye=(.07, .04, .02), hat="straw", wear=dict(kind="tunic", top="woad", zw=.10, length=.55, hem=2.0, hose="undyed", shoes="wrap", sleeve=.40, shirt=False)),
    K=dict(shape=dict(gender=0, age=.58, muscle=.5, weight=.58, stature=1.63, race=EUR), face=(("nose/nose-hump-incr", .3), ("head/head-diamond", .5)), tone=FAIR, red=1.3, age=.4, hair="long", under=True, haircol=(.20, .11, .05), veil="undyed", eye=(.15, .20, .16), wear=dict(kind="dress", top="ochre", zw=.60, length=.97, hem=2.9, apron="white", hose="dark", shoes="shoe", sleeve=.90)))


def dress(b, w, seed):
    """Garments of one recipe in solving order."""
    P = []; s = b.scale; zw = b.zw(w["zw"]); top = w["top"]; dr = w["kind"] == "dress"; hem = w["hem"] * s if s > .85 else w["hem"]
    leg = b.a.H[B["LeftLeg"], 2]; hw = b.a.H[B["LeftUpLeg"], 2]
    P.append(cl.skinned(b, -1 if w["shoes"] == "none" else .05 * s, 9 if not dr else leg + .12 * s, w["hose"], "hose", .008 if not dr else .004, seed=seed)); P[-1].name = "hose"
    if w["shoes"] == "wrap": P.append(cl.skinned(b, .075 * s, leg - .04 * s, "linen", "wraps", .013, wrap=.009, seed=seed)); P.append(cl.shoes(b, .11 * s, "leather", seed))
    else: P.append(cl.shoes(b, (.26 if w["shoes"] == "boot" else .10) * s, "leather", seed))
    P.append(cl.wear(b, zw, w["sleeve"], mat=top, seed=seed, ease=.017 * s ** .5, arm_ease=(.022 if dr else .025) * s))
    if w.get("shirt"): P.append(cl.skinned(b, b.zneck - .05 * s, b.zneck + .036 * s, "linen", "collar", .0045, field="neck", seed=seed)); P.append(cl.skinned(b, .80, .985, "linen", "cuffs", .006, field="arm", seed=seed))
    if w.get("vest"): v = cl.wear(b, zw, .9, mat=w["vest"], seed=seed + 5, ease=.024, name="vest", torso_only=True, free=.8); v.sim.update(over="bodice", thick2=.006); P.append(v)
    P.append(cl.skirt(b, zw, w["length"] * s, hem, w["vest"] if w.get("vest") == "x" else top, seed=seed, cols=128 if dr and s > .85 else 104, off=.006))
    if w.get("apron"): P.append(cl.apron(b, zw, w["length"] * s * .80, .64 * s, w["apron"], seed))
    P.append(cl.belt(b, zw, w.get("sash", w.get("apron", "leather")), h=.030 if w.get("apron") else .044, off=.0165 if w.get("apron") or w.get("vest") else .0135, tail=.24 * s, seed=seed)); return P


class Person: pass


def build(name):
    """Assemble (or load) one villager."""
    f = f"{WORK}/cache/{name}.pkl"; src = max(os.path.getmtime(os.path.join(os.path.dirname(os.path.abspath(__file__)), n)) for n in ("body.py", "clothes.py")); c = CAST[name]
    if os.path.exists(f) and os.path.getmtime(f) > src:
        q = pickle.load(open(f, "rb"))
        if q.spec == c: return q
    p = Person(); p.name, p.spec = name, c; seed = sum(map(ord, name)); V = bd.shape(details=c["face"], **c["shape"]); a = mo.Actor(V); b = cl.Body(a); p.act, p.scale = a, b.scale; colors = cl.skin_colors(b, c["tone"], None, seed, c.get("stubble", 0), c.get("red", 1), c.get("age", 0)); p.parts = cl.skin_part(b, colors, ucut=c["wear"]["sleeve"] - .16) + dress(b, c["wear"], seed)
    if c.get("coif"): p.parts.append(cl.coif(b, c["coif"], seed=seed))
    if c.get("hood"): h = cl.coif(b, c["hood"], off=.022, open_=1.0, name="hood", seed=seed, neck=.94); p.parts += [h, cl.cape(b, c["hood"], .27, seed)]
    if c.get("veil"): p.parts.append(cl.veil(b, c["veil"], seed=seed))
    if c.get("hat") == "straw": p.parts += cl.straw_hat(b, seed)
    p.hair = cl.hair(b, c.get("hair"), seed, c.get("beard"), brow=1. if c["shape"]["gender"] > .6 else .62, under=c.get("under", False)); p.eye = cl.eyes(b)
    p.hands = {(sd, h): bd.hand_delta(V, sd, h)[p.parts[0].ids].astype(np.float32) for sd in "LR" for h in bd.HANDS}; p.expr = {e: [bd.expr_delta(e, b.scale)[q.ids].astype(np.float32) for q in p.parts[:2]] for e in bd.EXPR}
    t = np.unique(base()["F"]["helper-tights"]); W = base()["W"]; bi = np.flatnonzero((np.arange(len(V)) < 13380)); hand = bi[(b.u[bi] > .95)][::4]; head = bi[b.head[bi] & (bd.mask_uv("inside-mouth", base()["uv"])[bi] < .5)]; ids = np.concatenate([t, hand, head]); p.col = dict(V=V[ids].copy(), N=b.N[ids], idx=bd.sparse4(W[ids], 4)[0], wt=bd.sparse4(W[ids], 4)[1], nbr=cloth.neighbours(V[ids]), arm=(b.u[ids] > -5), hand=b.u[ids] > .6, shin=W[ids][:, [B["LeftLeg"], B["RightLeg"]]].sum(1) > .75, foot=W[ids][:, [B["LeftFoot"], B["LeftToeBase"], B["RightFoot"], B["RightToeBase"]]].sum(1) > .3, head=np.r_[np.zeros(len(t) + len(hand), bool), np.ones(len(head), bool)]); p.col["V"][p.col["head"]] += p.col["N"][p.col["head"]] * (.004 if c.get("veil") else .0)
    pickle.dump(p, open(f"{f}.{os.getpid()}.tmp", "wb"), 4); os.replace(f"{f}.{os.getpid()}.tmp", f); return p


def simulate(p, m, wind, ground, frames, settle=.8):
    """Solve the garments along Move m. Returns {part name: (nf, 2, n, 3)} at t = f/30 -+ 1/120 s. wind(t, x) -> (3,) m/s."""
    H, act = p.act.H, p.act; R, P = m.R, m.P; T = len(m.t); C = p.col; ns = int(settle * mo.HZ); I = np.tile(np.eye(3), (1, 31, 1, 1)); w = smooth(0, .55, np.arange(ns) / mo.HZ); rR = mo.blend(np.repeat(mo.rz(mo.yaw_of(R[:1, 0]))[:, None] @ I, ns, 0), np.repeat(R[:1], ns, 0), np.repeat(w[:, None], 31, 1)); rP = act.fk(np.repeat(m.root[:1], ns, 0), rR); R, P = np.concatenate([rR, R]), np.concatenate([rP, P]); t = np.r_[m.t[0] - (ns - np.arange(ns)) / mo.HZ, m.t]
    A = R.astype(float); tr = P - np.einsum("tbij,bj->tbi", R, H); sims = [q for q in p.parts if q.mode == "sim"]; st = {}; nc = len(C["V"]); C0, C1, CN = np.zeros((nc, 3)), np.zeros((nc, 3)), np.zeros((nc, 3)); zero = np.zeros((31, 3)); cloth.skin4(C["V"], C["idx"], C["wt"], A[0], tr[0], C1); i0 = int(round(-m.t[0] * mo.HZ)) + ns; want = {}; dress_ = p.spec["wear"]["kind"] == "dress"
    for j, f in enumerate(frames): want[i0 + 4 * f - 1] = (j, 0); want[i0 + 4 * f + 1] = (j, 1)
    out = {q.name: np.zeros((len(frames), 2, len(q.V), 3), np.float32) for q in sims}
    for q in sims:
        G = np.zeros_like(q.V); cloth.skin4(q.V, q.idx, q.wt, A[0], tr[0], G); s = q.sim; ok = np.ones(nc, bool) if q.name in ("veil", "cape") else ~C["head"] if q.name in ("bodice", "vest") else ~C["arm"] & ~C["head"] & ~C["foot"] & (dress_ | ~C["shin"])
        if q.name in ("bodice", "vest"): ok &= ~C["hand"] | (np.arange(nc) < 2674)
        st[q.name] = dict(X=G.copy(), V=np.zeros_like(G), N=np.zeros_like(G), G0=G, G1=G.copy(), near=np.full(len(G), -1, np.int64), near2=np.full(len(G), -1, np.int64), nearb=np.full(len(G), -1, np.int64), ok=(ok & (C["V"][:, 0] >= 0), ok & (C["V"][:, 0] < 0)) if q.name in ("skirt", "apron") else (ok, None), nbr=cloth.neighbours(q.V, 10), F=q.F.astype(np.int64), th=s["th"].astype(np.int64), z=np.zeros(len(G)))
        if q.name == "skirt": d = q.V[:, :2] - q.V[:, :2].mean(0); st[q.name]["D"] = np.column_stack([norm(d), 0 * d[:, 0]])
    none = np.zeros((1, 3)); segs = [[B[s_ + e] for s_ in ("Left", "Right") for e in E_] for E_ in ((("UpLeg", "Leg"), ("Leg", "Foot")) if dress_ else (("UpLeg",), ("Leg",)))]; rad = np.array([.095, .070] * 2 if dress_ else [.095] * 2) * p.scale
    for k in range(1, len(R)):
        C0[:] = C1; cloth.skin4(C["V"], C["idx"], C["wt"], A[k], tr[k], C1); cloth.skin4(C["N"], C["idx"], C["wt"], A[k], zero, CN); full = k % 16 == 1; wd = np.asarray(wind(t[k], P[k, 0]), float) * (0 if k < ns else min(1, (k - ns) / 40)); g = float(ground(P[k, 0, 0], P[k, 0, 1]))
        for q in sims:
            s, u = q.sim, st[q.name]
            if q.name == "skirt": cloth.guard(u["X"], u["D"], A[k - 1, 0], P[k - 1][segs[0]], P[k - 1][segs[1]], rad)
            u["G0"][:] = u["G1"]; cloth.skin4(q.V, q.idx, q.wt, A[k], tr[k], u["G1"]); cloth.vnormals(u["X"], u["F"], u["N"]); o = st.get(s.get("over"))
            [cloth.nearest(u["X"], C0, u["ok"][h], u[a], full, C["nbr"]) for h, a in ((0, "near"), (1, "nearb")) if u["ok"][h] is not None]
            if o is not None: cloth.nearest(u["X"], o["X"], np.ones(len(o["X"]), bool), u["near2"], full, o["nbr"])
            u["z"][:] = g + .012 if full or k == 1 else u["z"]; cloth.step(u["X"], u["V"], u["N"], u["G0"], u["G1"], s["md"].astype(float), q.sim["E"], s["L"], s["al"], u["th"], s["tl"], u["near"], u["nearb"], C0, C1, CN, s["thick"], u["near2"], o["X"] if o else none, o["N"] if o else none, s.get("thick2", 0.), wd, t[k], s["gain"] * .48, s["damp"], s["fr"], u["z"], 1 / mo.HZ, 3, 2)
            if k in want: j, h = want[k]; out[q.name][j, h] = u["X"]
    return out


def bake(p, m, wind, ground, frames):
    """Everything the renderer needs for the given frames of one performance."""
    i0 = int(round(-m.t[0] * mo.HZ)); k = np.stack([[i0 + 4 * f - 1, i0 + 4 * f + 1] for f in frames]); P = m.P; H = P[:, B["Head"]]; Rh = m.R[:, B["Head"]]; gz = np.tile(np.array([0, -1., 0]), (len(m.t), 1))
    if m.gaze is not None: tg, w = m.gaze; d = mo.mv(np.swapaxes(Rh, -1, -2), norm(tg - H - [0, 0, .08])); d[:, 1] = np.minimum(d[:, 1], -.25); d = norm(d * [1, 1, 1.]); a = np.clip(np.arccos(np.clip(-d[:, 1], -1, 1)), 0, .45); q = norm(d * [1, 0, 1] + 1e-9); gz = norm(gz + (np.sin(a)[:, None] * q + (1 - np.cos(a))[:, None] * [0, 1, 0]) * np.asarray(w)[:, None])
    return dict(name=p.name, frames=np.array(frames), R=m.R[k].astype(np.float32), P=P[k].astype(np.float64), sim=simulate(p, m, wind, ground, frames), hand={s: [(n, w[k[:, 0]]) for n, w in m.hand[s]] for s in "LR"}, expr=[(n, w[k[:, 0]]) for n, w in m.expr], gaze=gz[k], tools=[(n, M[k]) for n, M in m.tools], slide=m.slide)
