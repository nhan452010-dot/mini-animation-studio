"""Clip "Nồi cơm của ngoại": the shots of the approved storyboard, in motion. Second 0 is the cut into the shot.

RACE_SHOT=5 realistic render.py board.py --preset look --still 1 --out look.png       # run from a copy of styles/realistic/blender
RACE_SHOT=5 realistic render.py board.py --preset draft --clip 5.mp4 --jobs 2

RACE_VOICES: folder with the lines that voices.py cut, for the lips. RACE_MARKS: folder for SHOT.json, where the drawn effects find the places
that move: name -> [x, y, metres away] of every picture, in a frame of 540 x 960."""

import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "treo-gi-ban-nay")]
import numpy as np
import race
import take
import timing
import story as first  # the first clip: its market
import things
import engine
import wash
from scipy.interpolate import PchipInterpolator
from words import said
from realkit import bl, shots
from realkit.geo import rot, smooth, tube, xform
from realkit.people import acting, cast, moves
from realkit.people.motion import turn

SHOT = os.environ.get("RACE_SHOT", "1a")
PARTS = {"9": ("9", 0.0, 1.7), "9b": ("9", 3.2, 4.8), "10": ("10", 0.0, 2.4), "10b": ("10", 2.4, 4.8)}  # shots of two scenes: seconds of the shot
_of, FROM, TILL = PARTS.get(SHOT, (SHOT, 0.0, timing.length(SHOT)))
SECONDS = TILL - FROM + 1 / 15
NOW = {"6b": 1.0, "7a": 1.7, "8": 3.5}.get(SHOT, 1.0)  # the second that the storyboard shows
V = 12.0  # metres a second: 43 km/h
RED, YELLOW, BLUE, WHITE = (0.70, 0.03, 0.02), (0.80, 0.45, 0.02), (0.02, 0.12, 0.55), (0.75, 0.75, 0.72)
EYE = np.array([0.0, -1.62, 0.90])
says = lambda who: said(_of, who, FROM)


def canal(track, **options):
    return race.canal(track, **{"seconds": SECONDS, **options})


def ours(s, v=V, y0=0.0, tam=True, spray=True, slow=1.0, **how):
    """Grandmother's canoe with its two pumpkins; Tam on the front seat."""
    b = s.boat("bare-canoe", (0, 0), 180, finish="green", seed=4)
    race.follow(b, s.track, y0, v, **{"planing": min(1.0, v / 9), "bounce": min(1.0, v / 9), **how})
    b.big = engine.fit(b)
    b.loose = b.heap("pumpkin", -3.25, -2.75, 0.02, 3)
    p = race.passenger(s, b) if tam else None
    if spray:
        race.Spray(s, b, v / slow, n=int(4200 * min(1.0, v / slow / 12)), slow=slow)
    return b, p


def rival(s, me, finish, ahead, side, v=V * 0.55, seed=9):
    """A racing canoe whose driver is `ahead` metres in front of Tam at second NOW, or at any second if it is a function."""
    b = s.boat("canoe", (0, 0), 180, finish=finish, seed=seed)
    y = V * NOW if me is None else me.pose(NOW)[1, 3]
    fore = 1.6 + b.hull.engine[0] * -1 - 0.35
    if callable(ahead):
        race.follow(b, s.track, 0.0, v, side=side, way=lambda t: y + V * (t - NOW) + fore + float(ahead(t)))
    else:
        race.follow(b, s.track, y + fore + ahead - v * NOW, v, side=side)
    race.Spray(s, b, max(v, 3), n=int(80 * v), seed=seed)
    return b


def eyes(me):
    """Where Tam's eyes are at second NOW."""
    return me.world(EYE, NOW)


def seen_from(b, point, t=NOW):
    """A point of the world in the frame of b as it lies at second t."""
    M = b.pose(t)
    return (np.asarray(point, float) - M[:3, 3]) @ M[:3, :3]


def towards(b, me, spot):
    """For somebody on b who keeps looking at a spot on boat me: function of the seconds -> places in the frame of b."""
    return lambda T: np.array([seen_from(b, me.world(spot, t), t) for t in T])


