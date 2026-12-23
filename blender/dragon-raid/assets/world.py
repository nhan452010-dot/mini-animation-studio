"""The one shared world: rolling hills, barley slope, lane, village, church, windmill, woods. +y is up-field from the village edge; metres."""
import os, pickle, hashlib
import numpy as np
from lib.geo import Geo, fbm, smooth, norm, rot, xform, grid_quads
from assets import house, tree, props

CACHE = os.environ.get("DRAGON_CACHE", "/home/user/work/dragon/cache")
def sun_dir(az, el): az, el = np.radians(az), np.radians(el); return np.array([np.sin(az) * np.cos(el), np.cos(az) * np.cos(el), np.sin(el)])


SUNS = dict(field=(-104.0, 20.0), lane=(-157.0, 27.0))      # the light is placed per set-up, as on a film stage
MILL, MILL_YAW, CHURCH, CHURCH_YAW = np.array([-31., 292.]), .28, np.array([4.5, 214.]), -.12
LANE = np.array([[-7.0, -30], [-6.2, 0], [-7.5, 22], [-5.0, 60], [-1.5, 100], [-.6, 125], [0, 140], [.6, 158], [1.2, 172], [.0, 184], [-6, 197], [-15, 225], [-24, 262], [-30, 284]], float)
SQUARE = np.array([1.2, 183.])


