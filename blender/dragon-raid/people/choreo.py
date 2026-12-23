"""Who does what in every shot. Each entry of SHOW[shot]() is (cast name, Move); t = 0 is the first frame, one second of pre-roll lets the cloth settle."""
import os, sys
import numpy as np
from scipy.ndimage import gaussian_filter1d as gauss, map_coordinates
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from lib.geo import norm, smooth
from people import cast, motion as mo
from people.motion import gait, clip, line, bump, rz, axrot, arc, basis, mv, B, ARM, HZ
from shots.timeline import SHOTS, WIND
from assets import world as w

RUN = dict(lo=.5, hi=.95, t0=.03, vmin=2)


class Ground:
    """Fast bilinear copy of the terrain around a shot."""

    def __init__(s, x0, x1, y0, y1, d=.12): s.x0, s.y0, s.d = x0, y0, d; X, Y = np.meshgrid(np.arange(x0, x1, d), np.arange(y0, y1, d)); s.Z = w.height(X, Y)
    def __call__(s, x, y): x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float)); return map_coordinates(s.Z, [(y.ravel() - s.y0) / s.d, (x.ravel() - s.x0) / s.d], order=1, mode="nearest").reshape(x.shape)


def clock(shot): return np.arange(-HZ, int((SHOTS[shot][1] - SHOTS[shot][0] + .1) * HZ)) / HZ


def pose_hand(m, sides, pose, wt=1.):
    """Cross-fade the fingers of one or both hands to a named pose."""
    wt = np.broadcast_to(np.asarray(wt, float), m.t.shape)
    for s in sides: m.hand[s] = [(n, q * (1 - wt)) for n, q in m.hand[s]] + [(pose, wt.copy())]
    return m


def spread(m, deg, sides="LR"):
    """Lift the elbows away from the body (room for skirts, panic arms); deg may be a curve."""
    fw = -rz(mo.yaw_of(m.R[:, B["Spine1"]]))[:, :, 1]
    for s in sides: m.rot(ARM[s][0], axrot(fw, np.radians(np.broadcast_to(np.asarray(deg, float), m.t.shape)) * (-1 if s == "L" else 1)))
    return m


def aim(m, side, up, fore, across, wt):
    """Set the directions of upper arm, forearm and knuckle line of one arm in the chest's heading frame, with weight wt."""
    Y = rz(gauss(np.unwrap(mo.yaw_of(m.R[:, B["Spine1"]])), 6)); n = len(m.t); f = lambda v: mv(Y, np.broadcast_to(np.asarray(v, float), (n, 3))); o = m.R.copy(); a, e, h = (B[k] for k in ARM[side])
    P = m.P; m.rot(ARM[side][0], arc(P[:, e] - P[:, a], f(up))); P = m.P; m.rot(ARM[side][1], arc(P[:, h] - P[:, e], f(fore))); R = basis(f(across), f(fore)) @ m.a.palm[side].T; m.rot(ARM[side][2], R @ np.swapaxes(m.R[:, h], -1, -2)); ids = [B[k] for k in ARM[side] + mo.FING[side]]; q = np.broadcast_to(np.asarray(wt, float), (n,)); m.R[:, ids] = mo.blend(o[:, ids], m.R[:, ids], np.repeat(q[:, None], len(ids), 1)); return m


def wave(m, side, wt, hz=1.7, lift=.55, amp=.40, phase=0.):
    """A big friendly wave: elbow out at shoulder height, open palm swinging, wrist trailing the forearm."""
    s = 1 if side == "L" else -1; a = .12 + amp * np.sin(2 * np.pi * hz * m.t + phase); b = .10 + amp * 1.25 * np.sin(2 * np.pi * hz * m.t + phase - .55); n = np.ones(len(m.t)); aim(m, side, np.stack([n * s * .80, -.42 * n, lift * n], 1), np.stack([s * np.sin(a), -.22 * n, np.cos(a)], 1), np.stack([-s * np.cos(b), 0 * n - .05, s * s * np.sin(b)], 1), wt); return pose_hand(m, side, "open", wt)


def shield(m, side, wt, high=.02):
    """Forearm in front of the brow against glare, heat or dust."""
    s = 1 if side == "L" else -1; R = m.R[:, B["Head"]]; H = m.P[:, B["Head"]]; pt = H + mv(R, np.array([s * .045, -.215, .135 + high]) * m.a.V[:, 2].max() / 1.76); f = mv(R, np.array([-s * .92, -.12, .30])); ac = mv(R, np.array([-s * .28, -.25, .93])); h = B[ARM[side][2]]; Rh = basis(ac, f) @ m.a.palm[side].T; m.ik(ARM[side], pt - f * .06, pole=mv(R, np.array([s * .9, -.35, -.45])), w=wt); m.rot(ARM[side][2], mo.blend(m.R[:, h], Rh, wt) @ np.swapaxes(m.R[:, h], -1, -2)); return m


def xf(R, p): M = np.zeros((len(p), 4, 4)); M[:, :3, :3] = R; M[:, :3, 3] = p; M[:, 3, 3] = 1; return M