def throw(p0, t0, p1, t1):
    """Path of a thing that flies from p0 at second t0 through p1 at t1; before t0 it rests."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    g, d = np.array([0, 0, -9.81]), t1 - t0
    v = (p1 - p0) / d - g * d / 2
    return lambda t: p0 + v * max(t - t0, 0) + g / 2 * max(t - t0, 0) ** 2


# ---------------------------------------------------------------- the shots
def scene_1a():
    """In the middle of the race."""
    s = canal(race.Track())
    race.green(s, -6, 150)
    race.weeds(s, (9, -1.9, 7), (15, 2.1, 9), (24, -2.3, 10), (33, 2.2, 8), (41, -2.0, 9), (52, 2.4, 10))
    me, tam = ours(s)
    return race.through_eyes(s, me, tam)


def scene_1b():
    """He turns round: grandmother enjoys the ride and nods to the music."""
    s = canal(race.Track(start=22.0))
    s.sky = dict(s.sky, az=20, el=50)
    race.green(s, -90, 30, homes=((-14, 1), (-30, -1), (-50, 1), (-70, -1)))
    race.weeds(s, (2, -2.4, 9), (-8, 2.3, 9))
    me, _ = ours(s, tam=False, spray=False)
    wash.Wash(s, me, V, near=(-34, 26))
    beat = np.arange(0.2, 3.0, 0.4)
    race.grandmother(
        s, me, "friendly", 1.0, look=(0.6, -6.0, 1.6), grip=me.big(engine.GRIP), act=lambda q: q.nod(beat, 0.9, length=0.30), mouthLeft=0.25, cheekPuff=0.25
    )
    s.lamp(me.world((0.9, -0.6, 2.2), NOW), me.world((0, 2.8, 0.9), NOW), 1.0)
    s.marks = dict(face=lambda t: me.world((0.04, 2.45, 1.05), t))
    return race.through_eyes(s, me, vfov=43, eye=(0.10, -1.0, 1.02), shake=0.6, aim=lambda t: me.world((0.10, 3.0, 0.86), t))


def scene_4():
    """The start: racers left and right, the crowd, the banner; then she opens the throttle."""
    t = race.Track(half=8.5, bend=1.2, wave=160.0)
    s = canal(t)
    v = 3.0
    race.green(s, -6, 150, homes=((44, -1), (62, 1), (90, -1)), clear=((1, 26, 1), (1, 26, -1)))
    place = race.jetty(s, 1, 6, 22, off=-2.2)
    race.crowd(s, place, 1, 0.75, ("chi-hai", "anh-tam", "ut", "di-bay", "nam", "lan"), (0, 8, 1.2))
    me, tam = ours(s, v, spray=False, way=lambda u: v * u + 4.5 * max(u - 4.15, 0) ** 2)
    race.gate(s, 21.5, "XUẤT PHÁT", z=4.2, half=6.4, h=1.5)
    for who, finish, colour, ahead, side in (("anh-bay", "racered", RED, 0.55, 1.75), ("nam", "raceyellow", YELLOW, 6.0, 3.9)):
        b = rival(s, me, finish, ahead, side, v, seed=9 if side > 0 else 12)
        if who == "anh-bay":
            tams, hers = towards(b, me, EYE), towards(b, me, (0.0, 2.6, 1.1))
            here, way = moves.seen((0.02, -b.hull.engine[0] - 0.35), 42, b.floor(0.02, -b.hull.engine[0] - 0.35))
            asks = dict(palm=way(0.2, -0.3, 1), fingers=way(-0.6, -0.8, 0.1), shape="open", ease=0.25)
            act = lambda q: (
                q.look(hers(q.t), 1.9, 9, body=0.45).lean(q.span(0.35, 1.6, 0.25), pitch=0.10, side=0.05).nod([2.6, 3.2], 0.8).reach("r", here(-0.40, -0.36, 0.62), 0.45, 1.75, **asks)
            )
            puzzled = dict(browInnerUp=0.9, browOuterUp_L=0.9, browDown_R=0.4, eyeWide=0.5, jawOpen=0.16, mouthFrown=0.3)
            race.racer(
                s, b, who, colour, {}, tams, turn=0.35, yaw=42, says=says("Bảy"), act=act, wind=None, steer=False,
                moods=(("glaring", None, 0.30, 1.0), ("surprised", 0.35, 1.9, 0.6), (puzzled, 2.0, None, 1.0)),
            )  # fmt: skip
            s.marks = dict(face=lambda u, b=b: b.world((0.0, -b.hull.engine[0] - 0.4, 1.15), u))
        else:
            race.racer(s, b, who, colour, "angry", (0.4, -9, 0.7), wind=None)
    b = rival(s, me, "raceblue", 7.0, -2.3, v, seed=15)
    race.racer(s, b, "anh-tam", BLUE, "angry", (0, -9, 0.7), detail=0, wind=None)
    s.lamp(eyes(me) + [0.1, 1.3, 1.0], eyes(me) + [1.75, 0.55, 0], 1.6)

    def aim(u):  # from anh Bay to the start line
        e, w = me.world(EYE, u), float(smooth(3.45, 3.95, u))
        a, b = me.world((-1.9, -2.75, 0.74), u) - e, me.world((0.0, -14.0, 1.7), u) - e
        return e + (1 - w) * a / np.linalg.norm(a) + w * b / np.linalg.norm(b)

    return race.through_eyes(s, me, tam, vfov=84, aim=aim)


def scene_5():
    """Past anh Bay: she stays beside him to ask after his mother, then leaves him behind."""
    s = canal(race.Track(half=4.8))
    race.green(s, -6, 150, homes=((33, -1), (47, 1), (66, -1), (84, 1)), clear=((9, 19, 1),))
    race.weeds(s, (9, -2.1, 7), (24, -2.6, 10), (33, 2.2, 8), (41, -2.0, 9), (52, 2.4, 10))
    me, tam = ours(s)
    ahead = PchipInterpolator([-1, 0, 0.5, 1.0, 3.5, 3.9, 5.2], [11.0, 4.8, 1.05, 0.65, 0.20, -0.7, -9.5])
    b = rival(s, me, "racered", ahead, 1.6, V * 0.95)
    hers = towards(b, me, (0.0, 2.6, 1.1))
    act = lambda q: q.look(hers(q.t), 0.9, 2.3, body=0.45).lean(q.span(3.7, 9, 0.3), pitch=0.10).nod(1.9, 1.0)
    lost = dict(jawOpen=0.5, browInnerUp=0.9, browOuterUp=0.9, eyeWide=0.8)
    race.racer(s, b, "anh-bay", RED, "surprised", towards(b, me, EYE), 0.7, turn=0.35, yaw=42, act=act, steer=False, moods=((lost, 3.4, None, 0.5),))
    c = rival(s, me, "raceyellow", 13.0, -1.5, seed=12)
    race.racer(s, c, "nam", YELLOW, "angry", (0, -9, 0.7), detail=0)
    s.lamp(eyes(me) + [0.1, 1.3, 1.0], eyes(me) + [1.6, 0.65, 0], 1.8)
    s.marks = dict(face=lambda u: b.world((0.0, -b.hull.engine[0] - 0.4, 1.15), u))

    def aim(u):  # his eyes stay on the man, and give him up at the end
        w = float(smooth(3.7, 4.5, u))
        return me.world(np.array((-1.9, -2.75, 0.92)) * (1 - w) + np.array((-0.9, -6.0, 0.55)) * w, u)

    return race.through_eyes(s, me, tam, vfov=84, aim=aim)


def scene_8():
    """Slow motion: chu Ba fishes from the monkey bridge, greets, and lifts his feet at the last moment."""
    slow = 0.13
    s = canal(race.Track())
    race.green(s, -6, 150)
    race.weeds(s, (9, 2.1, 9), (17, -2.3, 10), (26, 2.2, 8))
    v = V * slow
    y = v * NOW + 1.6 + 2.5
    c = race.monkey_bridge(s, y, z=2.15, posts=(-2.7, 2.8))
    me, tam = ours(s, v, slow=slow, planing=1.0, bounce=0.3)
    clothes = [(k, dict(o, hem=0.10, below=0.0, slit=0.0) if k == "shirt" else o) for k, o in cast.CAST["chu-ba"]["clothes"]]
    p = s.person("chu-ba", clothes=clothes)  # a short blouse: the long one hangs out between his legs, seen from below
    at, floor = (c[0] + 0.25, c[1] + 0.05), c[2] - 0.12
    q = p.sit(at=at, yaw=0, floor=floor - 0.30, seat=0.45, forward=0.30, spread=0.13, lean=0.10, hands=None)
    up = p.sit(at=at, yaw=0, floor=floor, seat=0.15, forward=0.52, spread=0.16, lean=0.05, hands=None)
    q.mix(up, moves.ramp(q, 2.95, 3.5))
    here, way = moves.seen(at, 0, floor)
    eye = np.array([me.world(EYE, u) for u in q.t])
    q.look(eye, body=0.05)
    bob = np.outer(np.sin(2 * np.pi * q.t / 2.3), [0, 0, 0.012])
    q.reach("r", here(-0.30, -0.34, 0.40) + bob, palm=way(0.6, 0, -0.8), fingers=way(0.5, -0.8, 0), shape="grip")
    q.reach("l", here(0.62, 0.02, 0.20), palm=way(0, 0, -1), fingers=way(0.6, 0.7, -0.2), shape="grip")
    from realkit.geo import Geo

    g = Geo()
    P = np.array([(0, -0.35, 0), (0, 0.6, 0), (0, 1.5, 0.03), (0, 2.5, 0.0)])
    W, T, Q = tube(P, np.array([0.013, 0.011, 0.007, 0.003]), 8)
    g.add(W, T, Q, mat=0, uvw=W)
    aimed = np.stack([np.array([1.0, 0, 0]), np.array([0, 0, 1.0]), np.array([0, -1.0, 0])], -1)
    p.hold(bl.mesh("rod", g, s.kit.list(["bamboo"])), "r", at=(0, 0.02, 0.015), turned=aimed)
    p.perform(q, ("friendly", None, None, 0.8), says=says("Chú Ba"), blinks=0.2)
    s.lamp(**shots.key(np.array([c[0] + 0.25, c[1] - 0.1, c[2] + 0.75]), 1.8))
    face = np.array([c[0] + 0.15, c[1], c[2] - 0.02])
    s.marks = dict(face=lambda t: face + [0.1, 0, 0.5])

    def aim(t):  # never steeper than he can bend his neck: from below his eyes go on ahead
        e = me.world(EYE, t)
        d = face - e
        flat = max(math.hypot(d[0], d[1]), 1.05)
        return e + [d[0] * 0.8, flat, d[2]]

    return race.through_eyes(s, me, tam, vfov=74, shutter=0.12, shake=0.25, aim=aim)


JEANS = [q for q in cast.CAST["tam"]["clothes"] if q[0] != "shirt"]
TAM = dict(clothes=[*race.vest(), *JEANS])  # as others see him


def at_market(kind="canoe"):
    """Grandmother's canoe leaves the market."""
    first.SECONDS = SECONDS
    s, m = first.market("hazy")
    b = s.boat(kind, (0.35, 9.4), -10, finish="green", seed=4)
    b.heap("pumpkin", -3.25, -2.75, 0.02, 3)
    first.crowd(s, m, (0, 1, 2, 3), (0,))
    return s, m, b


