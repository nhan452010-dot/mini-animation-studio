"""Performance of the dragon: one pose per shot and time, built on dragon_path; plus its moving shadow on the ground."""
import os, pickle, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from assets import dragon as dg, dragon_pose as dp, world as w
from shots import timeline as T

WORK = os.environ.get("DRAGON_WORK", "/home/user/work/dragon"); ease = T.ease
FOOT, HAND = .75, .72          # height of the ankle and of the wing wrist above the sole


def body(fwd, bank=0.0, up=(0, 0, 1)):
    """Body axes as columns: forward, left, up."""
    f = np.asarray(fwd, float); f = f / np.linalg.norm(f); l = np.cross(up, f); l /= np.linalg.norm(l); u = np.cross(f, l); c, s = np.cos(bank), np.sin(bank); return np.stack([f, c * l + s * u, c * u - s * l], 1)


def tilt(R, a): c, s = np.cos(a), np.sin(a); return np.stack([R[:, 0] * c + R[:, 2] * s, R[:, 1], R[:, 2] * c - R[:, 0] * s], 1)


def neck(P, q, look, roll=0.0):
    """Set the neck by its bends (base, middle, end, sideways) and point the head along look (world)."""
    st = [s for s in P["spine"] if s[0] < 6]; b0 = dict((s[0], s[1]) for s in P["spine"]).get(4, 0.); P = dict(P, spine=st + [(7.6, .5 * b0 + .45 * q[0], .35 * q[3], 0), (10.2, q[0], .8 * q[3], 0), (13.2, q[1], q[3], 0), (15.6, q[2], q[3], 0), (17.2, q[2], q[3], 0)])
    _, A = dg.Spine(P["pos"], P["R"], P["spine"]).frame(np.array([16.25])); v = A[0].T @ (np.asarray(look, float) / np.linalg.norm(look)); yaw = np.arctan(v[1] * v[0] / (v[0] ** 2 + .15)); pitch = np.arctan2(v[2], v[0] * np.cos(yaw) + v[1] * np.sin(yaw)); lim = lambda a, m: m * np.tanh(a / m); return dict(P, head=(lim(pitch, 2.0), lim(yaw, 1.0), roll))      # smooth even when the head looks straight down past the neck


def tail(P, t):
    """Standing: the tail lies out to one side and lashes slowly, like that of an angry cat."""
    q = lambda lag: np.sin(1.1 * t - lag) + .35 * np.sin(2.3 * t - 1.7 * lag); return dict(P, spine=[(-34, .08 + .05 * q(2.4), 1.25 + .34 * q(2.8), 0), (-25, -.02 + .04 * q(1.6), 1.22 + .22 * q(1.9), 0), (-16, -.12, 1.08 + .10 * q(.9), 0), (-10.5, -.12, .78 + .05 * q(.4), 0), (-6.6, -.05, .32, 0), (-3.6, .02, .04, 0)] + [s for s in P["spine"] if s[0] > -3])      # it leaves the hips sideways, behind one hind leg


def reach(P, head_at, look, bend=(.4, .5, -.1), roll=0.0):
    """Bend the neck so that the head joint comes close to head_at and point the head along look (world)."""
    from scipy.optimize import least_squares      # smooth and exact, so that the head never jitters between frames
    st = [s for s in P["spine"] if s[0] < 6]; b0 = dict((s[0], s[1]) for s in P["spine"]).get(4, 0.); head_at = np.asarray(head_at, float)
    def mk(q): return st + [(7.6, .5 * b0 + .45 * q[0], .35 * q[3], 0), (10.2, q[0], .8 * q[3], 0), (13.2, q[1], q[3], 0), (15.6, q[2], q[3], 0), (17.2, q[2], q[3], 0)]
    def res(q): C, _ = dg.Spine(P["pos"], P["R"], mk(q), n=120).frame(np.array([16.25])); return np.concatenate([C[0] - head_at, .2236 * np.array([q[0] - bend[0], q[1] - bend[1], 4 * (q[2] - bend[2])]), [.5 * q[3], .1414 * (q[1] - q[0]), .1414 * (q[2] - q[1]), 1.5 * max(0., q[0] - 1.45)]])
    q = least_squares(res, [*bend, 0.], method="lm", x_scale=1.0, diff_step=1e-4, xtol=1e-9, ftol=1e-10, max_nfev=400).x; return neck(P, q, look, roll)