def pole_tool(m, kind, G, upper, L, low, lift=0., spin=0., flip=1, drop=.05):
    """Handle runs from the mocap's upper hand through the lower hand to a tip that stays on the ground; both hands are then locked to it."""
    lo_ = "LR"[upper == "L"]; P = m.P; U, Lw = (gauss(P[:, B[ARM[k][2]]], 6, axis=0) for k in (upper, lo_)); d = Lw - U; az = gauss(np.unwrap(np.arctan2(d[:, 0], -d[:, 1])), 10); reach = np.hypot(d[:, 0], d[:, 1]); U = U + [0, 0, 0]; top = L * .93; g = G(U[:, 0], U[:, 1]); c = np.clip((U[:, 2] - g - drop) / top, .35, .97); hz = np.sqrt(1 - c * c); D = np.stack([np.sin(az) * hz, -np.cos(az) * hz, -c], 1)
    for _ in range(2): tip = U + D * top; e = tip[:, 2] - G(tip[:, 0], tip[:, 1]) - drop - lift; c = np.clip(-D[:, 2] + e / top, .3, .985); hz = np.sqrt(1 - c * c); D = np.stack([np.sin(az) * hz, -np.cos(az) * hz, -c], 1)
    up = -D; tip = U + D * top; x = norm(np.cross(np.stack([np.sin(az), -np.cos(az), 0 * az], 1), [0, 0, 1.])) * flip; R = basis(x, np.cross(up, x)); R = np.stack([R[..., 0], np.cross(up, R[..., 0]), up], -1)
    if spin: R = R @ rz(np.full(len(tip), spin))
    m.hold(upper, tip + up * top, up); q = m.P; a, b, c = (B[k] for k in ARM[lo_][:3]); r = .90 * (np.linalg.norm(m.a.off[b]) + np.linalg.norm(m.a.off[c])); v = q[:, a] - tip; k = (v * up).sum(1); h = np.sqrt(np.maximum(r * r - (v * v).sum(1) + k * k, 0)); low = gauss(np.clip(np.maximum(low, k - h), None, top - .20), 5)      # the lower hand slides up the handle when the arm is too short
    m.hold(lo_, tip + up * low[:, None], up); pose_hand(m, "LR", "grip"); m.tools.append((kind, xf(R, tip))); return m


def mow(m, G, starts, stop=None, cut=.62, back=.62, adv=0.):
    """Scythe strokes: hips and chest wind up to the right, sweep the blade flat along the ground to the left, and return lifted. stop: time when the mower straightens."""
    t = m.t; th = np.full(len(t), -.55); lift = np.zeros(len(t)); wt = np.zeros(len(t))
    for s in starts: c = np.clip((t - s) / cut, 0, 1); r = np.clip((t - s - cut) / back, 0, 1); q = np.where(t < s + cut, c * c * (3 - 2 * c), 1 - r * r * r * (r * (6 * r - 15) + 10)); on = (t >= s) & (t < s + cut + back); th = np.where(on, -.95 + 1.85 * q, th); lift = np.where(on & (t > s + cut), .07 * np.sin(np.pi * r), lift)
    first = starts[0]; th = np.where(t < first, -.95 + .10 * smooth(first - .1, first - .8, t), th); end = 1 - (0 if stop is None else 1) * smooth((stop or 0) - .1, (stop or 0) + .55, t); th = gauss(th, 5) * end + .30 * (1 - end); fwd = mo.yaw_of(m.R[:, 0]); yaw0 = gauss(np.unwrap(fwd), 40)
    side = rz(yaw0)[:, :, 0]; m.root += side * (.065 * np.sin(np.clip(th * 1.3, -1.4, 1.4)) * end)[:, None] - np.array([0, 0, 1]) * (.055 * end)[:, None]
    for b, k in (("Hips", .22), ("LowerBack", .16), ("Spine", .16), ("Spine1", .14)): m.rot(b, rz(gauss(th, 3) * k * (.35 + .65 * end)))
    legs = [B[k] for k in mo.LEG["L"] + mo.LEG["R"]]; lean = gauss(.16 * end, 10)
    for b in ("LowerBack", "Spine", "Spine1"): m.rot(b, axrot(mv(rz(yaw0 + th * .5), np.array([1., 0, 0])), lean))
    for b in ("Neck", "Head"): m.rot(b, axrot(mv(rz(yaw0), np.array([1., 0, 0])), -lean * .55) @ rz(-th * .16))
    return th, lift, end, yaw0