def scene_2():
    """Tam has just stepped in, finds his balance and asks for a slow ride."""
    s, m, b = at_market()
    b.knock(-0.35, size=0.10, period=1.5, fade=1.3)
    p = s.person("tam", on=b, **TAM)
    at, yaw = (0.0, -2.15), 112
    q = p.stand(at=at, yaw=yaw, floor=b.floor(*at), width=0.24)
    calm = moves.ramp(q, 0.1, 1.5)
    rock = np.sin(2 * np.pi * (q.t + 0.35) / 1.5) * np.exp(-(q.t + 0.35).clip(0) / 1.3)
    q.lean(1 - 0.5 * calm, 0.22).lean(rock, side=0.30, twist=0.15)
    hers = (0.05, 2.9, 0.85)
    q.look(hers, 0.25, 99, ease=0.35)
    here, way = moves.seen(at, yaw, b.floor(*at))
    pat = np.outer(np.sin(2 * np.pi * (q.t - 0.6) / 0.52) * q.span(0.75, 1.45, 0.15), [0, 0, 0.055])  # slow, slow
    for side, x in (("l", 1), ("r", -1)):
        wide = here(x * 0.62, -0.22, 1.12) + np.outer(x * rock, [0, 0, 0.35])
        low = here(x * 0.24, -0.40, 1.04) + pat
        w = moves.ramp(q, 0.35, 0.75)[:, None]
        q.reach(side, wide * (1 - w) + low * w, -9, 1.55 if x < 0 else 1.70, palm=way(0, 0, -1), fingers=way(x * 0.4, -0.9, 0.1), shape="open", ease=0.35)
    moves.on_heart(q, 1.75, 3.6, side="r")
    p.perform(q, ("worried", None, 2.6, 0.9), ("friendly", 3.6, None, 1.0), ({"mouthSmile": 0.4, "browInnerUp": 0.5}, 4.9, None, 1.0), says=says("Tâm"))

    def kind(q):  # she nods and waves it away
        q.nod([2.95, 4.0, 5.0], [1.2, 0.8, 1.0])
        h, w = moves.around(q)
        off = np.outer(np.sin(2 * np.pi * (q.t - 3.9) / 0.5), [0.05, 0, 0.0])
        q.reach("l", h(0.20, -0.36, 0.02) + off, 3.75, 5.0, palm=w(0, -1, 0.1), fingers=w(0.2, -0.1, 1), shape="open", ease=0.3)

    race.grandmother(s, b, "friendly", 1.0, (0.0, -2.0, 1.5), says=says("Ngoại"), act=kind, wind=None)
    cam, to = b.world((1.75, -5.3, 1.55), 9.0), b.world((0.10, -1.2, 0.78), 9.0)
    s.lamp(b.world((2.5, -5.0, 3.6), 9.0), to, 0.6)
    near, face = b.world((0.95, -0.75, 1.12), 9.0), b.world((-0.02, 2.95, 0.92), 9.0)  # when she answers: over his shoulder, on her kind face
    s.lamp(b.world((1.3, 0.6, 2.4), 9.0), face, 0.5)
    return s.camera(move=lambda t: (cam, to, 52) if t < 2.4 - 1e-6 else (near, face, 27))


