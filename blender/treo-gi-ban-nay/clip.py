"""The moving shots of "Treo gì bán nấy", cut to the voices. Times are those of the sound (timing.json of the sound mix).

    TREO_SHOT=4b python draft.py            (see draft.py)

Every shot is a scene of its own: `make(name)` builds it, second 0 is where it starts in the clip. Zooms, shakes, words on the picture
and the rewind are done in edit.py."""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import story as st
import things
from realkit.delta.market import shows
from realkit.geo import rot, smooth, xform
from realkit.people import acting, cast, speech
from story import aim, bare, crowd, market, put, seen, skiff, toward

AUDIO = os.environ.get("TREO_AUDIO", os.path.expanduser("~/treo/audio"))
LINES = {q["id"]: q for q in json.load(open(f"{AUDIO}/timing.json", encoding="utf8"))["lines"]}
FPS = int(os.environ.get("TREO_FPS", 30))

# name: first and last second in the clip
SHOTS = {
    "1a": (0.0, 1.95), "1b": (1.95, 4.267),
    "2": (4.95, 8.5),
    "3a": (8.5, 9.70), "3b": (9.70, 10.44), "3c": (10.44, 11.1),
    "4a": (11.1, 14.70), "4b": (14.70, 16.0), "4c": (16.0, 16.72), "4d": (16.72, 18.2),
    "5a": (18.2, 20.1), "5b": (20.1, 21.80), "5c": (21.80, 24.15), "5d": (24.15, 26.267),
    "6a": (26.267, 27.25), "6b": (27.25, 29.76), "6c": (29.76, 31.86), "6d": (31.86, 36.267),
    "7a": (36.267, 39.05), "7b": (39.05, 41.12), "7c": (41.12, 44.87), "7d": (44.87, 46.65), "7e": (46.65, 47.467),
    "8a": (47.467, 48.95), "8b": (48.95, 50.13), "8c": (50.13, 51.233),
    "9a": (51.233, 53.10), "9b": (53.10, 54.90), "9c": (54.90, 57.52), "9d": (57.52, 58.333),
    "10": (58.333, 62.133),
}  # fmt: skip
# Bà ngoại of this story: silver bun, small round face, a flowered suit (đồ bộ) and her scarf round the neck
NGOAI = dict(
    face=dict(
        cast.WOMAN, face_width=1.2, jaw_width=-1.8, chin_width=-1.6, face_length=-1.2, cheeks_forward=1.4, eye_open=0.2, nose_width=0.8,
        nose_length=-0.8, lip_upper=0.6, lip_lower=0.6,
    ),
    face_seed=3,
    head=dict(style=("tied", dict(knot="bun", volume=0.012, sides=0.10)), grey=0.90, brow=0.3, seed=24, lashes=0.5),
    clothes=[*cast.suit(cast.VIOLET, cast.ROSES, 0.93), cast.scarf(), ("sandals", dict(colour=(0.07, 0.06, 0.05)))],
)  # fmt: skip
# Tâm's T-shirt a little wider, so that it does not sink in between his ribs in close pictures
shirt = cast.CAST["tam"]["clothes"][0][1]
cast.CAST["tam"]["clothes"][0] = ("shirt", dict(shirt, ease=0.019, flare=0.006))
T0 = 0.0  # where the shot that is being built starts


# ---------------------------------------------------------------- helpers
def said(line):
    """A recorded line, with second 0 at the start of this shot."""
    q = LINES[line]
    return speech.Speech(q["words"], f"{AUDIO}/voice/{line}.wav", q["start"] - T0)


def face(p, m, *moods, says=(), floor=None, blinks=0.25, nods=0.6):
    """Perform m. moods: (mood or weights, from, to, amount) one after the other or together; says: lines."""
    lines = [said(q) for q in says]
    for q in lines:
        if nods:
            m.nod(*zip(*((t, k * nods) for t, k in q.accents(0.3))))
    f = acting.Face(m.t, seed=len(p.name) + 3, blinks=blinks).look(m.gaze)
    for mood, *rest in moods:
        a, b, k = (*rest, None, None, 1.0)[:3] if len(rest) < 3 else rest
        f.feel(mood, -9 if a is None else a, b, 1.0 if k is None else k, ease=0.18)
    for q in lines:
        f.say(q)
    p.act(m, f, floor=floor)
    return p


def wave(m, period, phase=0.0):
    return np.sin(2 * np.pi * m.t / period + phase)


def ramp(m, a, b):
    """0 before second a, 1 after b."""
    return smooth(a, b, m.t)


def curve(w):
    return w[:, None]


def rocking(b, at, size, period=0.75, fade=0.9):
    """The boat gets a knock at second `at` and rolls until it is calm again."""
    pose = b.pose

    def rolled(t):
        u = max(t - at, 0.0)
        a = size * np.sin(2 * np.pi * u / period) * np.exp(-u / fade)
        return pose(t) @ xform(rot((0, 1, 0), a))

    b.pose = rolled
    return b


def glide(b, move):
    """The boat is where move(t) says: metres along its course after second 0."""
    pose, start = b.pose, b.at.copy()

    def moved(t):
        b.at, b.speed = start + b.course * move(t), 0.0
        return pose(t)

    b.pose = moved
    b.drift(0.0)
    return b