def scythe(m, G, th, lift, end, yaw0, free_hand=None):
    """Attach the scythe to a planted mower and lock both hands to the snath."""
    c = m.root * [1, 1, 0]; k = m.a.leg / .88; yaw = yaw0 + th; o = c + mv(rz(yaw), np.array([-.10, -1.02 * k, 0.])); o[:, 2] = G(o[:, 0], o[:, 1]) + .015 + lift; d0 = norm(np.array([.26, .60, .76])); d1 = norm(np.array([.10, .10, .99])); o1 = c + mv(rz(yaw0), np.array([.40, -.40, 0.])); o1[:, 2] = G(o1[:, 0], o1[:, 1]) + .02; q = 1 - end; o = o * end[:, None] + o1 * q[:, None]; o[:, 2] += .10 * np.sin(np.pi * q); R0 = np.eye(3); T = np.stack([arc(d0, norm(d0 * (1 - a) + d1 * a)) for a in q]); R = rz(yaw * end + (yaw0 + .3) * q) @ T; up = mv(R, d0); m.hold("L", o + up * (1.36 * k), up); r = np.ones(len(q)) if free_hand is None else 1 - free_hand; m.hold("R", o + up * (.84 * k), up, w=r, pole=mv(rz(yaw0), np.array([-.7, .5, -.5]))); pose_hand(m, "L", "grip"); pose_hand(m, "R", "grip", r); m.tools.append(("scythe", xf(R, o))); return m


def carry_basket(m, side="L", hand="hold"):
    """Basket resting on the hip, far rim held by the hand of that side."""
    s = 1 if side == "L" else -1; k = m.a.V[:, 2].max() / 1.66; Y = rz(gauss(np.unwrap(mo.yaw_of(m.R[:, 0])), 8)); p = m.root + mv(Y, np.array([s * .30, -.09, .015]) * k); tilt = axrot(Y[:, :, 1], np.full(len(m.t), s * .10)); R = tilt @ Y @ rz(np.full(len(m.t), np.pi / 2)); m.tools.append(("basket", xf(R, p))); rim = p + mv(tilt @ Y, np.array([s * .10, -.215, .195])); m.hold(side, rim, mv(Y, np.array([-s * .9, -.35, .1])), pole=mv(Y, np.array([s * .8, .55, -.4])), fwd=mv(Y, np.array([-s * .15, -.55, -.80]))); return pose_hand(m, side, hand)


def carry_sheaf(m, side="R"):
    """Sheaf on the shoulder, steadied by the raised hand."""
    s = 1 if side == "L" else -1; k = m.a.V[:, 2].max() / 1.75; C = m.R[:, B["Spine1"]]; Y = rz(gauss(np.unwrap(mo.yaw_of(C)), 6)); sh = m.P[:, B[ARM[side][0]]]; ax = norm(mv(Y, np.array([-s * .10, .93, .30]))); mid = sh + mv(Y, np.array([-s * .015, .02, .185]) * k); R = basis(mv(Y, np.array([1., 0, 0])), np.cross(ax, mv(Y, np.array([1., 0, 0])))); R = np.stack([R[..., 0], np.cross(ax, R[..., 0]), ax], -1); m.tools.append(("sheaf", xf(R, mid - ax * .44))); m.hold(side, mid - ax * .30 + mv(Y, np.array([s * .085, -.02, -.02])), norm(mv(Y, np.array([-s * .25, .10, .95]))), pole=mv(Y, np.array([s * .75, -.5, -.35]))); return pose_hand(m, side, "hold")


def hug_sheaf(m):
    """Child hugging a small sheaf in front of the chest."""
    k = m.a.V[:, 2].max() / 1.21; C = m.R[:, B["Spine1"]]; Y = rz(gauss(np.unwrap(mo.yaw_of(C)), 6)); c = m.P[:, B["Spine1"]] + mv(Y, np.array([.0, -.205, .015]) * k); ax = norm(mv(Y, np.array([.38, -.10, .92]))); R = basis(np.cross(np.broadcast_to([0, 1., 0], ax.shape), ax), np.cross(ax, np.cross(np.broadcast_to([0, 1., 0], ax.shape), ax))); R = np.stack([R[..., 0], np.cross(ax, R[..., 0]), ax], -1); m.tools.append(("sheaf_small", xf(R, c - ax * .33)))
    m.hold("R", c + mv(Y, np.array([.035, -.105, -.055]) * k), norm(mv(Y, np.array([.1, .2, .95]))), pole=mv(Y, np.array([-.8, .3, -.6]))); m.hold("L", c + mv(Y, np.array([-.02, -.115, .055]) * k), norm(mv(Y, np.array([-.1, .2, .95]))), pole=mv(Y, np.array([.8, .3, -.6]))); return pose_hand(m, "LR", "hold")


def stand(a, t, at, yaw, G, name="111_06", start=11.4, rate=.12, seed=0):
    """Quiet standing with living sway."""
    return clip(a, t, name, at, yaw, G, start=start, rate=rate * np.cos(2 * np.pi * (t * .11 + seed * .37)), anchor=start)


def act(n): return cast.build(n).act