def scene_3a():
    """The rice cooker comes to her mind."""
    s, m, b = at_market()
    p = s.person("ba-ngoai", on=b, **race.NGOAI)
    at = (0.02, -b.hull.engine[0] - 0.35)
    q = p.sit(at=at, yaw=0, floor=b.floor(*at), seat=0.26, forward=0.36, spread=0.16, lean=0.05)
    q.look((0.0, -3.0, 1.2)).look((0.35, -1.0, 0.95), 0.14, 99, ease=0.10)
    hit = moves.ramp(q, 0.02, 0.16)
    q.lean(hit, pitch=-0.12).lean(np.exp(-(((q.t - 0.30) / 0.09) ** 2)), pitch=0.10, side=-0.06)  # the hand hits the head
    here, way = moves.seen(at, 0, b.floor(*at))
    q.reach("l", here(0.155, -0.10, 0.97), 0.28, 99, palm=way(-1, 0.25, 0), fingers=way(-0.1, 0.35, 1), shape="open", ease=0.22)
    shock = dict(acting.MOODS["caught"], mouthPress=0.0)
    p.perform(q, ("friendly", None, 0.02, 1.0), (shock, 0.12, None, 1.0), says=says("Ngoại"), blinks=None, ease=0.09)
    face = b.world(at + (b.floor(*at) + 0.93,), NOW)
    s.lamp(**shots.key(face, 0.9))
    f = shots.on(face, "chest", side=0.3, low=0.10)
    return s.camera(**f)


def crew(s, me, lean=0.10, moods=("panicked",), act=None, tam_says=(), **hers):
    """Both as others see them in the race: Tam holds on at the bow, grandmother steers."""
    blown = dict(cast.CAST["tam"]["head"], style=("blown", dict(back=1.6)))
    tam = race.passenger(s, me, clothes=TAM["clothes"], head=blown, moods=moods, lean=lean, act=act, says=tam_says)
    hers = {"look": (0.1, -9.0, 1.0), "grip": me.big(engine.GRIP), **hers}
    return tam, race.grandmother(s, me, "friendly", 1.0, **hers)


def scene_3b():
    """She bends down, tears the big engine through the floor, holds it over her head and swings it onto the stern."""
    s, m, b = at_market("bare-canoe")
    b.knock(0.92, size=0.07, period=0.9).knock(2.92, size=0.10, period=0.8)
    at = (0.0, 1.55)
    z = b.floor(*at)
    top = np.array([0.0, at[1] + 0.02, z + 1.80])
    # the engine: below the river, up in front of her, over the head, and in a bow to the stern
    K = [(-1, (0, 0.95, -1.75)), (0.42, (0, 0.95, -1.75)), (0.66, (0, 0.92, z + 0.25)), (0.82, (0, 1.12, z + 1.30)), (0.98, top + [0, 0, 0.06]), (1.12, top),
         (2.45, top + [0, 0, 0.0]), (2.62, top + [0, -0.10, 0.05]), (2.80, (0, 2.60, 1.75)), (2.93, engine.FOOT), (9, engine.FOOT)]  # fmt: skip
    path = PchipInterpolator([k for k, _ in K], np.array([p for _, p in K], float))
    turn = lambda t: rot((0, 1, 0), 0.10 * float(smooth(0.8, 1.1, t) * smooth(2.8, 2.5, t)) + 0.012 * math.sin(t * 31) * float(smooth(1.0, 1.2, t) * smooth(2.5, 2.4, t)))
    engine.fit(b)
    race.moving(b, b.objects[-1], lambda t: xform(turn(t), path(t), engine.SIZE))
    g = s.person("ba-ngoai", on=b, **race.NGOAI)
    q = g.stand(at=at, yaw=0, floor=z, width=0.44)
    low = g.squat(at=at, yaw=0, floor=z, lean=0.75, spread=0.22)
    w = 1 - smooth(0.60, 0.88, q.t)
    q.mix(low, w)
    q.lean(smooth(0.85, 1.0, q.t) * smooth(2.9, 2.6, q.t), -0.10).lean(np.exp(-(((q.t - 2.45) / 0.13) ** 2)), 0.16).lean(smooth(2.55, 2.8, q.t), -0.26)
    e = np.stack([[turn(t) @ (np.array([x * 0.12, -0.05, 0.03]) * engine.SIZE) + path(t) - [0, 0, 0.02] for t in q.t] for x in (1, -1)])
    for side, x, P in (("l", 1, e[0]), ("r", -1, e[1])):
        P = np.where(P[:, 2:] < z + 0.12, np.array([x * 0.17, 0.98, z + 0.12]), P)
        q.reach(side, P, -9, 2.68, palm=(0, 0, 1), fingers=(x * 0.5, 0.7, 0.1), pole=(x, -0.2, -0.3), shape="open", ease=0.14)
    q.look((0.1, -6.0, 1.7), 0.8, 99, ease=0.2)
    strain = dict(mouthPress=0.8, browDown=0.9, eyeSquint=0.5, noseSneer=0.3)
    proud = dict(acting.MOODS["brave"], mouthPress=0.6, browDown=0.7)
    g.perform(q, (strain, None, 0.9, 1.0), (proud, 1.0, None, 1.0), blinks=None)
    p = s.person("tam", on=b, **TAM)
    spot = (0.27, -0.70)  # seen from the side, so that his eyes can jump out towards her (fx_board.s3b)
    r = p.sit(at=spot, yaw=-122, floor=b.floor(*spot), seat=0.14, forward=0.42, spread=0.18, lean=-0.02, hands=None)
    r.lean(moves.ramp(r, 0.70, 0.95), pitch=-0.14).look((0, 1.0, 0.4)).look((-0.75, 0.6, 1.25), 0.72, 99, ease=0.15)
    here, way = moves.seen(spot, -122, b.floor(*spot))
    r.reach("l", here(0.20, -0.36, 0.30), palm=way(0, 0, -1), fingers=way(0, -1, -0.2), shape="grip")
    r.reach("r", here(-0.40, -0.12, 0.98), 0.85, 99, palm=way(0, -1, 0.1), fingers=way(-0.2, 0.1, 1), shape="open", ease=0.2)
    p.perform(r, ("doubtful", None, 0.65, 0.8), (dict(acting.MOODS["panicked"], jawOpen=0.75), 0.75, None, 1.0), blinks=None, ease=0.1)
    b._own("old", engine.small())
    off = throw((0, 3.45, 0.30), 0.80, (-1.15, 2.7, 1.75), 1.30)
    race.moving(b, b.objects[-1], lambda t: xform(rot((1, 0, 0), 1.8 * max(t - 0.8, 0)) @ rot((0, 0, 1), 1.4 * max(t - 0.8, 0)), off(t)))
    for k, (x, y, h, a) in enumerate(((-0.70, 0.9, 1.05, 0.5), (0.85, 1.35, 0.95, -0.7), (0.62, 0.6, 1.60, 1.2))):
        d = race.Geo()
        race.timber.board(d, np.zeros(3), 0.13, 0.62, 0.022, 0)
        b._own(f"plank{k}", bl.mesh(f"plank{k}", d, [b.kit["deck"]]))
        fly = throw((x * 0.15, y * 0.6 + 0.4, z - 0.03), 0.50, (x, y, h), 0.95)
        spin = lambda t, a=a: rot((0.3, 1, 0.2), a * (1 + 6 * (t - 0.95)) * float(t > 0.5)) @ rot((0, 0, 1), a * 2)
        race.moving(b, b.objects[-1], lambda t, fly=fly, spin=spin: xform(spin(t), fly(t)))
    cam, to = b.world((-0.75, -3.55, 1.05), 0.0), b.world((0.25, 1.5, 1.42), 0.0)
    s.lamp(b.world((-1.6, -2.6, 2.8), 0.0), b.world((0, 1.4, 1.3), 0.0), 1.2)
    head = p.sk.index["head"]
    s.marks = dict(head=lambda t: b.world(r.P[int(np.argmin(np.abs(r.t - t))), head] + [0, 0, 0.06 + p.lift], t), hers=lambda t: b.world(path(t), t))
    return s.camera(cam, to, 45)