def flipping(b, o, a, z, half):
    """The sign turns to its back at second a and to its front again at z. half: seconds for one turn."""
    M, drift = np.array(o.matrix_basis), b.drift

    def turned(t):
        drift(t)
        w = smooth(a, a + half, t) + smooth(z, z + half, t)
        shiver = 0.05 * np.sin(9 * t)
        out = np.array([0, -0.30 * abs(np.sin(np.pi * w)) - 0.04 * np.sin(np.pi * w / 2), 0])  # the wind lifts it clear of the basket
        o.matrix_basis = things.bl.Matrix(
            (M @ xform(np.eye(3), out) @ xform(rot((0, 0, 1), np.pi * w + shiver * (1 if 0.02 < w < 1.98 else 0.3)))).tolist()
        )
        return b

    b.drift = turned
    return b


# ---------------------------------------------------------------- 1, 8, 10: on sale
def basket(tag, back=None, cam=(-0.9, 5.4, 2.75), arms="hug", people=True):
    s, m = market("hazy")
    b = things.undress(m.pineapple)
    cam = np.array(cam, float)
    p, q, c, yaw, here, way = st.in_basket(s, b, cam, arms=arms)
    o = things.sign(b, c, yaw, tag, back=back)
    if people:
        crowd(s, m, (1, 3), (0,))
    q.look(b.here(cam))
    return s, m, b, p, q, c, cam, here, way, o


DEADPAN = dict(eyeSquint=0.30, mouthPress=0.35, browInnerUp=0.10, mouthFrown=0.15, eyeBlink=0.22)


def s_1a():
    s, m, b, p, q, c, cam, here, way, o = basket("120 TRIỆU")
    face(p, q, (DEADPAN,), floor=c[2] + 0.02, blinks=0)
    end = b.world(c + [0, 0, 0.52], 0.0)
    low = b.world(things.foot(b) + [0.25, -0.1, 1.15], 0.0)  # the pumpkin on the pole

    def move(t):
        w = float(smooth(0.05, 1.10, t))
        return cam + [0.15 * (1 - w), 1.3 * (1 - w), -0.55 * (1 - w)], low + (end - low) * w, 21 + 19 * w

    s.lamp((1.5, 2.0, 4.5), end, 0.5)
    return s.camera(move=move)


def s_1b():
    s, m, b, p, q, c, cam, here, way, o = basket("120 TRIỆU", cam=(-0.9, 7.0, 2.75))
    f = [(DEADPAN,), (dict(eyeBlink=0.9), 1.25, 1.55, 1.0), (dict(browOuterUp_L=0.7), 1.55, 9, 1.0)]
    face(p, q, *f, floor=c[2] + 0.02, blinks=0)
    to = b.world(c + [0, 0, 0.76], 0.0)
    return s.lamp((1.5, 2.0, 4.5), to, 0.6).camera(cam, to, 29)


def on_shelf(tag, step):
    mood = (
        dict(mouthSmile=0.55, browOuterUp=0.6, eyeWide=0.2, cheekSquint=0.3),
        dict(mouthFrown=0.40, browInnerUp=0.8, mouthPress=0.4, eyeSquint=0.2),
        dict(mouthFrown=0.85, browInnerUp=1.0, eyeBlink=0.35, mouthShrugLower=0.5, jawOpen=0.05),
    )[step]
    s, m, b, p, q, c, cam, here, way, o = basket(tag, cam=(-0.9, 6.3 + 0.35 * step, 2.75))
    if step == 0:
        q.look(b.here((0.9, 5.0, 1.6)), 0.55, 9, ease=0.25)  # anybody there?
    if step == 2:
        q.look(here(0.1, -1.0, 0.1), 0.35, 9, ease=0.35)
    face(p, q, (mood,), floor=c[2] + 0.02, blinks=0.5)
    to = b.world(c + [0, 0, 0.50], 0.0)
    return s.camera(cam + [0.25 * step, 0, -0.15 * step], to, 42 - 3 * step)


def s_8a():
    return on_shelf("120 TRIỆU", 0)


def s_8b():
    return on_shelf("99K", 1)


def s_8c():
    return on_shelf("LẤY GIÙM", 2)


def s_10():
    s, m, b, p, q, c, cam, here, way, o = basket("120 TRIỆU", back="LỐP", cam=(-0.9, 7.0, 2.75))
    flip = 60.359 - T0
    flipping(b, o, flip, flip + 0.95, 0.40)
    brave = dict(browInnerUp=1.0, mouthSmile=0.42, mouthPress=0.35, mouthShrugLower=0.45, eyeWide=0.25, mouthFrown=0.25)
    q.look(b.world(c + [0, -0.6, 0.1]) * 0 + c + [0, -1.2, 0.15], flip + 0.25, flip + 0.80, ease=0.18)
    face(p, q, (brave, None, flip + 0.9, 1.0), (DEADPAN, flip + 1.0, 99, 1.0), says=["s10-1-tam"], floor=c[2] + 0.02, blinks=0.4)
    to = b.world(c + [0, 0, 0.64], 0.0)
    return s.lamp((1.5, 2.0, 4.5), to, 0.6).camera(cam, to, 29)