def foot(x, y, lift=0.0, pitch=0.0, yaw=0.0): R = body((np.sin(yaw), -np.cos(yaw), 0)); return dict(world=True, ankle=np.array([x, y, T.gz(x, y) + FOOT + lift]), R=tilt(R, pitch), curl=0.0)


def step(a, b, t0, t1, t, h=2.6, side=1):
    """A clawed stride from ground point a to b between t0 and t1: lift, reach, then a fast slam."""
    if t <= t0: return foot(*a)
    if t >= t1: k = min(1, (t - t1) / .10); return dict(foot(*b), curl=.32 * k)
    u = (t - t0) / (t1 - t0); q = ease(min(1, u * 1.12)); z = h * np.sin(np.pi * min(1, u ** .8)) * (1 - u ** 6); f = foot(a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q, z, .55 * np.sin(np.pi * u)); f["curl"] = -.35 * np.sin(np.pi * u); return f


def forearm(P, side, f, t, k=0.0):
    """Wing from a stride made with foot()/step(). k=0: it walks on its wrist claws, fingers folded up and back; k=1: thrown up and open, towering over its head and the roofs. Bone lengths hold in between."""
    C, A = dg.Spine(P["pos"], P["R"], P["spine"]).frame(np.array([dg.WS[0]])); A = A[0]; S = C[0] + A @ (dg.WS * [0, side, 1]); fw, l, u = A[:, 0], A[:, 1] * side, np.array([0, 0, 1.]); W0 = f["ankle"] + np.array([0, 0, HAND - FOOT]); br = np.sin(1.3 * t + side) + .6 * np.sin(2.9 * t + 2 * side); air = np.clip(f["ankle"][2] - T.gz(*f["ankle"][:2]) - FOOT, 0, 3) / 3
    W1 = S + l * (6.3 + .15 * br) + A[:, 2] * (9.2 + .25 * br) + fw * .6; W_ = T.lerp(W0, W1, k) + np.sin(np.pi * k) * (1.6 * l + 1.0 * u - .8 * fw); d = W_ - S; m = np.linalg.norm(d); W_ = S + d / m * min(m, dg.LH + dg.LF - .25); q = k * k * (3 - 2 * k)
    return dict(plant=W_, hand=f["R"], free=min(1., 3 * k), pole=T.lerp(-fw * .85 + l * .55 + u * .55, -fw * .75 + l * .62 + u * .05, q), up=T.lerp(l * (.16 + .06 * air) - fw * (.60 - .10 * air) + u * .82, u * .93 + l * (.36 + .03 * br) + fw * .05, q), fan=(T.lerp(-fw * .55 - u * .85 - l * .25, l * .90 - fw * .42 - u * .30, q), T.lerp(.66 + .10 * air + .02 * br, 1.72, q)), bend=.55 + .45 * k, curl=.04 + .06 * k, sag=.55 + .25 * k, flutter=.16, claw=f["curl"] + .08 + .5 * k, pleat=.30 * (1 - k))


BURSTS = dict(S09=(.29, .98, 1.74), S10=(.29, 1.88))      # when the pressure of its violet fire jumps up: each claw that slams, each roar


