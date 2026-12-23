"""Village props that share the cottage material list: church, windmill, walls, fences, carts, sheaves, well, tools."""
import numpy as np
from lib.geo import Geo, tube, norm, fbm, smooth, rot, xform, sweep, rect_section, multi_ribbons, cube_sphere
from assets.house import stone_wall, beam, window, door, plank_panel, panel, stones, box_between, STONE, MORTAR, PLASTER, WOOD, THATCH, GLASS, DARK, IRON, PAINT, STRAW

UP = np.array([0, 0, 1.0])


def shingles(g, rng, o, u, v, L, H, row=.34, w=.26, mat=WOOD, taper=None):
    """Rows of split shingles on the plane o + u*a + v*b. taper(b/H) -> (a0,a1) fractions for hipped or spire faces."""
    o, u, v = (np.asarray(k, float) for k in (o, u, v)); n = norm(np.cross(u, v)); rows = int(H / row) + 1; P = []; D = []
    for j in range(rows):
        b = min(j * row, H - .01); a0, a1 = (0, 1) if taper is None else taper(b / H); x = a0 * L + (-.5 * w if j % 2 else 0)
        while x < a1 * L:
            ww = w * rng.uniform(.75, 1.2); x0, x1 = max(x, a0 * L), min(x + ww * .95, a1 * L); x += ww
            if x1 - x0 < .04: continue
            P.append(o + u * (x0 + x1) / 2 + v * (b - .04) + n * .02); D.append((x1 - x0, row * rng.uniform(1.22, 1.45), rng.uniform(.010, .022)))
    P = np.array(P); D = np.array(D); m = len(P); c = np.array([[-.5, 0, 0], [.5, 0, 0], [.5, 1, 0], [-.5, 1, 0], [-.5, 0, 1], [.5, 0, 1], [.5, 1, .2], [-.5, 1, .2]]); tl = rng.uniform(.10, .15, m)
    V = P[:, None] + u * (c[None, :, 0] * D[:, None, 0])[..., None] + v * (c[None, :, 1] * D[:, None, 1])[..., None] + n * (c[None, :, 2] * D[:, None, 2] + tl[:, None] * (1 - c[None, :, 1]) * D[:, None, 1] * .5)[..., None]
    q = np.array([[4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [3, 0, 4, 7]]); r = np.repeat(rng.uniform(0, .9, m), 8); wv = np.stack([np.tile(c[:, 1] * .4, m), np.tile(c[:, 0] * .2, m), np.repeat(rng.uniform(0, 60, m), 8)], 1); g.add(V.reshape(-1, 3), quads=(q[None] + (np.arange(m) * 8)[:, None, None]).reshape(-1, 4), mat=mat, rnd=r, wuv=wv)


def arch_window(g, rng, c, u, n, w, h, lit=0.0):
    """Lancet window with stone surround and leaded glass."""
    c, u, n = (np.asarray(k, float) for k in (c, u, n)); t = np.linspace(0, 1, 9); R = w * 1.05; a = np.arccos(1 - w / 2 / R); L = [(-w / 2 + R - R * np.cos(a * s), h - w * .85 + R * np.sin(a * s)) for s in t]; pts = [(-w / 2, 0)] + L; pts += [(-x, z) for x, z in L[::-1][1:]] + [(w / 2, 0)]; P = np.array([c + u * x + UP * z for x, z in pts])
    g.add(np.concatenate([P - n * .16, [c + UP * h * .5 - n * .16]]), [(i, (i + 1) % len(P), len(P)) for i in range(len(P))], mat=GLASS, rnd=.4, lit=lit)
    V, T, Q, _ = sweep(P + n * .02, rect_section(.16, .22, .02), n); g.add(V, T, Q, STONE, rnd=.62); beam(g, rng, c - u * (w / 2 + .15) + n * .06, c + u * (w / 2 + .15) + n * .06, .26, .14, ref=UP, mat=STONE, wob=.004, rnd=.62)
    beam(g, rng, c - n * .08, c + UP * (h - .05) - n * .08, .07, .07, ref=n, wob=.0, mat=STONE, rnd=.62)
    for z in np.arange(.35, h - .3, .35): g.add(*box_between(c - u * w / 2 + UP * z - n * .14, c + u * w / 2 + UP * z - n * .14, .014, .014), mat=IRON, rnd=.5)


def church(seed=1, course=.30, detail=3, lit=0.0):
    """Stone parish church: nave along +x behind a west tower with a shingled spire."""
    rng = np.random.default_rng(seed); g = Geo(); L, D, H = 17., 8.2, 5.4; T, HT = 5.4, 15.0; pitch = np.radians(52)
    for o, u, n, ln, sk in (((0, -D / 2, 0), (1, 0, 0), (0, -1, 0), L, 1), ((L, D / 2, 0), (-1, 0, 0), (0, 1, 0), L, 1), ((L, -D / 2, 0), (0, 1, 0), (1, 0, 0), D, 0)):
        o, u, n = (np.array(k, float) for k in (o, u, n)); xs = [2.2 + 4.2 * i for i in range(4)] if sk else [D / 2]; ww, wh = (1.0, 3.0) if sk else (2.0, 4.6); z0 = 1.5; skip = [(x - ww / 2, x + ww / 2, z0, z0 + wh) for x in xs]; stone_wall(g, rng, o, u, n, ln, -.5, H, thick=.09, skip=skip, course=course, detail=detail)
        for x in xs: arch_window(g, rng, o + u * x + UP * z0, u, n, ww, wh, lit)
        if sk:
            for x in np.arange(0.2, L + .1, 4.2): stone_wall(g, rng, o + u * (x - .35) + n * .75, u, n, .7, -.5, H * .72, thick=.07, course=course, detail=detail, taper=.09); stone_wall(g, rng, o + u * (x + .35) + n * .75, -n, u, .75, -.5, H * .72, thick=.05, course=course, detail=detail); stone_wall(g, rng, o + u * (x - .35), n, -u, .75, -.5, H * .72, thick=.05, course=course, detail=detail)
    zr = H + D / 2 * np.tan(pitch); sl = np.hypot(D / 2 + .4, (D / 2 + .4) * np.tan(pitch)); z0 = H - .4 * np.tan(pitch)
    shingles(g, rng, (-.1, -D / 2 - .4, z0), (1, 0, 0), norm(np.array([0, 1, np.tan(pitch)])), L + .6, sl); shingles(g, rng, (L + .5, D / 2 + .4, z0), (-1, 0, 0), norm(np.array([0, -1, np.tan(pitch)])), L + .6, sl); beam(g, rng, (-.1, 0, zr + .02), (L + .5, 0, zr + .02), .22, .16)
    m = 14
    for i in range(m): y0, y1 = -D / 2 + D * i / m, -D / 2 + D * (i + 1) / m; h0, h1 = (D / 2 - abs(y0)) * np.tan(pitch), (D / 2 - abs(y1)) * np.tan(pitch); g.add([(L, y0, H), (L, y1, H), (L, y1, H + h1), (L, y0, H + h0)], quads=[(0, 1, 2, 3)], mat=PLASTER, rnd=.5)
    c = np.array([-T / 2, 0, 0]); hs = T / 2
    for k in range(4):
        R = rot((0, 0, 1), k * np.pi / 2); u, n = R @ [1, 0, 0], R @ [0, -1, 0]; o = c + n * hs - u * hs; bel = [(T / 2 - .95, T / 2 - .25, HT - 3.4, HT - 1.0), (T / 2 + .25, T / 2 + .95, HT - 3.4, HT - 1.0)]; sk = list(bel); dr = k == 3
        if dr: sk.append((T / 2 - .8, T / 2 + .8, 0, 2.6))
        else: sk.append((T / 2 - .3, T / 2 + .3, 5.6, 7.4))
        stone_wall(g, rng, o, u, n, T, -.6, HT, thick=.10, skip=sk, course=course, detail=detail, taper=.006); g.add([o + u * .1 - n * .5 + UP * (HT - 3.5), o + u * (T - .1) - n * .5 + UP * (HT - 3.5), o + u * (T - .1) - n * .5 + UP * (HT - .8), o + u * .1 - n * .5 + UP * (HT - .8)], quads=[(0, 1, 2, 3)], mat=DARK)
        for a, b, zz, zt in bel:
            for z in np.arange(zz + .1, zt, .24): beam(g, rng, o + u * a + UP * z - n * .10, o + u * b + UP * z - n * .10, .22, .035, ref=norm(UP + n * .9), wob=.002)
        if dr: door(g, rng, o + u * T / 2, u, n, 1.5, 2.5)
        else: arch_window(g, rng, o + u * T / 2 + UP * 5.6, u, n, .6, 1.8, lit)
        for zc in (4.6, 9.8, HT): beam(g, rng, o - u * .12 + UP * zc + n * .06, o + u * (T + .12) + UP * zc + n * .06, .28, .24, ref=UP, mat=STONE, wob=.004, rnd=.6)
        for s in (0, 1): p = o + u * (T * s) + n * .05; beam(g, rng, p - UP * .6, p + UP * HT, .42, .42, ref=n, mat=STONE, wob=.012, seg=.5, rnd=.55, bev=.03)
        # broach spire
        SH = 9.5; ap = c + UP * (HT + SH); b0 = o - u * .35 + n * .35 + UP * (HT + .05); w = T + .7; up_ = norm(ap - (b0 + u * w / 2)); ln = np.linalg.norm(ap - (b0 + u * w / 2)); shingles(g, rng, b0, u, up_, w, ln, row=.30, w=.24, taper=lambda t: (t / 2, 1 - t / 2)); e = b0 + 0 * u; beam(g, rng, e, ap, .13, .13, wob=.004)
    p = c + UP * (HT + SH - .2); beam(g, rng, p, p + UP * 1.9, .07, .07, ref=(1, 0, 0), mat=IRON, wob=0); beam(g, rng, p + UP * 1.25 - [.42, 0, 0], p + UP * 1.25 + [.42, 0, 0], .07, .07, mat=IRON, wob=0); return g


def windmill(seed=1):
    """Smock mill (no sails): brick-stone base, eight-sided weatherboard body, boat cap. Shaft at (0,-2.55,10.6) facing -y."""
    rng = np.random.default_rng(seed); g = Geo(); a = np.arange(8) * np.pi / 4 + np.pi / 8; ring = lambda r, z: np.stack([r * np.cos(a), r * np.sin(a), 0 * a + z], 1); A, B, C = ring(3.6, -.6), ring(3.45, 2.2), ring(2.35, 9.6)
    for i in range(8):
        j = (i + 1) % 8; p, q = A[i], A[j]; u = norm((q - p) * [1, 1, 0]); n = np.array([u[1], -u[0], 0]); ln = np.linalg.norm(q - p); sk = [(ln / 2 - .55, ln / 2 + .55, 0, 2.1)] if i == 5 else (); stone_wall(g, rng, p * [1, 1, 0], u, n, ln, -.6, 2.2, course=.22, detail=3, skip=sk, taper=.05)
        if i == 5: door(g, rng, (p + q) / 2 * [1, 1, 0], u, n, 1.0, 2.0)
        z = 0.; k = 34
        for s in range(k): t0, t1 = s / k, (s + 1.25) / k; P0, P1 = B[i] + (C[i] - B[i]) * t0, B[j] + (C[j] - B[j]) * t0; Q0, Q1 = B[i] + (C[i] - B[i]) * t1, B[j] + (C[j] - B[j]) * t1; nn = norm(np.cross(P1 - P0, Q0 - P0)); f = rng.uniform(0, 50); w_ = np.linalg.norm(P1 - P0); h_ = np.linalg.norm(Q0 - P0); g.add([P0 + nn * .055, P1 + nn * .055, Q1 + nn * .01, Q0 + nn * .01, P0, P1], quads=[(0, 1, 2, 3), (4, 5, 1, 0)], mat=WOOD, rnd=rng.uniform(.1, .8), wuv=np.array([(0, 0, f), (w_, 0, f), (w_, h_, f), (0, h_, f), (0, 0, f), (w_, 0, f)]))
        beam(g, rng, B[i], C[i], .20, .20, ref=norm(B[i] * [1, 1, 0]), wob=.004)
        if i in (5, 1, 3): m0 = (B[i] + B[j]) / 2; m1 = (C[i] + C[j]) / 2; c = m0 + (m1 - m0) * .55; nn = norm(np.cross(B[j] - B[i], C[i] - B[i])); up = norm(m1 - m0); window(g, rng, c + nn * .06, u, nn, .7, .9, shutters=False)
    # gallery
    for i in range(8):
        j = (i + 1) % 8; o0, o1 = ring(4.6, 3.0)[i], ring(4.6, 3.0)[j]; i0, i1 = ring(3.3, 3.0)[i], ring(3.3, 3.0)[j]
        for t in np.linspace(.02, 1, 14): beam(g, rng, i0 + (i1 - i0) * t, o0 + (o1 - o0) * t, .20, .04, wob=.002)
        beam(g, rng, o0, o1, .10, .12); beam(g, rng, o0 + UP * .95, o1 + UP * .95, .07, .08); beam(g, rng, o0, o0 + UP * 1.0, .09, .09, ref=(1, 0, 0)); beam(g, rng, (i0 * [1, 1, 0] + UP * 2.0) * [1.03, 1.03, 1], o0, .11, .11)
    # cap: boat-shaped shingle hull
    n1, n2 = 16, 13; th = np.linspace(0, np.pi, n2); X = []
    for s in np.linspace(-1, 1, n1): r = 2.55 * (1 - .28 * s * s) * (1 - .22 * max(0, s)); X.append(np.stack([r * np.cos(th), 0 * th + s * 3.0, 9.55 + 2.5 * np.sin(th) * (1 - .18 * s * s)], 1))
    X = np.array(X); m = n1 * n2; Q = [[i * n2 + j, i * n2 + j + 1, (i + 1) * n2 + j + 1, (i + 1) * n2 + j] for i in range(n1 - 1) for j in range(n2 - 1)]; uv = np.stack([X[..., 1].ravel(), np.tile(th * 2.5, n1), np.repeat(np.arange(n1) * 7.7, n2)], 1); g.add(X.reshape(-1, 3), quads=Q, mat=WOOD, rnd=.35, wuv=uv)
    for s, k in ((0, 0), (n1 - 1, 1)): c = X[s].mean(0); c[2] = 9.55; P = np.concatenate([X[s], [c]]); g.add(P, [(j, j + 1, n2) if k else (j + 1, j, n2) for j in range(n2 - 1)], mat=WOOD, rnd=.6, wuv=np.stack([P[:, 0], P[:, 2], 0 * P[:, 0]], 1))
    beam(g, rng, (0, -3.9, 10.6), (0, 1.0, 10.9), .42, .42, ref=UP, wob=.0, rnd=.3); return g


def sails(seed=2, R=8.2):
    """Four lattice sails in the xz plane around the origin (facing -y); two with cloth set."""
    rng = np.random.default_rng(seed); g = Geo()
    for k in range(4):
        Rk = rot((0, 1, 0), k * np.pi / 2 + .02); f = lambda x, y, z: Rk @ np.array([x, y, z]); beam(g, rng, f(0, 0, 0), f(0, 0, R), .20, .16, ref=(0, 1, 0), wob=.004)
        for z in np.arange(1.5, R, .42): beam(g, rng, f(-.12, -.05, z), f(1.55, .12, z), .045, .04, ref=(0, 1, 0), wob=.002)
        for x in (.42, .98, 1.52): beam(g, rng, f(x, -.03 + .1 * x, 1.45), f(x, -.03 + .1 * x, R - .05), .04, .035, ref=(0, 1, 0), wob=.002)
        beam(g, rng, f(-.30, -.05, 1.5), f(-.30, -.05, R - .1), .16, .03, ref=(0, 1, 0), wob=.002); u, v = np.meshgrid(np.linspace(0, 1, 9), np.linspace(0, 1, 22)); z = 1.6 + v * (R - 1.8); x = .05 + u * 1.45; y = -.10 + .1 * x - .10 * np.sin(np.pi * u) * (1 + .4 * np.sin(v * 40)); P = np.stack([x, y, z], -1).reshape(-1, 3) @ Rk.T; Q = [[j * 9 + i, j * 9 + i + 1, (j + 1) * 9 + i + 1, (j + 1) * 9 + i] for j in range(21) for i in range(8)]; g.add(P, quads=Q, mat=PLASTER, rnd=.5)
    beam(g, rng, (0, -.25, 0), (0, .4, 0), .5, .5, ref=UP, mat=IRON, wob=0); return g


def drywall(seed, path, h=.95, detail=4, course=.17):
    """Low fieldstone wall following a ground polyline (n,3); both faces plus coping stones."""
    rng = np.random.default_rng(seed); g = Geo(); path = np.asarray(path, float)
    for a, b in zip(path[:-1], path[1:]):
        d = b - a; L = np.linalg.norm(d[:2]); u = norm(d); n = norm(np.cross(u, UP)); S = rng.uniform(.8, 1.2); w = .26; stone_wall(g, rng, a + n * w, u, n, L, -.2, h - .1, thick=.10, course=course, detail=detail, mortar=False, taper=.08); stone_wall(g, rng, b - n * w, -u, -n, L, -.2 , h - .1, thick=.10, course=course, detail=detail, mortar=False, taper=.08)
        g.add([a + n * .2 + UP * -.1, b + n * .2 + UP * -.1, b + n * .15 + UP * (h - .15), a + n * .15 + UP * (h - .15), a - n * .2 + UP * -.1, b - n * .2 + UP * -.1, b - n * .15 + UP * (h - .15), a - n * .15 + UP * (h - .15)], quads=[(0, 1, 2, 3), (5, 4, 7, 6), (3, 2, 6, 7)], mat=MORTAR, rnd=.5)
        k = int(L / .26); t = (np.arange(k) + .5) / max(k, 1); C = a + d * t[:, None] + UP * (h - .02) + rng.normal(0, .015, (k, 3)); stones(g, rng, C, np.stack([np.full(k, L / max(k, 1) * 1.02), rng.uniform(.16, .26, k), rng.uniform(.42, .60, k)], 1), np.stack([u, norm(np.cross(n, u)) if np.cross(n, u)[2] > 0 else -norm(np.cross(n, u)), n]), n=detail, rough=.16)
    return g


def wattle(seed, path, h=1.05):
    """Woven hazel fence."""
    rng = np.random.default_rng(seed); g = Geo(); path = np.asarray(path, float); seg = np.linalg.norm(np.diff(path, axis=0), axis=1); s = np.concatenate([[0], np.cumsum(seg)]); at = lambda t: np.stack([np.interp(t, s, path[:, i]) for i in range(3)], -1); L = s[-1]; ps = np.arange(0, L + .01, .42)
    for i, t in enumerate(ps): p = at(t); q = p + UP * (h + rng.uniform(.02, .22)) + rng.normal(0, .03, 3); beam(g, rng, p - UP * .2, q, .055, .055, ref=(1, 0, 0), wob=.012, seg=.2)
    for j, z in enumerate(np.arange(.08, h, .062)):
        t = np.linspace(0, L, int(L / .07)); P = at(t); d = norm(np.gradient(P, axis=0)); n = np.cross(d, UP); ph = np.pi * (t / .42 + j); P = P + n * (.045 * np.cos(ph))[:, None] + UP * (z + .015 * np.sin(t * 2.1 + j * 1.7) + .012 * fbm(np.stack([t * 2, t * 0 + j * 3.3, t * 0], 1), 2))[:, None]; V, T, Q = tube(P, rng.uniform(.013, .021), 5); g.add(V, T, Q, WOOD, rnd=rng.uniform(.2, .9), wuv=np.stack([np.concatenate([np.repeat(t, 5), [0, L]]), np.zeros(len(V)), np.full(len(V), j * 3.1)], 1))
    return g


def ribbons(g, C, W, mat, rnd, **k):
    n, m = C.shape[:2]; V = np.stack([C - W, C + W], 2).reshape(-1, 3); q = np.array([[2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2] for i in range(m - 1)]); g.add(V, quads=(q[None] + (np.arange(n) * 2 * m)[:, None, None]).reshape(-1, 4), mat=mat, rnd=np.repeat(rnd, 2 * m), **k)


def sheaf(seed, n=2000, L=1.02, r=.17, tie=.43):
    """Tied bundle of cut barley, base at z=0: thin stalks, a waist, and ears that spread and nod outwards."""
    rng = np.random.default_rng(seed); g = Geo(); a = rng.uniform(0, 2 * np.pi, n); q = np.sqrt(rng.uniform(0, 1, n)) * r; l = L * rng.uniform(.84, 1.05, n); t = np.array([0, .22, tie, .64, .80, .90, .97, 1.03]); w = np.array([1.12, .82, .58, .78, 1.12, 1.42, 1.78, 2.15])
    b = a + rng.normal(0, .5, n); R = np.outer(q, w); e = np.maximum(t - .80, 0) / .23; out = rng.uniform(.01, .13, n) * L; nod = rng.uniform(.02, .19, n) * L * (.35 + .65 * q / r); D = np.stack([np.cos(b), np.sin(b), 0 * b], 1); C = np.stack([np.cos(a)[:, None] * R, np.sin(a)[:, None] * R, l[:, None] * t], -1); C[:, 1:, :2] += rng.normal(0, .010, (n, 7, 2)); C += D[:, None] * (out[:, None] * e ** 1.6)[..., None]; C[..., 2] -= nod[:, None] * e ** 2
    f = b + rng.uniform(-1.3, 1.3, n); T = np.stack([-np.sin(f), np.cos(f), 0 * f], 1); h = rng.uniform(.0014, .0022, n)[:, None] * np.array([1, 1, 1, 1, .9, 2.6, 3.1, .8]); ribbons(g, C, T[:, None] * h[..., None], STRAW, rng.uniform(.35, .92, n))
    k = np.repeat(np.arange(n), 3); m = len(k); s = rng.uniform(.15, 1, m)[:, None]; P = C[k, 5] * (1 - s) + C[k, 7] * s; d = C[k, 7] - C[k, 5]; d /= np.linalg.norm(d, axis=1, keepdims=True); d = d + rng.normal(0, .20, (m, 3)); A = P[:, None] + d[:, None] * (rng.uniform(.07, .14, m)[:, None] * np.array([0, .5, 1]))[..., None]; A[:, 2, 2] -= .012; ribbons(g, A, T[k][:, None] * (.00075 * np.array([1, .8, .3]))[None, :, None], STRAW, rng.uniform(.7, 1, m))      # awns
    a = np.linspace(0, 2 * np.pi, 26); V, T, Q = tube(np.stack([r * .62 * np.cos(a), r * .62 * np.sin(a), L * tie + .012 * np.sin(3 * a)], 1), .013, 6); g.add(V, T, Q, STRAW, rnd=.75); return g


def stook(seed, k=7):
    """Sheaves leaning together to dry, heads mingled in a bushy crown."""
    rng = np.random.default_rng(seed); g = Geo()
    for i in range(k): a = 2 * np.pi * i / k + rng.normal(0, .14); p = np.array([np.cos(a), np.sin(a), 0]) * (.43 + rng.normal(0, .03)); g.merge(sheaf(seed * 50 + i, 1500, 1.02 * rng.uniform(.94, 1.05), .16), xform(rot((-np.sin(a), np.cos(a), 0), -.33 + rng.normal(0, .05)) @ rot((0, 0, 1), rng.uniform(0, 6.28)), p))
    return g


def haystack(seed, r=1.7, h=2.9, n=26000):
    rng = np.random.default_rng(seed); g = Geo(); prof = lambda t: r * np.where(t < .45, .86 + .28 * np.sin(t / .45 * 1.57), 1.14 * np.sqrt(np.maximum(0, 1 - ((t - .45) / .57) ** 2))); m, k = 26, 40; t = np.linspace(0, 1, m); a = np.arange(k) / k * 2 * np.pi; X = np.stack([(prof(t)[:, None] * np.cos(a)).ravel(), (prof(t)[:, None] * np.sin(a)).ravel(), np.repeat(t * h, k)], 1); X *= 1 + .05 * fbm(X * 1.3 + seed, 3)[:, None]; g.add(X, quads=[[i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j] for i in range(m - 1) for j in range(k)], mat=THATCH, rnd=.5)
    u = rng.uniform(0, 1, n) ** .8; b = rng.uniform(0, 2 * np.pi, n); R = prof(u) * (1 + .05 * fbm(np.stack([np.cos(b) * 1.3, np.sin(b) * 1.3, u * h * 1.3], 1) + seed, 3)); P = np.stack([R * np.cos(b), R * np.sin(b), u * h], 1); N = norm(np.stack([np.cos(b), np.sin(b), .4 + u * 1.5], 1)); d = norm(np.stack([np.cos(b) * .4, np.sin(b) * .4, -1 + 0 * b], 1) + rng.normal(0, .38, (n, 3))); d = norm(d - N * ((d * N).sum(1, keepdims=True) - .10)); l = rng.uniform(.14, .42, n); s = np.array([0, .5, 1.]); C = P[:, None] + d[:, None] * (l[:, None] * s)[..., None] + N[:, None] * .01 - np.array([0, 0, 1]) * (.12 * l[:, None] * s ** 2)[..., None]; W = norm(np.cross(d, N))[:, None] * (rng.uniform(.002, .0045, n)[:, None] * np.array([1, .9, .3]))[..., None]; ribbons(g, C, W, STRAW, rng.uniform(.1, 1, n)); return g


def wheel(rng, g, M, R=.62, sp=10):
    P = lambda x, y, z: (M @ np.array([x, y, z, 1.]))[:3]; ax = M[:3, 1]; k = 28; a = np.linspace(0, 2 * np.pi, k + 1)
    ring = np.array([P(R * np.cos(t), 0, R * np.sin(t)) for t in a]); V, T, Q, uv = sweep(ring, rect_section(.075, .085, .01), ax); g.add(V, T, Q, WOOD, rnd=.4, wuv=np.concatenate([uv, np.zeros((len(uv), 1))], 1)); ring = np.array([P((R + .045) * np.cos(t), 0, (R + .045) * np.sin(t)) for t in a]); V, T, Q, _ = sweep(ring, rect_section(.055, .014, .002), ax); g.add(V, T, Q, IRON, rnd=.4)
    for i in range(sp): t = 2 * np.pi * i / sp; beam(g, rng, P(.08 * np.cos(t), 0, .08 * np.sin(t)), P(R * np.cos(t), 0, R * np.sin(t)), .045, .055, ref=ax, wob=.001)
    V, T, Q = tube(np.array([P(0, -.14, 0), P(0, -.07, 0), P(0, .07, 0), P(0, .14, 0)]), np.array([.06, .10, .10, .06]), 12); g.add(V, T, Q, WOOD, rnd=.2, wuv=np.zeros((len(V), 3)))


def cart(seed, load=0):
    """Two-wheel farm cart, shafts towards +x; load sheaves count."""
    rng = np.random.default_rng(seed); g = Geo()
    for s in (-1, 1): wheel(rng, g, xform(t=(0, s * .78, .66)))
    beam(g, rng, (0, -.8, .66), (0, .8, .66), .09, .09, wob=0)
    for s in (-1, 1): beam(g, rng, (-1.25, s * .52, .80), (2.9, s * .40, .78), .09, .10, wob=.01)
    for i, x in enumerate(np.arange(-1.2, 1.25, .16)): beam(g, rng, (x, -.62, .87), (x, .62, .87), .15, .03, wob=.002)
    for s in (-1, 1):
        for x in (-1.2, -.4, .4, 1.2): beam(g, rng, (x, s * .62, .85), (x, s * .74, 1.45), .05, .05, ref=(1, 0, 0), wob=.002)
        for z in (1.0, 1.2, 1.4): y = s * (.62 + .12 * (z - .85) / .6 + .02); beam(g, rng, (-1.25, y, z), (1.25, y, z), .13, .022, ref=(0, s, 0), wob=.003)
    for x in (-1.24, 1.24):
        for z in (1.0, 1.2): beam(g, rng, (x, -.64, z), (x, .64, z), .13, .022, ref=(1, 0, 0), wob=.003)
    for i in range(load): r = rng.uniform(-.25, .25); z = 1.0 + .20 * (i // 4); g.merge(sheaf(seed * 90 + i, 700), xform(rot((0, 0, 1), rng.normal(0, .18)) @ rot((0, 1, 0), 1.57), (-.95 + rng.uniform(-.15, .45), -.42 + .28 * (i % 4), z)))
    return g


def well(seed=1):
    rng = np.random.default_rng(seed); g = Geo(); k = 14
    for z in np.arange(-.1, .80, .20):
        a = (np.arange(k) + .5 * (int(z * 5 + 9) % 2)) / k * 2 * np.pi
        for t in a: u = np.array([-np.sin(t), np.cos(t), 0]); n = np.array([np.cos(t), np.sin(t), 0]); stones(g, rng, np.array([n * .72 + UP * (z + .1)]), np.array([[.33, .195, .30]]), np.stack([u, UP, n]), n=4)
    for s in (-1, 1): beam(g, rng, (s * .80, 0, -.2), (s * .80, 0, 2.05), .13, .13, ref=(1, 0, 0))
    beam(g, rng, (-.95, 0, 1.45), (.95, 0, 1.45), .14, .14); beam(g, rng, (-.85, 0, 2.05), (.85, 0, 2.05), .10, .10)
    for s in (-1, 1): shingles(g, rng, (-1.0 if s < 0 else 1.0, s * .85, 1.60), (-s * -1. if s > 0 else 1., 0, 0) if s < 0 else (-1., 0, 0), norm(np.array([0, -s, .75])), 2.0, 1.12, row=.24, w=.2)
    t = np.linspace(0, 2 * np.pi * 5, 90); V, T, Q = tube(np.stack([-.2 + t * .012, .085 * np.cos(t), 1.45 + .085 * np.sin(t)], 1), .016, 6); g.add(V, T, Q, STRAW, rnd=.8); V, T, Q = tube(np.array([(.1, .09, 1.45), (.1, .09, .95)]), .012, 6); g.add(V, T, Q, STRAW, rnd=.8); g.merge(bucket(seed), xform(t=(.1, .09, .62))); return g


def bucket(seed=1, r=.15, h=.28):
    rng = np.random.default_rng(seed); g = Geo(); k = 14
    for i in range(k): a = 2 * np.pi * i / k; n = np.array([np.cos(a), np.sin(a), 0]); beam(g, rng, n * r * .84, n * r + UP * h, 2 * np.pi * r / k * .98, .018, ref=n, wob=0, bev=.003)
    for z in (.06, .21): a = np.linspace(0, 2 * np.pi, 25); q = r * (.84 + .16 * z / h) + .012; V, T, Q = tube(np.stack([q * np.cos(a), q * np.sin(a), 0 * a + z], 1), .008, 5); g.add(V, T, Q, IRON, rnd=.4)
    a = np.linspace(0, np.pi, 14); V, T, Q = tube(np.stack([r * np.cos(a), 0 * a, h - .02 + .16 * np.sin(a)], 1), .006, 5); g.add(V, T, Q, IRON, rnd=.4); g.add(np.concatenate([np.stack([r * .9 * np.cos(np.arange(k) / k * 6.283), r * .9 * np.sin(np.arange(k) / k * 6.283), np.full(k, .04)], 1), [[0, 0, .04]]]), [(i, (i + 1) % k, k) for i in range(k)], mat=DARK); return g


def barrel(seed=1, r=.30, h=.86):
    rng = np.random.default_rng(seed); g = Geo(); k = 18; z = np.linspace(0, h, 9); q = r * (1 - .20 * (2 * z / h - 1) ** 2)
    for i in range(k): a = 2 * np.pi * i / k; n = np.array([np.cos(a), np.sin(a), 0]); V, T, Q, uv = sweep(np.outer(q, n) + np.outer(z, UP), rect_section(2 * np.pi * r / k * .97, .025, .004), n); g.add(V, T, Q, WOOD, rnd=rng.uniform(.1, .7), wuv=np.concatenate([uv, np.full((len(uv), 1), i * 3.3)], 1))
    for zz in (.08, .24, .62, .78): a = np.linspace(0, 2 * np.pi, 33); rr = np.interp(zz, z, q) + .018; V, T, Q, _ = sweep(np.stack([rr * np.cos(a), rr * np.sin(a), 0 * a + zz], 1), rect_section(.035, .006, .001), UP); g.add(V, T, Q, IRON, rnd=.4)
    g.add(np.concatenate([np.stack([r * .8 * np.cos(np.arange(k) / k * 6.283), r * .8 * np.sin(np.arange(k) / k * 6.283), np.full(k, h - .05)], 1), [[0, 0, h - .05]]]), [(i, (i + 1) % k, k) for i in range(k)], mat=WOOD, rnd=.5, wuv=np.random.default_rng(1).uniform(0, .3, (k + 1, 3))); return g
