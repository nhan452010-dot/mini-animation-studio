"""Pose presets and helpers for the dragon rig (angles in radians, distances in metres)."""
import numpy as np
from assets.dragon import flap, Ry, Rx, Rz


def fly_legs(sway=0.0, reach=0.0, hang=0.0):
    """Hind legs in flight (body space): folded back along the tail; hang 0..1 lets them dangle below a body that is pitched up; reach 0..1 swings them forward with open claws."""
    r, h = reach, hang * (1 - reach); mix = lambda a, b, c: np.asarray(a, float) * (1 - r - h) + np.asarray(b, float) * h + np.asarray(c, float) * r; ank = mix((-12.6, 2.0, -3.2), (-12.6, 2.35, -6.0), (-3.6, 2.7, -9.4)) + np.array([0, 0, .22 * sway]); a = float(mix(2.25, 2.0, .45)); q = dict(ankle=ank, R=Ry(a), curl=float(mix(.85, .45, .12)), shin=mix((-.5, 0, 2.2), (-1.3, 0, 2.0), (-1.0, 0, 2.1))); p = dict(q, ankle=ank + np.array([.9 * hang, 0, .6 * hang - .2 * sway]), R=Ry(a - .22 * hang)); return dict(HL=q, HR=p)


def stand_legs(): q = dict(ankle=np.array([-5.3, 2.85, -9.3]), R=np.eye(3), curl=.1); return dict(HL=q, HR=q)


def fly(pos, R, phase, t=0.0, amp=1.0, glide=0.0, neck=(0.0, 0.0), head=(0.0, 0.0, 0.0), jaw=.10, reach=0.0, tail=1.0, bank=0.0, hang=0.0):
    """Powered flight; body heaves against the wing beat, tail and neck follow with a lag."""
    k = 2 * np.pi * phase; s = lambda lag: np.sin(k - lag); a = amp * (1 - glide); y = lambda lag: np.sin(1.35 * t - lag)
    st = [(-34, -.24 + .36 * tail * s(3.7) * (.4 + a), .48 * tail * y(2.6), 0), (-25, -.16 + .26 * tail * s(2.8) * (.4 + a), .38 * tail * y(1.6), 0), (-16, -.05 + .13 * tail * s(1.9) * (.4 + a), .22 * tail * y(.7), 0), (-7, .02 + .035 * a * s(1.0), 0, 0), (0, .0, 0, 0), (4, .02, 0, 0), (8, .20 + .05 * a * s(.6) + .5 * neck[0], .5 * neck[1], 0), (11.5, .24 + .07 * a * s(.3) + neck[0], neck[1], 0), (15, .02 + .05 * a * s(.0) + .9 * neck[0], 1.1 * neck[1], 0), (17, -.12 + .8 * neck[0], 1.1 * neck[1], 0)]
    W = [flap(phase + .012 * q * np.sin(.9 * t + .4), amp * (1 + .05 * q * np.sin(.7 * t + 1)), glide) for q in (1, -1)]; return dict(pos=np.asarray(pos, float) + np.asarray(R)[:, 2] * (-.95 * a * np.cos(k + .35)), R=np.asarray(R, float), spine=st, legs=fly_legs(s(1.2), reach, hang), wingL=W[0], wingR=W[1], head=head, jaw=jaw)


def blend(a, b, k): return {q: a.get(q, b[q]) * (1 - k) + b[q] * k for q in b}


def brake(phase, amp=.66, fold=.55, lift=.30, sweep=-.16, elbow=.52, wrist=.10, twist=.34):
    """Braking wing beat with the body upright: arms forward, sails wide open, the whole wing scoops the air towards the front and the finger tips trail."""
    return flap(phase, amp, 0., fold, 1.0, lift=lift, sweep=sweep, elbow=elbow, wrist=wrist, twist=twist)


def spread(lift=.10, sag=.6, **kw): return dict(dict(phi=lift, phi_f=lift - .02, phi_h=lift - .06, sweep=-.28, elbow=.50, wrist=.36, spread=1.0, twist=.0, trail=np.zeros(4), curl=.10, sag=sag, flutter=.08), **kw)      # braking or hovering: arms forward, sails wide open


def planted(side, S, wrist, hand, body, fan=.72, lean=(.42, .62, .75), sag=.5, flutter=.12, claw=.10):
    """Wing used as a foreleg: wrist claws on the ground, elbow high behind the shoulder, fingers folded up and back. body: 3x3 axes (fwd, left, up) of the shoulders; lean: outward, back and up parts of the leading finger."""
    f, l, u = body[:, 0], body[:, 1] * side, np.array([0, 0, 1.]); o, b, h = lean; return dict(plant=np.asarray(wrist, float), hand=hand, pole=-f * .85 + l * .55 + u * .55, up=l * o - f * b + u * h, fan=(-f * .55 - u * .85 - l * .25, fan), bend=.55, curl=.04, sag=sag, flutter=flutter, claw=claw, pleat=.30)


def stand(pos, R, wrists, hands, neck_up=.75, neck_yaw=0.0, head=(-.75, 0.0, 0.0), jaw=.15, **kw):
    """Standing on hind legs and wing wrists (world positions and hand rotations, left then right)."""
    st = [(-34, .10, .55, 0), (-24, .02, .42, 0), (-15, -.16, .20, 0), (-7, -.10, .03, 0), (0, .06, 0, 0), (4, .14, 0, 0), (8, .55 * neck_up + .1, .4 * neck_yaw, 0), (11.5, 1.0 * neck_up, neck_yaw, 0), (15, .55 * neck_up, 1.1 * neck_yaw, 0), (17, .30 * neck_up, 1.1 * neck_yaw, 0)]
    R = np.asarray(R, float); W = [planted(s, None, w, h, R, **kw) for s, w, h in zip((1, -1), wrists, hands)]; return dict(pos=np.asarray(pos, float), R=R, spine=st, legs=stand_legs(), wingL=W[0], wingR=W[1], head=head, jaw=jaw)
