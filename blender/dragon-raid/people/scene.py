"""Blender side of the villagers: materials, meshes that are rewritten every frame with velocity blur, hair curves, lights, proxies."""
import numpy as np, pickle, os
import bpy
from mathutils import Matrix
from lib import bl, geo
from people import clothes as cl, body as bd
from people.body import B
from assets import world as w

NOT = np.zeros((0, 3), int)


def cloth_paint(q, col):
    """Per-vertex colour of a garment (wear, fading, dirt towards the hem) and its small creases as offsets along the normal."""
    p, h = q.final_attr(q.attrs["rp"]).astype(float), q.final_attr(q.attrs["dirt"]).astype(float); c = np.array(col); f = lambda k, o, x=0.: .5 + .62 * geo.fbm(p * np.array(k) + x, o); a, b, d = f((3.1,) * 3, 3), f((19.,) * 3, 3, 5.), f((11.,) * 3, 4, 9.); C = c * (.70 + .58 * geo.smooth(.25, .78, a))[:, None] + .012 * a[:, None]; m = .42 * geo.smooth(.52, .80, b)[:, None]; C = C * (1 - m) + (c * .55 + np.array([.042, .032, .022])) * m; m = (.8 * np.clip((h - .5) * 1.9, 0, 1) * geo.smooth(.24, .62, d))[:, None]; C = C * (1 - m) + np.array([.155, .108, .066]) * m
    s = geo.fbm(p * [15, 13, 6.5] + .8 * geo.fbm(p * 7., 2)[:, None], 3); return np.clip(C, .004, .85), .0034 * s * (1 - .5 * (q.name in ("wraps", "belt")))


def cloth_mat(name, thin=.10, linen=False):
    def f(n): p = n.attr("rp", out="Vector"); C = n.attr("col", out="Color"); wv = n.noise(n.v("MULTIPLY", p, (620, 430, 560)), 1., 1, .5); C = n.mix(n.mr(wv, .32, .62), n.mix(.42, C, (.02, .016, .012, 1)), C); s = n.principled(Base_Color=C, Roughness=.92, Specular_IOR_Level=.22, Sheen_Weight=.05 if linen else .16, Sheen_Roughness=.5, Normal=n.bump(wv, .5, .0012)); n.out(n.mixs(thin, s, n.bsdf("trans", C)))
    return bl.material(name, f)