def scene_3c():
    """Two pulls at the cord for nothing; at the third it fires and the boat is gone."""
    s, m, b = at_market("bare-canoe")
    b.big = engine.fit(b)
    pulls, fires = (0.06, 0.56, 1.20), 1.50
    b.glide(lambda t: 5.2 * max(t - fires, 0) ** 2)
    g = s.person("ba-ngoai", on=b, **race.NGOAI)
    at, yaw = (-0.12, 2.30), 62
    z = b.floor(*at)
    q = g.stand(at=at, yaw=yaw, floor=z, width=0.46)
    pulled = lambda t: sum(smooth(a, a + 0.13, t) * (1 if a == pulls[-1] else smooth(a + 0.44, a + 0.20, t)) for a in pulls)
    w = pulled(q.t)
    gone = smooth(fires, fires + 0.25, q.t)
    q.lean(1 - w, 0.30, side=-0.10).lean(w, 0.08, side=-0.24, twist=0.10).lean(gone, -0.16)
    q.look(b.big((0, 0, 0.4))).look((0.4, -3.0, 1.2), 1.32, 99, ease=0.18)
    near, far = b.big((0.02, -0.47, 0.20)), np.array([0.12, 1.42, z + 1.12])
    hand = near + (far - near) * w[:, None]
    q.reach("r", hand, palm=(0.2, 0.9, -0.2), fingers=(1, 0, 0.1), shape="grip")
    q.reach("l", b.big((0.02, -0.22, 0.60)), palm=(0, 0, -1), fingers=(0.2, 1, 0), shape="open")
    wild = dict(acting.MOODS["shouting"], mouthSmile=0.6, browOuterUp=0.6)
    air = lambda t, x: race.rush(t, x) * float(smooth(fires, fires + 0.5, t)) * 0.7 + [0.3, 0.2, 0]
    g.perform(q, ("angry", None, 1.25, 0.7), (wild, 1.35, None, 0.9), blinks=None, wind=air)
    c = race.Geo()
    V, T, Q = tube(np.array([(0, 0, 0), (0, 0, 0.5), (0, 0, 1.0)]), 0.011, 8)
    c.add(V, T, Q, mat=0, uvw=V)
    b._own("cord", bl.mesh("cord", c, [b.kit["red"]]))

    def cord(t):  # from the wheel to her hand; after the last pull it hangs
        a, e = b.big((0.0, -0.37, 0.17)), near + (far - near) * float(pulled(t))
        d = e + [0, 0.03, 0] - a
        n = d / np.linalg.norm(d)
        x = np.cross([0, 0, 1.0], n)
        x /= max(np.linalg.norm(x), 1e-6)
        return xform(np.stack([x, np.cross(n, x), d], -1), a)

    race.moving(b, b.objects[-1], cord)
    race.Rooster(s, b, 7.0, b.big(engine.PROPELLER), high=2.3, since=fires)
    cam, to = b.world((1.55, -1.25, 1.25), NOW), b.world((0.10, 2.9, 0.98), NOW)
    s.lamp(b.world((1.9, -0.6, 2.8), NOW), b.world((0, 2.3, 1.2), NOW), 1.2)
    s.marks = dict(pipe=lambda t: b.world(engine.FOOT + [-0.2, 0.6, 1.9], t), hand=lambda t: b.world(near + (far - near) * float(pulled(t)), t))
    return s.camera(cam, to, 50)


def scene_6a():
    """From the bank: here she comes."""
    s = canal(race.Track(half=4.6, bend=1.6, wave=120.0))
    race.green(s, -34, 60, homes=((-6, 1), (-22, -1), (30, 1)), clear=((8, 26, -1),))
    me, _ = ours(s, tam=False)
    crew(s, me)
    race.Rooster(s, me, V, me.big(engine.PROPELLER))
    bow = me.world((0, -4.2, 0.4), NOW)
    cam = np.array([-2.3, bow[1] + 5.0, 0.80])
    race.weeds(s, (bow[1] + 2.6, -3.4, 5))
    wash.Wash(s, me, V, near=(-16, 34))
    s.marks = dict(stern=lambda t: me.world((0, 3.9, 0.3), t), bow=lambda t: me.world((0, -4.2, 0.4), t))
    s.camera(move=lambda t: (cam, me.world((0.0, 1.6, 1.75), t), 42))
    return race.camera_blur(s, me)


