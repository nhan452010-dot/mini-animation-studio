"""Broadleaf trees and shrubs: recursive branching with folded leaf cards."""
import numpy as np
from lib.geo import Geo, multi_tubes, norm, rot

BARK, LEAF = 0, 1


def tree(seed, h=9.0, spread=0.62, leaves=26000, leaf=0.075, trunk=0.34, bare=0.0, crown=0.32, char=0.0):
    rng = np.random.default_rng(seed); g = Geo(); paths = {}; tips = []
    def grow(p, d, L, r, lvl):
        k = 7; P = [p]; dd = d.copy()
        for i in range(k - 1):
            dd = norm(dd + rng.normal(0, .10 + .05 * lvl, 3) + np.array([0, 0, .06 if lvl < 2 else -.01])); P.append(P[-1] + dd * L / (k - 1))
        P = np.array(P); R = np.linspace(r, r * (.62 if lvl < 4 else .3), k); 
        if lvl == 0: R[0] *= 1.45; R[1] *= 1.10
        paths.setdefault(k, []).append((P, R))
        if lvl >= 4 or r < .012:
            for i in range(2, k): tips.append((P[i], norm(P[i] - P[i - 1]), lvl))
            return
        if lvl >= 3:
            for i in range(3, k): tips.append((P[i], dd, lvl))
        n = {0: 5, 1: 4, 2: 4, 3: 4}[lvl]; base = rng.uniform(0, 6.28)
        for j in range(n):
            t = rng.uniform(crown if lvl == 0 else .30, 1.0) if j else 1.0; i = min(int(t * (k - 1)), k - 2); q = P[i] + (P[i + 1] - P[i]) * (t * (k - 1) - i)
            a = base + 2.4 * j + rng.normal(0, .3); el = rng.uniform(.45, 1.05) if j else rng.uniform(.05, .3); ax = norm(np.cross(dd, [np.cos(a), np.sin(a), .1])); nd = rot(ax, el * (spread / .62)) @ dd
            grow(q, nd, L * rng.uniform(.58, .80), max(.010, r * rng.uniform(.48, .66) * (1.1 if j == 0 else 1)), lvl + 1)
    grow(np.zeros(3), np.array([rng.normal(0, .05), rng.normal(0, .05), 1.0]), h * .40, trunk, 0)
    P = np.array([p for p, _ in paths[7]]); R = np.array([r for _, r in paths[7]]); V, Q = multi_tubes(P, R, 7); g.add(V, quads=Q, mat=BARK, rnd=.5)
    if leaves and tips:
        tp = np.array([t[0] for t in tips]); n = int(leaves * (1 - bare)); i = rng.integers(0, len(tp), n); c = tp[i] + rng.normal(0, .20, (n, 3)) * [1, 1, .8]
        u = norm(rng.normal(size=(n, 3)) + [0, 0, -.35]); nn = norm(rng.normal(size=(n, 3)) * .7 + [0, 0, .9]); w = norm(np.cross(u, nn)); nn = np.cross(w, u); s = leaf * rng.uniform(.6, 1.25, n)[:, None]
        a, b, l, r_, m1 = c, c + u * s * 2.0 - nn * s * .25, c + u * s * .9 + w * s * .62 + nn * s * .16, c + u * s * .9 - w * s * .62 + nn * s * .16, c + u * s * .95
        V = np.stack([a, l, b, m1, r_], 1).reshape(-1, 3); t = np.array([[0, 1, 3], [1, 2, 3], [0, 3, 4], [3, 2, 4]]); T = (t[None] + (np.arange(n) * 5)[:, None, None]).reshape(-1, 3)
        ctr = tp.mean(0); dpt = np.linalg.norm((c - ctr) / (tp.std(0) * 2 + 1e-3), axis=1); g.add(V, T, mat=LEAF, rnd=np.repeat(rng.uniform(0, 1, n), 5), dep=np.repeat(np.clip(dpt, 0, 1.5), 5))
    return g


