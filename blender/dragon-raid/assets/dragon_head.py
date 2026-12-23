"""Dragon head: skull and jaw as implicit surfaces, plus horns, pale cheek and brow spikes, crown quills, teeth, eyes and tongue. Head frame: x forward, y left, z up,
origin at the neck joint, metres."""
import numpy as np
from lib.geo import Geo, catmull, frames, norm, fbm, smooth, tube, grid_quads, perlin, rot
from lib.sdf import SDF, vertex_normals, smooth_mesh

HINGE = np.array([0.42, 0.0, -0.40])       # jaw axis (parallel to y)
NARROW = .90                               # final squeeze of the whole head: a long, narrow skull
EYE = np.array([1.63, 0.560, 0.330]); EYE_R = 0.205


def upper():
    s = SDF()
    s.cone((-1.3, 0, -.10), (.2, 0, .10), .86, .80, .3, s=(1, .92, 1.05))                       # neck joint
    s.ell((.58, 0, .30), (1.08, .78, .70), .32)                                                 # cranium
    s.cone((1.25, 0, .24), (3.85, 0, .00), .56, .30, .28, s=(1, .92, .80))                      # muzzle
    s.cone((1.45, 0, .60), (2.6, 0, .47), .19, .11, .14); s.cone((2.6, 0, .47), (3.70, 0, .34), .11, .13, .12)   # bridge
    s.cone((2.05, .36, .43), (3.72, .245, .22), .125, .105, .09)                                # side ridges
    s.cone((.30, .86, -.04), (1.95, .62, .02), .24, .13, .15)                                   # cheekbone
    s.ell((.34, .76, -.46), (.60, .28, .50), .20)                                               # masseter
    s.cone((.95, .70, -.19), (2.6, .47, -.22), .15, .125, .11).cone((2.6, .47, -.22), (3.95, .27, -.25), .125, .145, .10)   # lip line
    s.ell((3.98, 0, .02), (.46, .38, .28), .16); s.cone((4.22, 0, .02), (4.44, 0, -.32), .17, .07, .12)     # nose, beak hook
    s.ell((3.95, .27, .20), (.30, .13, .15), .08); s.cone((3.80, .30, .31), (4.18, .27, .27), .055, .05, .05)   # nostril flare and rim
    s.ell((1.00, .94, .28), (.44, .15, .19), .14, op=-1)                                        # temple hollow
    s.ell((2.62, .60, .08), (.78, .135, .115), .13, op=-1)                                      # hollow under the side ridge
    s.ell((1.45, .86, -.14), (.55, .09, .07), .08, op=-1)                                       # crease under the cheekbone
    s.cone((1.0, 0, -.42), (3.9, 0, -.42), .50, .235, .12, op=-1, s=(1, 1, .72))                # palate
    R = rot((0, 1, 0), .30) @ rot((0, 0, 1), -.12)
    s.ell((1.66, .70, .34), (.38, .23, .150), .06, op=-1, R=R)                                  # eye socket
    s.cone((.62, .62, .82), (1.40, .67, .655), .25, .185, .16).cone((1.40, .67, .655), (2.05, .47, .415), .185, .115, .08).cone((2.05, .47, .415), (2.45, .33, .42), .115, .08, .08)   # overhanging brow
    s.cone((1.24, .745, .22), (1.70, .70, .12), .080, .075, .05).cone((1.70, .70, .12), (2.12, .53, .22), .075, .05, .05)  # lower lid
    s.cone((1.30, .74, .10), (1.95, .63, .00), .05, .04, .05)                                   # second fold
    s.ell((4.12, .335, .200), (.17, .085, .070), .04, op=-1, R=rot((0, 0, 1), .35))             # nostril
    s.cone((.15, .52, .86), (-.35, .74, 1.12), .36, .29, .16)                                   # horn bosses
    s.cone((.02, .82, .40), (-.35, .98, .50), .24, .17, .12); s.cone((.0, .90, .0), (-.30, 1.05, .02), .20, .13, .10)
    for x, y, z, r in ((2.30, .43, .30, .10), (2.62, .40, .27, .09), (2.94, .36, .24, .085), (3.24, .33, .21, .08), (3.52, .30, .19, .07)): s.ell((x, y, z), (r * 1.1, r * .7, r), .05)   # bony bosses along the ridge
    for t, r in ((.60, .10), (.885, .115)):                                                     # canine roots
        c = lipcurve(True); q = c[int(t * 119)]; s.cone(q + [0, .06, .02], q + [-.05, .07, .30], r, r * .55, .07)
    return s