def state(shot, t):
    """Flap phase, jaw, violet glow, breath (0..1), mouth fire (0..1), roar (0..1) and pressure (0 idle .. 1 full jets) of its own violet fire at local time t."""
    g = t + T.SHOTS[shot][0]; fl = 1 + .10 * np.sin(23.0 * g) * np.sin(7.1 * g + 1) + .06 * np.sin(41 * g); s = dict(phase=0., jaw=.06, glow=fl, breath=0., maw=0., roar=0., press=0.); puff = lambda a, b, c: T.w.S(a, a + .07, t) * T.w.S(c, b, t)
    if shot in ("S04", "S05"): s.update(phase=.28 + (g - 19.4) / 1.7, jaw=.05 + .62 * T.w.S(17.5, 17.9, g) * T.w.S(19.3, 18.7, g) + .30 * T.w.S(20.2, 21.2, g), glow=1.15 * fl)
    if shot == "S06": s.update(phase=.28 + (t - 1.12) / 1.7, jaw=.42, glow=1.2 * fl)
    if shot == "S07": b = T.w.S(.80, 1.05, t) * T.w.S(5.35, 5.05, t); s.update(phase=.10 + t / 1.75, jaw=.12 + .55 * T.w.S(.15, .45, t) * T.w.S(5.5, 5.15, t), breath=b, maw=max(.6 * T.w.S(.35, .85, t), b), glow=(1.1 + .5 * b) * fl)
    if shot == "S08": s.update(phase=t / 1.8, jaw=.35)
    if shot == "S09": r = T.w.S(1.80, 2.12, t) * T.w.S(3.85, 3.40, t); s.update(jaw=.10 + .60 * r + .035 * r * np.sin(34 * t) + .03 * np.sin(5 * t) * (1 - r), roar=r, press=max(.92 * puff(.29, .55, 1.05), puff(.98, 1.25, 1.85), T.w.S(1.72, 1.98, t) * (1 - .45 * T.w.S(3.35, 4.0, t))), glow=(1.0 + .35 * T.w.S(1.6, 3.4, t) + .45 * r) * fl)
    if shot == "S10": i = T.w.S(1.9, 3.0, t); s.update(jaw=.20 + .06 * np.sin(4 * t) * (1 - i) + .60 * T.w.S(1.9, 2.9, t), glow=(1.1 + .9 * i) * fl, maw=i, breath=T.w.S(3.08, 3.25, t), roar=i, press=max(.55 * T.w.S(.30, .0, t), .95 * puff(.29, .50, 1.45), T.w.S(1.85, 2.25, t)))
    return s