def scene_6b():
    """And gone: the water comes down, the palms are dragged after her, the waves run into the banks."""
    s = canal(race.Track(half=4.6, bend=1.6, wave=120.0))
    race.green(s, -10, 90, homes=((26, 1), (40, -1), (58, 1)), clear=((-4, 12, -1),))
    me, _ = ours(s, tam=False)
    crew(s, me)
    race.Rooster(s, me, V, me.big(engine.PROPELLER))
    stern = me.world((0, 4.0, 0.4), NOW)
    cam = np.array([-4.4, stern[1] - 9.6, 1.10])
    race.weeds(s, (stern[1] - 5.2, -3.3, 6))
    wash.Wash(s, me, V, near=(-12, 44))
    s.marks = dict(stern=lambda t: me.world((0, 3.9, 0.3), t))
    hold = lambda t: min(t, 1.25)  # then the camera lets her go
    s.camera(move=lambda t: (cam, me.world((0.0, 7.0, 1.75), hold(t)), 54))
    return race.camera_blur(s, me)


def scene_6():
    """The race in one take, see take.py."""
    s = canal(race.Track(half=5.2, bend=7.0, wave=92.0, start=57.0))
    s.sky = dict(s.sky, az=28, el=34, fill=1.7)  # against the light: water and leaves glow
    take.open_sky(s, V)
    take.wide_water()
    race.green(s, -14, 190, homes=((20, 1), (31, -1), (62, 1), (74, -1), (104, 1), (118, -1), (140, 1)))
    race.weeds(s, (9, -3.4, 7), (26, 3.5, 8), (52, -3.6, 9), (71, 3.3, 8), (84, -3.2, 9))
    take.far_land(s, -30, 420)
    clock = take.Clock()
    big = take.WAVE
    s.fps = 120  # people for the slow part
    hits = [(0.95, 0.07, 6.0, 2.0), (big, 0.40, 9.5, 0.8), (clock.world(7.55), 0.10, 6.5, 2.5), (clock.world(8.45), 0.08, 5.5, 2.0)]
    near = lambda t: -2.3 * float(smooth(clock.world(6.5), clock.world(7.9), t))  # she hugs the inside of the bend
    me, _ = ours(s, tam=False, hits=hits, side=near)
    up = lambda t, high: take.floating(t, big + 0.30, big + 1.05, high)

    def flies(q):
        q.root = q.root + np.stack([0 * q.t, 0 * q.t, up(q.t, 0.26)], 1)
        there = clock.world(7.30), clock.world(8.30)  # "The bend!"
        q.reach("r", (-0.20, -2.20, 0.84), *there, palm=(0, 0, -1), fingers=(0.12, -1, 0.10), shape="point", ease=0.16)
        return {"r": (there[0] - 0.1, there[1] + 0.1)}

    lines = said("6", "Tâm", 6.60 - clock.world(6.6))
    tam, _ = crew(s, me, act=flies, tam_says=lines, moods=("panicked", ("surprised", big + 0.1, big + 1.2, 1.0)))
    s.fps = 60
    lift, heart = np.array(me.loose.matrix_basis), np.array([0, -3.0, 0.15])

    def tumble(t):  # the pumpkins hang in the air
        R = rot((1, 0.3, 0), 0.6 * float(up(t, 1.0)))
        return xform(R, heart - R @ heart + [0, 0, float(up(t, 0.40))]) @ lift

    race.moving(me, me.loose, tumble)
    race.Rooster(s, me, V, me.big(engine.PROPELLER), high=3.0)
    wash.Wash(s, me, V, near=(-6, 96))
    birds = take.Egrets(at=(float(s.track.mid(70)), 70.0, 9.5), since=clock.world(5.45))
    race.also(me, birds.at)
    take.flight(s, me, tam, clock, V, near)
    race.camera_blur(s, me)
    s.marks = dict(
        pipe=lambda t: me.world(engine.FOOT + [0, 0.6, 1.9], t), stern=lambda t: me.world((0, 3.9, 0.3), t),
        bow=lambda t: me.world((0, -4.2, 0.4), t), face=lambda t: me.world((0.0, -1.62, 0.95 + float(up(t, 0.26))), t),
        hers=lambda t: me.world((0.04, 2.45, 1.05), t), tip=lambda t: me.world((-0.2, -2.32, 0.86), t),
    )  # fmt: skip
    return take.on_film(s, clock)


def scene_wash():
    """Test in motion, from the bank: the boat tears past, the palms are dragged after it, its waves run into both banks."""
    s = canal(race.Track(half=4.6, bend=1.6, wave=120.0), seconds=4.6)
    race.green(s, -12, 80, homes=((34, -1), (52, 1)), clear=((-6, 8.5, -1),))
    me, _ = ours(s, tam=False, y0=-9.0)
    crew(s, me)
    race.Rooster(s, me, V, me.big(engine.PROPELLER))
    race.weeds(s, (6.5, -3.5, 6), (13.0, 3.6, 7))
    wash.Wash(s, me, V)
    cam = np.array([float(s.track.mid(0.0)) - 4.9, 0.0, 1.55])
    s.camera(move=lambda t: (cam + [0, 0.02 * t, 0], cam + [4.9, 12.0, 0.10], 62))
    return race.camera_blur(s, me)


BEND = dict(half=5.0, bend=6.5, wave=64.0, start=-2.0)


def scene_7a():
    """She takes the bend."""
    s = canal(race.Track(**BEND))
    race.green(s, -30, 70, homes=((40, 1), (54, -1)), clear=((2, 34, -1), (15, 30, 1)))
    me, _ = ours(s, tam=False, heel=0.42, slide=0.30, y0=-V * (NOW - 1.0))
    crew(s, me)
    race.Rooster(s, me, V, me.big(engine.PROPELLER), high=3.0, share=0.15)
    wash.Wash(s, me, V, near=(-16, 40))
    cam = me.world((-0.4, -8.6, 0.0), NOW) * [1, 1, 0] + [0, 0, 1.0]
    s.marks = dict(stern=lambda t: me.world((0, 3.9, 0.3), t), pipe=lambda t: me.world(engine.FOOT + [0, 0.6, 1.9], t))
    s.camera(move=lambda t: (cam, me.world((0.0, 0.5 + 2.6 * float(smooth(1.65, 2.15, t)), 1.05), t), 40))  # past him it stays on her
    return race.camera_blur(s, me)