def lower():
    s = SDF()
    s.cone((.26, .70, -.56), (1.6, .56, -.80), .32, .24, .13).cone((1.6, .56, -.80), (3.2, .31, -.72), .24, .175, .13).cone((3.2, .31, -.72), (3.92, .14, -.64), .175, .18, .12)
    s.ell((3.88, 0, -.72), (.38, .29, .22), .13)
    s.cone((.5, 0, -.92), (3.6, 0, -.78), .42, .20, .22, s=(1, 1.1, .42))
    s.cone((.55, .80, -.52), (1.9, .58, -.60), .11, .08, .07)                                   # lip fold
    s.cone((.6, 0, -.44), (3.75, 0, -.46), .44, .17, .10, op=-1, s=(1, 1, .75))
    s.cone((.18, .80, -.78), (-.26, .96, -.98), .22, .14, .12)
    s.cone((4.00, 0, -.84), (4.06, 0, -1.04), .13, .06, .07)
    for x, y, z, r in ((1.2, .70, -.84, .11), (1.65, .62, -.88, .10), (2.1, .54, -.86, .09), (2.55, .45, -.83, .085), (3.0, .37, -.80, .08)): s.ell((x, y, z), (r * 1.3, r * .7, r), .06)
    c = lipcurve(False); q = c[int(.925 * 119)]; s.cone(q + [0, .05, -.02], q + [-.03, .06, -.24], .10, .06, .07)
    return s


def folds(p):
    """Skin folds: snarl wrinkles across the muzzle, creases towards the mouth corner, scalloped lips."""
    x, y, z = p[..., 0], np.abs(p[..., 1]), p[..., 2]; w = .35 * fbm(p * 2.1, 2)
    snarl = (1 - np.abs(np.sin(9.5 * (x - .85 * y + .45 * z) + 5 * w))) ** 3 * smooth(2.1, 2.5, x) * smooth(3.85, 3.5, x) * smooth(-.18, .05, z)
    cheek = (1 - np.abs(np.sin(8.0 * (.75 * x + 1.1 * z) + 6 * w))) ** 3 * smooth(.6, .95, x) * smooth(2.1, 1.5, x) * smooth(.15, -.02, z) * smooth(-.75, -.45, z)
    lips = np.cos(2 * np.pi * x / .205) * smooth(1.0, 1.5, x) * smooth(4.2, 3.9, x) * np.exp(-((z + .20) / .11) ** 2)
    return .034 * snarl + .034 * cheek - .016 * lips


def wrinkles(amp, stretch=(1, 1, 1)):
    def f(p):
        q = p * np.asarray(stretch); return amp * (.75 * fbm(q * 2.3, 4) + .55 * (np.abs(perlin(q * 5.1 + 9)) - .35) + .25 * fbm(q * 13.0 + 3, 2)) + folds(p)
    return f


def horn(P, r0, n=18, seg=60, rings=16, ring_amp=.055, flute=.05, tip=.012, flat=.86):
    """Horn with growth rings that fade towards the tip and shallow flutes."""
    C = catmull(P, seg); t = np.linspace(0, 1, seg); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]); r = r0 * (1 - t) ** .82 * (1 - .12 * t) + tip
    ph = 2 * np.pi * rings * (t ** .85); r = r * (1 + ring_amp * (np.abs(np.sin(ph / 2)) ** .6 * 2 - 1) * (1 - t) ** .7); a = np.arange(n) * 2 * np.pi / n
    pr = 1 + flute * np.cos(5 * a[None] + 2.2 * t[:, None]) + .035 * fbm(np.stack([np.cos(a)[None] * 2 + 0 * t[:, None], np.sin(a)[None] * 2 + 0 * t[:, None], t[:, None] * 24 + 0 * a[None]], -1), 3)
    V, T, Q = tube(C, np.stack([r, r * flat], 1), n, pr); u = np.concatenate([np.repeat(t, n), [0, 1]]); return V, T, Q, u