def S01():
    t = clock("S01"); G = Ground(-14, 12, 34, 74); out = []
    for n, l, p0, p1, sp, ph in (("F", "136_21", (-5.6, 40.5), (-4.6, 47.5), 1.18, .1), ("G", "35_01", (-6.6, 43.2), (-5.4, 50.2), 1.12, .62)): m = gait(act(n), t, l, line(p0, p1), G, sp, ph).plant(G); out.append((n, spread(m, 4)))
    out[1][1].look(out[0][1].P[:, B["Head"]], bump(t, 1.2, 3.4, .5)); m = gait(act("B"), t, "136_21", line((-4.4, 66), (-4.9, 58)), G, 1.22, .35).plant(G); carry_basket(m); out.append(("B", m))
    for n, at, yaw, st in (("A", (2.5, 53), .35, (-.9, .42, 1.76, 3.1, 4.42)), ("I", (5.8, 56), -.25, (-1.4, -.02, 1.33, 2.71, 4.05))): m = stand(act(n), t, at, yaw, G, "111_37", .1, .05, seed=ord(n)); q = mow(m, G, st); m.plant(G); out.append((n, scythe(m, G, *q)))
    m = clip(act("C"), t, "80_34", (0, 58), .5, G, 4.).plant(G); out.append(("C", pole_tool(m, "rake", G, "R", 1.75, 1.12, .0))); m = clip(act("K"), t, "80_09", (-1.6, 50.9), .2, G, 3.4).plant(G); c = np.array([-1.55, 50.38]); M = np.tile(np.eye(4), (len(t), 1, 1)); M[:, :3, 3] = [*c, float(G(*c))]; m.tools.append(("sheaf", M)); a = 2 * np.pi * .8 * t
    for s, k in (("L", 1), ("R", -1)): m.hold(s, np.stack([c[0] + k * .12 + .03 * np.sin(a), c[1] + .10 - .10 * np.cos(a * .5 + k), np.full(len(t), float(G(*c)) + .50) + .03 * np.sin(a + k)], 1), np.array([0, .3, .95]))
    out.append(("K", pose_hand(m, "LR", "hold"))); return out, G


def S02():
    t = clock("S02"); G = Ground(-8, 14, 40, 64); out = []; m = stand(act("A"), t, (1.3, 49.6), -.42, G, "111_37", .1, .05); q = mow(m, G, (-1.1, .2, 1.5), 2.12); m.plant(G); wv = bump(t, 2.62, 3.95, .38, .5); m.look(np.array([-.6, 41.5, float(G(.7, 42)) + 2.3]), smooth(2.0, 2.6, t)); scythe(m, G, *q, free_hand=smooth(2.10, 2.35, t)); wave(m, "R", wv, 1.75, .50); m.expr = [("grin", smooth(2.2, 2.75, t)), ("squint", .5 * (1 - smooth(2.1, 2.6, t))), ("blink", np.exp(-((t - 2.35) / .05) ** 2) + np.exp(-((t - .9) / .05) ** 2))]; out.append(("A", m))
    m = gait(act("B"), t, "35_01", line((4.8, 54.6), (-1.6, 55.2)), G, 1.42, .2).plant(G); wb = bump(t, 1.55, 2.55, .32, .4); m.look(np.array([1.0, 49.0, float(G(1, 49)) + 1.7]), bump(t, 1.2, 2.9, .45, .6)); carry_basket(m); wave(m, "R", wb, 1.9, .62, .36, 1.); m.expr = [("smile", smooth(.9, 1.5, t)), ("blink", np.exp(-((t - 1.1) / .05) ** 2))]; out.append(("B", m))
    m = gait(act("D"), t, "08_01", line((6.35, 54.35), (-.2, 55.05)), G, 1.38, .55).plant(G); m.look(np.array([1.0, 48.0, float(G(1, 49)) + 1.4]), .75 * bump(t, 1.9, 3.6, .5)); hug_sheaf(m); m.expr = [("smile", np.ones(len(t)) * .8)]; out.append(("D", m))
    m = clip(act("C"), t, "80_34", (-1.5, 52.8), .55, G, 6.2, .95).plant(G); pole_tool(m, "rake", G, "R", 1.75, 1.12); out.append(("C", m)); return out, G