# ---------------------------------------------------------------- 2, 3: on the way
def s_2():
    s, m = market("hazy", keep=("rower", "canoe"))
    knock = 7.70 - T0
    b = rocking(put(m.rower, (0.1, 9.9), 12), knock, 0.17)
    glide(b, lambda t: 0.45 * t)
    crowd(s, m, (0, 1, 2), (0,))
    ut = s.person("ut", on=b)
    u = b.row(ut).look(b.here((0.0, 0, 1.8)))
    face(ut, u, ("friendly", None, knock + 0.1, 1.0), (dict(mouthSmile=0.8, browInnerUp=0.5, jawOpen=0.25), knock + 0.2, 9, 1.0))
    p = s.person("tam", on=b)
    x, y, z = b.spot("bow")
    q = p.stand(at=(0.02, y), yaw=0, floor=z, width=0.14, step=0.08)
    calm, lost = 1 - ramp(q, knock - 0.02, knock + 0.12), ramp(q, knock, knock + 0.12)
    slow = wave(q, 2.6)
    q.lean(calm, pitch=-0.20).lean(calm * slow, pitch=-0.06)
    q.lean(lost * wave(q, 0.75, -2 * np.pi * knock / 0.75), side=0.45, twist=0.25).lean(lost, pitch=0.18)
    here, way = seen((0.02, y), 0, z)
    for side, k in (("l", 1), ("r", -1)):
        spin = 2 * np.pi * (q.t - knock) / 0.55 * k + (0 if k > 0 else 2.0)
        still = here(k * 0.78, 0.02, 1.62) + np.outer(slow, [0, 0, 0.04])
        wild = here(k * 0.55, -0.05, 1.45) + np.stack([0.16 * np.cos(spin), -0.30 * np.cos(spin), 0.32 * np.sin(spin)], 1)
        goal = still * curve(calm) + wild * (1 - curve(calm))
        q.reach(side, goal, palm=way(0, -0.7, 0.7), fingers=way(k, 0, 0.3), pole=way(0, 0.4, -1), shape="open")
    q.look(here(0, -3, 2.7), None).look(here(0.4, -2, 0.7), knock + 0.05, 9, ease=0.12)
    bliss = dict(eyeBlink=1.0, mouthSmile=0.75, cheekSquint=0.5, browInnerUp=0.55, browOuterUp=0.3)
    panic = dict(eyeWide=1.0, browInnerUp=0.9, browOuterUp=0.9, jawOpen=0.55, mouthStretch=0.5)
    face(p, q, (bliss, None, knock - 0.05, 1.0), (panic, knock + 0.05, 9, 1.0), blinks=0)
    return s.camera((1.9, 3.2, 1.75), (0.0, 9.0, 1.65), 46)


def s_3a():
    s, m = market()
    b = skiff(s, (0.45, 7.45), 28)
    glide(b, lambda t: 0.3 * t)
    b.heap("pineapple", -1.35, -0.55, 0.14, 5)
    crowd(s, m, (0, 1), (0,))
    ut = s.person("ut", on=b)
    seat = np.array([0.0, 0.42])
    z = b.floor(*seat)
    b.prop("stool", seat, variant=0)
    yaw = -22
    here, way = seen(seat, yaw, z)
    u = b.row(ut).look(b.here((0.0, 4.5, 1.9))).look(here(0, -0.3, 1.2), 0.0, 0.5, ease=0.2)
    face(ut, u, (dict(mouthSmile=0.4, browOuterUp=0.5, browInnerUp=0.3),), says=["s03-1-ut"])
    p = s.person("tam", on=b)
    q = p.sit(at=seat, yaw=yaw, floor=z, seat=0.27, forward=0.34, spread=0.15, lean=0.10)
    q.reach("r", here(-0.27, -0.32, 0.95), 0.62, 9, palm=way(1, 0.2, 0), fingers=way(0.2, -1, 0.1), shape="thumb-up", ease=0.3)
    q.look(b.here((0.6, 1.0, 1.7))).nod([0.45, 0.8, 1.1], 1.5)
    face(p, q, ("sly", None, None, 1.7))
    return s.lamp((-1.0, 3.0, 1.0), (0, 8.6, 1.7), 0.9).camera((-0.45, 3.6, 1.75), (-0.05, 7.9, 1.62), 36)


def s_3b():
    s, m = market()
    b = m.pineapple
    crowd(s, m, (0,), ())
    top = b.world(things.foot(b) + [0.35, -0.15, 4.2], 0.0)
    return s.camera(top + [1.3, -3.6, -1.6], top, 40)


def s_3c():
    s, m = market()
    b = m.pumpkin
    crowd(s, m, (2,), ())
    top = b.world(things.foot(b) + [-1.0, -0.2, 4.0], 0.0)
    return s.camera(top + [-1.4, -3.6, -1.6], top, 40)


# ---------------------------------------------------------------- 4: the shorts
SNIFF = dict(eyeBlink=1.0, mouthSmile=0.65, browInnerUp=0.8, browOuterUp=0.5, cheekSquint=0.4, noseSneer=0.25)
GLARE = dict(browDown_L=1.0, browOuterUp_R=0.9, mouthFrown=0.6, mouthPress=0.4, eyeSquint_L=0.4, eyeWide_R=0.5)