def spike(base, d, L, r, n=8, seg=9, curve=(0, 0, 0), flat=.62, side=None):
    s = np.linspace(0, 1, seg)[:, None]; base, d = np.asarray(base, float), norm(np.asarray(d, float)); P = base + d * L * s + np.asarray(curve, float) * L * s ** 2
    R = r * (1 - s[:, 0]) ** .8 * (1 + .25 * np.exp(-(s[:, 0] / .12) ** 2)) + .004; V, T, Q = tube(P, np.stack([R * flat, R], 1), n, ref=side); return V, T, Q, np.concatenate([np.repeat(s[:, 0], n), [0, 1]])


SKIN, HORN, TOOTH, EYEM, FLESH, MANE = 0, 1, 2, 3, 4, 6


def lipcurve(upper_=True):
    c = np.array([[.95, .60, -.24], [1.6, .56, -.29], [2.4, .455, -.30], [3.1, .37, -.31], [3.7, .27, -.33], [4.12, .13, -.36], [4.24, 0.0, -.36]]) if upper_ else np.array([[.95, .60, -.55], [1.6, .53, -.56], [2.4, .42, -.545], [3.1, .315, -.53], [3.65, .205, -.50], [3.98, .10, -.50], [4.06, 0, -.50]])
    return catmull(c, 120)