def S03():
    t = clock("S03"); G = Ground(-8, 8, 126, 184); out = []; talk = lambda f, p: .5 * np.clip(np.sin(f * t + p) * np.sin(2.3 * t + p * 2) + .3, 0, 1)
    f = gait(act("F"), t, "136_21", line((-1.38, 139.0), (-1.42, 134.0)), G, 1.09, .1).plant(G); h = gait(act("H"), t, "35_01", line((-.46, 139.15), (-.34, 134.15)), G, 1.09, .47).plant(G); f.look(h.P[:, B["Head"]], bump(t, .5, 2.2, .5), .15); h.look(f.P[:, B["Head"]], np.maximum(bump(t, -.8, .9, .5), bump(t, 2.5, 4.2, .5)), .15); spread(h, 7); spread(f, 4, "R"); f.expr = [("talk", talk(13, 0) * bump(t, .3, 2.4)), ("smile", .5 + 0 * t)]; h.expr = [("smile", .6 + .4 * bump(t, 1.6, 4)), ("talk", talk(15, 1) * bump(t, 2.6, 4.4))]
    aim(f, "R", (-.25, -.30, -.9), (.28, -.86, .1 + .15 * 0), (.2, .2, .95), .85 * bump(t, .4, 2.2, .4)); out += [("F", f), ("H", h)]
    m = gait(act("G"), t, "104_02", line((1.5, 137), (1.62, 142)), G, 1.12, .3).plant(G); out.append(("G", carry_sheaf(m)))
    m = stand(act("B"), t, (-.95, 147.0), 1.25, G, "111_06", 11.4, seed=3).plant(G); sp = 1.15 * (1 - smooth(.6, 1.5, t)); k = gait(act("K"), t, "136_21", line((1.55, 147.75), (.25, 147.15)), G, np.maximum(sp, .02), .8); i = stand(act("K"), t, tuple(k.root[-1, :2]), -1.25, G, "111_06", 11.6, seed=5); k.mix(i, smooth(.85, 1.6, t)); k.plant(G); m.look(k.P[:, B["Head"]], np.ones(len(t))); k.look(m.P[:, B["Head"]], np.ones(len(t)) * .9); nod = .22 * np.sin(2 * np.pi * 1.5 * (t - 1.9)) * bump(t, 1.95, 2.9, .15)
    k.rot("Head", axrot(k.R[:, B["Head"], :, 0], gauss(nod, 4))); wave(m, "R", bump(t, .55, 1.9, .3), 2.0, .35, .33); spread(m, 5, "L"); m.expr = [("smile", np.ones(len(t)))]; k.expr = [("smile", smooth(.5, 1.2, t))]; out += [("B", m), ("K", k)]
    m = clip(act("C"), t, "13_23", (-3.15, 145.1), .7, G, 8.0).plant(G); out.append(("C", pole_tool(m, "broom", G, "L", 1.50, .92, drop=.0)))
    p = lambda off: (lambda P: lambda s: np.stack([np.interp(s, P[0], P[1]), np.interp(s, P[0], P[2])], 1))(_smooth([(4.6, 144.0 + off), (2.6, 143.5 + off), (0, 143.0 + off * .6), (-2.2, 142.0 + off * .3), (-3.5, 139.8), (-3.9, 136.), (-4.0, 128.)]))
    for n, l, sp, ph, off, dl in (("E", "16_35", 2.75, .2, 0., .15), ("D", "02_03", 2.7, .7, .55, .75)): q = p(off); m = gait(act(n), t, l, lambda s, q=q, d=dl: q(s - d * 2.7), G, sp, ph, **RUN).plant(G); m.look(np.array([-3, 140, 0]) + [0, 0, float(G(-3, 140)) + 1.1], .4 * np.ones(len(t))); spread(m, 9); m.expr = [("grin", np.ones(len(t)))]; out.append((n, m))
    m = stand(act("O"), t, (2.15, 148.9), -.35, G, "111_06", 11.8, seed=7).plant(G); m.look(np.array([-.8, 138, float(G(0, 138)) + 1.6]), np.ones(len(t)) * .9); wave(m, "R", bump(t, 1.1, 3.6, .55), 1.05, .15, .22); m.expr = [("smile", smooth(.8, 1.4, t))]; out.append(("O", m))
    for n, l, p0, p1, sp, ph in (("A", "104_02", (-.6, 170), (-.2, 176), 1.0, .4), ("I", "35_01", (1.7, 177), (1.5, 170), 1.2, .9)): out.append((n, spread(gait(act(n), t, l, line(p0, p1), G, sp, ph).plant(G), 4)))
    return out, G


def _smooth(P, n=400):
    """Arc-length table of a smooth curve through points."""
    from lib.geo import catmull
    q = catmull(np.array(P, float), n); q = gauss(q, 8, axis=0, mode="nearest"); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]; s = np.r_[-20, s, s[-1] + 20]; a, b = q[0] - q[1], q[-1] - q[-2]; q = np.concatenate([[q[0] + a / np.linalg.norm(a) * 20], q, [q[-1] + b / np.linalg.norm(b) * 20]]); return s, q[:, 0], q[:, 1]


def path(*P): T = _smooth(P); return lambda s: np.stack([np.interp(s, T[0], T[1]), np.interp(s, T[0], T[2])], 1)


def panic_arms(m, style, hz=1.45, ph=0.):
    """Break the jogger's arm swing: 'flail' throws both arms forward and up, 'skirt' gathers the dress at the hips, 'head' covers the head with one arm."""
    n = np.ones(len(m.t)); w = 2 * np.pi * hz * m.t + ph
    for s, side in ((1, "L"), (-1, "R")):
        a = np.sin(w + (0 if s > 0 else 2.6))
        if style == "flail": aim(m, side, np.stack([s * (.52 + .12 * a), -.62 * n, -.28 + .30 * a], 1), np.stack([-s * .10 * n, -.72 + .22 * a, .55 + .35 * a], 1), np.stack([-s * .8 * n, .1 * n, .35 * n], 1), .80); pose_hand(m, side, "open", .7)
        elif style == "skirt": aim(m, side, np.stack([s * .42 * n, .12 + .10 * a, -.88 * n], 1), np.stack([-s * .12 * n, -.55 + .08 * a, -.70 * n], 1), np.stack([-s * .35 * n, -.75 * n, .5 * n], 1), .85); pose_hand(m, side, "grip")
    return m