def materials():
    """Shared material table."""
    M = {k: cloth_mat("c_" + k, .22 if k == "white" else .15 if k == "linen" else .06, k in ("linen", "white")) for k, v in cl.COL.items() if k not in ("leather", "straw")}; at = lambda n: n.attr("rp", out="Vector")
    def leather(n): p = at(n); a = n.noise(p, 14., 5, .65); h = n.attr("dirt"); c = n.mix(n.mr(a, .3, .75), (.060, .032, .017, 1), (.175, .098, .052, 1)); c = n.mix(n.mul(n.mr(h, .1, 1.), n.mr(n.noise(p, 30., 4), .3, .6)), c, (.20, .145, .092, 1)); n.out(n.principled(Base_Color=c, Roughness=n.mr(a, .3, .7, .45, .75), Specular_IOR_Level=.4, Normal=n.bump(n.add(n.noise(p, 60., 4, .6), n.mul(n.noise(p, 9., 3), 2.)), .5, .006)))
    def skin(n): c = n.attr("col", out="Color"); p = n.attr("rp", out="Vector"); f = n.noise(p, 210., 2, .65); c = n.mix(n.mr(f, .35, .7, 0, .22), c, n.mix(.5, c, (.5, .22, .14, 1))); n.out(n.principled(Base_Color=c, Roughness=.50, Specular_IOR_Level=.42, Subsurface_Weight=.16, Subsurface_Radius=(1., .33, .16), Subsurface_Scale=.010, Normal=n.bump(f, .35, .0020)))
    def straw(n): p = at(n); q = n.sep(p); r = n.m("SINE", n.mul(q[1], 95.)); b = n.noise(n.v("MULTIPLY", p, (55., 60., 1.)), 1., 3, .6); c = n.mix(n.mr(b, .25, .75), (.27, .175, .062, 1), (.62, .46, .205, 1)); c = n.mix(n.mr(r, -1, -.3, .55, 0), c, (.13, .08, .03, 1)); s = n.principled(Base_Color=c, Roughness=.62, Specular_IOR_Level=.35, Normal=n.bump(n.add(n.mul(r, .6), b), .7, .004)); n.out(n.mixs(.16, s, n.bsdf("trans", c)))
    def teeth(n): n.out(n.principled(Base_Color=(.52, .42, .31, 1), Roughness=.35))
    def eye(n):
        a = n.attr("ang"); c = n.new("ShaderNodeObjectInfo").outputs["Color"]; p = n.attr("rp", out="Vector"); ir = n.mix(n.mr(n.noise(n.v("MULTIPLY", p, (900, 60, 900)), 1., 3), .3, .7), n.mix(.55, c, (0, 0, 0, 1)), c); ir = n.mix(n.mr(a, .33, .41, 0, .8), ir, (.015, .012, .010, 1)); k = n.mix(n.mr(a, .15, .18), (.002, .002, .002, 1), ir); k = n.mix(n.mr(a, .395, .435), k, (.58, .50, .45, 1)); n.out(n.principled(Base_Color=k, Roughness=.06, Specular_IOR_Level=.5))
    def tool(kind):
        def f(n):
            p = n.attr("wuv", out="Vector"); r = n.attr("rnd")
            if kind == "wood": g = n.noise(n.v("MULTIPLY", p, (4., 60., 60.)), 1., 4, .6); n.out(n.principled(Base_Color=n.mix(n.mr(g, .3, .7), (.115, .070, .038, 1), (.30, .20, .115, 1)), Roughness=.62, Normal=n.bump(g, .4, .002)))
            elif kind == "iron": g = n.noise(n.coord(), 30., 4, .6); n.out(n.principled(Base_Color=n.mix(n.mr(g, .4, .65), (.30, .29, .28, 1), (.13, .075, .045, 1)), Metallic=.85, Roughness=n.mr(g, .3, .7, .28, .6)))
            elif kind == "straw": c = n.ramp(r, [(0, (.30, .185, .07)), (.5, (.52, .36, .14)), (1, (.70, .53, .25))]); n.out(n.mixs(.15, n.principled(Base_Color=c, Roughness=.6), n.bsdf("trans", c)))
            elif kind == "apple": n.out(n.principled(Base_Color=n.ramp(r, [(0, (.36, .045, .02)), (.6, (.40, .16, .03)), (1, (.30, .32, .05))]), Roughness=.35))
            else: n.out(n.principled(Base_Color=n.mix(r, (.075, .045, .026, 1), (.17, .105, .058, 1)), Roughness=.8))
        return f
    M.update(leather=bl.material("leather", leather), skin=bl.material("skin", skin), straw=bl.material("strawhat", straw), band=M["dark"], teeth=bl.material("teeth", teeth), eye=bl.material("eye", eye)); T = {k: bl.material("t_" + k, tool(k)) for k in ("wood", "iron", "straw", "apple", "dark")}; M["tools"] = [T["wood"]] * 10; M["tools"][cl.IRON], M["tools"][cl.DARK], M["tools"][cl.STRAW], M["tools"][8] = T["iron"], T["dark"], T["straw"], T["apple"]; return M


def hair_mat(name, col):
    def f(n): r = n.attr("hr"); c = np.array(col); C = n.mix(n.mr(r, 0, 1), (*c * .55, 1), (*np.minimum(c * 1.5 + .004, .85), 1)); n.out(n.mixs(.20, n.principled(Base_Color=C, Roughness=.38, Specular_IOR_Level=.45), n.bsdf("trans", C)))
    return bl.material(name, f)


def curves(name, X, r, mat, rng, xmat=None):
    """Strands (n,k,3) with root radius r as a Cycles hair object."""
    n, k = X.shape[:2]; c = bpy.data.hair_curves.new(name); c.add_curves([k] * n); c.position_data.foreach_set("vector", X.astype(np.float32).ravel()); a = c.attributes.get("radius") or c.attributes.new("radius", "FLOAT", "POINT"); a.data.foreach_set("value", np.tile(r * (1 - np.linspace(0, 1, k) ** 2 * .75), n).astype(np.float32)); h = c.attributes.new("hr", "FLOAT", "CURVE"); h.data.foreach_set("value", rng.uniform(0, 1, n).astype(np.float32)); c.materials.append(mat); return bl.obj(name, c)