def build(h=.022, seed=1):
    """Returns {'head': Geo, 'jaw': Geo} in rest pose with the jaw closed; attributes: heat, part-specific u."""
    rng = np.random.default_rng(seed); H, J = Geo(), Geo()
    V, T = upper().mesh((-1.75, -1.35, -1.1), (4.75, 1.35, 1.55), h, wrinkles(.030)); V = smooth_mesh(V, T, 1)
    inside = smooth(.06, -.06, V[:, 2]) * smooth(.62, .42, np.abs(V[:, 1]) + .06 * V[:, 0]) * smooth(.2, .8, V[:, 0]) * smooth(3.92, 3.75, V[:, 0]); N = vertex_normals(V, T); inside = inside * smooth(.15, -.25, N[:, 2])
    H.add(V, T, mat=SKIN, flesh=inside, heat=inside * smooth(2.4, .9, V[:, 0]) * .9, u=0.)
    V, T = lower().mesh((-.45, -1.2, -1.25), (4.45, 1.2, -.2), h, wrinkles(.026)); V = smooth_mesh(V, T, 1); N = vertex_normals(V, T)
    ins = smooth(-.72, -.52, V[:, 2] + .0) * smooth(.60, .40, np.abs(V[:, 1]) + .09 * V[:, 0]) * smooth(-.2, .3, N[:, 2]); J.add(V, T, mat=SKIN, flesh=ins, heat=ins * smooth(2.2, .8, V[:, 0]) * .8, u=0.)
    # horns
    MAIN = [(.18, .54, .86), (-.55, 1.02, 1.62), (-1.60, 1.66, 2.15), (-2.85, 2.22, 2.62), (-4.10, 2.46, 3.42), (-4.95, 2.34, 4.60)]
    SEC = [(.05, .84, .40), (-.75, 1.34, .66), (-1.70, 1.86, .74), (-2.75, 2.14, 1.12)]; TER = [(.0, .92, .0), (-.6, 1.24, -.06), (-1.3, 1.44, -.10), (-1.85, 1.48, .06)]
    for sg in (1, -1):
        m = np.array([1, sg, 1.])
        for P, r, k, rg in ((MAIN, .360, 80, 22), (SEC, .215, 46, 12), (TER, .155, 34, 8)):
            V, T, Q, u = horn(np.array(P) * m, r, 22 if r > .3 else 14, k, rg); T, Q = (T, Q) if sg > 0 else (T[:, ::-1], Q[:, ::-1]); H.add(V, T, Q, HORN, u=u, pale=.25 if r > .3 else .7)
        # brow, cheek and crown spikes
        for b, d, L, r in (((.78, .70, 1.0), (-.6, .30, .8), .62, .115), ((1.18, .70, .92), (-.45, .32, .8), .50, .10), ((1.55, .64, .84), (-.35, .30, .8), .38, .082), ((1.90, .54, .70), (-.3, .28, .8), .26, .062),
                           ((.55, 1.04, -.10), (-.75, .7, .1), .55, .10), ((.95, .98, .02), (-.7, .75, .1), .40, .08), ((1.35, .86, .10), (-.7, .75, .15), .28, .06), ((.12, 1.0, -.42), (-.9, .55, -.15), .72, .12),
                           ((2.35, .46, .50), (-.5, .35, .8), .20, .05), ((2.75, .42, .43), (-.5, .35, .8), .17, .045), ((3.15, .37, .37), (-.5, .35, .8), .15, .04), ((-.2, .45, 1.05), (-.7, .2, .7), .75, .12)):
            V, T, Q, u = spike(np.array(b) * m, np.array(d) * m, L, r, curve=(-.35, 0, .12)); H.add(V, T, Q, HORN, u=u, pale=.9)
        # frill of long pale spikes that sweep back from the brow and the cheeks
        for b, d, L, r in (((.30, .60, .98), (-.85, .30, .50), 1.35, .125), ((-.30, .66, .90), (-.88, .40, .36), 1.75, .150), ((-.42, .88, .58), (-.88, .55, .22), 1.60, .140), ((-.45, .98, .20), (-.90, .58, .02), 1.85, .150), ((-.38, 1.02, -.20), (-.90, .55, -.12), 1.65, .140), ((-.20, .98, -.52), (-.88, .48, -.26), 1.30, .125), ((.55, .92, .26), (-.85, .55, .20), .85, .100), ((.25, 1.0, -.30), (-.88, .60, -.08), .95, .105)):
            V, T, Q, u = spike(np.array(b) * m, np.array(d) * m, L * rng.uniform(.92, 1.08), r, 10, 12, curve=(-.30, -.10 * sg, .16)); H.add(V, T, Q, HORN, u=u, pale=.95)
        for b, d, L, r in (((-.05, .90, -.82), (-.85, .45, -.35), 1.05, .16), ((.45, .84, -.80), (-.7, .55, -.55), .62, .11), ((.95, .74, -.88), (-.6, .5, -.7), .46, .09), ((1.5, .64, -.90), (-.6, .4, -.75), .36, .075), ((2.1, .52, -.88), (-.6, .3, -.8), .28, .06), ((2.7, .40, -.86), (-.6, .25, -.8), .22, .05), ((3.6, .15, -.86), (-.5, .15, -.9), .30, .07)):
            V, T, Q, u = spike(np.array(b) * m, np.array(d) * m, L, r, curve=(-.35, 0, .10)); J.add(V, T, Q, HORN, u=u, pale=.8)
    for x, L in ((.15, 1.35), (-.25, 1.8), (-.65, 2.15), (-1.05, 2.3)):      # crown quills: the mane starts here and covers the neck joint
        for a in np.linspace(-1.05, 1.05, 6) + rng.normal(0, .06, 6): V, T, Q, u = spike((x + rng.normal(0, .06), .66 * np.sin(a), .12 + .84 * np.cos(a)), (-.92, .55 * np.sin(a), .58 * np.cos(a)), L * (1 - .25 * abs(a)) * rng.uniform(.85, 1.15), .055 + .034 * L, 8, 10, curve=(-.28, 0, -.05), flat=.6, side=(0, 0, 1)); H.add(V, T, Q, MANE, u=u)
    for b, d, L, r in (((3.60, 0, .42), (-.35, 0, 1), .26, .080), ((3.12, 0, .55), (-.45, 0, 1), .28, .08), ((2.65, 0, .60), (-.5, 0, 1), .22, .07), ((2.2, 0, .68), (-.5, 0, 1), .20, .065), ((1.5, 0, .86), (-.6, 0, 1), .30, .085), ((1.0, 0, .98), (-.65, 0, 1), .45, .11), ((.45, 0, 1.0), (-.7, 0, 1), .65, .14), ((-.2, 0, .92), (-.75, 0, 1), .85, .17), ((-.85, 0, .82), (-.75, 0, 1), .95, .18)):
        V, T, Q, u = spike(b, d, L, r, curve=(-.30, 0, .05), flat=.45, side=(0, 0, 1)); H.add(V, T, Q, HORN, u=u)
    V, T, Q, u = spike((4.04, 0, -.86), (-.15, 0, -1), .42, .085, curve=(-.35, 0, 0)); J.add(V, T, Q, HORN, u=u)
    # teeth: interlocking, canines longest
    def teeth(G, curve, up, spec, lenf):
        L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(curve, axis=0), axis=1))]); L /= L[-1]
        for t in spec:
            p = np.array([np.interp(t, L, curve[:, k]) for k in range(3)]); q = np.array([np.interp(min(t + .02, 1), L, curve[:, k]) for k in range(3)]); f = norm(q - p + 1e-9); ln = lenf(t) * rng.uniform(.86, 1.14); r = .038 + .105 * ln
            for sg in (1, -1):
                if t > .985 and sg < 0: continue
                m = np.array([1, sg, 1.]); d = np.array([.10, .16 * (1 - .4 * t), up]) + rng.normal(0, .045, 3); b = p + np.array([0, -.015, -.10 * up]); V, T, Q, u = spike(b * m, d * m, ln + .10, r, 9, 9, curve=(-.24, -.06 * sg, 0), flat=.74, side=(1, 0, 0)); G.add(V, T, Q, TOOTH, u=u)
    can = lambda c, w, a: (lambda t: a * np.exp(-((t - c) / w) ** 2))
    fu = lambda t: .15 + .09 * np.sin(np.pi * t) + can(.885, .030, .46)(t) + can(.60, .030, .22)(t) + can(.76, .02, .12)(t); fl = lambda t: .14 + .08 * np.sin(np.pi * t) + can(.925, .026, .42)(t) + can(.70, .028, .20)(t)
    teeth(H, lipcurve(True), -1, np.concatenate([np.linspace(.10, .56, 11), [.60, .645, .685, .72, .76, .80, .84, .885, .93, .965, .995]]), fu); teeth(J, lipcurve(False), 1, np.concatenate([np.linspace(.12, .62, 12), [.66, .70, .745, .785, .825, .865, .925, .965, .995]]), fl)
    # eyes: sphere with polar coordinates about the gaze axis for the slit pupil
    from lib.geo import icosphere
    B, F = icosphere(4)
    for sg in (1, -1):
        g = norm(np.array([.52, sg * .85, .05])); c = EYE * [1, sg, 1]; H.add(B * EYE_R + c, F, mat=EYEM, ex=B @ norm(np.cross([0, 0, 1.], g)), ey=B @ norm(np.cross(g, np.cross([0, 0, 1.], g))), ez=B @ g)
    # tongue and throat
    s = np.linspace(0, 1, 34); P = np.stack([.75 + 2.75 * s, .03 * np.sin(5 * s), -.60 + .10 * np.sin(np.pi * s) - .02 * s + .05 * s ** 3], 1); w = .27 * (1 - s ** 2.6) ** .6 * (1 - .35 * s) + .02; a = np.arange(20) * 2 * np.pi / 20
    pr = 1 - .22 * np.exp(-((a - np.pi / 2) / .28) ** 2)[None]; V, T, Q = tube(P, np.stack([w, w * .34], 1), 20, pr, ref=(0, 0, 1)); J.add(V, T, Q, FLESH, u=np.concatenate([np.repeat(s, 20), [0, 1]]), heat=np.concatenate([np.repeat(smooth(.45, 0, s), 20), [1, 0]]) * .6)
    return H, J


