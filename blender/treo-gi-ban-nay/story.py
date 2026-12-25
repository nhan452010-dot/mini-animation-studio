"""Clip "Treo gì bán nấy": the ten shots of the approved script as scenes of the REALISTIC style.

    cd styles/realistic/blender
    REALISTIC_SHOT=1 python render.py ../../../blender/treo-gi-ban-nay/story.py --still 1 --scale .375 --spp 16 --out look.png

Shots: 1 to 10; 8a, 8b, 8c are the three price cuts of shot 8."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import things
from realkit import Scene
from realkit.delta.market import WIND, floating_market, passes, shows, sorts
from realkit.geo import rot
from realkit.people import acting

SHOT = os.environ.get("REALISTIC_SHOT", "1")
NOW = 1.0  # the second that the storyboard shows
R = things.R
CRADLE = ((-10, 20, 30), (0, 3, 5), (0, 3, 5), (1, 5, 6), (4, 10, 12), 0.2)  # fingers behind a phone, the thumb on its edge
PHONE = (0.0035, 0.080, 0.041)  # where it lies in that hand


# ---------------------------------------------------------------- helpers
def aim(a, b):
    """Yaw in degrees of somebody at a who faces b."""
    d = np.asarray(b, float)[:2] - np.asarray(a, float)[:2]
    return float(np.degrees(np.arctan2(d[0], -d[1])))


def seen(at, yaw, z=0.0):
    """Places and directions as somebody at `at` sees them (left, behind, up) -> in the frame of the boat."""
    Q = rot((0, 0, 1), np.radians(yaw))
    base = np.array([at[0], at[1], z])
    return lambda *p: Q @ np.array(p, float) + base, lambda *d: Q @ np.array(d, float)


def toward(b, d):
    """Direction of the world as a unit vector in the frame of the boat."""
    d = np.array(d, float) @ rot((0, 0, 1), b.yaw)
    return d / np.linalg.norm(d)


def put(b, at, yaw, speed=0.0):
    """Move a boat of the market."""
    b.at, b.yaw, b.speed = np.asarray(at, float), np.radians(yaw), speed
    b.course = np.array([np.sin(b.yaw), -np.cos(b.yaw)])
    return b.drift(0.0)


SECONDS, FPS = 2, 30  # of the scenes; clip.py sets them for each shot


def market(sky="hazy", keep=()):
    """The market without the small boats that would be in the way: those not in `keep` go behind the camera."""
    s = Scene(sky=sky, seconds=SECONDS, fps=FPS, wind=WIND, size=(1080, 1920), blur=False)
    m = floating_market(s)
    for i, name in enumerate(("noodles", "buyer", "rower", "canoe")):
        if name not in keep:
            put(getattr(m, name), (30.0 * (-1) ** i, -60.0 - 12 * i), 0)
    return s, m


def skiff(s, at, yaw, speed=0.0, seed=24):
    """The boat that Út rows for Tâm: empty, so that there is room to stand."""
    return s.boat("sampan", at, yaw, load=0.3, speed=speed, seed=seed)


def bare(b):
    """Without the anchor rope, which would cross the picture in front of the bow."""
    for o in [o for o in b.objects if o.name.endswith("_anchor")]:
        o.hide_render = True
        o.location.z = -50
    return b


def play(p, m, mood, amount=1.0, floor=None, eye=None, blinks=0.0, **more):
    """Perform m with a face. mood: name or weights; more: weights on top. eye: point to look at, in the frame of the boat."""
    if eye is not None:
        m.look(eye)
    f = acting.Face(m.t, seed=len(p.name), blinks=blinks).look(m.gaze).feel(mood, amount=amount)
    if more:
        f.feel(more)
    p.act(m, f, floor=floor)
    return p


def crowd(s, m, traders=(0, 1, 2, 3), rowers=(0,)):
    """People in the boats behind, small in the picture."""
    names = ("chu-ba", "di-tu", "anh-bay", "di-bay", "chi-hai", "ut", "anh-tam")
    make = (shows, sorts, passes, sorts, shows, shows, passes)
    for j in traders:
        b = m.rows[j]
        x, y, _ = b.spot("bow")
        way = (-1) ** j
        p = s.person(names[j * 3 % 7], on=b, detail=0)
        play(p, make[j](p, (-0.15 * way, y), 29 * way), "friendly", 0.7)
    for j in rowers:
        p = s.person(("di-bay", "ut", "chi-hai")[j], on=m.rowers[j], detail=0)
        play(p, m.rowers[j].row(p), "friendly", 0.7)


def in_basket(s, b, eye, side=1, arms="hug"):
    """Tâm on the bottom of the big basket, knees up, facing the point `eye` of the world."""
    c = things.hang_basket(b, side)
    yaw = aim(c, b.here(eye))
    p = s.person("tam", on=b)
    here, way = seen(c, yaw, c[2])
    at = here(0, 0.14, 0)[:2]
    q = p.sit(at=at, yaw=yaw, floor=c[2] + 0.02, seat=0.05, forward=0.36, spread=0.10, lean=0.32, hands=None)
    if arms == "hug":
        q.reach("l", here(-0.11, -0.37, 0.41), palm=way(-0.2, 1, 0), fingers=way(-1, 0.25, -0.1), pole=way(1, -0.1, -0.35), shape="rest")
        q.reach("r", here(0.10, -0.42, 0.35), palm=way(0.2, 1, 0), fingers=way(1, 0.25, -0.1), pole=way(-1, -0.1, -0.35), shape="grip")
    return p, q.breathe(), c, yaw, here, way


# ---------------------------------------------------------------- the shots
def shot1(tag="120 TRIỆU", mood=None, sky="hazy", near=0.0, arms="hug", tilt=0.0):
    """On sale: Tâm in the basket on the pole."""
    s, m = market(sky)
    b = m.pineapple
    things.undress(b)
    cam = np.array([-0.9, 5.4 + near, 2.75])
    p, q, c, yaw, here, way = in_basket(s, b, cam, arms=arms)
    things.sign(b, c, yaw, tag)
    crowd(s, m, (1, 3), (0,))
    face = mood or dict(eyeSquint=0.30, mouthPress=0.35, browInnerUp=0.10, mouthFrown=0.12, eyeBlink=0.22)
    play(p, q, face, floor=c[2] + 0.02, eye=b.here(cam))
    to = b.world(c + [0, 0, 0.52 + tilt], 0.0)
    return s, m, b, p, cam, to


def scene_1():
    s, m, b, p, cam, to = shot1()
    return s.lamp((1.5, 2.0, 4.5), to, 0.5).camera(cam, to, 40)


def scene_2():
    """Ten minutes earlier: arms wide at the bow, Út rows."""
    s, m = market("hazy", keep=("rower", "canoe"))
    b = put(m.rower, (0.1, 9.2), 12, 0.5)
    crowd(s, m, (0, 1, 2), (0,))
    ut = s.person("ut", on=b)
    play(ut, b.row(ut), "friendly", eye=b.here((0.0, 0, 1.8)))
    p = s.person("tam", on=b)
    x, y, z = b.spot("bow")
    q = p.stand(at=(0.02, y), yaw=0, floor=z, width=0.14, step=0.08)
    q.lean(1 + 0 * q.t, pitch=-0.20)
    here, way = seen((0.02, y), 0, z)
    for side, k in (("l", 1), ("r", -1)):
        q.reach(side, here(k * 0.78, 0.02, 1.62), palm=way(0, -0.7, 0.7), fingers=way(k, 0, 0.3), pole=way(0, 0.4, -1), shape="open")
    play(p, q, dict(eyeBlink=1.0, mouthSmile=0.75, cheekSquint=0.5, browInnerUp=0.55, browOuterUp=0.3), eye=here(0, -3, 2.7))
    return s.camera((1.9, 3.2, 1.75), (0.0, 9.0, 1.65), 46)


def scene_3():
    """The rule of the market, told by Út while she rows."""
    s, m = market()
    b = skiff(s, (0.45, 7.3), 28, 0.3)
    b.pole(["pineapple", "pumpkin"], at=b.spot("bow") + [0.0, 0.1, 0], height=2.35, lean=(0.10, -0.02))
    b.heap("pineapple", -1.35, -0.55, 0.14, 5)
    crowd(s, m, (0, 1), (0,))
    ut = s.person("ut", on=b)
    q = b.row(ut)
    seat = np.array([0.0, 0.42])
    z = b.floor(*seat)
    b.prop("stool", seat, variant=0)
    p = s.person("tam", on=b)
    yaw = -22
    r = p.sit(at=seat, yaw=yaw, floor=z, seat=0.27, forward=0.34, spread=0.15, lean=0.10)
    here, way = seen(seat, yaw, z)
    r.reach("r", here(-0.27, -0.32, 0.95), palm=way(1, 0.2, 0), fingers=way(0.2, -1, 0.1), shape="thumb-up")
    play(ut, q, dict(jawOpen=0.25, mouthSmile=0.4, browOuterUp=0.5, browInnerUp=0.3), eye=b.here((0.0, 4.5, 1.9)))
    play(p, r, "sly", 1.7, eye=b.here((0.6, 1.0, 1.7)))
    return s.lamp((-1.0, 3.0, 1.0), (0, 8.6, 1.7), 0.9).camera((-0.55, 2.5, 1.75), (0.35, 7.7, 1.45), 47)


def scene_4():
    """Sniffing at chú Ba's shorts on the line."""
    s, m = market("morning")
    put(m.pumpkin, (40, -60), 0)
    b = bare(s.boat("ghe-open", (5.05, 19.2), -8, ["pumpkin", "potato"], 0.95, None, "VL - 11043", "blue", load=0.55, red=False, seed=4))
    y0 = b.spot("bow")[1]
    w = b.side(y0)
    side = b.world((-w - 0.75, y0 - 0.2, 0), 0.0)
    a = skiff(s, side[:2] + np.array([0.0, 0.6]), np.degrees(b.yaw))
    crowd(s, m, (0, 1), (0,))
    z = b.floor(0, y0)
    p = s.person("tam", on=a)
    foot = a.here(b.world((-w - 0.62, y0 - 0.20, 0), 0.0))
    za = a.floor(foot[0], foot[1])
    k = np.array([foot[0], foot[1], za])
    yaw = 78
    here, way = seen(k, yaw, za)
    q = p.stand(at=k[:2], yaw=yaw, floor=za, width=0.13, step=0.08)
    q.lean(1 + 0 * q.t, pitch=0.24)
    nose = q.eyes()[0] + way(0, -0.03, -0.05)
    cloth = nose + way(-0.02, -0.12, 0.24)  # middle of the waistband: his nose is in the left leg
    top = b.here(a.world(cloth, 0.0))
    things.shorts(b, top, yaw=-4)
    things.line(b, top + [-1.0, 0.02, 0.03], top + [1.15, 0.35, 0.06], (z, z))
    q.reach("r", nose + way(-0.10, -0.12, -0.24), palm=way(1, -0.3, 0), fingers=way(0.2, -0.6, 1), shape="pinch")
    play(
        p,
        q,
        dict(eyeBlink=1.0, mouthSmile=0.65, browInnerUp=0.8, browOuterUp=0.5, cheekSquint=0.4, noseSneer=0.2),
        eye=nose + way(-0.35, -1, 0.10),
    )
    ba = s.person("chu-ba", on=b)
    at = (top[0] + 0.62, top[1] + 0.95)
    turn_ = aim(at, top)
    r = ba.stand(at=at, yaw=turn_, floor=z, width=0.14)
    f, g = seen(at, turn_, z)
    for side_, x in (("l", 1), ("r", -1)):
        r.reach(side_, f(x * 0.21, 0.02, 0.92), palm=g(-x, 0, -0.2), fingers=g(-x * 0.2, -1, -0.5), pole=g(x, 0.4, 0), shape="rest")
    angry = dict(browDown_L=1.0, browOuterUp_R=0.9, mouthFrown=0.6, mouthPress=0.4, eyeSquint_L=0.4, eyeWide_R=0.5)
    play(ba, r, angry, eye=b.here(a.world(nose, 0.0)))
    face = a.world(nose, 0.0)
    return s.camera(face + [-0.75, -2.1, 0.12], face + [0.17, 0.0, 0.16], 47)