class Puppet:
    """A villager in the Blender scene; pose(j) writes frame j of its baked performance."""

    def __init__(s, p, D, M, tag="", hair=True):
        s.p, s.D, s.ob = p, D, []; mk = lambda n, q, mat, at: bl.obj(n, bl.mesh_from_arrays(n, np.zeros((q[0], 3)), NOT, q[1], mats=[mat], attrs=at)); tag = tag or p.name
        for q in p.parts:
            at = {k: q.final_attr(v) for k, v in q.attrs.items()}
            if q.name == "skin": at["col"] = np.clip(at["col"], 0, 1)
            elif q.mat in cl.COL and q.mat not in ("leather", "straw"): at["col"], q.crease = cloth_paint(q, cl.COL[q.mat])
            nv = q.n + (2 * len(q.hem[0]) if q.hem else 0); o = mk(f"{tag}_{q.name}", (nv, q.f), M[q.mat], at); o.data.attributes.new("velocity", "FLOAT_VECTOR", "POINT"); s.ob.append(o)
        X, c, F, ang = p.eye; o = mk(f"{tag}_eyes", (2 * len(X), np.concatenate([F, F + len(X)])), M["eye"], dict(ang=np.r_[ang, ang], rp=np.r_[X, X])); o.color = (*p.spec["eye"], 1); o.data.attributes.new("velocity", "FLOAT_VECTOR", "POINT"); s.eye = o; rng = np.random.default_rng(5); hm = hair_mat("hair_" + tag, p.spec["haircol"]); s.rigid = [(curves(f"{tag}_hair{i}", x - p.act.H[B["Head"]], r, hm, rng), "head") for i, (x, r) in enumerate(p.hair)] if hair else []; s.tools = []
        for i, (n, T) in enumerate(D["tools"]): g, _ = cl.tool(n); s.tools.append((bl.obj(f"{tag}_{n}{i}", bl.mesh(n, g, M["tools"], smooth=True)), T))

    def verts(s, j):
        """Both shutter states of all deforming parts, as (object, (2,n,3))."""
        p, D = s.p, s.D; A = D["R"][j].astype(float); t = D["P"][j] - np.einsum("tbij,bj->tbi", A, p.act.H); out = []
        for q, o in zip(p.parts, s.ob):
            if q.mode == "sim": X = D["sim"][q.name][j]
            else:
                V = q.V
                if q.name == "skin":
                    V = V.copy()
                    for sd in "LR":
                        for n, wt in D["hand"][sd]: V += wt[j] * p.hands[(sd, n)]
                if q.name in ("skin", "teeth"): V = V + sum((wt[j] * p.expr[n][q.name == "teeth"] for n, wt in D["expr"]), 0.)
                if q.mode == "head": X = np.stack([V @ A[h, B["Head"]].T + t[h, B["Head"]] for h in (0, 1)])
                else: a = A[:, q.idx]; X = np.einsum("tnk,tnkij,nj->tni", np.broadcast_to(q.wt, (2,) + q.wt.shape), a, V) + np.einsum("nk,tnkj->tnj", q.wt, t[:, q.idx])
            out.append((o, np.stack([q.final(X[0]), q.final(X[1])])))
        X, c, F, _ = p.eye; E = []
        for h in (0, 1): R = geo.xform()[:3, :3]; g = D["gaze"][j, h]; import_ = bd.norm(np.cross(np.array([0, -1., 0]), g) + 1e-12); a = np.arccos(np.clip(-g[1], -1, 1)); R = geo.rot(import_, a) if a > 1e-4 else np.eye(3); Q = np.concatenate([X @ R.T + c[0], X @ R.T + c[1]]); E.append(Q @ A[h, B["Head"]].T + t[h, B["Head"]])
        out.append((s.eye, np.stack(E))); return out

    def pose(s, j):
        for o, X in s.verts(j):
            m = o.data; m.vertices.foreach_set("co", ((X[0] + X[1]) / 2).astype(np.float32).ravel()); m.attributes["velocity"].data.foreach_set("vector", ((X[1] - X[0]) * 60).astype(np.float32).ravel()); m.update()
        for o, _ in s.rigid: key(o, [geo.xform(s.D["R"][j, h, B["Head"]], s.D["P"][j, h, B["Head"]]) for h in (0, 1)])
        for o, T in s.tools: key(o, T[j])

    def points(s, j):
        """Joint cloud for framing."""
        return np.concatenate([s.D["P"][j].reshape(-1, 3)] + [(T[j] @ np.array([[0, 0, 0, 1], [0, 0, 1.6, 1], [.8, 0, 0, 1.]]).T).transpose(0, 2, 1)[..., :3].reshape(-1, 3) for _, T in s.D["tools"]])


