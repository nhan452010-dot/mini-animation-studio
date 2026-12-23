"""Overlapping keeled scales as real geometry, burning wounds, and the dragon's materials."""
import numpy as np
from lib.geo import norm, fbm, smooth


def template(nu=6, nv=6, crown=.17, keel=.15, tip=.03, width=(.58, .90, 1.0, .74, .40)):
    """One scale in unit size: x across (-1..1), y along (0 root .. 1 tip), z out: a flat pointed shield with a sharp keel. Returns V, Q, edge, along, across."""
    u = np.linspace(-1, 1, nu + 1); v = np.linspace(0, 1, nv + 1); U, W = np.meshgrid(u, v)
    w = np.interp(W, [0, .16, .42, .68, .86, 1], [*width, tip]); x = U * w * .60; y = W * 1.78 - .30
    z = .05 + .17 * W ** .9 + crown * (1 - np.abs(U) ** 2.2) * np.sin(np.pi * np.clip(W * .80 + .12, 0, 1)) + keel * np.maximum(0, 1 - np.abs(U) * 2.9) * W ** .5 * (1 - .45 * W) - .05 * np.abs(U) ** 3
    top = np.stack([x, y, z], -1).reshape(-1, 3); n = nu + 1; m = nv + 1; i, j = np.meshgrid(np.arange(nu), np.arange(nv)); q = np.stack([j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i], -1).reshape(-1, 4)
    ring = np.concatenate([np.arange(n), np.arange(1, m) * n + nu, (m - 1) * n + np.arange(nu)[::-1], np.arange(1, m - 1)[::-1] * n]); k = len(ring); low = top[ring] * [.90, .97, 1] - [0, 0, .15]; low[:, 2] = np.maximum(low[:, 2], -.10)
    a = np.arange(k); s = np.stack([ring[(a + 1) % k], ring[a], len(top) + a, len(top) + (a + 1) % k], -1); V = np.concatenate([top, low]); edge = np.concatenate([np.maximum(np.abs(U) ** 2.5, W ** 4).ravel(), np.ones(k)]); al = np.concatenate([W.ravel(), W.ravel()[ring]]); ac = np.concatenate([U.ravel(), U.ravel()[ring]])
    return V, np.concatenate([q, s]), edge, al, ac


def frames_on(P, N, flow, rng, jitter=.12):
    """Tangent frames with y along the flow direction."""
    f = flow - N * (flow * N).sum(1, keepdims=True); f = norm(f + np.cross(N, f) * rng.normal(0, jitter, (len(P), 1))); return np.cross(f, N), f, N


def place(T, P, X, Y, Z, S, aspect=None, lift=None):
    """Instance template vertices: returns (n*m,3). S (n,) size; lift tilts the free end away from the skin."""
    V = T[None] * S[:, None, None]
    if aspect is not None: V = V * np.stack([aspect, np.ones_like(aspect), np.ones_like(aspect)], -1)[:, None]
    if lift is not None:
        c, s = np.cos(lift)[:, None], np.sin(lift)[:, None]; V = np.stack([V[..., 0], V[..., 1] * c - V[..., 2] * s, V[..., 1] * s + V[..., 2] * c], -1)
    return (P[:, None] + V[..., :1] * X[:, None] + V[..., 1:2] * Y[:, None] + V[..., 2:] * Z[:, None]).reshape(-1, 3)


def tile(Q, n, m): return (Q[None] + (np.arange(n) * m)[:, None, None]).reshape(-1, 4)