def S(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def lane_x(y): return np.interp(y, LANE[:, 1], LANE[:, 0])


def lane_dist(x, y):
    """Distance to the lane centre line."""
    P = np.stack([np.asarray(x, float), np.asarray(y, float)], -1); d = np.full(P.shape[:-1], 1e9)
    for a, b in zip(LANE[:-1], LANE[1:]): v = b - a; t = np.clip(((P - a) @ v) / (v @ v), 0, 1); d = np.minimum(d, np.linalg.norm(P - a - t[..., None] * v, axis=-1))
    return d


def base(x, y):
    n = lambda s, o: fbm(np.stack([x / s + o, y / s - o, 0 * x + .37 * o], -1), 3); r = np.hypot(x, y); h = 10.5 * S(18, 138, y) + 15.5 * S(118, 222, y) + 2.2 * n(70., 3.1) * S(25, 90, r) + .35 * n(14., 7.7) * S(6, 40, r)
    h = h + 17.5 * np.exp(-((x - MILL[0]) / 46) ** 2 - ((y - MILL[1]) / 50) ** 2); far = S(260, 900, y); h = h + far * (96 + 84 * n(520., 11.) + 11 * n(170., 5.)) + S(900, 2600, y) * (330 + 520 * n(1100., 2.4)); side = S(60, 260, np.abs(x)) * S(20, 200, y); return h + side * (10 + 24 * n(150., 9.3))


def height(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float); h = base(x, y); d = lane_dist(x, y); lx = lane_x(np.clip(y, -30, 184)); flat = base(lx, y); w = S(9, 2.5, d) * S(230, 200, y); h = h * (1 - w) + flat * w
    q = np.hypot((x - SQUARE[0]) / 15, (y - SQUARE[1]) / 13); wq = S(1.25, .75, q); h = h * (1 - wq) + base(np.array(SQUARE[0]), np.array(SQUARE[1])) * wq; rut = np.exp(-((d - .74) / .20) ** 2) * .075 - .05 * np.exp(-(d / .3) ** 2); return h - rut * S(4, 1.5, d) + .03 * fbm(np.stack([x * .9, y * .9, 0 * x], -1), 3)


def cached(key, fn, *a, **k):
    os.makedirs(CACHE, exist_ok=True); p = f"{CACHE}/{key}_{hashlib.md5(repr((a, sorted(k.items()))).encode()).hexdigest()[:8]}.pkl"
    if os.path.exists(p): return pickle.load(open(p, "rb"))
    g = fn(*a, **k); g.arrays_ = g.arrays(); h = Geo(); V, T, Q, TM, QM, A = g.arrays_
    with open(p + f".{os.getpid()}", "wb") as f: pickle.dump(g.arrays_, f, 4)
    os.replace(p + f".{os.getpid()}", p); return g.arrays_


def burn_fn(seed, amount):
    r = np.random.default_rng(seed); cs = [(r.uniform(-3.2, 3.2), r.uniform(-1.6, 1.6), r.uniform(1.3, 2.6), r.uniform(1.0, 2.0)) for _ in range(3)]
    def f(x, y): d = np.max([amount * (1.55 - np.sqrt(((x - a) / u) ** 2 + ((y - b) / v) ** 2)) for a, b, u, v in cs], 0); return d + .34 * fbm(np.stack([x * 1.3, y * 1.3, x * 0 + seed], -1), 4)
    return f


# seed, L, D, kwargs ; unique cottages used by the placements below
KIT = [dict(seed=5, L=8.5, D=5.4, front="xwdwx"), dict(seed=9, L=9.6, D=5.6, front="wxdww", storeys=2, chim=-.3), dict(seed=12, L=7.4, D=5.0, front=".wdw", hip=1.3, chim=.5), dict(seed=17, L=10.2, D=5.8, front="wxwdw.", chim=.2), dict(seed=23, L=8.0, D=5.4, front="wdxw", storeys=2, hip=1.4, chim=-.5), dict(seed=31, L=6.6, D=4.8, front="xdw", chim=.5)]
# x, y, yaw (deg), kit index
HOUSES = [(-7.4, 146.0, 92, 0), (7.6, 142.5, -88, 1), (-7.9, 157.5, 87, 4), (8.1, 154.8, -93, 2), (-9.0, 169.5, 95, 5), (9.4, 167.0, -90, 3), (-14.5, 186.0, 80, 1), (18.5, 184.0, -104, 0),
          (-22.0, 140.0, 20, 2), (-33.0, 151.0, -12, 3), (-27.0, 168.0, 35, 0), (24.0, 139.0, -14, 5), (31.0, 153.0, 12, 0), (25.0, 168.0, -30, 4), (-44.0, 163.0, 8, 5), (43.0, 170.0, -20, 2), (-36.0, 186.0, 25, 4), (36.0, 189.0, 5, 3), (-52, 142, 12, 0), (52, 146, -16, 1)]
# x, y, kind, scale
TREES = [(-15.5, 133, 0, 1.05), (14.8, 131, 1, .95), (-16.5, 158, 2, 1.1), (17.0, 160.5, 0, 1.0), (-20.5, 178, 1, 1.25), (24.5, 199, 2, 1.35), (-10, 206, 0, 1.3), (30, 211, 1, 1.4), (-29, 135, 3, 1.0), (-40, 139, 1, 1.15), (34, 134.5, 2, 1.05), (41, 141, 0, 1.1), (-58, 156, 2, 1.3), (57, 160, 3, 1.2), (12.4, 201, 3, .9), (-3.5, 226, 1, 1.35), (-46, 178, 0, 1.35), (47, 184, 1, 1.4), (-9.4, 137.4, 4, .8), (11.6, 176.5, 4, .85)]


def materials(bl, soot=0.0, char=0.0):
    M = house.materials(bl, soot=soot); t = tree.materials(bl, char=char); return M, t


def ground_material(bl, wet=0.0, ash=0.0):
    def f(n):
        p = n.geo(); w = n.attr("dirt"); g = n.attr("grass"); fl = n.attr("field"); a = n.noise(p, .9, 5, .62); b = n.noise(p, 7.0, 6, .68); c3 = n.noise(p, 46.0, 4, .7); peb = n.voro(p, 11.0, "F1"); pk = n.mul(n.mr(peb, .30, .16), n.mr(n.noise(p, 2.3, 3), .50, .62))
        dirt = n.mix(n.mr(b, .3, .7), (.135, .092, .056, 1), (.265, .195, .125, 1)); dirt = n.mix(n.mr(a, .5, .72, 0, .6), dirt, (.105, .070, .043, 1)); dirt = n.mix(n.mr(c3, .55, .8, 0, .5), dirt, (.36, .285, .19, 1)); dirt = n.mix(pk, dirt, (.33, .30, .255, 1)); gr = n.mix(n.mr(b, .3, .7), (.052, .072, .022, 1), (.125, .135, .042, 1)); gr = n.mix(n.mr(a, .42, .7, 0, .7), gr, (.21, .175, .065, 1))
        far = n.noise(n.v("MULTIPLY", p, (.021, .021, .0)), 1.0, 2, .5); stripe = n.noise(n.v("MULTIPLY", p, (.75, .05, 0)), 1.0, 4, .6); fie = n.mix(n.mr(b, .3, .7), (.40, .265, .095, 1), (.62, .435, .165, 1)); fie = n.mix(n.mr(stripe, .40, .66, 0, .45), fie, (.30, .20, .075, 1)); c = n.mix(n.add(g, n.mul(n.sub(b, .5), .5)), dirt, gr); c = n.mix(fl, c, fie); pk2 = n.attr("pick"); c = n.mix(n.mul(n.mr(pk2, .30, .02), .45), c, (.17, .155, .055, 1)); c = n.mix(n.mr(n.attr("hedge"), .1, .7), c, n.mix(n.mr(c3, .35, .7), (.016, .024, .008, 1), (.052, .070, .020, 1)))
        c = n.mix(n.mul(n.attr("under"), .62), c, n.mix(n.mr(c3, .42, .70), (.030, .021, .011, 1), (.115, .078, .034, 1)))
        if ash > 0: c = n.mix(n.mul(n.mr(n.noise(p, .55, 5, .66), .36, .60), ash), c, (.020, .017, .015, 1))
        n.out(n.principled(Base_Color=c, Roughness=n.mixf(wet, .93, .35), Specular_IOR_Level=.3, Normal=n.bump(n.add(n.add(n.mul(b, .55), n.mul(c3, .16)), n.mul(pk, .5)), .9, .05)))
    return bl.material("ground", f)


def fields_far(x, y):
    """Patchwork of the distant hills: 1 barley, 0 pasture."""
    u = x / 118 + .30 * fbm(np.stack([x / 260, y / 260, 0 * x], -1), 2) * 2; v = y / 150 + .35 * fbm(np.stack([x / 240 + 9, y / 240, 0 * x], -1), 2) * 2; i, j = np.floor(u), np.floor(v); r = np.modf(np.abs(np.sin(i * 127.1 + j * 311.7) * 43758.5453))[0]; fu, fv = u - i, v - j; e = np.minimum(np.minimum(fu, 1 - fu) * 118, np.minimum(fv, 1 - fv) * 150); return r, e


def ground(bl, cam, fwd=0.0, half=.55, near=.4, far=6000, na=420, nr=620, name="ground", mat=None, **m):
    """Polar terrain patch around the camera so that detail follows the view."""
    a = np.linspace(-half, half, na) + fwd; r = near * (far / near) ** np.linspace(0, 1, nr); A, R = np.meshgrid(a, r); X = cam[0] + np.sin(A) * R; Y = cam[1] + np.cos(A) * R; Z = height(X, Y); d = lane_dist(X, Y); nse = fbm(np.stack([X * .45, Y * .45, 0 * X], -1), 4)
    q = np.hypot((X - SQUARE[0]) / 12.5, (Y - SQUARE[1]) / 11); vill = S(119, 127, Y); dirt = np.maximum(S(2.9, 1.7, d + 1.1 * nse), vill * S(1.15, .85, q + .25 * nse)); dirt = np.maximum(dirt, vill * S(4.6, 3.0, d + 1.6 * nse) * S(195, 180, Y)); r_, e = fields_far(X, Y); farm = S(262, 300, Y + 30 * nse); hedge = farm * S(3.4, 1.4, e + 1.2 * nse); Z = Z + hedge * (1.9 + .9 * nse); cut = S(-3.6, -3.0, X + .5 * nse) * S(9.9, 9.3, X + .5 * nse) * S(44.6, 45.3, Y + .4 * nse) * S(64.5, 63.8, Y + .4 * nse) * S(2.2, 3.0, d + .5 * nse); under = (Y < 124.6) * S(2.0, 2.7, d + .5 * nse) * (1 - cut); dirt = np.maximum(dirt, .72 * under); field = np.where(farm > .5, (r_ > .66) * S(1.5, 5, e), cut); g = Geo(); g.add(np.stack([X, Y, Z], -1).reshape(-1, 3), quads=grid_quads(nr, na, wrap_b=False)[:, ::-1], dirt=dirt.ravel(), grass=(1 - dirt).ravel(), field=field.ravel(), hedge=hedge.ravel(), under=under.ravel(), pick=np.where(farm > .5, r_, .3).ravel())
    return bl.obj(name, bl.mesh(name, g, [mat or ground_material(bl, **m)]))


def build(bl, lod=62, soot=0.0, burnt=None, trees=True, grass_at=None, grass_n=26000, far_trees=True, houses=True, seed=4):
    """Place the village. burnt: dict house index -> burn amount (0..1.3). Returns dict of named object lists."""
    M, tm = materials(bl, soot, 0.0); out = dict(houses=[], trees=[], church=[], mill=[], props=[]); burnt = burnt or {}; meshes = {}
    def me(key, arr, mats):
        if key not in meshes: meshes[key] = bl.mesh_from_arrays(key, arr[0], arr[1], arr[2], arr[3], arr[4], arr[5], mats)
        return meshes[key]
    def put(kind, key, arr, mats, x, y, yaw, z=0.0, s=1.0, R=None): o = bl.obj(key, me(key, arr, mats), xform(rot((0, 0, 1), yaw) if R is None else R, (x, y, float(height(x, y)) + z), s)); out[kind].append(o); return o
    if houses:
        for i, (x, y, yaw, k) in enumerate(HOUSES):
            kw = dict(KIT[k]); near = y < 185 and abs(x) < 15; dens = lod if near else lod * .45; kw["dens"] = int(dens)
            if i in burnt: b = burnt[i]; key = f"h{k}_{i}_b{b}_{int(dens)}"; arr = cached(key, lambda **q: house.cottage(burn=burn_fn(100 + i, b), **q), **kw)
            else: key = f"h{k}_{int(dens)}"; arr = cached(key, house.cottage, **kw)
            put("houses", key, arr, M, x, y, np.radians(yaw), z=.12)
        put("church", "church", cached("church", props.church), M, *CHURCH, CHURCH_YAW); put("mill", "mill", cached("mill", props.windmill), M, *MILL, MILL_YAW)
    if trees:
        TK = [dict(seed=4), dict(seed=7, h=10.5, spread=.58), dict(seed=11, h=8.2, spread=.72), dict(seed=19, h=12.5, spread=.50, leaves=32000), dict(seed=23, h=6.2, leaves=17000)]; T = [cached(f"tree{i}", tree.tree, **k) for i, k in enumerate(TK)]
        for x, y, k, s in TREES: put("trees", f"tree{k}", T[k], [tm["bark"], tm["leaf"]], x, y, x * 1.7 + y, s=s, z=-.1)
        B = [cached(f"bush{i}", tree.bush, i + 1, r=1.0 + .25 * i) for i in range(3)]; rng = np.random.default_rng(seed)
        for x, y, yaw, k in HOUSES:
            for _ in range(3): a = rng.uniform(0, 6.28); L = KIT[k]["L"] / 2; q = rot((0, 0, 1), np.radians(yaw)) @ np.array([rng.choice([-1, 1]) * (L + .6), rng.uniform(-2.4, 2.4), 0]); put("trees", f"bush{_}", B[_], [tm["leaf"], tm["leaf"]], x + q[0], y + q[1], a, s=rng.uniform(.45, .85))
        if far_trees:
            N = 11000; y = 230 + 2100 * rng.uniform(0, 1, N) ** 1.7; x = rng.uniform(-1, 1, N) * (70 + y * .42); r, e = fields_far(x, y); wood = fbm(np.stack([x / 130, y / 130, 0 * x + 3], -1), 3); hill = np.hypot(x - MILL[0], y - MILL[1]); keep = ((e < 5.5) | (wood > .13)) & (hill > 24) & (y > 236); x, y = x[keep], y[keep]; n = len(x); s = rng.uniform(.75, 1.35, n) * np.where(y > 700, 1.25, 1.0); a = rng.uniform(0, 6.28, n); Mx = np.zeros((n, 3, 3)); Mx[:, 0, 0] = np.cos(a) * s; Mx[:, 0, 1] = -np.sin(a) * s; Mx[:, 1, 0] = np.sin(a) * s; Mx[:, 1, 1] = np.cos(a) * s; Mx[:, 2, 2] = s
            low = [cached(f"treelow{i}", tree.tree, **{**TK[i], "leaves": 2600, "leaf": .26}) for i in range(4)]; out["far"] = [bl.instancer("fartrees", [bl.mesh_from_arrays(f"tl{i}", *l[:5], l[5], [tm["bark"], tm["leaf"]]) for i, l in enumerate(low)], np.stack([x, y, height(x, y) - .2], 1), rng.integers(0, 4, n), M=Mx)]
    if grass_at is not None:
        cx, cy, half, r1 = grass_at; rng = np.random.default_rng(seed + 9); protos = [bl.mesh(f"gt{i}", tree.grass_tuft(i, dry=.35 + .12 * i), [tm["grass"]]) for i in range(5)]; a = rng.uniform(-half, half, grass_n); r = .8 * (r1 / .8) ** rng.uniform(0, 1, grass_n) ** .75; x = cx + np.sin(a) * r; y = cy + np.cos(a) * r; d = lane_dist(x, y); nse = fbm(np.stack([x * .45, y * .45, 0 * x], -1), 4); q = np.hypot((x - SQUARE[0]) / 12.5, (y - SQUARE[1]) / 11); keep = (d + 1.6 * nse > 2.9) & (q + .25 * nse > .95) | (rng.uniform(0, 1, grass_n) < .035); keep &= np.abs(d) > .95
        x, y, r = x[keep], y[keep], r[keep]; n = len(x); s = rng.uniform(.55, 1.35, n) * (1 + .012 * r); a = rng.uniform(0, 6.28, n); Mx = np.zeros((n, 3, 3)); Mx[:, 0, 0] = np.cos(a) * s; Mx[:, 0, 1] = -np.sin(a) * s; Mx[:, 1, 0] = np.sin(a) * s; Mx[:, 1, 1] = np.cos(a) * s; Mx[:, 2, 2] = s * rng.uniform(.7, 1.3, n); out["grass"] = [bl.instancer("grass", protos, np.stack([x, y, height(x, y)], 1), rng.integers(0, 5, n), M=Mx)]
    out["mats"] = M; out["tmats"] = tm; out["put"] = put; return out


def dress(bl, W, skip=()):
    """Street furniture: carts, barrels, fences, walls, well, stooks, haystacks."""
    M = W["mats"]; C = cached; put = lambda kind, key, *a, **k: None if key in skip else W["put"](kind, key, *a, **k); P = lambda pts: np.array([(x, y, float(height(x, y))) for x, y in pts])
    put("props", "well", C("well", props.well), M, 1.6, 181.5, .4); put("props", "cart_a", C("cart_a", props.cart, 5, 14), M, 3.1, 150.6, 1.45); put("props", "cart_b", C("cart_b", props.cart, 6, 0), M, -5.6, 178.6, .5)
    for i, (x, y) in enumerate(((-4.15, 142.4), (-4.25, 143.1), (4.35, 146.9), (-4.3, 160.9), (4.6, 158.2), (4.7, 171.3))): put("props", f"barrel{i % 3}", C(f"barrel{i % 3}", props.barrel, i % 3 + 1), M, x, y, i * 1.3)
    for i, (x, y) in enumerate(((-3.8, 143.9), (3.85, 148.0), (2.6, 181.0), (-4.0, 154.6))): put("props", "bucket", C("bucket", props.bucket), M, x, y, i * 2.1)
    for i, (x, y, s) in enumerate(((-20, 131.5, 1.0), (19.5, 133.0, .95), (-12.5, 172.5, .9), (30, 144, 1.1), (-38, 145, 1.05))): put("props", f"hay{i % 2}", C(f"hay{i % 2}", props.haystack, i % 2 + 3), M, x, y, i, s=s)
    for i, (sd, pts) in enumerate(((3, [(-4.6, 126.0), (-4.5, 131), (-4.7, 137.0), (-5.0, 140.6)]), (4, [(4.0, 125.5), (4.2, 130.5), (4.6, 136.6)]), (5, [(-5.0, 126.0), (-12, 126.8), (-21, 126.0), (-33, 127.5)]), (6, [(4.4, 125.5), (12, 126.2), (22, 125.4), (36, 127.0)]))):
        arr = C(f"dry{sd}_{i}", lambda **k: props.drywall(sd, P(pts), h=.92, detail=3 if i > 1 else 4), i=i); bl.obj(f"dry{i}", bl.mesh_from_arrays(f"dry{i}", *arr[:5], arr[5], M))
    for i, pts in enumerate(([(-5.2, 151.6), (-7.6, 151.8), (-10.6, 151.7)], [(5.4, 148.6), (8.0, 148.7), (11.4, 148.9)], [(-5.6, 163.6), (-8.4, 163.4), (-11, 163.6)], [(5.8, 160.2), (8.6, 160.3), (12, 160.4)])):
        arr = C(f"wat{i}", lambda **k: props.wattle(i + 2, P(pts)), i=i); bl.obj(f"wat{i}", bl.mesh_from_arrays(f"wat{i}", *arr[:5], arr[5], M))