def washing_line(part):
    s, m = market("morning")
    put(m.pumpkin, (40, -60), 0)
    b = bare(s.boat("ghe-open", (5.05, 19.2), -8, ["pumpkin", "potato"], 0.95, None, "VL - 11043", "blue", load=0.55, red=False, seed=4))
    y0 = b.spot("bow")[1]
    w = b.side(y0)
    side = b.world((-w - 0.75, y0 - 0.2, 0), 0.0)
    a = skiff(s, side[:2] + np.array([0.0, 0.6]), np.degrees(b.yaw))
    a.lively = b.lively = 0.4
    crowd(s, m, (0, 1), (0,))
    z = b.floor(0, y0)
    k = a.here(b.world((-w - 0.62, y0 - 0.20, 0), 0.0))
    za = a.floor(k[0], k[1])
    yaw = 78
    here, way = seen(k, yaw, za)
    p = s.person("tam", on=a)
    q = p.stand(at=k[:2], yaw=yaw, floor=za, width=0.13, step=0.08)
    q.lean(1 + 0 * q.t, pitch=0.24)
    nose = q.eyes()[0] + way(0, -0.03, -0.05)
    cloth = nose + way(-0.02, -0.12, 0.24)
    top = b.here(a.world(cloth, 0.0))
    things.shorts(b, top, yaw=-4)
    things.line(b, top + [-1.0, 0.02, 0.03], top + [1.15, 0.35, 0.06], (z, z))
    q.reach("r", nose + way(-0.10, -0.12, -0.24), palm=way(1, -0.3, 0), fingers=way(0.2, -0.6, 1), shape="pinch")
    dreamy = nose + way(-0.35, -1, 0.10)
    q.look(dreamy)
    ask, seen_him = 12.05 - T0, 16.05 - T0
    boss = a.here(b.world(top + [0.62, 0.95, 1.0], 0.0))
    if part == "a":  # a long sniff, then the question to nobody in particular
        q.lean(ramp(q, 0.0, 0.55) * (1 - ramp(q, ask - 0.15, ask + 0.1)), pitch=0.10).lean(ramp(q, ask, ask + 0.3), pitch=-0.10)
        q.look(boss * [1, 1, 0] + [0, 0, nose[2] + 0.25], 13.55 - T0, 9, ease=0.3)
        face(p, q, (SNIFF, None, ask + 0.95, 1.0), ("friendly", ask + 1.1, 9, 1.3), says=["s04-1-tam"], blinks=0)
    else:  # the eyes open slowly, then he looks at us
        back = ramp(q, seen_him + 0.10, seen_him + 0.40)
        q.lean(back, pitch=-0.16, twist=-0.75)
        q.look(a.here(a.world(nose, 0.0) + [-0.45, -1.6, 0.05]), seen_him + 0.32, 9, ease=0.22)
        shock = dict(eyeWide=0.9, browInnerUp=1.0, browOuterUp=0.6, mouthPress=0.5, mouthFrown=0.3)
        face(p, q, (SNIFF, None, seen_him + 0.05, 1.0), (shock, seen_him + 0.25, 99, 1.0), blinks=0)
    ba = s.person("chu-ba", on=b)
    at = (top[0] + 0.62, top[1] + 0.95)
    turn_ = aim(at, top)
    r = ba.stand(at=at, yaw=turn_, floor=z, width=0.14)
    f, g = seen(at, turn_, z)
    for side_, x in (("l", 1), ("r", -1)):
        r.reach(side_, f(x * 0.21, 0.02, 0.92), palm=g(-x, 0, -0.2), fingers=g(-x * 0.2, -1, -0.5), pole=g(x, 0.4, 0), shape="rest")
    r.breathe().look(b.here(a.world(nose, 0.0)))
    if part == "d":
        r.lean(ramp(r, 0.0, 0.25), pitch=0.10)
    face(ba, r, (GLARE,), says=["s04-2-chu-ba"], blinks=0, nods=0.8)
    face_ = a.world(nose, 0.0)
    him = b.world(np.array([*at, z + 1.40]), 0.0)
    if part == "a":
        return s.camera(face_ + [-0.75, -2.1, 0.12], face_ + [0.17, 0.0, 0.16], 47)
    if part == "c":
        far = np.array([-0.42, -1.75, 0.10])  # he leans out from behind the cloth, and the picture goes with him

        def follow(t):
            w = float(smooth(seen_him + 0.05, seen_him + 0.40, t))
            here_ = face_ + np.array([-0.30, 0.02, 0.0]) * w
            return here_ + far, here_ + [-0.02, 0, 0.02], 29

        return s.camera(move=follow)
    near = 1.0 if part == "b" else 0.72
    return s.lamp(him + [-1.0, -2.0, 0.2], him, 0.6).camera(him + [-0.55 * near, -2.3 * near, -0.55 * near], him + [0, 0, 0.02], 34)


def s_4a():
    return washing_line("a")


def s_4b():
    return washing_line("b")


def s_4c():
    return washing_line("c")


def s_4d():
    return washing_line("d")


