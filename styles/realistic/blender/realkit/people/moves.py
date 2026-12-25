"""Gestures that held up in a finished film, by name. Each is a layer on a Motion that stands, sits or squats:

    m = p.stand(at=(0, 4))
    moves.point(m, (1.2, 6.0, 3.0), 0.4, 2.0)             # at something, from second 0.4 to 2
    moves.thumb_up(m, a=2.4)                              # and from 2.4 on
    p.perform(m, ("friendly", None, 2.2), ("sly", 2.4))

They fit every body: places are measured from the shoulders and grow with the arms. a, b: seconds from and to; without them the gesture
lasts the whole shot. Turn the head and lean first, then add gestures: a chest that turns afterwards takes the hands along
(`Motion.misses` and check.py find such hands)."""

import numpy as np
from ..geo import norm, rot, smooth
from .rig import SIDES

CRADLE = ((-10, 20, 30), (0, 3, 5), (0, 3, 5), (1, 5, 6), (4, 10, 12), 0.2)  # fingers behind a flat thing, the thumb on its edge
FLAT_THING = (0.0035, 0.080, 0.041)  # where a phone or a card lies in that hand
PALM_UP = ((-4, -8, 8), (-9, 2, 16), (-6, 2, 18), (0, 4, 16), (12, 0, 10), 0.35)  # fingers below a fruit that stands on the palm
ROUND = ((-12, -4, 2), (17, 2, 4), (17, 5, 6), (19, 3, 3), (12, 2, 2), 0.3)  # fingers round its far side
EVER = 99.0  # seconds: until the end of any shot


# ---------------------------------------------------------------- places and directions
def aim(a, b):
    """Yaw in degrees of somebody at a who faces b."""
    d = np.asarray(b, float)[:2] - np.asarray(a, float)[:2]
    return float(np.degrees(np.arctan2(d[0], -d[1])))


def seen(at, yaw, z=0.0):
    """Two functions for somebody who stands at `at` and faces yaw (degrees): here(left, behind, up) -> place, way(left, behind, up) ->
    direction. Numbers or curves."""
    R = rot((0, 0, 1), np.radians(yaw))
    many = lambda v: np.stack(np.broadcast_arrays(*v), -1).astype(float)
    return lambda *p: many(p) @ R.T + [at[0], at[1], z], lambda *d: many(d) @ R.T


def around(m, turned=0.0):
    """here and way of a motion, up measured from its shoulders, in the measure of its arms. turned: degrees that the chest has turned to
    the left by then (Motion.lean(twist=...), look(body=...))."""
    x, y, _, yaw = m.place
    yaw = yaw + np.radians(turned)
    k = m.sk["upperarm_l"][2] / 1.35
    i = int(np.argmin(np.abs(m.t)))
    z = np.mean([m.P[i, m.sk.index[f"upperarm_{s}"], 2] for s in SIDES])
    here, way = seen((x, y), np.degrees(yaw), z)
    return lambda *p: here(*(k * np.asarray(v) for v in p)), way


def _x(side):
    return 1 if side == "l" else -1


def wave(m, period, phase=0.0):
    """A swing between -1 and 1. period: seconds."""
    return np.sin(2 * np.pi * m.t / period + phase)


def ramp(m, a, b):
    """0 before second a, 1 after b."""
    return smooth(a, b, m.t)


def _span(a, b):
    return (None, None) if a is None and b is None else (-EVER if a is None else a, EVER if b is None else b)


# ---------------------------------------------------------------- one hand
def thumb_up(m, a=None, b=None, side="r"):
    here, way = around(m)
    x = _x(side)
    return m.reach(
        side, here(0.30 * x, -0.32, -0.02), *_span(a, b), palm=way(-x, 0.2, 0), fingers=way(-0.2 * x, -1, 0.1), shape="thumb-up", ease=0.3
    )


def point(m, target, a=None, b=None, side=None, stretch=0.97):
    """The arm and one finger at a place. target: in the frame of the motion (on board: `b.here(...)`). side: by default the nearer arm."""
    here, way = around(m)
    target = np.asarray(target, float)
    if side is None:
        side = "l" if (target - here(0, 0, 0)) @ way(1, 0, 0) > 0 else "r"
    shoulder = here(0.17 * _x(side), 0, 0)
    d = norm(target - shoulder)
    return m.reach(side, shoulder + d * stretch * _arm(m), *_span(a, b), fingers=d, palm=(0, 0, -1), shape="point", ease=0.3)