def scale_sites(H, J, rng):
    """Where scales grow on the skin meshes: (geo, V, T, N, size, mask)."""
    out = []
    for G, nm in ((H, "head"), (J, "jaw")):
        V, T = G.V[0], G.T[0]; N = vertex_normals(V, T); fl = G.A["flesh"][0]; x, y, z = V[:, 0], np.abs(V[:, 1]), V[:, 2]
        size = .155 - .055 * smooth(1.0, 3.6, x) + .06 * smooth(.35, .8, z) * smooth(2.4, 1.2, x); e = np.linalg.norm((V - EYE * [1, 0, 1]) * [1, 0, 1] + np.stack([0 * x, y - EYE[1], 0 * x], 1), axis=1); size = size * (.55 + .45 * smooth(.25, .75, e))
        lip = curve_dist(V * [1, 0, 1] + np.stack([0 * x, y, 0 * x], 1), lipcurve(nm == "head")); size = size * (.60 + .40 * smooth(.05, .4, lip)); nos = np.linalg.norm(np.stack([x - 4.18, y - .345, z - .205], 1), axis=1)
        mask = (fl < .15) & (lip > .055) & ((nos > .13) | (nm == "jaw")) & ((e > .27) | (nm == "jaw")) & (x > -1.55); out.append((nm, V, T, N, size, mask.astype(float)))
    return out


def curve_dist(P, C):
    from scipy.spatial import cKDTree
    return cKDTree(C).query(P)[0]