# ---------------------------------------------------------------- 5: the tyre
def tyre(part):
    s, m = market("morning")
    put(m.pumpkin, (40, -60), 0)
    b = s.boat("ghe-open", (4.4, 18.0), -8, ["orange", "potato"], 0.95, ["orange", "orange", "potato"], "VL - 11043", "pale", load=0.55, red=False, seed=5)  # fmt: skip
    bare(b)
    a = skiff(s, (2.2, 9.9), 78)
    crowd(s, m, (0, 1), (0,))
    x, y, z = b.spot("bow")
    tu = s.person("di-tu", on=b)
    at = (x + 0.30, y - 0.75)
    z = b.floor(*at)
    yaw = aim(at, b.here((1.6, 5, 0)))
    here, way = seen(at, yaw, z)
    q = tu.stand(at=at, yaw=yaw, floor=z, width=0.12)
    q.lean(1 + 0 * q.t, pitch=0.18)
    one, two = wave(q, 1.1), wave(q, 1.1, 1.8)
    q.reach("r", here(-0.10, -0.36, 1.08) + np.outer(one, way(0.02, 0, 0.05)), palm=way(0.5, 0, 1), fingers=way(0.4, -1, 0.1), shape="claw")
    q.reach(
        "l", here(0.14, -0.36, 1.12) + np.outer(two, way(0.02, 0, 0.05)), palm=way(-0.9, 0, 0.3), fingers=way(-0.3, -1, 0), shape="claw"
    )
    tu.hold(s.goods("orange")[0], "r", at=(0, 0.02, 0.035))
    tu.hold(s.goods("orange")[1], "l", at=(0, 0.02, 0.035))
    q.look(here(0.0, -1.3, 1.25))
    if part == "b":
        q.look(b.here((2.0, 9.9, 1.6)), 0.95, 9, ease=0.15)  # one short look at him
    bored = dict(browOuterUp_L=0.8, browDown_R=0.3, mouthFrown=0.4, eyeSquint=0.2)
    face(tu, q, (bored,), says=["s05-2-di-tu"] if part in "ab" else [])
    head = b.world(here(0, 0, 1.4), 0.0)
    p = s.person("tam", on=a)
    at = a.here((2.0, 9.9, 0))[:2]
    at[0] = 0.0
    za = a.floor(*at)
    yaw = aim(at, a.here((2.6, 5.0, 0)))
    here, way = seen(at, yaw, za)
    q = p.stand(at=at, yaw=yaw, floor=za, width=0.14).sway(0.6, 2)
    d = toward(a, (0.80, 0.10, 0.36))  # at the tyre as the camera sees it
    up = (0.02, 1.75) if part == "a" else (-9, -8)
    q.reach("l", here(0.17, 0, 1.35) + d * 0.62, *up, fingers=d, palm=(0, 0, -1), shape="point", ease=0.3)
    lens = a.here((2.0, 5.7, 1.95))
    if part == "a":
        q.look(a.here((2.4, 5.4, 1.9))).look(a.here((4.2, 7.6, 2.4)), 0.7, 9, ease=0.25)
        face(p, q, (dict(mouthSmile=0.6, browInnerUp=0.6, browOuterUp=0.8, eyeWide=0.4),), says=["s05-1-tam"])
    elif part == "c":  # the smile goes out in three steps
        lop, mothballed, mould = (LINES["s05-2-di-tu"]["start"] + k - T0 for k in (1.95, 2.85, 3.40))
        q.look(a.here((4.4, 7.4, 2.5))).look(lens, mould + 0.05, 9, ease=0.2)
        f = [(dict(mouthSmile=0.7, browOuterUp=0.6, eyeWide=0.2), None, lop - 0.1, 1.0)]
        f += [(dict(mouthSmile=0.25, browInnerUp=0.6, eyeBlink=0.1), lop, mothballed + 0.05, 1.0)]
        f += [(dict(mouthFrown=0.5, browInnerUp=0.9, mouthPress=0.3), mothballed + 0.15, mould, 1.0)]
        f += [(dict(mouthFrown=0.9, browInnerUp=1.0, mouthShrugLower=0.6, eyeBlink=0.25, jawOpen=0.05), mould + 0.1, 99, 1.0)]
        face(p, q, *f, blinks=0.3)
    else:
        q.lean(ramp(q, 0.1, 1.0), pitch=0.30)
        q.look(here(0.05, -0.8, 0.5), 0.1, 9, ease=0.5)
        face(p, q, (dict(mouthFrown=0.8, browInnerUp=1.0, eyeBlink=0.4),))
    if part == "b":
        return s.lamp(head + [-0.7, -1.8, -0.35], head, 3.0).camera(head + [-0.75, -2.5, -0.35], head + [0, 0, -0.05], 32)
    if part == "c":
        to = a.world(here(0, 0, 1.52), 0.0)
        return s.lamp(to + [0.6, -2.0, 0.5], to, 0.4).camera(to + [0.10, -1.9, 0.05], to, 27)
    return s.lamp((2.0, 6.0, 1.2), head, 0.9).camera((2.0, 5.7, 1.95), (2.85, 10.8, 1.85), 44)


def s_5a():
    return tyre("a")


def s_5b():
    return tyre("b")


def s_5c():
    return tyre("c")


def s_5d():
    return tyre("d")


# ---------------------------------------------------------------- 6: the frond
ENCHANTED = dict(browInnerUp=0.9, browOuterUp=0.6, eyeWide=0.45, mouthSmile=0.65)


def s_6a():
    s, m, b = st.frond_boat("hazy")
    crowd(s, m, (1,), ())
    top = b.world(things.foot(b) + [-0.75, -0.3, 4.55], 0.0)
    return s.camera(move=lambda t: (top + [1.0 + 0.25 * t, -3.0, -1.7], top + [0.05 * t, 0, 0], 44))


def buyer(s, at=(-1.2, 8.1), look=(0.9, 3.0, 0), hand="l"):
    """Tâm in his small boat beside the big one."""
    a = skiff(s, at, 25)
    p = s.person("tam", on=a)
    spot = np.array([0.0, a.spot("middle")[1] - 0.4])
    z = a.floor(*spot)
    yaw = aim(spot, a.here(look))
    here, way = seen(spot, yaw, z)
    return a, p, p.stand(at=spot, yaw=yaw, floor=z, width=0.14), here, way


def seller(s, b, at=(0.35, -0.1), look=(0.2, 2.0, 0), width=0.17):
    """Anh Bảy on his foredeck."""
    p = s.person("anh-bay", on=b)
    x, y, z = b.spot("bow")
    spot = (x + at[0], y + at[1])
    yaw = aim(spot, b.here(look))
    here, way = seen(spot, yaw, z)
    return p, p.stand(at=spot, yaw=yaw, floor=z, width=width, step=0.05), here, way