def _arm(m):
    """From the shoulder to the middle of the palm."""
    o = m.sk.offset
    return np.linalg.norm(o[m.sk.index["lowerarm_l"]]) + np.linalg.norm(o[m.sk.index["hand_l"]]) + 0.075


def on_heart(m, a=None, b=None, side="l", turned=0.0):
    """turned: as in around(), for a chest that turns to us while the hand comes."""
    here, way = around(m, turned)
    x = _x(side)
    return m.reach(side, here(0.05 * x, -0.20, -0.13), *_span(a, b), palm=way(0, 1, 0), fingers=way(-x, 0, 0.35), shape="flat", ease=0.3)


def offer(m, a=None, b=None, side="r"):
    """The open hand held out, palm up: here you are, what do you say, how much?"""
    here, way = around(m)
    x = _x(side)
    return m.reach(
        side, here(0.10 * x, -0.44, -0.20), *_span(a, b), palm=way(0, 0, 1), fingers=way(-0.2 * x, -1, 0), shape="open", ease=0.22
    )


def present(m, a=None, b=None, side="r"):
    """An open hand beside the shoulder shows what stands there: this one."""
    here, way = around(m)
    x = _x(side)
    return m.reach(
        side, here(0.30 * x, -0.40, -0.03), *_span(a, b), palm=way(-x, 0, 0.1), fingers=way(-0.1 * x, -1, 0.3), shape="open", ease=0.22
    )


def count_two(m, a=None, b=None, side="r"):
    """Two fingers up beside the face, for a price."""
    here, way = around(m)
    x = _x(side)
    return m.reach(
        side, here(0.18 * x, -0.36, -0.04), *_span(a, b), palm=way(-0.5 * x, -0.6, 0.3), fingers=way(-0.1 * x, -0.2, 1), shape="count-two", ease=0.25
    )  # fmt: skip


def show(p, m, thing, a=None, b=None, side="r", to=None):
    """Hold a flat thing (a phone, a card; its picture on +z) up to the camera. to: direction it faces, default straight ahead."""
    here, way = around(m)
    x = _x(side)
    out = way(0, -1, 0.08) if to is None else norm(np.asarray(to, float))
    m.reach(side, here(0.22 * x, -0.42, 0.0), *_span(a, b), palm=out, fingers=way(-0.2 * x, 0, 1), ease=0.3).hand(side, CRADLE)
    p.hold(thing, side, at=FLAT_THING)
    return m


def beckon(m, a=None, b=None, side="r", period=0.45):
    """Waves with a stretched arm: come here, wait for me."""
    here, way = around(m)
    x = _x(side)
    swing = np.outer(wave(m, period), way(0.10, 0, 0.03))
    return m.reach(
        side, here(0.36 * x, -0.36, 0.10) + swing, *_span(a, b), palm=way(-0.3 * x, -0.4, -1), fingers=way(0.1 * x, -1, 0.35), shape="open"
    )


# ---------------------------------------------------------------- both hands
def hold_up(p, m, thing, a=None, b=None, at=(-0.10, -0.42, -0.26), radius=0.063, grip=0.105, size=1.0):
    """Something heavy that stands upright, a pineapple, a pot, held out with pride: its foot on the right palm, the left hand round it. The
    origin of the mesh is its foot. at: the right palm from the shoulders (left, behind, up). radius: of the thing where the left hand
    lies, `grip` metres above the foot; both grow with size, by which the mesh is enlarged. The numbers fit a pineapple of the library:
    moves.hold_up(p, m, s.goods("pineapple")[0], size=1.2). It stays in the hand for the whole shot."""
    here, way = around(m)
    foot = (0.004, 0.014, 0.005)
    out0 = way(np.cos(0.44), -np.sin(0.44), 0)

    def left(q):
        h = q.sk.index["hand_r"]
        Q = q.R[:, h] @ q.sk.palm["r"]
        up = Q[..., 2]
        out = norm(out0 - (up @ out0)[:, None] * up)
        ahead = np.cross(up, out)
        ahead *= np.sign(ahead @ way(0, -1, 0))[:, None]
        goal = q.P[:, h] + Q @ (np.array([0, 0.075, 0.018]) + foot) + size * grip * up + (size * radius + 0.0225) * out
        q.reach("l", goal, *_span(a, b), palm=-out, fingers=norm(ahead + 0.55 * up))

    m.reach("r", here(*at), *_span(a, b), palm=way(0.15, -0.12, 1), fingers=way(0.45, -1, 0.12)).hand("r", PALM_UP).hand(
        "l", ROUND, *_span(a, b)
    )
    m.late.append(left)
    p.hold(thing, "r", at=foot, turned=size * np.eye(3))
    return m