def scene_7b():
    """The bend through grandmother's eyes: Tam looks back, screams and points at it."""
    s = canal(race.Track(**BEND))
    race.green(s, -8, 110)
    me, _ = ours(s, tam=False, heel=0.30, slide=0.12)

    def shows(q):
        q.lean(q.span(0.15, 1.35, 0.2), twist=-0.45).look((-0.5, 2.4, 1.3), 0.12, 1.35, body=0.4, ease=0.18)
        q.reach("r", (-0.62, -2.05, 1.05), 0.32, 1.45, palm=(0, 0, -1), fingers=(-0.25, -1, 0.10), shape="point", ease=0.16)
        return {"r": (0.05, 1.75)}

    tam, g = crew(s, me, act=shows, tam_says=says("Tâm"))
    s.marks = dict(head=lambda t: me.world((0.0, -1.55, 0.95), t))
    return race.through_eyes(s, me, vfov=64, eye=(0.04, 2.10, 1.22), shake=0.8, aim=lambda t: me.world((-0.16, -2.6, 0.30), t))


def ditch(y0=0.0):
    """The short cut behind the houses."""
    s = canal(race.Track(half=2.3, bend=0.8, wave=90.0))
    race.green(s, -6, 110, homes=((8, -1), (38, 1), (50, -1), (66, 1), (80, -1)), clear=((4, 31, 1), (14, 31, -1)))
    s.exposure = 1.9
    me, tam = ours(s, y0=y0)
    things.shorts(me, (0, 0, 0))
    return s, me, tam, me.objects[-1]


def scene_9():
    """The short cut under the washing line, and into it."""
    s, me, tam, shorts = ditch()
    hit = 1.60
    face = xform(rot((0, 0, 1), math.radians(174)), (0.05, -2.02, 1.17))
    hung = me.pose(hit) @ face
    race.moving(me, shorts, lambda t: np.linalg.inv(me.pose(t)) @ hung @ xform(rot((1, 0, 0), 0.10 * math.sin(4 * t))) if t < hit else face)
    race.clothesline(s, hung[1, 3], z=1.30, items=2)
    race.clothesline(s, hung[1, 3] + 5.6, z=2.2, items=9, seed=5)
    s.marks = dict(shorts=lambda t: hung[:3, 3] - [0, 0, 0.2])
    return race.through_eyes(s, me, tam)


def scene_9b():
    """The shorts fly off, the ditch races on."""
    s, me, tam, shorts = ditch(V * 1.6)
    away = lambda t: np.array([0.05 + 1.2 * t, -2.0 + 9 * t * t, 1.17 + 2.6 * t])
    race.moving(me, shorts, lambda t: xform(rot((1, 0, 0), -3.5 * t) @ rot((0, 0, 1), math.radians(174)), away(t)))
    return race.through_eyes(s, me, tam)


def finish(back=False):
    """The finish with its crowd. The boat runs over the line at about second 1.5 of the shot."""
    s = canal(race.Track(half=5.2, bend=1.0, wave=160.0))
    homes = ((46, -1), (64, 1), (92, -1)) if not back else ((44, -1), (2, -1), (-16, 1), (-34, -1))
    race.green(s, -60 if back else -6, 70 if back else 150, homes=homes, clear=((10, 34, 1), (10, 34, -1)))
    y = V + 1.6
    names = ("chi-hai", "anh-tam", "ut", "di-bay", "lan", "chu-ba", "nam", "di-tu")
    to = (0, y + (14 if back else 1), 1.2)
    place = race.jetty(s, 1, y + 4.5, y + 20, off=-2.6)
    race.crowd(s, place, 1, 0.75, names[:4], to, start=5.4)
    race.podium(s, place(3.9, 0.2), 0.75, 1)
    place = race.jetty(s, -1, y + 5.0, y + 18, off=-2.6)
    race.crowd(s, place, -1, 0.75, names[4:], to, seed=2, start=3.6)
    race.gate(s, y + 5.5, "ĐÍCH", z=3.9, half=2.5, h=1.2)
    race.confetti(s, (0, y + 4.0, 2.2), (6.5, 7.0, 4.0))
    return s, y


def scene_10():
    """First over the line, and on."""
    s, y = finish()
    me, tam = ours(s)
    s.marks = dict(sign=lambda t: np.array([float(s.track.mid(y + 5.5)), y + 5.5, 3.9]))
    return race.through_eyes(s, me, tam, aim=lambda t: (0.45, me.pose(t)[1, 3] + 14.6, 0.0))


def scene_10b():
    """He looks back: the finish gets small, she wonders what they want."""
    s, y = finish(back=True)
    s.sky = dict(s.sky, az=20, el=50)
    me, _ = ours(s, y0=V * FROM, tam=False, spray=False)
    wash.Wash(s, me, V, near=(-20, 52))

    def wonders(q):  # to the loudspeaker on the bank, a shake of the head, and on
        q.look((1.9, -1.0, 1.7), 0.05, 1.30, ease=0.18)
        no = q.span(0.75, 1.55, 0.15) * np.sin(2 * np.pi * q.t / 0.46)
        q.rot("head", turn((0, 0, 1), 0.10 * no))

    race.grandmother(s, me, "doubtful", 0.7, look=(0.6, -6.0, 1.5), grip=me.big(engine.GRIP), says=says("Ngoại"), act=wonders)
    s.lamp(me.world((0.9, -0.6, 2.2), 0.8), me.world((0, 2.8, 0.9), 0.8), 1.0)
    s.marks = dict(face=lambda t: me.world((0.04, 2.45, 1.05), t))
    return race.through_eyes(s, me, vfov=43, eye=(0.10, -1.0, 1.02), shake=0.6, aim=lambda t: me.world((0.10, 3.0, 0.86), t))


def at_home(tam_at, tam_yaw, lift=(-9.0, -8.0)):
    """The kitchen, the cooker, grandmother behind the table and Tam as the race left him. lift: seconds from and to which she takes off the
    lid. Returns the scene, the corner of the kitchen, both people with their motions, the pot."""
    s = canal(race.Track())
    floor = 1.25
    x, y = s.track.bank(1, 12.0, 1.2)
    race.green(s, -14, 60, homes=((34, 1), (44, -1)), clear=((6, 17.5, 1),))
    top, (cx, cy) = race.kitchen(s, (x, y), floor)
    bl.obj("pot", race.rice_cooker(lid=False), race.xform(None, (cx + 0.12, cy - 0.02, top)), lightgroup="glow")
    p = s.person("tam", clothes=[*race.vest(), *JEANS], head=dict(cast.CAST["tam"]["head"], style=("blown", {}), wear=[("lily", {})]))
    q = p.stand(at=(x + tam_at[0], y + tam_at[1]), yaw=tam_yaw, floor=floor, width=0.16).sway(0.5).breathe(rate=0.45, depth=1.3)
    g = s.person("ba-ngoai", **race.NGOAI)
    at = (cx + 0.14, cy + 0.42)
    r = g.stand(at=at, yaw=0, floor=floor, width=0.14).sway(0.5, seed=4)
    here, way = moves.seen(at, 0, floor)
    pot = np.array([cx + 0.12, cy, top + 0.12])

    def lid(r):
        """Her right hand with the lid: from the pot into the air."""
        w = smooth(*lift, r.t)[:, None]
        on = np.array([cx + 0.12, cy - 0.02, top + 0.255 + 0.055])
        r.reach("r", on * (1 - w) + here(-0.17, -0.40, 1.16) * w, palm=way(0.2, 0, -1), fingers=way(0.3, -1, -0.2), shape="grip")
        g.hold(race.cooker_lid(), "r", at=(0, 0.01, 0.055), turned=np.diag([1.0, -1.0, -1.0]))

    return s, (x, y, floor), (p, q), (g, r), pot, lid