def key(o, Ms, fr=(.75, 1.25)):
    """Linear transform keys at shutter open and close around scene frame 1."""
    o.rotation_mode = "QUATERNION"; last = None
    for M, f in zip(Ms, fr):
        l, q, sc = Matrix(np.asarray(M, float).tolist()).decompose()
        if last is not None and last.dot(q) < 0: q = -q
        last = q; o.location, o.rotation_quaternion, o.scale = l, q, sc; o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_quaternion", frame=f)
    act = o.animation_data.action
    for fc in (act.fcurves if hasattr(act, "fcurves") else [c for l in act.layers for st in l.strips for b in st.channelbags for c in b.fcurves]):
        for k in fc.keyframe_points: k.interpolation = "LINEAR"


def proxies(shot, col=None):
    """Ground (and houses, cart) that only bounce and block light."""
    lane = shot in ("S03", "S08", "S09"); cx, cy, r = (0, 150, 60) if lane else (0, 52, 70); n = 140; q = np.linspace(-1, 1, n); q = np.sign(q) * np.abs(q) ** 1.6 * r; X, Y = np.meshgrid(cx + q, cy + q); d = w.lane_dist(X, Y); g = geo.Geo(); field = ((Y < 124) & (d > 2.4)).astype(float); g.add(np.stack([X, Y, w.height(X, Y) - .002], -1).reshape(-1, 3), quads=geo.grid_quads(n, n, wrap_b=False), field=field.ravel())
    m = bl.material("proxy", lambda n: n.out(n.principled(Base_Color=n.mix(n.attr("field"), (.20, .145, .09, 1), (.40, .275, .11, 1)), Roughness=1., Specular_IOR_Level=0.))); out = [bl.obj("ground", bl.mesh("ground", g, [m]))]
    if lane:
        from scipy.spatial import ConvexHull
        hm = bl.material("house", lambda n: n.out(n.principled(Base_Color=(.33, .27, .19, 1), Roughness=1.)))
        for i, (x, y, yaw, k) in enumerate(w.HOUSES[:7]): kw = dict(w.KIT[k], dens=int(62 * .45)); V = w.cached(f"h{k}_{int(62 * .45)}", w.house.cottage, **kw)[0]; z = V[:, 2]; ev = np.quantile(z[np.abs(V[:, 1]) > np.abs(V[:, 1]).max() - .12], .1); M4 = geo.xform(geo.rot((0, 0, 1), np.radians(yaw)), (x, y, float(w.height(x, y)) + .12)); wall = V[(z < ev - .1)][::5]; wall = wall[np.abs(wall[:, 1]) < kw["D"] / 2 + .15]; roof = V[z > ev - .1][::5]; out += [bl.obj(f"h{i}{k_}", bl.mesh_from_arrays(f"h{i}{k_}", U, ConvexHull(U).simplices, np.zeros((0, 4), int), mats=[hm], smooth=False), M4) for k_, U in (("w", wall), ("r", roof))]
        a = w.cached("cart_a", w.props.cart, 5, 14); out.append(bl.obj("cart", bl.mesh_from_arrays("cart", *a[:5], None, [hm]*10), geo.xform(geo.rot((0, 0, 1), 1.45), (3.1, 150.6, float(w.height(3.1, 150.6))))))
    for o in out: o.visible_camera = False
    return out