def s_6b():
    s, m, b = st.frond_boat("hazy")
    crowd(s, m, (1, 3), (0,))
    a, p, q, here, way = buyer(s)
    q.sway(1.0, 4).lean(ramp(q, 0.0, 0.8), pitch=-0.12)
    deal = 28.68 - T0
    q.reach("l", here(0.05, -0.20, 1.22), palm=way(0, 1, 0), fingers=way(-1, 0, 0.3), shape="flat")
    q.reach("r", here(-0.30, -0.42, 1.30), deal - 0.05, 9, palm=way(1, 0, 0.1), fingers=way(0.1, -1, 0.3), shape="open", ease=0.22)
    q.look(here(-0.5, -2.0, 3.0)).look(here(-1.3, -1.2, 1.9), deal, 9, ease=0.25)
    face(
        p, q, (ENCHANTED, None, deal, 1.0), (dict(mouthSmile=0.8, browOuterUp=0.7, cheekSquint=0.4), deal + 0.1, 9, 1.0), says=["s06-1-tam"]
    )
    to = a.world(here(0, 0, 1.42), 0.0)
    return s.camera(to + [0.75, -2.5, -0.30], to + [-0.10, 0, 0.08], 38)


def cheering(q, here, way, start, claps=0.30):
    """Jumps up, then claps."""
    up = ramp(q, start, start + 0.18) * (1 - ramp(q, start + 0.55, start + 0.8))
    beat = 0.5 + 0.5 * np.cos(2 * np.pi * (q.t - start) / claps)
    for side, k in (("l", 1), ("r", -1)):
        high = here(k * 0.42, -0.12, 1.92)
        clap = here(0, -0.36, 1.20) + np.outer(0.035 + 0.17 * beat, way(k, 0, 0.1))
        goal = high * curve(up) + clap * (1 - curve(up))
        q.reach(side, goal, palm=way(-k, -0.2, 0.1), fingers=way(k * 0.1, -0.5, 1), pole=way(k, 0.1, -0.5), shape="flat")
    u = np.clip((q.t - start) / 0.42, 0, 1)
    q.root += np.outer(0.20 * 4 * u * (1 - u), [0, 0, 1.0])
    return q


def s_6c():
    s, m, b = st.frond_boat("hazy")
    crowd(s, m, (1, 3), ())
    bay, q, here, way = seller(s, b)
    q.look(b.here((-0.6, 5.0, 1.5)))
    cheering(q, here, way, 0.03)
    face(bay, q, ("laughing", None, None, 1.0), says=["s06-2-anh-bay"], nods=0.8)
    to = b.world(here(0, 0, 1.40), 0.0)
    return s.camera(to + [1.75, -2.9, -0.50], to + [0, 0, 0.05], 42)


def s_6d():
    s, m, b = st.frond_boat("hazy")
    crowd(s, m, (1, 3), (0,))
    bay, q, here, way = seller(s, b)
    q.look(b.here((-0.4, 5.0, 1.8)))
    cheering(q, here, way, 0.2, 0.36)
    face(bay, q, ("laughing", None, None, 1.0))
    a, p, r, here, way = buyer(s)
    what = LINES["s06-3-tam"]["start"] - T0
    r.sway(0.6, 4)
    r.reach("l", here(0.05, -0.20, 1.22), None, None, palm=way(0, 1, 0), fingers=way(-1, 0, 0.3), shape="flat")
    boat = a.here(b.world((0.3, 0.0, 1.8), 0.0))
    r.look(a.here(b.world(b.spot("bow") + [0.3, 0, 1.5], 0.0))).look(here(0.0, -2.0, 1.45), what + 0.45, what + 1.5, ease=0.2)
    r.look(boat, what + 1.7, what + 2.9, ease=0.3).look(here(0, -2, 1.5), what + 3.2, 9, ease=0.25)
    oh = dict(eyeWide=0.9, browInnerUp=1.0, browOuterUp=0.7, mouthFrown=0.3)
    face(p, r, (dict(mouthSmile=0.7, browOuterUp=0.5), None, what, 1.0), (oh, what + 0.1, 99, 1.0), says=["s06-3-tam"])
    head = a.world(here(0, 0, 1.45), 0.0)
    far, aim_ = np.array([0.5, 2.6, 1.15]), np.array([-2.40, 9.0, 2.80])
    near = head + [0.55, -2.2, -0.15]

    def move(t):
        w = float(smooth(what + 0.95, what + 1.75, t))  # the camera flies back and shows what he has bought
        return near + (far - near) * w, head + (aim_ - head) * w, 34 + 21 * w

    return s.camera(move=move)


# ---------------------------------------------------------------- 7: the honest heart
def s_7a():
    s, m, b = st.frond_boat("hazy")
    crowd(s, m, (1, 3), ())
    bay, q, here, way = seller(s, b, (0.55, -0.35), width=0.14)
    price, how = (LINES["s07-1-anh-bay"]["start"] + k - T0 for k in (0.0, 1.10))
    q.sway(1.0, 2).lean(ramp(q, how - 0.2, how + 0.2), pitch=0.16)
    q.look(b.here((-0.7, 5.6, 1.6)))
    hip = here(0.20, 0.02, 0.92)
    q.reach("l", hip, palm=way(-1, 0, -0.2), fingers=way(-0.2, -1, -0.5), pole=way(1, 0.4, 0), shape="rest")
    q.reach(
        "r",
        here(-0.18, -0.36, 1.28),
        price - 0.1,
        how - 0.1,
        palm=way(0.5, -0.6, 0.3),
        fingers=way(0.1, -0.2, 1),
        shape="count-two",
        ease=0.25,
    )
    q.reach("r", here(-0.10, -0.46, 1.10), how + 0.15, 9, palm=way(0, 0, 1), fingers=way(0.2, -1, 0), shape="open", ease=0.22)
    face(bay, q, ("happy", None, None, 1.35), says=["s07-1-anh-bay"], nods=0.9)
    to = b.world(here(0, 0, 1.38), 0.0)
    return s.camera(to + [1.05, -2.5, -0.45], to + [0, 0, 0.02], 38)