def scene_11():
    """The cooker was never plugged in."""
    s, (x, y, z), (p, q), (g, r), pot, lid = at_home((-0.50, 0.46), 12, lift=(0.45, 1.05))
    out = np.array([x + 0.1, y - 2.6, z + 1.5])
    q.look(out).look(pot, 3.55, 4.70, body=0.05, ease=0.35)  # to the pot, and slowly back to us
    p.perform(q, (dict(acting.MOODS["deadpan"], eyeWide=0.6, eyeBlink=0.0, eyeSquint=0.0), None, 3.4, 1.0), ("deadpan", 3.6, None, 1.0), blinks=None)
    p.face.blink(1.3).blink(5.35, 2.0)
    plug = pot + [-0.12, -0.27, -0.10]
    r.lean(np.ones(len(r.t)), pitch=0.10).lean(moves.ramp(r, 1.0, 1.35), pitch=0.12)
    r.look(pot).look(plug, 2.15, 3.45, ease=0.2).look((x - 0.4, y - 2.0, z + 1.35), 3.7, 99, ease=0.3)
    lid(r)
    oops = dict(browInnerUp=0.9, mouthSmile=0.35, mouthPress=0.4, mouthStretch=0.3, eyeWide=0.2)
    g.perform(r, ("friendly", None, 1.0, 0.7), ("surprised", 1.25, 3.4, 0.55), (dict(jawOpen=-0.42), 1.25, 3.4, 0.55), (oops, 3.7, None, 1.0), says=says("Ngoại"))
    s.lamp((x + 1.2, y - 2.4, z + 2.9), (x, y + 1, z + 1.2), 1.1)
    return s.camera((x - 0.02, y - 2.55, z + 1.55), (x - 0.13, y + 1.0, z + 1.12), 50)


def scene_12():
    """And the rice stayed at the market. She is off already; he knows what comes."""
    s, (x, y, z), (p, q), (g, r), pot, _ = at_home((-0.42, 1.52), 8)
    leaves = 3.35
    q.look((x + 0.1, y - 2.6, z + 1.3)).look(r.eyes()[0], 1.0, 2.9, body=0.05, ease=0.3)
    no = q.span(3.2, 4.2, 0.2) * np.sin(2 * np.pi * (q.t - 3.2) / 0.55)
    q.rot("head", turn((0, 0, 1), 0.20 * no))
    aghast = dict(acting.MOODS["panicked"], jawOpen=0.25)
    p.perform(q, ("deadpan", None, 0.9, 0.8), ("crushed", 2.4, 4.3, 0.9), (aghast, 4.45, None, 1.0), blinks=None)
    p.face.blink(0.5).blink(2.3)
    go = smooth(leaves, leaves + 0.75, r.t) ** 1.4
    step = np.abs(np.sin(2 * np.pi * (r.t - leaves) / 0.36)) * (r.t > leaves)
    r.root = r.root + np.outer(go, [1.55, 0.1, 0]) + np.outer(step, [0, 0, 0.03])  # the table hides her feet
    r.lean(smooth(0.70, 0.85, r.t), pitch=-0.08).lean(smooth(leaves - 0.2, leaves + 0.1, r.t), side=-0.12, twist=0.7)
    r.look(pot).look((x + 0.2, y - 2.0, z + 1.35), 0.72, leaves - 0.15, ease=0.12).look((x + 3.0, y + 0.6, z + 1.3), leaves, 99, ease=0.2)
    shock = dict(acting.MOODS["caught"], jawOpen=0.22, mouthPress=0.0)
    here, way = moves.around(r)
    r.reach("r", here(-0.10, -0.38, -0.05) + np.outer(go, [1.55, 0.1, 0]), palm=way(0.2, 0, -1), fingers=way(0.3, -1, -0.2), shape="grip")
    g.hold(race.cooker_lid(), "r", at=(0, 0.01, 0.055), turned=np.diag([1.0, -1.0, -1.0]))
    g.perform(r, ("friendly", None, 0.6, 0.4), (shock, 0.72, None, 1.0), says=says("Ngoại"), blinks=0.15, ease=0.1)
    s.lamp((x + 1.0, y - 1.6, z + 2.6), (x, y + 1.3, z + 1.3), 1.1)
    s.marks = dict(face=lambda t: r.eyes()[int(np.argmin(np.abs(r.t - t)))])
    return s.camera((x + 0.10, y - 1.15, z + 1.50), (x - 0.10, y + 1.3, z + 1.30), 40)


def mark(s, folder):
    """Write down where the places of s.marks are in every picture."""
    out = {"fps": s.fps}
    for name, place in getattr(s, "marks", {}).items():
        rows = []
        for i in range(round(s.seconds * s.fps) + 1):
            t = s.clock.world(i / s.fps) if hasattr(s, "clock") else i / s.fps
            p, _, _, _, R, f = s._view(t, 540, 960)
            c = R @ (np.asarray(place(t), float) - p)
            d = max(c[2], 0.05)
            rows.append([round(float(v), 2) for v in (270 + f * c[0] / d, 480 - f * c[1] / d, c[2])])
        out[name] = rows
    with open(f"{folder}/{SHOT}.json", "w") as q:
        json.dump(out, q)


def scene():
    s = globals()[f"scene_{SHOT}"]()
    if os.environ.get("RACE_MARKS"):
        mark(s, os.environ["RACE_MARKS"])
    return s