def scene_5():
    """What about this tyre?"""
    s, m = market("morning")
    put(m.pumpkin, (40, -60), 0)
    b = s.boat(
        "ghe-open",
        (4.4, 18.0),
        -8,
        ["orange", "potato"],
        0.95,
        ["orange", "orange", "potato"],
        "VL - 11043",
        "pale",
        load=0.55,
        red=False,
        seed=5,
    )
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
    q.reach("r", here(-0.10, -0.36, 1.08), palm=way(0.5, 0, 1), fingers=way(0.4, -1, 0.1), shape="claw")
    q.reach("l", here(0.14, -0.36, 1.12), palm=way(-0.9, 0, 0.3), fingers=way(-0.3, -1, 0), shape="claw")
    tu.hold(s.goods("orange")[0], "r", at=(0, 0.02, 0.035))
    tu.hold(s.goods("orange")[1], "l", at=(0, 0.02, 0.035))
    bored = dict(browOuterUp_L=0.8, browDown_R=0.3, mouthFrown=0.4, eyeSquint=0.2)
    play(tu, q, bored, eye=here(0.0, -1.3, 1.25))
    head = b.world(here(0, 0, 1.4), 0.0)
    p = s.person("tam", on=a)
    at = a.here((2.0, 9.9, 0))[:2]
    at[0] = 0.0
    za = a.floor(*at)
    yaw = aim(at, a.here((2.6, 5.0, 0)))
    here, way = seen(at, yaw, za)
    q = p.stand(at=at, yaw=yaw, floor=za, width=0.14)
    d = toward(a, (0.80, 0.10, 0.36))  # at the tyre as the camera sees it
    q.reach("l", here(0.17, 0, 1.35) + d * 0.62, fingers=d, palm=(0, 0, -1), shape="point")
    play(p, q, dict(jawOpen=0.3, mouthSmile=0.6, browInnerUp=0.6, browOuterUp=0.8, eyeWide=0.4), eye=a.here((2.5, 5.0, 1.9)))
    s.lamp((2.0, 6.0, 1.2), head, 0.9)
    return s.camera((2.0, 5.7, 1.95), (2.85, 10.8, 1.85), 44)