def pose(shot, t):
    """Pose dictionary for assets.dragon.Rig.pose, or None when the dragon is not visible."""
    d = T.dragon_path(shot, t); s = state(shot, t)
    if d is None: return None
    p, h = d; k = 2 * np.pi * s["phase"]
    if shot in ("S04", "S05"):
        v = np.array(h); early, fl = (1 - ease((t - 1.6) / 2.2), ease((t - 2.35) / 1.75)) if shot == "S05" else (0., 0.); f = body(v); R = tilt(body(v, bank=.16 * np.sin(.9 * t + .5) * (1 - fl)), .14 + 1.02 * fl); P = dp.fly(p, R, s["phase"], t, amp=1.0, glide=.55 * early, jaw=s["jaw"], hang=.95 * fl)      # fl: it brakes, body upright, legs down, wings wide open towards the village
        for nm in ("wingL", "wingR"): P[nm] = dp.blend(P[nm], dp.brake(s["phase"]), fl)
        look = T.camera(shot, t)[0] - p - R[:, 0] * 12; look = look / np.linalg.norm(look) * fl + f[:, 0] * (1 - fl); return neck(P, T.lerp((.22, .20, -.05, .04 * np.sin(t)), (-.20, -.95, -1.10, .05 * np.sin(1.3 * t)), fl), look)
    if shot == "S06":
        e = .06; v = (T.dragon_path(shot, t + e)[0] - T.dragon_path(shot, t - e)[0]); R = tilt(body(v, bank=.05), .06 + .05 * np.sin(k)); P = dp.fly(p, R, s["phase"], t, amp=1.05, neck=(-.10 - .30 * T.w.S(.2, 1.0, t), 0.0), jaw=s["jaw"], reach=.42, head=(-.35 * T.w.S(.3, 1.0, t), 0.05, 0.)); return P
    if shot == "S07":
        e = .06; v = (T.dragon_path(shot, t + e)[0] - T.dragon_path(shot, t - e)[0]); R = tilt(body(v, bank=.07 * np.sin(1.4 * t)), .52 + .06 * np.sin(k)); P = dp.fly(p, R, s["phase"], t, amp=.95, jaw=s["jaw"], hang=.60)      # slow flight: steep body, wings that face the camera
        for nm in ("wingL", "wingR"): P[nm] = dict(P[nm], twist=P[nm]["twist"] + .22, sweep=P[nm]["sweep"] - .10)
        a = aim_point(t); fh = v * [1, 1, 0]; C = p + fh / np.linalg.norm(fh) * 11.4 - np.array([0, 0, 2.4]); look = a - C; b = T.w.S(.1, .7, t); look = look / np.linalg.norm(look) * b + R[:, 0] * (1 - b); return reach(P, C + np.array([0, 0, .4 * np.sin(k + .6)]), look, bend=(-.45, -1.0, -.95))
    if shot == "S08": R = tilt(body(h, bank=-.18), .06); return dp.fly(p, R, s["phase"], t, amp=1.0, neck=(.0, -.25), jaw=s["jaw"])
    slope = np.arctan2(T.gz(1, 166) - T.gz(1, 154), 12.0); g = T.gz(1.0, 146); s9 = shot == "S09"; tt = t if s9 else t + 4.0; r = ease((t - 1.30) / 1.35) if s9 else .62 * (1 - T.w.S(-.12, .34, t)); base = dict(legs=None, head=(0, 0, 0), jaw=s["jaw"], spine=[(-34, 0, 0, 0), (0, .06, 0, 0), (4, .14, 0, 0)])      # r: how far it rears up on its hind legs
    if s9:
        P = tail(dict(base, pos=p + np.array([0, .9 * r, 2.7 * r]), R=tilt(body(h, bank=.05 * np.sin(np.pi * np.clip(t / 1.1, 0, 1))), -slope + .10 + .40 * r)), tt); P["legs"] = dict(HL=step((3.7, 170.6), (3.7, 166.6), .20, .85, t, 1.3), HR=step((-1.7, 172.4), (-1.7, 168.4), .95, 1.65, t, 1.2)); P["wingR"] = forearm(P, -1, step((-2.6, 160.9), (-2.4, 154.6), -.35, .30, t, 3.2), tt, ease((t - 1.42) / 1.25)); P["wingL"] = forearm(P, 1, step((4.0, 158.6), (3.7, 151.6), .42, 1.0, t, 3.0), tt, ease((t - 1.50) / 1.25))
        u = ease((t - 1.0) / 1.7); at = T.lerp((.6, p[1] - 10.5, p[2] + 8.2), (1.35, 148.6, g + 10.4), u) + np.array([.22 * np.sin(1.1 * t), .16 * np.sin(1.5 * t + 1), .16 * np.sin(1.9 * t)]); see = T.camera("S09", t)[0] + np.array([0, .5, .3]) - at; yaw = np.radians(40 - 23 * ease((t - 2.60) / 1.25)); c, q = np.cos(yaw), np.sin(yaw); see = np.array([[c, q, 0], [-q, c, 0], [0, 0, 1.]]) @ see; see = see / np.linalg.norm(see) + np.array([0, 0, .34 * s["roar"]]); at = at + s["roar"] * np.array([.035 * np.sin(41 * t), .05 * np.sin(33 * t + 1), .30 + .04 * np.sin(47 * t + 2)]); return reach(P, at, T.lerp(np.array([.10, -1., -.15]), see / np.linalg.norm(see), u), bend=tuple(T.lerp((1.0, .75, -.2), (.85, .0, -1.0), u)), roll=.12 * np.sin(.9 * t) * u)      # it rears up in three-quarter view, then turns its glare on the camera
    q = t - .30; sink = .55 * np.exp(-5.5 * q) * np.sin(11 * q) if q > 0 else 0.      # it drops onto its wing claws at t = .30, the chest dips and swings back
    P = tail(dict(base, pos=p + np.array([0, .9 * r, 2.7 * r - sink - .35 * ease((t - .5) / 1.8)]), R=tilt(body(h), -slope + .10 + .40 * r - .10 * ease((t - .4) / 1.8))), tt); P["legs"] = dict(HL=foot(3.7, 165.4), HR=foot(-1.7, 167.2)); P["wingR"], P["wingL"] = [forearm(P, sd, dict(foot(x, y), curl=.32 * T.w.S(.30, .40, t)), tt, .62 * (1 - T.w.S(-.14, .30, t)) ** .8) for sd, x, y in ((-1, -1.95, 151.6), (1, 3.75, 150.6))]
    u = ease(t / 2.5); back = .8 * T.w.S(1.9, 2.95, t) - 1.3 * T.w.S(3.0, 3.2, t); at = T.lerp((1.45, 147.9, g + 10.2), (1.15, 147.3, g + 3.0), u) + np.array([.10 * np.sin(1.3 * t), back, .10 * np.sin(1.9 * t) + .28 * T.w.S(1.9, 2.95, t) - .6 * sink]); cam, _, _ = T.camera("S10", t); look = cam + np.array([0, 0, .35]) - at; yaw = np.radians(17 * (1 - ease((t - .2) / 2.0))); c, k = np.cos(yaw), np.sin(yaw); look = np.array([[c, k, 0], [-k, c, 0], [0, 0, 1.]]) @ look; look = look / np.linalg.norm(look); up = np.array([0, 0, 1.]) - look * look[2]; g2 = .44 * T.w.S(1.9, 2.9, t); look = look * np.cos(g2) + up / np.linalg.norm(up) * np.sin(g2); return reach(P, at, look, bend=tuple(T.lerp((.80, .05, -.95), (-.35, -1.15, -.30), u)), roll=.12 * np.sin(1.1 * t) * (1 - u) + .05)