def runner(n, l, P, sp, ph, t, G, arms=0., lean=.10, face="fear", wt=1., style=None):
    """Panicked run along a path."""
    m = gait(act(n), t, l, path(*P), G, sp, ph, **RUN); Y = rz(mo.yaw_of(m.R[:, 0])); [m.rot(b, axrot(Y[:, :, 0], np.full(len(t), lean / 2))) for b in ("LowerBack", "Spine1")]; m.plant(G, thr=1.6, hz=.035)
    if arms: spread(m, arms)
    if style: panic_arms(m, style, 1.3 + .3 * ph, 6 * ph)
    m.expr = [(face, np.full(len(t), wt))]; return m


def tumble(n, l, P, sp, ph, t, G, tf, up=1.75, run2=1.0):
    """Run, trip at tf, land on hands and knees, scramble up and run on."""
    v = sp * (1 - .93 * smooth(tf - .05, tf + .55, t) + .93 * smooth(tf + up - .35, tf + up + .35, t) * run2); m = gait(act(n), t, l, path(*P), G, v, ph, **RUN); c = np.interp(t, [tf + .0, tf + .42, tf + .80, tf + up, tf + up + .8], [5.9, 6.0, 6.3, 8.9, 9.6]); rate = np.gradient(c, t); i0 = np.argmin(np.abs(t)); y = gauss(np.unwrap(mo.yaw_of(m.R[:, 0])), 30); f = clip(act(n), t, "111_06", (0, 0), 0, G, start=c[i0], rate=rate, anchor=8.6); fy = np.unwrap(mo.yaw_of(f.R[:, 0])); q = m.root[:, :2]; f.root[:, :2] = q + 0; Y = rz(np.full(len(t), np.median(y))); f.R = Y[:, None] @ f.R; hz = f.root[:, 2] - G(0, 0); f.root[:, 2] = G(q[:, 0], q[:, 1]) + hz
    wt = smooth(tf, tf + .38, t) * (1 - smooth(tf + up - .30, tf + up + .15, t)); m.mix(f, wt); Yh = rz(y); trip = .55 * bump(t, tf + .05, tf + .25, .18); [m.rot(b, axrot(Yh[:, :, 0], trip / 2)) for b in ("LowerBack", "Spine1")]; m.plant(G, thr=1.0, hz=.04); m.expr = [("fear", np.ones(len(t)))]
    for s in "LR":                                                                                    # palms meet the ground while he is down
        p = m.P[:, B[ARM[s][2]]]; g = G(p[:, 0], p[:, 1]); wh = bump(t, tf + .30, tf + .85, .16) ; e = np.column_stack([p[:, 0], p[:, 1], g + .05]); m.ik(ARM[s], e, w=wh)
        p = m.P[:, B[ARM[s][2]]]; g = G(p[:, 0], p[:, 1]); low = np.maximum(g + .045 - p[:, 2], 0); m.ik(ARM[s], p + np.stack([0 * low, 0 * low, low], 1))
    return m


def S04():
    t = clock("S04"); G = Ground(-6, 7, 40, 58); up = np.array([1.5, 118, 60.]); out = []; tn = smooth(.35, 1.15, t)
    a = stand(act("A"), t, (1.2, 48.2), 2.05, G, "111_06", 11.4, seed=1); a.rot("Hips", rz(.55 * tn)); a.plant(G); a.look(np.array([-1.0, 49.2, float(G(-1, 49)) + 1.5]), 1 - smooth(.25, .7, t)); a.look(np.array([2., 120, 34.]), tn, .3); shield(a, "L", smooth(.95, 1.45, t)); aim(a, "R", (-.55, .1, -.82), (-.35, -.35, -.86), (.0, -.9, .3), .5 * tn); a.expr = [("smile", .6 * (1 - tn)), ("squint", tn), ("fear", .45 * smooth(1.6, 2.3, t))]; out.append(("A", a))
    back = -.62 * bump(t, 1.95, 2.75, .2); b = stand(act("B"), t, (-1.0, 49.4), -2.35, G, "111_06", 11.7, seed=2); q = gait(act("B"), t, "104_02", line((-1.0, 49.4), (-1.0 + .3, 50.4)), G, .75 * np.where(np.abs(back) > .01, back / .62, 1e-4) - 1e-4, .25); q.root[:, :2] += b.root[:, :2] * 0; wq = bump(t, 1.95, 2.8, .22); dx = q.root - q.root[np.argmin(np.abs(t - 1.7))]; b.root[:, :2] += dx[:, :2] * 1; q.root[:, :2] = b.root[:, :2]; b.mix(q, wq * .85); b.plant(G); b.look(np.array([1.2, 48.3, float(G(1, 48)) + 1.6]), 1 - smooth(.3, .8, t)); b.look(np.array([-1., 120, 36.]), smooth(.5, 1.2, t), .3); b.expr = [("smile", .7 * (1 - tn)), ("fear", smooth(.9, 1.7, t))]
    d = stand(act("D"), t, (-1.52, 49.12), -2.6, G, "111_06", 11.5, seed=4); d.root[:, :2] += dx[:, :2] + np.array([.16, .10]) * smooth(1.5, 1.95, t)[:, None]; d.plant(G); d.look(np.array([0, 48.3, float(G(1, 48)) + 1.3]), 1 - smooth(.5, .9, t)); d.look(np.array([-1., 120, 38.]), smooth(.6, 1.3, t), .3); d.expr = [("fear", smooth(1., 1.8, t))]
    ds, bw = d.P, smooth(1.45, 1.95, t); sh = ds[:, B["Spine1"]]; yb = rz(mo.yaw_of(b.R[:, B["Spine1"]])); w0 = np.linalg.norm(b.P[:, B["LeftArm"], :2] - sh[:, :2], axis=1).mean(); wd = np.linalg.norm(b.P[:, B["RightArm"], :2] - sh[:, :2], axis=1).mean(); s = "L" if w0 < wd else "R"; away = norm((sh - b.root) * [1, 1, 0]); b.ik(ARM[s], sh + away * .10 + [0, 0, .10] + mv(yb, np.array([0, -.08, 0])), w=bw); pose_hand(b, s, "hold", bw); shield(b, "R" if s == "L" else "L", smooth(1.5, 2.1, t) * .9, .05); out += [("B", b), ("D", d)]; return out, G