def frond_boat(sky):
    s, m = market(sky)
    b = m.pineapple
    things.undress(b)
    things.frond_pole(b)
    return s, m, b


def scene_6():
    """Sold: a whole boat."""
    s, m, b = frond_boat("hazy")
    a = skiff(s, (-1.2, 8.1), 25)
    crowd(s, m, (1, 3), (0,))
    x, y, z = b.spot("bow")
    bay = s.person("anh-bay", on=b)
    at = (x + 0.35, y - 0.1)
    yaw = aim(at, b.here((0.2, 2.0, 0)))
    q = bay.stand(at=at, yaw=yaw, floor=z, width=0.17, step=0.06)
    here, way = seen(at, yaw, z)
    for side, k in (("l", 1), ("r", -1)):
        q.reach(side, here(k * 0.42, -0.12, 1.92), palm=way(0, -1, 0.1), fingers=way(k * 0.25, 0, 1), pole=way(k, 0, 0), shape="open")
    play(bay, q, "laughing", 1.15, eye=b.here((-0.4, 5.0, 1.8)), eyeWide=0.2)
    p = s.person("tam", on=a)
    at = np.array([0.0, a.spot("middle")[1] - 0.4])
    za = a.floor(*at)
    yaw = aim(at, a.here((0.9, 3.0, 0)))
    here, way = seen(at, yaw, za)
    r = p.stand(at=at, yaw=yaw, floor=za, width=0.14)
    d = toward(a, (-0.55, 0.0, 0.85))  # at the frond as the camera sees it
    r.reach("r", here(-0.18, 0, 1.38) + d * 0.60, fingers=d, palm=way(0.4, 0, -1), shape="point")
    r.reach("l", here(0.05, -0.17, 1.22), palm=way(0, 1, 0), fingers=way(-1, 0, 0.3), shape="flat")
    play(p, r, dict(browInnerUp=0.9, browOuterUp=0.6, eyeWide=0.5, jawOpen=0.20, mouthSmile=0.65), eye=here(-0.5, -2.0, 3.0))
    return s.camera((0.5, 2.6, 1.15), (-2.40, 9.0, 2.80), 55)