def heat_field(P, wounds, seed=0.0):
    """0 on healthy hide, 1 in the core of a burning wound. Domain-warped so that wounds are torn and branching, never round.
    wounds: (centre, radii, 3x3 axes, strength)."""
    h = np.zeros(len(P)); k = 1.0 / np.mean([np.mean(r) for _, r, _, _ in wounds])
    def f(o, s, n): return fbm(P * s + np.array([o, 2.3 * o, 7.1 - o]) + seed, n)
    warp = np.stack([f(1.7, .9 * k, 4), f(11.3, .9 * k, 4), f(23.9, .9 * k, 4)], 1); fine = f(5.0, 2.6 * k, 4); ridge = 1 - np.abs(f(31.0, 1.15 * k, 4)) * 5.0
    for c, r, R, s in wounds:
        r = np.asarray(r); Q = P + warp * 1.7 * r.mean(); q = (Q - np.asarray(c)) @ np.asarray(R) / r; d = np.linalg.norm(q, axis=1) + 1.5 * fine; h = np.maximum(h, s * smooth(1.75, .55, d)); h = np.maximum(h, s * .92 * smooth(.35, .95, ridge) * smooth(3.4, 1.5, d))
    return h


def materials(bl):
    """skin, horn, tooth, eye, flesh, scale, mane, membrane; attribute 'heat' drives the violet furnace under the hide."""
    PU_DEEP, PU_MID, PU_HOT = (.15, .010, .55, 1), (.52, .045, 1.0, 1), (.86, .34, 1.0, 1)

    def glow(n, h, lo, hi, gain, scale=2.6):
        """Violet fire: emission colour and strength from heat with slow turbulent variation (scene time drives W)."""
        t = n.new("ShaderNodeValue"); t.label = "TIME"; t.name = "TIME"; p = n.attr("rest", out="Vector")
        a = n.noise(p, scale, 5, .66, 1.1, w=t.outputs[0]); isl = n.voro(n.v("ADD", p, n.v("SCALE", n.v("SUBTRACT", n.noise(p, 2.0, 3, .6, color=True), (.5, .5, .5)), scale=.55)), 3.1, "DISTANCE_TO_EDGE"); crust = n.mul(n.mr(isl, .07, .30), n.mr(n.noise(p, 1.7, 3, .6), .34, .58)); k = n.mr(n.add(h, n.mul(n.sub(a, .5), .80)), lo, hi); k = n.mul(k, n.mr(crust, 0, 1, 1.0, .10)); c = n.mix(n.mr(k, .10, .60), PU_DEEP, PU_MID); c = n.mix(n.mr(k, .80, 1.05), c, PU_HOT); g = n.new("ShaderNodeValue"); g.label = "GLOW"; g.name = "GLOW"; g.outputs[0].default_value = 1.0
        return c, n.mul(n.mul(n.pow(k, 2.0), gain), g.outputs[0]), k

    def hide(n, c0, c1):
        p = n.attr("rest", out="Vector"); a = n.noise(p, .55, 4, .6); b = n.noise(p, 3.4, 4, .6); return n.mix(n.mr(a, .32, .68), c0, c1), a, b, p

    def skin(n):
        c, a, b, p = hide(n, (.058, .018, .013, 1), (.112, .034, .021, 1)); h = n.attr("heat"); v = n.voro(p, 17.0, "DISTANCE_TO_EDGE"); c = n.mix(n.mr(v, .09, .0, 0, .7), c, (.010, .005, .004, 1)); fl = n.attr("flesh")
        c = n.mix(fl, c, n.mix(b, (.20, .030, .040, 1), (.10, .014, .022, 1))); ec, es, k = glow(n, n.m('MAXIMUM', n.mul(n.mr(v, .11, .02), n.mr(h, .08, .55, 0, .85)), n.mr(h, .52, 1.0)), .16, 1.0, 6.5); c = n.mix(n.mr(h, .1, .5), c, (.010, .006, .009, 1))
        n.out(n.principled(Base_Color=c, Roughness=n.mixf(fl, .60, .28), Specular_IOR_Level=.45, Normal=n.bump(n.add(n.mr(v, 0, .12), n.mul(b, .6)), .55, .02), Emission_Color=ec, Emission_Strength=es))

    def scale(n):
        """Small keeled scales: red-brown, almost black along the back, paler and browner on the belly, worn only at the tips."""
        r = n.attr("rnd"); e = n.attr("edge"); al = n.attr("along"); h = n.attr("heat"); be = n.attr("belly"); do = n.attr("dors"); c, a, b, p = hide(n, (.165, .034, .018, 1), (.320, .076, .031, 1)); c = n.mix(n.mr(r, 0, .8, .55, 0), c, (.085, .022, .015, 1)); c = n.mix(n.mr(r, .88, 1.0, 0, .6), c, (.36, .125, .055, 1)); c = n.mix(n.mul(be, .55), c, (.185, .060, .032, 1)); c = n.mix(n.mul(do, n.mr(a, .25, .7, .88, .45)), c, (.040, .014, .014, 1))
        ac = n.attr("acr"); loc = n.comb(n.add(n.mul(ac, 2.6), n.mul(r, 37.0)), n.mul(al, .9), n.mul(r, 91.0)); st = n.noise(loc, 2.6, 5, .66); ring = n.m("ABSOLUTE", n.sub(n.m("FRACT", n.add(n.mul(al, 6.0), n.add(n.mul(st, 1.1), n.mul(r, 5.0)))), .5)); f = n.noise(n.v("MULTIPLY", p, (3.2, 9, 9)), 3.0, 5, .65); ridge = n.mr(n.m("ABSOLUTE", ac), .22, .0)
        c = n.mix(n.mr(st, .50, .72, 0, .62), c, (.030, .011, .009, 1)); c = n.mix(n.mr(f, .55, .80, 0, .5), c, (.026, .010, .008, 1)); wear = n.mr(n.add(n.add(n.mul(n.pow(al, 3.0), .75), n.mul(ridge, n.mr(al, .1, .8, .10, .42))), n.mul(n.sub(st, .5), .8)), .50, 1.0); c = n.mix(n.mul(wear, n.mixf(do, .46, .20)), c, (.42, .175, .085, 1)); c = n.mix(n.mr(al, .38, .05, 0, .92), c, (.010, .005, .004, 1)); c = n.mix(n.mul(n.mr(e, .60, 1.0), .70), c, (.016, .007, .006, 1))
        c = n.mix(n.mr(h, .10, .48), c, (.014, .010, .011, 1)); ec, es, k = glow(n, n.mul(h, n.mr(e, .2, 1.0, .35, 1.0)), .55, 1.15, 3.2, 3.4)
        n.out(n.principled(Base_Color=c, Roughness=n.add(n.mr(st, .3, .7, .50, .34), n.mul(n.mr(f, .4, .7), .12)), Specular_IOR_Level=.5, Coat_Weight=.08, Coat_Roughness=.3, Normal=n.bump(n.add(n.add(n.mul(st, 1.0), n.mul(ring, .14)), n.mul(n.noise(p, 38.0, 3, .6), .35)), .75, .016), Emission_Color=ec, Emission_Strength=es))

    def mane(n):
        """Long quills of the mane: near-black plum with a violet sheen that fades to dry tips."""
        u = n.attr("u"); p = n.attr("rest", out="Vector"); f = n.noise(n.v("MULTIPLY", p, (3, 14, 14)), 3.0, 4, .6); c = n.ramp(u, [(0, (.030, .011, .014)), (.35, (.052, .013, .048)), (.75, (.075, .020, .085)), (1, (.17, .095, .12))]); c = n.mix(n.mr(f, .5, .8, 0, .6), c, (.016, .007, .012, 1)); n.out(n.principled(Base_Color=c, Roughness=n.mr(f, .3, .7, .46, .28), Specular_IOR_Level=.55, Coat_Weight=.25, Coat_Roughness=.25, Normal=n.bump(f, .5, .010)))

    def horn(n):
        u = n.attr("u"); pa = n.attr("pale"); p = n.attr("rest", out="Vector"); f = n.noise(p, 9.0, 5, .65); c = n.ramp(u, [(0, (.095, .055, .036)), (.35, (.052, .034, .026)), (1, (.016, .012, .011))]); q = n.ramp(u, [(0, (.13, .065, .040)), (.22, (.36, .26, .17)), (.75, (.52, .42, .30)), (1, (.30, .21, .14))]); c = n.mix(pa, c, q); c = n.mix(n.mr(f, .45, .75, 0, .5), c, n.mix(pa, (.20, .14, .095, 1), (.16, .095, .060, 1))); n.out(n.principled(Base_Color=c, Roughness=n.mr(f, .3, .7, .52, .34), Specular_IOR_Level=.5, Normal=n.bump(f, .6, .012)))

    def tooth(n):
        u = n.attr("u"); p = n.attr("rest", out="Vector"); f = n.noise(n.v("MULTIPLY", p, (14, 14, 3)), 2.0, 4, .6); c = n.ramp(u, [(0, (.17, .085, .045)), (.28, (.44, .32, .18)), (.7, (.68, .58, .42)), (1, (.74, .67, .54))]); c = n.mix(n.mr(f, .5, .8, 0, .5), c, (.22, .13, .07, 1)); n.out(n.principled(Base_Color=c, Roughness=.30, Specular_IOR_Level=.6, Subsurface_Weight=0.0, Normal=n.bump(f, .25, .006)))

    def eye(n):
        x, y, z = n.attr("ex"), n.attr("ey"), n.attr("ez"); r = n.m("SQRT", n.add(n.mul(x, x), n.mul(y, y))); ang = n.m("ARCTAN2", y, x); fib = n.noise(n.comb(n.mul(ang, 5.0), n.mul(r, 2.5), 0.0), 3.2, 5, .7)
        slit = n.mr(n.add(n.mul(n.m("ABSOLUTE", x), n.add(5.2, n.mul(n.mul(y, y), 38.0))), 0.0), .34, .54); c = n.mix(n.mr(r, .08, .52), (.95, .50, 1.0, 1), (.46, .045, 1.0, 1)); c = n.mix(n.mr(r, .55, .80), c, (.05, .0, .16, 1)); s = n.mul(n.mul(slit, n.mr(fib, .25, .8, .35, 1.5)), n.mr(r, .86, .45, .10, 1.0))
        n.out(n.principled(Base_Color=(.006, .003, .010, 1), Roughness=.06, Specular_IOR_Level=.8, Coat_Weight=1.0, Coat_Roughness=.03, Emission_Color=c, Emission_Strength=n.mul(s, 1.5)))

    def flesh(n):
        u = n.attr("u"); p = n.attr("rest", out="Vector"); f = n.noise(p, 12.0, 5, .65); h = n.attr("heat"); ec, es, k = glow(n, h, .20, .95, 7.0); n.out(n.principled(Base_Color=n.mix(f, (.26, .040, .055, 1), (.13, .018, .030, 1)), Roughness=.26, Specular_IOR_Level=.6, Normal=n.bump(f, .5, .02), Emission_Color=ec, Emission_Strength=es))

    def membrane(n):
        """Leathery wing web: dark at the arm, thin and lit through towards the scalloped hem; wrinkles follow the fingers, some stretches of the hem and a few holes smoulder violet."""
        p = n.attr("rest", out="Vector"); u, v, w = n.attr("mu"), n.attr("mv"), n.attr("web"); x, y, _ = n.sep(p); sail = n.m("LESS_THAN", w, 3.5); a = n.noise(p, .33, 5, .62); b = n.noise(p, 2.2, 5, .62)
        q = n.comb(n.add(x, n.mul(a, 2.6)), n.mul(y, .16), 0.0); wr = n.noise(q, 1.15, 5, .62); fine = n.noise(q, 4.6, 4, .6); ve = n.voro(n.comb(n.add(n.mul(x, .42), n.mul(a, 1.3)), n.add(n.mul(y, .10), n.mul(b, .10)), 0.0), 1.0, "DISTANCE_TO_EDGE"); vein = n.mr(ve, .034, .004)
        thin = n.mul(n.mr(n.add(v, n.mul(n.sub(wr, .5), .5)), .60, 1.06, smooth=True), sail); c = n.mix(n.mr(a, .30, .70), (.058, .016, .011, 1), (.125, .031, .017, 1)); c = n.mix(n.mr(wr, .52, .72, 0, .65), c, (.030, .010, .009, 1)); c = n.mix(n.mr(b, .55, .8, 0, .5), c, (.040, .013, .011, 1)); c = n.mix(n.mul(vein, .55), c, (.030, .010, .009, 1)); bone = n.m("MAXIMUM", n.mr(n.m("ABSOLUTE", n.sub(u, .5)), .455, .5), n.mr(v, .07, .0)); c = n.mix(n.mul(bone, .7), c, (.050, .015, .012, 1))
        patch = n.mr(n.noise(p, .085, 2, .5), .50, .64); hem = n.mul(n.mul(n.mr(v, .84, 1.0), sail), n.mr(patch, 0, 1, .15, 1.0)); hole = n.add(n.noise(p, .62, 5, .66), n.add(n.mul(hem, .235), n.mul(n.noise(p, .13, 2, .5), .12))); keep = n.mul(n.mr(u, .0, .10), n.mr(u, 1.0, .90)); hole = n.mul(hole, n.mr(keep, 0, 1, .84, 1.0)); hole = n.mul(hole, n.mr(v, .10, .32, .80, 1.0)); cut = n.m("GREATER_THAN", hole, .775); rim = n.mr(hole, .705, .773); char = n.mr(hole, .610, .705); c = n.mix(char, c, (.012, .008, .009, 1))
        t = n.new("ShaderNodeValue"); t.label = "TIME"; t.name = "TIME"; fl = n.noise(p, 1.9, 4, .65, .5, w=t.outputs[0]); g = n.new("ShaderNodeValue"); g.label = "GLOW"; g.name = "GLOW"; g.outputs[0].default_value = 1.0; e = n.mul(n.mul(n.pow(rim, 2.4), n.mr(fl, .30, .70, .12, 1.5)), n.mul(4.6, g.outputs[0])); ec = n.mix(n.mr(rim, .2, .9), PU_DEEP, PU_MID); ec = n.mix(n.mr(rim, .90, 1.0, 0, .5), ec, PU_HOT)
        nr = n.bump(n.add(n.add(n.mul(wr, 1.5), n.mul(fine, .45)), n.add(n.mul(vein, .35), n.mul(b, .35))), .8, .05); s1 = n.principled(Base_Color=c, Roughness=.50, Specular_IOR_Level=.42, Normal=nr, Emission_Color=ec, Emission_Strength=e); deep = n.mix(n.mr(b, .35, .70), (.050, .009, .006, 1), (.026, .006, .005, 1)); lit = n.mix(n.mr(wr, .35, .70), (.40, .078, .017, 1), (.17, .028, .009, 1)); tc = n.mix(thin, deep, lit); tc = n.mix(n.mul(vein, .6), tc, (.040, .008, .006, 1)); tc = n.mix(n.m("MAXIMUM", char, bone), tc, (.012, .006, .006, 1)); body = n.mixs(.36, s1, n.bsdf("trans", tc, normal=nr)); n.out(n.mixs(cut, body, n.bsdf("transp", (1, 1, 1, 1))))

    M = bl.material
    return [M("d_skin", skin), M("d_horn", horn), M("d_tooth", tooth), M("d_eye", eye), M("d_flesh", flesh), M("d_scale", scale), M("d_mane", mane), M("d_membrane", membrane)]