def S05():
    from shots.timeline import dragon_path
    t = clock("S05"); G = Ground(-5, 5, 38, 54); c = np.array([dragon_path("S05", max(q, .6))[0] for q in t]); out = []
    for n, at, yaw, seed, v, dl in (("A", (-.55, 43.2), np.pi - .15, 1, .95, 2.75), ("B", (.95, 43.8), np.pi + .2, 2, .80, 2.95)):
        m = stand(act(n), t, at, yaw, G, "111_06", 11.4 + .2 * seed, seed=seed); u = smooth(dl, dl + .35, t); q = gait(act(n), t, "104_02", line(at, (at[0] + .06 * (1 if n == "B" else -1), at[1] + 1)), G, -v * u - 1e-4, .3 * seed); dx = q.root[:, :2] - q.root[np.argmin(np.abs(t - dl)), :2]; m.root[:, :2] += dx * (t > dl)[:, None]; q.root[:, :2] = m.root[:, :2]; m.mix(q, .9 * u); m.rot("LowerBack", axrot(rz(np.full(len(t), yaw))[:, :, 0], -.16 * gauss(u, 8))); m.plant(G); m.look(c, .55 + .45 * smooth(0, .8, t), .35)
        if n == "A": shield(m, "L", 1 - smooth(2.6, 3.0, t)); spread(m, 38 * u, "R"); spread(m, 30 * smooth(2.9, 3.4, t), "L")
        else: spread(m, 6); aim(m, "R", (-.55, -.65, -.25), (.35, -.55, .75), (.7, .2, .3), smooth(dl - .3, dl + .25, t)); aim(m, "L", (.6, -.55, -.35), (-.25, -.65, .70), (-.7, .2, .3), smooth(dl - .1, dl + .4, t))
        m.expr = [("fear", smooth(.8, 2, t))]; out.append((n, m))
    return out, G


def S07():
    t = clock("S07"); G = Ground(-14, 12, 14, 92); out = []
    for n, l, P, sp, ph, ar in (("F", "09_01", [(-1.6, 45.5), (-1.9, 36), (-1.5, 28), (-1.3, 14)], 4.35, .1, 22), ("K", "02_03", [(3.7, 47.5), (3.3, 38), (3.1, 28), (3.6, 14)], 3.95, .55, 14), ("H", "35_22", [(-6.9, 50), (-7.3, 38), (-7.2, 22), (-6.5, 10)], 4.3, .3, 10), ("G", "16_35", [(.2, 53.5), (.5, 44), (-.3, 34), (-.6, 22)], 4.0, .8, 26), ("C", "09_05", [(5.0, 57), (4.3, 48), (4.2, 36), (3.9, 22)], 3.8, .45, 16), ("B", "35_17", [(-3.3, 58.), (-3.6, 48), (-3.0, 38), (-2.5, 24)], 3.7, .15, 8), ("A", "16_45", [(-6.3, 63), (-6.1, 52), (-7.3, 36), (-7.4, 20)], 4.5, .7, 6)):
        m = runner(n, l, P, sp, ph, t, G, ar, style=dict(K="skirt", C="flail", B="skirt", F="flail").get(n))
        if n == "K": q = m.P[:, B["Head"]]; m.look(q + [6., 14., 6.], bump(t, 1.4, 2.5, .3), .5)
        if n == "B": q = m.P[:, B["Head"]]; m.look(q + [-3., -10., 0.], bump(t, 2., 3.4, .3), .2)
        if n == "G": shield(m, "R", bump(t, 1.7, 3.3, .35))
        out.append((n, m))
    out.append(("I", tumble("I", "35_22", [(3.0, 51.5), (2.3, 44), (2.0, 40), (1.9, 30), (2.6, 14)], 4.4, .2, t, G, 2.25))); return out, G