def scene_7():
    """47.000đ and an honest heart."""
    s, m, b = frond_boat("hazy")
    a = skiff(s, (-1.1, 7.2), 25)
    crowd(s, m, (1, 3), (0,))
    x, y, z = b.spot("bow")
    cam = np.array([-0.05, 5.0, 1.75])
    p = s.person("tam", on=a)
    at = np.array([0.0, a.spot("middle")[1] - 0.4])
    za = a.floor(*at)
    yaw = aim(at, a.here(cam))
    here, way = seen(at, yaw, za)
    q = p.stand(at=at, yaw=yaw, floor=za, width=0.13)
    out = way(0, -1, 0.08)
    hold = here(-0.22, -0.46, 1.34)
    q.reach("r", hold, palm=out, fingers=way(0.2, 0, 1), shape=CRADLE)
    q.reach("l", here(0.05, -0.15, 1.20), palm=way(0, 1, 0), fingers=way(-1, 0, 0.35), shape="flat")
    p.hold(things.phone(), "r", at=PHONE)
    shine = dict(browInnerUp=1.0, mouthSmile=0.55, mouthPress=0.3, eyeWide=0.45, cheekSquint=0.2)
    play(p, q, shine, eye=a.here(cam))
    bay = s.person("anh-bay", on=b)
    at2 = (x + 0.75, y - 0.25)
    look = b.here(a.world(here(0, 0, 1.5), 0.0))
    yaw2 = aim(at2, look)
    r = bay.stand(at=at2, yaw=yaw2, floor=z)
    f, g = seen(at2, yaw2, z)
    for side, k in (("l", 1), ("r", -1)):
        r.reach(side, f(k * 0.20, 0.02, 0.92), palm=g(-k, 0, -0.2), fingers=g(-k * 0.2, -1, -0.5), pole=g(k, 0.4, 0), shape="rest")
    play(bay, r, dict(mouthFrown=0.7, browDown=0.5, eyeBlink=0.30, mouthPress=0.3, noseSneer=0.3), eye=look)
    face = a.world(here(0, 0, 1.45), 0.0)
    s.lamp(cam + [0.5, -0.4, 0.9], face, 0.7)
    return s.camera(cam, face + [-0.22, 0, 0.02], 44)