def bush(seed, r=1.0, leaves=6000, leaf=.05):
    rng = np.random.default_rng(seed); g = Geo(); m = 26; a = rng.uniform(0, 6.28, m); el = rng.uniform(.5, 1.5, m); d = np.stack([np.cos(a) * np.cos(el), np.sin(a) * np.cos(el), np.sin(el)], 1); s = np.linspace(0, 1, 6)
    P = d[:, None] * (s * r)[None, :, None] * rng.uniform(.6, 1.1, (m, 1, 1)) + rng.normal(0, .03, (m, 6, 3)) * s[None, :, None]; V, Q = multi_tubes(P, np.linspace(.02, .005, 6)[None].repeat(m, 0) * r, 5); g.add(V, quads=Q, mat=BARK, rnd=.5)
    i = rng.integers(0, m, leaves); j = rng.integers(1, 6, leaves); c = P[i, j] + rng.normal(0, .13 * r, (leaves, 3)); c[:, 2] = np.abs(c[:, 2]); u = norm(rng.normal(size=(leaves, 3))); nn = norm(rng.normal(size=(leaves, 3)) * .7 + [0, 0, .9]); w = norm(np.cross(u, nn)); q = leaf * rng.uniform(.6, 1.3, leaves)[:, None]
    V = np.stack([c, c + u * q + w * q * .55, c + u * q * 2, c + u * q - w * q * .55], 1).reshape(-1, 3); Qd = (np.arange(4)[None] + (np.arange(leaves) * 4)[:, None]); g.add(V, quads=Qd, mat=LEAF, rnd=np.repeat(rng.uniform(0, 1, leaves), 4), dep=1.0)
    return g


def grass_tuft(seed, n=46, h=.26, r=.10, dry=.5):
    """A tuft of meadow grass, a few seed heads included."""
    rng = np.random.default_rng(seed); g = Geo(); a = rng.uniform(0, 6.28, n); b = np.stack([np.cos(a), np.sin(a), 0 * a], 1) * (r * np.sqrt(rng.uniform(0, 1, n)))[:, None]; s = np.linspace(0, 1, 5); L = h * rng.uniform(.45, 1.25, n)
    az = a + rng.normal(0, .8, n); d = np.stack([np.cos(az), np.sin(az), 0 * az], 1); bend = rng.uniform(.1, 1.0, n)
    C = b[:, None] + np.array([0, 0, 1.])[None, None] * (L[:, None] * (s - .25 * bend[:, None] * s ** 2.4))[..., None] + d[:, None] * (L[:, None] * bend[:, None] * .75 * s ** 2)[..., None]
    w = np.stack([-np.sin(az), np.cos(az), 0 * az], 1)[:, None] * (rng.uniform(.0018, .0036, n)[:, None] * np.array([.8, 1, .85, .55, .06]))[..., None]
    V = np.stack([C - w, C + w], 2).reshape(-1, 3); i = np.arange(4); q = np.stack([2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2], -1); Q = (q[None] + (np.arange(n) * 10)[:, None, None]).reshape(-1, 4)
    g.add(V, quads=Q, mat=0, rnd=np.repeat(np.clip(rng.normal(dry, .28, n), 0, 1), 10), hgt=np.tile(np.repeat(s, 2), n)); return g


def materials(bl, autumn=0.15, char=0.0):
    def bark(n):
        p = n.coord("Object"); a = n.noise(n.v("MULTIPLY", p, (9, 9, 1.6)), 2.4, 6, .65); c = n.mix(n.mr(a, .3, .7), (.045, .034, .025, 1), (.17, .135, .10, 1)); c = n.mix(char, c, (.012, .010, .009, 1)); n.out(n.principled(Base_Color=c, Roughness=.9, Normal=n.bump(a, 1.0, .03)))
    def leaf(n):
        r = n.attr("rnd"); d = n.attr("dep"); o = n.info("Random"); c = n.mix(r, (.045, .085, .018, 1), (.115, .155, .035, 1)); c = n.mix(n.mr(r, 1 - autumn, 1.0), c, (.32, .20, .045, 1)); c = n.mix(n.mul(o, .45), c, (.13, .125, .03, 1)); c = n.mix(char, c, (.02, .015, .012, 1))
        n.out(n.mixs(.42 * (1 - char), n.principled(Base_Color=c, Roughness=.48, Specular_IOR_Level=.35), n.bsdf("trans", n.mix(1.0, c, (1.9, 2.1, .9, 1), "MULTIPLY"))))
    def grass(n):
        r = n.attr("rnd"); h = n.attr("hgt"); o = n.info("Random"); c = n.ramp(r, [(0, (.060, .105, .022)), (.45, (.125, .165, .040)), (.75, (.33, .27, .10)), (1, (.55, .42, .19))]); c = n.mix(n.mr(h, .35, 0, 0, .55), c, (.045, .040, .015, 1)); c = n.mix(n.mul(o, .3), c, (.24, .20, .07, 1)); c = n.mix(char, c, (.012, .010, .008, 1))
        n.out(n.mixs(.38 * (1 - char), n.principled(Base_Color=c, Roughness=.42, Specular_IOR_Level=.4), n.bsdf("trans", n.mix(1.0, c, (1.5, 1.5, 1.0, 1), "MULTIPLY"))))
    return dict(bark=bl.material("bark", bark), leaf=bl.material("leaf", leaf), grass=bl.material("grass", grass))