def heart(part):
    s, m, b = st.frond_boat("hazy")
    crowd(s, m, (1, 3), (0,))
    cam = np.array([-0.05, 5.0, 1.75])
    a, p, q, here, way = buyer(s, (-1.1, 7.2), cam)
    lens = a.here(cam)
    out = way(0, -1, 0.08)
    q.sway(0.8, 5).look(lens)
    chest = here(0.05, -0.195, 1.21)
    shine = dict(browInnerUp=1.0, mouthSmile=0.55, eyeWide=0.45, cheekSquint=0.2)
    if part == "b":
        q.reach("r", here(-0.22, -0.46, 1.34), 0.12, 9, palm=out, fingers=way(0.2, 0, 1), shape=st.CRADLE, ease=0.3)
        q.reach("l", chest, 1.5, 9, palm=way(0, 1, 0), fingers=way(-1, 0, 0.35), shape="flat", ease=0.3)
        p.hold(things.phone(), "r", at=(0.004, 0.080, 0.040))
        poor = dict(browInnerUp=1.0, mouthSmile=0.45, mouthPress=0.2, cheekSquint=0.3)
        face(p, q, (poor,), says=["s07-2-tam"])
    elif part == "c":  # he sings, and the arm opens on the long last word
        line = LINES["s07-3-tam"]["start"] - T0
        long_ = line + 1.95
        k = ramp(q, long_ - 0.45, long_ + 0.35)
        q.reach("l", chest, palm=way(0, 1, 0), fingers=way(-1, 0, 0.35), shape="flat")
        start, end = here(-0.12, -0.32, 1.12), here(-0.62, -0.38, 1.62)
        goal = start * (1 - curve(k)) + end * curve(k) + np.outer(k * wave(q, 0.30), way(0, 0, 0.012))
        q.reach("r", goal, palm=way(0.1, -0.5, 1), fingers=way(-0.7, -0.6, 0.5), shape="open")
        q.lean(np.sin(np.pi * np.clip((q.t - line) / 1.9, 0, 1)), side=0.10).lean(k, pitch=-0.14).lean(k * wave(q, 0.9), side=0.05)
        q.look(here(-0.4, -2.0, 2.3), long_ - 0.3, 9, ease=0.4)
        soul = dict(browInnerUp=1.0, browDown=0.2, eyeBlink=0.55, cheekSquint=0.3)
        face(p, q, (shine, None, line + 0.7, 1.0), (soul, line + 0.8, 99, 1.0), says=["s07-3-tam"], blinks=0, nods=0)
    else:  # frozen, the arm still out
        q.reach("l", chest, palm=way(0, 1, 0), fingers=way(-1, 0, 0.35), shape="flat")
        q.reach("r", here(-0.62, -0.38, 1.55), palm=way(0.1, -0.5, 1), fingers=way(-0.7, -0.6, 0.5), shape="open")
        q.look(a.here((-2.2, 9.0, 2.9)), None).look(lens, 0.28, 9, ease=0.12)
        face(p, q, (dict(browInnerUp=1.0, mouthSmile=0.45, mouthPress=0.6, eyeWide=0.5, mouthStretch=0.3),), blinks=0)
    x, y, z = b.spot("bow")
    bay = s.person("anh-bay", on=b)
    at = (x + 0.75, y - 0.25)
    look = b.here(a.world(here(0, 0, 1.5), 0.0))
    yaw = aim(at, look)
    r = bay.stand(at=at, yaw=yaw, floor=z).breathe().look(look)
    f, g = seen(at, yaw, z)
    for side, k in (("l", 1), ("r", -1)):
        r.reach(side, f(k * 0.20, 0.02, 0.92), palm=g(-k, 0, -0.2), fingers=g(-k * 0.2, -1, -0.5), pole=g(k, 0.4, 0), shape="rest")
    glad, grim = MOOD_7
    if part == "b":
        face(bay, r, (glad, None, 1.0, 1.0), (grim, 1.3, 99, 1.0))
    else:
        face(bay, r, (grim,), blinks=0.1)
    head = a.world(here(0, 0, 1.45), 0.0)
    s.lamp(cam + [0.5, -0.4, 0.9], head, 0.7)
    if part == "c":
        return s.camera(cam + [-0.10, 0.25, -0.12], head + [-0.12, 0, 0.12], 40)
    return s.camera(cam, head + [-0.22, 0, 0.02], 44)


MOOD_7 = (
    dict(mouthSmile=0.7, cheekSquint=0.5, browOuterUp=0.4),
    dict(mouthFrown=0.7, browDown=0.5, eyeBlink=0.30, mouthPress=0.3, noseSneer=0.3),
)


def s_7b():
    return heart("b")


def s_7c():
    return heart("c")


def s_7e():
    return heart("e")