def S08():
    t = clock("S08"); G = Ground(-9, 9, 112, 188); out = []
    f = runner("F", "16_35", [(-1.0, 141.5), (-1.3, 136), (-1.65, 130), (-1.9, 120)], 3.05, .1, t, G, 4); e = runner("E", "02_03", [(-.35, 142.1), (-.55, 136.6), (-1.05, 130.6), (-1.3, 120.6)], 3.05, .62, t, G, 4); fh, eh = f.P[:, B["LeftHand"]], e.P[:, B["RightHand"]]; ls, es = f.P[:, B["LeftArm"]], e.P[:, B["RightArm"]]; j = gauss(ls * .48 + es * .52 - [0, 0, .28], 3, axis=0); ax = norm(es - ls); f.hold("L", j, norm(np.cross(ax, [0, 0, 1.]) + [0, 0, .4]), fwd=norm(ax + [0, 0, -.55])); e.hold("R", j, norm(np.cross(-ax, [0, 0, 1.]) * -1 + [0, 0, .3]), fwd=norm(-ax + [0, 0, .45])); pose_hand(f, "L", "hold"); pose_hand(e, "R", "hold"); f.look(e.P[:, B["Head"]], bump(t, .6, 1.3, .25), .2); out += [("F", f), ("E", e)]
    for n, l, P, sp, ph, ar in (("H", "35_22", [(1.1, 147), (.75, 140), (.55, 132), (.75, 118)], 3.9, .3, 9), ("I", "16_45", [(3.3, 151.5), (1.8, 146.5), (-1.9, 141.5), (-2.3, 134), (-2.0, 120)], 4.3, .7, 14), ("K", "09_05", [(.2, 154.5), (.3, 146), (.55, 136), (.75, 122)], 3.8, .5, 12), ("C", "35_17", [(-1.7, 159), (-1.5, 150), (-1.4, 140), (-1.5, 126)], 3.6, .05, 14), ("A", "09_01", [(1.0, 166), (.9, 156), (1.5, 146), (1.6, 130)], 4.3, .85, 6), ("B", "16_35", [(-.5, 171), (-.4, 160), (-.3, 150), (-.4, 138)], 3.7, .4, 8)):
        m = runner(n, l, P, sp, ph, t, G, ar, style=dict(K="flail", C="skirt", B="flail", A="flail").get(n))
        if n == "H": shield(m, "L", bump(t, .35, 2.2, .3), .03)
        if n == "K": q = m.P[:, B["Head"]]; m.look(q + [-6., 9., 3.], bump(t, 1.2, 2.2, .3), .5)
        out.append((n, m))
    out.append(("G", tumble("G", "35_22", [(2.5, 147.2), (2.2, 142), (2.05, 139), (1.8, 132), (2.0, 118)], 4.0, .25, t, G, 1.75, 1.7)))
    for n, l, P, sp, ph in (("O", "09_01", [(2.6, 174), (.5, 172), (-3.2, 171), (-6, 170)], 2.6, .1), ("D", "02_03", [(-2.6, 179), (-1.0, 174), (-.2, 166), (0, 156)], 2.6, .6)): out.append((n, runner(n, l, P, sp, ph, t, G, 10)))
    return out, G


def S09():
    t = clock("S09"); G = Ground(-14, 14, 146, 168); return [("I", runner("I", "16_45", [(-.1, 158.3), (-2.4, 157.8), (-5., 157.2), (-12, 157)], 4.4, .3, t, G, 12)), ("K", runner("K", "35_22", [(1.5, 159.6), (3.6, 159.4), (6., 159.2), (12, 159)], 4.0, .8, t, G, 14))], G


SHOW = dict(S01=S01, S02=S02, S03=S03, S04=S04, S05=S05, S07=S07, S08=S08, S09=S09)


def wind(shot):
    """Wind at the people (m/s) as a function of local time: timeline mean, gusts, and the dragon's downwash ramp in S04."""
    W = np.array([*WIND[shot], 0.]); calm = np.array([*WIND["S02"], 0.])
    def f(t, x):
        g = 1 + .28 * np.sin(2.1 * t + .35 * x[0] - .2 * x[1]) + .18 * np.sin(5.3 * t + .8 * x[0] + 1.3) + .10 * np.sin(11.7 * t + x[1]); b = W
        if shot == "S04": b = calm + (W - calm) * smooth(.15, .75, t)
        s = np.array([-b[1], b[0], 0]) * (.16 * np.sin(3.1 * t + .5 * x[1]) + .10 * np.sin(7.9 * t + x[0])); return (b * g + s + [0, 0, .06 * np.linalg.norm(b) * np.sin(4.3 * t + x[0])]) * (.45 if shot in ("S01", "S02") else .72)      # a light breeze must not lift an apron
    return f