def on_hips(m, a=None, b=None, sides=SIDES):
    """Hands on the hips. One side only leaves the other arm free."""
    here, way = around(m)
    for s in sides:
        x = _x(s)
        m.reach(
            s, here(0.23 * x, 0.02, -0.38), *_span(a, b), palm=way(-x, 0, -0.2), fingers=way(-0.2 * x, -1, -0.5), pole=way(x, 0.4, 0), shape="rest"
        )  # fmt: skip
    return m


def arms_wide(m, a=None, b=None):
    """Arms spread at shoulder height, chest out: the whole world is mine."""
    here, way = around(m)
    slow = wave(m, 2.6)
    w = np.ones(len(m.t)) if a is None and b is None else m.span(*_span(a, b))
    m.lean(w, pitch=-0.20).lean(w * slow, pitch=-0.06)
    for s in SIDES:
        x = _x(s)
        goal = here(0.62 * x, 0.02, 0.20) + np.outer(slow, [0, 0, 0.04])
        m.reach(s, goal, *_span(a, b), palm=way(0, -0.7, 0.7), fingers=way(x, 0, 0.3), pole=way(0, 0.4, -1), shape="open")
    return m


def flail(m, a, b=None, turn=0.55):
    """Loses the balance at second a: the arms turn like a mill, the trunk rocks. turn: seconds for one round. On a boat: `Boat.knock`."""
    here, way = around(m)
    b = EVER if b is None else b
    w = m.span(a + 0.12, b, 0.12)
    m.lean(w * wave(m, 0.75, -2 * np.pi * a / 0.75), side=0.45, twist=0.25).lean(w, pitch=0.18)
    for s in SIDES:
        x = _x(s)
        spin = 2 * np.pi * (m.t - a) / turn * x + (0 if x > 0 else 2.0)
        goal = here(0.45 * x, -0.05 - 0.26 * np.cos(spin), 0.08 + 0.26 * np.sin(spin))
        m.reach(s, goal, a + 0.12, b, palm=way(0, -0.7, 0.7), fingers=way(x, 0, 0.3), pole=way(0, 0.4, -1), shape="open", ease=0.12)
    return m


def cheer(m, a=0.0, claps=0.30, jump=0.20):
    """Jumps up with both arms at second a, lands and claps. claps: seconds from one to the next. jump: metres; 0 stays on the ground."""
    here, way = around(m)
    up = (ramp(m, a, a + 0.18) * (1 - ramp(m, a + 0.55, a + 0.8)))[:, None]
    beat = 0.5 + 0.5 * np.cos(2 * np.pi * (m.t - a) / claps)
    u = np.clip((m.t - a) / 0.42, 0, 1)
    air = np.outer(jump * 4 * u * (1 - u), [0, 0, 1.0])
    m.root += air
    for s in SIDES:
        x = _x(s)
        clap = here(0, -0.34, -0.13) + np.outer(0.035 + 0.15 * beat, way(x, 0, 0.1))
        goal = here(0.34 * x, -0.12, 0.44) * up + clap * (1 - up) + air
        m.reach(s, goal, a, EVER, palm=way(-x, -0.2, 0.1), fingers=way(0.1 * x, -0.5, 1), pole=way(x, 0.1, -0.5), shape="flat", ease=0.12)
    return m


def weigh(m, period=1.1):
    """Two things in two hands, compared by weight. Give them with p.hold(mesh, "r", at=(0, .02, .035)) and "l"."""
    here, way = around(m)
    one, two = wave(m, period), wave(m, period, 1.8)
    m.reach("r", here(-0.10, -0.36, -0.13 + 0.05 * one), palm=way(0.5, 0, 1), fingers=way(0.4, -1, 0.1), shape="claw")
    return m.reach("l", here(0.14, -0.36, -0.09 + 0.05 * two), palm=way(-0.9, 0, 0.3), fingers=way(-0.3, -1, 0), shape="claw")