def aim_point(t):
    """Where the breath meets the ground in S07 (local time): a smooth curve through the ignition points."""
    from scipy.interpolate import PchipInterpolator
    q = np.array([(24.4, 4.6, 137), (25.3, 4.3, 134)] + list(T.IGNITE) + [(30.1, .1, 36.4)]); x, y = PchipInterpolator(q[:, 0], q[:, 1:])(np.clip(t + T.SHOTS["S07"][0], q[0, 0], q[-1, 0])); return np.array([x, y, T.gz(x, y) + .3])


def mouth(rig):
    """World position and direction of the mouth after rig.pose()."""
    R, p = rig.head_frame; return R @ np.array([3.1, 0, -.55]) + p, R @ np.array([.995, 0, -.10])


def load(): D = pickle.load(open(f"{WORK}/dragon.pkl", "rb")); return D, dg.Rig(D)


def shadow(rig, shot, t, sun=(-60, 62), soft=1.4, dark=.80):
    """Ground raster (compositor grid) with the sunlight that passes the dragon: 1 lit .. 1-dark shaded."""
    import cv2; from comp import comp as c
    X = rig.pose(pose(shot, t), t); d = w.sun_dir(*sun); m = np.zeros((c.GNY, c.GNX), np.uint8); q = lambda V: np.stack([(V[:, 0] - d[0] / d[2] * V[:, 2] - c.GX0) / c.GDX, (V[:, 1] - d[1] / d[2] * V[:, 2] - c.GY0) / c.GDX], 1)
    from lib.geo import grid_quads
    Q = grid_quads(dg.NV, dg.NU, wrap_b=False)
    for k, V in X.items():
        P = q(V)
        if k.startswith("memb"):
            for i in range(5): cv2.fillPoly(m, list((P[i * dg.NV * dg.NU:(i + 1) * dg.NV * dg.NU][Q] * 16).astype(np.int32)), 255, shift=4)
        else: a = np.round(P).astype(int); a = a[(a[:, 0] >= 0) & (a[:, 0] < c.GNX) & (a[:, 1] >= 0) & (a[:, 1] < c.GNY)]; m[a[:, 1], a[:, 0]] = 255
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)); return 1 - dark * cv2.GaussianBlur(m.astype(np.float32) / 255, (0, 0), soft / c.GDX)