def scene_8(tag="120 TRIỆU", step=0):
    """Three jump cuts: the price falls."""
    mood = (
        dict(mouthSmile=0.45, browOuterUp=0.5, eyeWide=0.2),
        dict(mouthFrown=0.35, browInnerUp=0.7, mouthPress=0.4, eyeSquint=0.2),
        dict(mouthFrown=0.8, browInnerUp=1.0, eyeBlink=0.35, mouthShrugLower=0.5, jawOpen=0.05),
    )[step]
    s, m, b, p, cam, to = shot1(tag, mood, "hazy", 0.9 + 0.35 * step, tilt=-0.02)
    return s.camera(cam + [0.25 * step, 0, -0.15 * step], to, 42 - 3 * step)


def scene_9():
    """Grandmother would rather have no pumpkin."""
    s, m = market("hazy", keep=("buyer",))
    b = m.pineapple
    things.undress(b)
    a = put(m.buyer, (0.0, 6.6), 14, 0.7)
    back = np.array([0.3, 2.0, 2.4])
    p, q, c, yaw, here, way = in_basket(s, b, back, arms=None)
    things.sign(b, c, yaw, "LẤY GIÙM")
    q.reach("r", here(-0.42, -0.62, 1.12), palm=way(0.3, -0.4, -1), fingers=way(-0.1, -1, 0.35), shape="open")
    q.reach("l", here(0.16, -0.33, 0.47), palm=way(0, 0.3, -1), fingers=way(-0.4, -1, 0), shape="rest")
    play(p, q, dict(jawOpen=0.5, browInnerUp=1.0, mouthStretch=0.4, eyeWide=0.5), floor=c[2] + 0.02, eye=b.here((0.5, 5.5, 1.5)))
    x, y, z = b.spot("bow")
    bay = s.person("anh-bay", on=b)
    at = (x - 0.15, y + 0.2)
    play(bay, shows(bay, at, aim(at, b.here(back))), "happy", eye=b.here((0.4, 5.5, 1.5)))
    ngoai = s.person("ba-ngoai", on=a)
    r = a.row(ngoai)
    play(ngoai, r, dict(mouthFrown=0.8, browDown=0.6, mouthPress=0.5, eyeSquint=0.3, noseSneer=0.3), eye=a.here((0.9, 0.0, 1.3)))
    crowd(s, m, (1, 3), (0,))
    return s.camera((0.9, 2.2, 1.75), (-1.45, 8.4, 1.95), 46)


def scene_10():
    """I am fine."""
    mood = dict(browInnerUp=1.0, mouthSmile=0.42, mouthPress=0.35, mouthShrugLower=0.45, eyeSquint=0.15, eyeWide=0.25, mouthFrown=0.2)
    s, m, b, p, cam, to = shot1("120 TRIỆU", mood, near=1.6, tilt=0.12)
    return s.lamp((1.5, 2.0, 4.5), to, 0.6).camera(cam, to + [0, 0, 0.12], 29)


def scene():
    if SHOT[0] == "8":
        k = "abc".index(SHOT[1:] or "a")
        return scene_8(("120 TRIỆU", "99K", "LẤY GIÙM")[k], k)
    return globals()[f"scene_{SHOT}"]()