def sing(m, a, high, side="r"):
    """Sings from second a, one hand on the heart; on the high note at second `high` the other arm opens and the head goes up."""
    here, way = around(m)
    x = _x(side)
    k = ramp(m, high - 0.45, high + 0.35)
    first = np.sin(np.pi * np.clip((m.t - a) / max(high - a, 0.1), 0, 1))
    m.lean(first, side=0.10).lean(k, pitch=-0.14).lean(k * wave(m, 0.9), side=0.05)
    m.look(here(0.4 * x, -2.0, 0.95), high - 0.3, EVER, ease=0.4)
    on_heart(m, side="l" if side == "r" else "r")
    w = k[:, None]
    goal = here(0.12 * x, -0.32, -0.21) * (1 - w) + here(0.50 * x, -0.34, 0.20) * w + np.outer(k * wave(m, 0.30), [0, 0, 0.012])
    return m.reach(side, goal, palm=way(-0.1 * x, -0.5, 1), fingers=way(0.7 * x, -0.6, 0.5), shape="open")


def hug_knees(m):
    """Arms round the shins. For somebody who sits low: p.sit(seat=.05, forward=.36, spread=.10, lean=.32, hands=None)."""
    x, y, z, yaw = m.place
    here, way = seen((x, y), np.degrees(yaw), z)
    k = m.sk["upperarm_l"][2] / 1.35
    q = lambda *p: here(*(k * v for v in p))
    m.reach("l", q(-0.10, -0.49, 0.41), palm=way(-0.2, 1, 0), fingers=way(-1, 0.25, -0.1), pole=way(1, -0.1, -0.35), shape="rest")
    return m.reach("r", q(0.08, -0.49, 0.36), palm=way(0.2, 1, 0), fingers=way(1, 0.25, -0.1), pole=way(-1, -0.1, -0.35), shape="grip")


# ---------------------------------------------------------------- the whole body
def recoil(m, a, twist=0.0):
    """Jerks back at second a. twist: radians to the left, away from what was there."""
    return m.lean(ramp(m, a, a + 0.30), pitch=-0.16, twist=twist)


def lean_in(m, a, b=None, amount=0.16):
    """Bends towards somebody, to ask or to sell."""
    return m.lean(m.span(a + 0.2, EVER if b is None else b, 0.4), pitch=amount)


def slump(m, a, amount=0.30):
    """All hope goes out of the back: head and shoulders sink within a second."""
    here, _ = around(m)
    m.lean(ramp(m, a, a + 0.9), pitch=amount)
    return m.look(here(0.05, -0.8, -0.85), a + 0.3, EVER, ease=0.5)


GESTURES = {  # name -> (what it says, how to show it: function of person and motion)
    "thumb-up": ("Thumb up", lambda p, m: thumb_up(m)),
    "point": ("Points at a place with the nearer arm", lambda p, m: point(m, m.root[0] + [1.2, -0.6, 0.9])),
    "on-heart": ("Hand on the heart", lambda p, m: on_heart(m)),
    "offer": ("Open hand held out, palm up", lambda p, m: offer(m)),
    "present": ("Open hand shows what stands there", lambda p, m: present(m)),
    "count-two": ("Two fingers beside the face, a price", lambda p, m: count_two(m)),
    "show": ("Holds a phone or a card up to the camera", lambda p, m: show(p, m, _card())),
    "hold-up": ("Holds a fine fruit out with both hands", lambda p, m: hold_up(p, m, _pineapple(), size=1.2)),
    "beckon": ("Waves somebody over with a stretched arm", lambda p, m: beckon(m)),
    "on-hips": ("Both hands on the hips", lambda p, m: on_hips(m)),
    "arms-wide": ("Arms spread, chest out", lambda p, m: arms_wide(m)),
    "flail": ("Loses the balance, arms like a mill", lambda p, m: flail(m, -0.2)),
    "cheer": ("Jumps up, then claps", lambda p, m: cheer(m, -0.02)),
    "weigh": ("Compares two things by weight", lambda p, m: weigh(m)),
    "sing": ("Sings, the arm opens on the high note", lambda p, m: sing(m, -2.0, -0.4)),
    "hug-knees": ("Sits low with the arms round the shins", lambda p, m: hug_knees(m)),
    "recoil": ("Jerks back", lambda p, m: recoil(m, -0.4, 0.5)),
    "lean-in": ("Bends towards somebody", lambda p, m: lean_in(m, -1.0)),
    "slump": ("Head and shoulders sink", lambda p, m: slump(m, -1.0)),
}


def _card():
    from .. import signs

    return signs.phone(signs.lettering("47K", (720, 1480), paper=(16, 122, 96), ink=(255, 255, 255)))


def _pineapple():
    from .. import bl
    from ..delta import goods, materials

    return bl.mesh("pineapple", goods.pineapple(1), materials.produce("pineapple"))