def s_7d():
    s, m, b = st.frond_boat("hazy")
    crowd(s, m, (1, 3), ())
    bay, q, here, way = seller(s, b, (0.55, -0.35), width=0.14)
    q.breathe().look(b.here((-0.7, 5.6, 1.6)))
    for side, k in (("l", 1), ("r", -1)):
        q.reach(side, here(k * 0.20, 0.02, 0.92), palm=way(-k, 0, -0.2), fingers=way(-k * 0.2, -1, -0.5), pole=way(k, 0.4, 0), shape="rest")
    face(bay, q, (MOOD_7[1],), says=["s07-4-anh-bay"], blinks=0.1, nods=0.4)
    to = b.world(here(0, 0, 1.50), 0.0)
    return s.camera(to + [0.75, -1.9, -0.35], to, 32)


# ---------------------------------------------------------------- 9: a customer
def customer(part):
    s, m = market("hazy", keep=("buyer",))
    b = things.undress(m.pineapple)
    back = np.array([0.3, 2.0, 2.4])
    p, q, c, yaw, here, way = st.in_basket(s, b, back, arms="hug" if part != "d" else None)
    things.sign(b, c, yaw, "LẤY GIÙM")
    old = put(m.buyer, (0.0, 6.6), 14)
    x, y, z = b.spot("bow")
    bay = s.person("anh-bay", on=b)
    at = (x - 0.15, y + 0.2)
    ngoai = s.person("ba-ngoai", on=old, **NGOAI)
    r = old.row(ngoai, period=0.62 if part == "d" else 3.2)
    her = old.world((0, 1.92, 1.6), 0.0)
    u = shows(bay, at, aim(at, b.here(back)), period=1.7).look(b.here(her))
    tam = b.world(c + [0, 0, 0.75], 0.0)
    sour = dict(mouthFrown=0.7, browDown=0.5, mouthPress=0.4, eyeSquint=0.3, noseSneer=0.2)
    if part == "a":
        glide(old, lambda t: -0.55 + 0.55 * (1 - (1 - min(t / 1.2, 1.0)) ** 2))
        r.look(old.here(b.world((0.6, -3.5, 1.6), 0.0)))
        face(ngoai, r, ("friendly", None, None, 1.0), says=["s09-1-ba-ngoai"])
    elif part == "c":  # looks up at him, thinks, and has made up her mind
        no = LINES["s09-3-ba-ngoai"]["start"] - T0
        r.look(old.here(tam), None, None).look(old.here((0.4, 2.0, 1.6)), no + 0.05, 9, ease=0.25)
        face(
            ngoai,
            r,
            (dict(browOuterUp_L=0.9, browDown_R=0.5, mouthPress=0.4), None, no - 0.1, 1.0),
            (sour, no, 99, 1.0),
            says=["s09-3-ba-ngoai"],
        )
    elif part == "d":
        glide(old, lambda t: 2.3 * t)
        r.look(old.here((0.9, 0.0, 1.3)))
        face(ngoai, r, (sour,))
    else:
        face(ngoai, r, ("neutral",))
    if part == "b":
        now = LINES["s09-2-anh-bay"]["start"] + 0.75 - T0
        q.look(b.here(her)).look(b.here((0.8, 5.0, 2.2)), now + 0.55, 9, ease=0.2)
        grin = dict(mouthSmile=1.0, mouthStretch=0.4, mouthUpperUp=0.5, browInnerUp=0.9, cheekSquint=0.5, jawOpen=0.06)
        face(p, q, (dict(browInnerUp=0.7, eyeWide=0.3), None, now, 1.0), (grin, now + 0.15, 99, 1.0), floor=c[2] + 0.02)
        u.reach("l", b.here(tam) * [0.35, 0.35, 0.35] + (np.array([*at, z + 1.35])) * 0.65, now - 0.1, 9, shape="open", ease=0.2)
        face(bay, u, ("happy", None, None, 1.3), says=["s09-2-anh-bay"], nods=0.8)
    else:
        if part == "d":
            k = wave(q, 0.45)
            q.reach(
                "r",
                here(-0.42, -0.62, 1.12) + np.outer(k, way(0.12, 0, 0.03)),
                palm=way(0.3, -0.4, -1),
                fingers=way(-0.1, -1, 0.35),
                shape="open",
            )
            q.reach("l", here(0.16, -0.33, 0.47), palm=way(0, 0.3, -1), fingers=way(-0.4, -1, 0), shape="rest")
            q.look(b.here((0.5, 5.0, 1.5)))
            face(p, q, (dict(jawOpen=0.6, browInnerUp=1.0, mouthStretch=0.4, eyeWide=0.5),), floor=c[2] + 0.02, blinks=0)
        else:
            q.look(b.here(her))
            face(p, q, (dict(mouthSmile=0.8, browInnerUp=0.9),), floor=c[2] + 0.02)
        face(bay, u, ("happy",))
    crowd(s, m, (1, 3), (0,))
    if part in "ac":
        k = 1.0 if part == "a" else 0.62
        return s.lamp(her + [0.8, -2.5, 0.4], her, 0.5).camera(her + [0.75 * k, -3.3 * k, 0.10], her + [-0.1 * k, 0, -0.22 * k], 38)
    if part == "b":
        return s.camera((0.2, 5.2, 1.55), b.world(c * [0.45, 1, 1] + [-0.05, 0, 0.12], 0.0), 40)
    return s.camera((0.9, 2.2, 1.75), (-1.45, 8.4, 1.95), 46)


def s_9a():
    return customer("a")


def s_9b():
    return customer("b")


def s_9c():
    return customer("c")


def s_9d():
    return customer("d")


def make(name):
    """The scene of one shot."""
    global T0
    a, b = SHOTS[name]
    T0 = a
    st.SECONDS, st.FPS = b - a, FPS
    return globals()[f"s_{name}"]()
