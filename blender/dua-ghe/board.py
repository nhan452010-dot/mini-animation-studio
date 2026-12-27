"""Clip "Nồi cơm của ngoại": the scenes of the approved script as storyboard stills.

RACE_SHOT=5 realistic render.py board.py --preset look --still 1 --out look.png       # run from a copy of styles/realistic/blender"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "treo-gi-ban-nay")]
import numpy as np
import race
import story as first  # the first clip: its market
import things
import engine
from realkit import bl, shots
from realkit.geo import rot
from realkit.people import cast, moves

SHOT = os.environ.get("RACE_SHOT", "1a")
NOW = 1.0  # the second that the storyboard shows
V = 12.0  # metres a second: 43 km/h
RED, YELLOW, BLUE, WHITE = (0.70, 0.03, 0.02), (0.80, 0.45, 0.02), (0.02, 0.12, 0.55), (0.75, 0.75, 0.72)
EYE = np.array([0.0, -1.62, 0.90])


def ours(s, v=V, y0=0.0, tam=True, spray=True, **how):
    """Grandmother's canoe with its two pumpkins; Tam on the front seat."""
    b = s.boat("bare-canoe", (0, 0), 180, finish="green", seed=4)
    race.follow(b, s.track, y0, v, planing=min(1.0, v / 9), bounce=min(1.0, v / 9), **how)
    b.big = engine.fit(b)
    b.heap("pumpkin", -3.25, -2.75, 0.02, 3)
    p = race.passenger(s, b) if tam else None
    if spray:
        race.Spray(b, v, n=int(4200 * min(1.0, v / 12)))
    return b, p


def rival(s, me, finish, ahead, side, v=V * 0.55, seed=9):
    """A racing canoe whose driver is `ahead` metres in front of Tam at second NOW."""
    b = s.boat("canoe", (0, 0), 180, finish=finish, seed=seed)
    y = V * NOW if me is None else me.pose(NOW)[1, 3]
    race.follow(b, s.track, y + 1.6 + ahead + b.hull.engine[0] * -1 - 0.35 - v * NOW, v, side=side)
    race.Spray(b, max(v, 3), n=int(80 * v), seed=seed)
    return b


def eyes(me):
    """Where Tam's eyes are at second NOW."""
    return me.world(EYE, NOW)


def seen_from(b, point):
    """A point of the world in the frame of b as it lies at second NOW."""
    M = b.pose(NOW)
    return (np.asarray(point, float) - M[:3, 3]) @ M[:3, :3]


# ---------------------------------------------------------------- the shots
def scene_1a():
    """In the middle of the race."""
    s = race.canal(race.Track())
    race.green(s, -6, 150)
    race.weeds(s, (9, -1.9, 7), (15, 2.1, 9), (24, -2.3, 10), (33, 2.2, 8), (41, -2.0, 9), (52, 2.4, 10))
    me, tam = ours(s)
    return race.through_eyes(s, me, tam)


def scene_1b():
    """He turns round: grandmother enjoys the ride."""
    s = race.canal(race.Track(start=22.0))
    s.sky = dict(s.sky, az=20, el=50)
    race.green(s, -110, 22, homes=((-14, 1), (-30, -1), (-50, 1), (-70, -1)))
    race.weeds(s, (2, -2.4, 9), (-8, 2.3, 9))
    me, _ = ours(s, tam=False, spray=False)
    race.trail(s, me, NOW, V)
    race.grandmother(s, me, "friendly", 0.9, look=(0.6, -6.0, 1.6), grip=me.big(engine.GRIP), mouthLeft=0.25, cheekPuff=0.25)
    s.lamp(me.world((0.9, -0.6, 2.2), NOW), me.world((0, 2.8, 0.9), NOW), 1.0)
    return race.through_eyes(s, me, vfov=43, eye=(0.10, -1.0, 1.02), shake=0.6, aim=lambda t: me.world((0.10, 3.0, 0.86), t))


def scene_4():
    """The start: racers left and right, the banner, the crowd."""
    t = race.Track(half=8.5, bend=1.2, wave=160.0)
    s = race.canal(t)
    v = 4.0
    race.green(s, -6, 150, homes=((44, -1), (62, 1), (90, -1)), clear=((4, 26, 1), (4, 26, -1)))
    place = race.jetty(s, 1, 9, 23, off=-2.2)
    race.crowd(s, place, 1, 0.75, ("chi-hai", "anh-tam", "ut", "di-bay", "nam", "lan"), (0, 10, 1.2))
    me, tam = ours(s, v, spray=False)
    race.gate(s, 19.0, "XUẤT PHÁT", z=4.2, half=6.4, h=1.5)
    for who, finish, colour, ahead, side in (("anh-bay", "racered", RED, 0.55, 1.75), ("nam", "raceyellow", YELLOW, 6.0, 3.9)):
        b = rival(s, me, finish, ahead, side, v, seed=9 if side > 0 else 12)
        look = seen_from(b, eyes(me)) if who == "anh-bay" else (0.4, -9, 0.7)
        race.racer(s, b, who, colour, "glaring" if who == "anh-bay" else "angry", look, turn=0.35, yaw=42 if who == "anh-bay" else 0)
    b = rival(s, me, "raceblue", 7.0, -2.3, v, seed=15)
    race.racer(s, b, "anh-tam", BLUE, "angry", (0, -9, 0.7), detail=0)
    s.lamp(eyes(me) + [0.1, 1.3, 1.0], eyes(me) + [1.75, 0.55, 0], 1.6)
    return race.through_eyes(s, me, tam, vfov=84, aim=lambda u: me.world((-1.9, -2.75, 0.74), u))


def scene_5():
    """Past anh Bay, who cannot believe it."""
    s = race.canal(race.Track(half=4.8))
    race.green(s, -6, 150, homes=((33, -1), (47, 1), (66, -1)), clear=((9, 19, 1),))
    race.weeds(s, (9, -2.1, 7), (24, -2.6, 10), (33, 2.2, 8), (41, -2.0, 9), (52, 2.4, 10))
    me, tam = ours(s)
    b = rival(s, me, "racered", 0.65, 1.6, V * 0.8)
    race.racer(s, b, "anh-bay", RED, "surprised", seen_from(b, eyes(me)), turn=0.35, yaw=42)
    c = rival(s, me, "raceyellow", 13.0, -1.5, seed=12)
    race.racer(s, c, "nam", YELLOW, "angry", (0, -9, 0.7), detail=0)
    s.lamp(eyes(me) + [0.1, 1.3, 1.0], eyes(me) + [1.6, 0.65, 0], 1.8)
    return race.through_eyes(s, me, tam, vfov=84, aim=lambda u: me.world((-1.9, -2.75, 0.74), u))


def scene_8():
    """Chu Ba fishes from the monkey bridge and lifts his feet."""
    s = race.canal(race.Track())
    race.green(s, -6, 150)
    race.weeds(s, (15, 2.1, 9), (24, -2.3, 10), (33, 2.2, 8), (41, -2.0, 9))
    y = V * NOW + 1.6 + 2.5
    c = race.monkey_bridge(s, y, z=2.15, posts=(-2.7, 2.8))
    me, tam = ours(s)
    clothes = [(k, dict(o, hem=0.10, below=0.0, slit=0.0) if k == "shirt" else o) for k, o in cast.CAST["chu-ba"]["clothes"]]
    p = s.person("chu-ba", clothes=clothes)  # a short blouse: the long one hangs out between his legs, seen from below
    at, floor = (c[0] + 0.25, c[1] + 0.05), c[2] - 0.12
    q = p.sit(at=at, yaw=0, floor=floor, seat=0.15, forward=0.52, spread=0.16, lean=0.05, hands=None)
    here, way = moves.seen(at, 0, floor)
    q.reach("r", here(-0.30, -0.34, 0.40), palm=way(0.6, 0, -0.8), fingers=way(0.5, -0.8, 0), shape="grip")
    q.reach("l", here(0.62, 0.02, 0.20), palm=way(0, 0, -1), fingers=way(0.6, 0.7, -0.2), shape="grip")
    from realkit.geo import Geo, tube

    g = Geo()
    P = np.array([(0, -0.35, 0), (0, 0.6, 0), (0, 1.5, 0.03), (0, 2.5, 0.0)])
    W, T, Q = tube(P, np.array([0.013, 0.011, 0.007, 0.003]), 8)
    g.add(W, T, Q, mat=0, uvw=W)
    aimed = np.stack([np.array([1.0, 0, 0]), np.array([0, 0, 1.0]), np.array([0, -1.0, 0])], -1)
    p.hold(bl.mesh("rod", g, s.kit.list(["bamboo"])), "r", at=(0, 0.02, 0.015), turned=aimed)
    race.play(p, q, "friendly", 0.8, eyes(me))
    s.lamp(**shots.key(np.array([c[0] + 0.25, c[1] - 0.1, c[2] + 0.75]), 1.8))
    face = np.array([c[0] + 0.15, c[1], c[2] + 0.1])
    return race.through_eyes(s, me, tam, vfov=74, shutter=0.12, shake=0.7, aim=lambda t: face - [0, 0, 0.12])


JEANS = [q for q in cast.CAST["tam"]["clothes"] if q[0] != "shirt"]
TAM = dict(clothes=[*race.vest(), *JEANS])  # as others see him


def at_market(kind="canoe"):
    """Grandmother's canoe leaves the market."""
    s, m = first.market("hazy")
    b = s.boat(kind, (0.35, 9.4), -10, finish="green", seed=4)
    b.heap("pumpkin", -3.25, -2.75, 0.02, 3)
    first.crowd(s, m, (0, 1, 2, 3), (0,))
    return s, m, b


def scene_2():
    """Tam steps in."""
    s, m, b = at_market()
    p = s.person("tam", on=b, **TAM)
    at = (0.0, -2.15)
    q = p.stand(at=at, yaw=112, floor=b.floor(*at), width=0.24)
    q.lean(moves.ramp(q, -1, 0), 0.22)
    here, way = moves.seen(at, 112, b.floor(*at))
    for side, x in (("l", 1), ("r", -1)):
        q.reach(side, here(x * 0.62, -0.22, 1.12), palm=way(0, 0, -1), fingers=way(x, -0.2, 0.1), shape="open")
    race.play(p, q, "worried", 1.0, (0.05, 2.9, 0.85))
    race.grandmother(s, b, "friendly", 1.0, (0.0, -2.0, 1.5))
    cam, to = b.world((1.75, -5.3, 1.55), NOW), b.world((0.10, -1.2, 0.78), NOW)
    s.lamp(b.world((2.5, -5.0, 3.6), NOW), to, 0.6)
    return s.camera(cam, to, 52)


def scene_3a():
    """The rice cooker comes to her mind."""
    s, m, b = at_market()
    p = s.person("ba-ngoai", on=b, **race.NGOAI)
    at = (0.02, -b.hull.engine[0] - 0.35)
    q = p.sit(at=at, yaw=0, floor=b.floor(*at), seat=0.26, forward=0.36, spread=0.16, lean=0.05)
    here, way = moves.seen(at, 0, b.floor(*at))
    q.reach("l", here(0.155, -0.10, 0.97), palm=way(-1, 0.25, 0), fingers=way(-0.1, 0.35, 1), shape="open")
    race.play(p, q, "caught", 1.0, (0.35, -1.0, 0.95), jawOpen=0.30, mouthPress=0.0)
    face = b.world(at + (b.floor(*at) + 0.93,), NOW)
    s.lamp(**shots.key(face, 0.9))
    f = shots.on(face, "chest", side=0.3, low=0.10)
    return s.camera(**f)


def crew(s, me, mood="panicked", vest=True, lean=0.10):
    """Both as others see them in the race: Tam holds on at the bow, grandmother steers."""
    blown = dict(cast.CAST["tam"]["head"], style=("blown", dict(back=1.6)))
    tam = race.passenger(s, me, clothes=TAM["clothes"], head=blown, mood=mood, lean=lean)
    return tam, race.grandmother(s, me, "friendly", 1.0, look=(0.1, -9.0, 1.0), grip=me.big(engine.GRIP))


def scene_3b():
    """From under the floor comes the big one, over her head."""
    s, m, b = at_market("bare-canoe")
    g = s.person("ba-ngoai", on=b, **race.NGOAI)
    at = (0.0, 1.55)
    z = b.floor(*at)
    q = g.stand(at=at, yaw=0, floor=z, width=0.44)
    q.lean(moves.ramp(q, -1, 0), -0.10)
    e = engine.fit(b, np.array([0.0, at[1] + 0.02, z + 1.80]), rot((0, 1, 0), 0.10))
    for side, x in (("l", 1), ("r", -1)):
        q.reach(side, e((x * 0.12, -0.05, 0.03)) - [0, 0, 0.02], palm=(0, 0, 1), fingers=(x * 0.5, 0.7, 0.1), pole=(x, -0.2, -0.3), shape="open")
    race.play(g, q, "brave", 1.0, (0.1, -6.0, 1.7), mouthPress=0.6, browDown=0.7)
    p = s.person("tam", on=b, **TAM)
    spot = (0.27, -0.70)  # seen from the side, so that his eyes can jump out towards her (fx_board.s3b)
    r = p.sit(at=spot, yaw=-122, floor=b.floor(*spot), seat=0.14, forward=0.42, spread=0.18, lean=-0.16, hands=None)
    here, way = moves.seen(spot, -122, b.floor(*spot))
    r.reach("l", here(0.20, -0.36, 0.30), palm=way(0, 0, -1), fingers=way(0, -1, -0.2), shape="grip")
    r.reach("r", here(-0.40, -0.12, 0.98), palm=way(0, -1, 0.1), fingers=way(-0.2, 0.1, 1), shape="open")
    race.play(p, r, "panicked", 1.0, (-0.75, 0.6, 1.25), jawOpen=0.75)
    b._own("old", engine.small(), race.xform(rot((1, 0, 0), 0.9) @ rot((0, 0, 1), 0.7), (-1.15, 2.7, 1.75)))
    for k, (x, y, h, a) in enumerate(((-0.70, 0.9, 1.05, 0.5), (0.85, 1.35, 0.95, -0.7), (0.62, 0.6, 1.60, 1.2))):
        d = race.Geo()
        race.timber.board(d, np.zeros(3), 0.13, 0.62, 0.022, 0)
        b._own(f"plank{k}", bl.mesh(f"plank{k}", d, [b.kit["deck"]]), race.xform(rot((0.3, 1, 0.2), a) @ rot((0, 0, 1), a * 2), (x, y, h)))
    cam, to = b.world((-0.75, -3.55, 1.05), NOW), b.world((0.25, 1.5, 1.42), NOW)
    s.lamp(b.world((-1.6, -2.6, 2.8), NOW), b.world((0, 1.4, 1.3), NOW), 1.2)
    return s.camera(cam, to, 45)


def scene_3c():
    """One pull at the cord."""
    s, m, b = at_market("bare-canoe")
    b.big = engine.fit(b)
    g = s.person("ba-ngoai", on=b, **race.NGOAI)
    at, yaw = (-0.12, 2.30), 62
    z = b.floor(*at)
    q = g.stand(at=at, yaw=yaw, floor=z, width=0.46)
    q.lean(moves.ramp(q, -1, 0), 0.12, side=-0.22)
    here, way = moves.seen(at, yaw, z)
    hand = np.array([0.12, 1.42, z + 1.12])
    q.reach("r", hand, palm=(0.2, 0.9, -0.2), fingers=(1, 0, 0.1), shape="grip")
    q.reach("l", b.big((0.02, -0.22, 0.60)), palm=(0, 0, -1), fingers=(0.2, 1, 0), shape="open")
    race.play(g, q, "shouting", 0.9, (0.4, -3.0, 1.2))
    c = race.Geo()
    race.timber.rope(c, race.timber.sag(b.big((0.0, -0.37, 0.17)), hand + [0, 0.03, 0], 0.015), 0.010, mat=0)
    b._own("cord", bl.mesh("cord", c, [b.kit["red"]]))
    cam, to = b.world((1.55, -1.25, 1.25), NOW), b.world((0.10, 2.9, 0.98), NOW)
    s.lamp(b.world((1.9, -0.6, 2.8), NOW), b.world((0, 2.3, 1.2), NOW), 1.2)
    return s.camera(cam, to, 50)


def scene_6a():
    """From the bank: here she comes."""
    s = race.canal(race.Track(half=4.6, bend=1.6, wave=120.0))
    race.green(s, -34, 60, homes=((-6, 1), (-22, -1), (30, 1)), clear=((8, 26, -1),))
    me, _ = ours(s, tam=False)
    crew(s, me)
    race.Rooster(s, me, V, me.big(engine.PROPELLER))
    bow = me.world((0, -4.2, 0.4), NOW)
    cam = np.array([-2.3, bow[1] + 5.0, 0.80])
    race.weeds(s, (bow[1] + 2.6, -3.4, 5))
    s.camera(move=lambda t: (cam, me.world((0.0, 1.6, 1.75), t), 42))
    return race.camera_blur(s, me)


def scene_6b():
    """And gone."""
    s = race.canal(race.Track(half=4.6, bend=1.6, wave=120.0))
    race.green(s, -10, 90, homes=((26, 1), (40, -1), (58, 1)), clear=((-4, 12, -1),))
    me, _ = ours(s, tam=False)
    crew(s, me)
    race.Rooster(s, me, V, me.big(engine.PROPELLER))
    stern = me.world((0, 4.0, 0.4), NOW)
    cam = np.array([-4.4, stern[1] - 9.6, 1.10])
    s.camera(move=lambda t: (cam, me.world((0.0, 7.0, 1.75), t), 54))
    return race.camera_blur(s, me)


BEND = dict(half=5.0, bend=6.5, wave=64.0, start=-2.0)


def scene_7a():
    """She takes the bend."""
    s = race.canal(race.Track(**BEND))
    race.green(s, -30, 70, homes=((40, 1), (54, -1)), clear=((2, 30, -1), (15, 30, 1)))
    me, _ = ours(s, tam=False, heel=0.42, slide=0.30)
    crew(s, me)
    race.Rooster(s, me, V, me.big(engine.PROPELLER), high=3.0, share=0.15)
    cam = me.world((1.7, -8.6, 0.0), NOW) * [1, 1, 0] + [0, 0, 1.0]
    s.camera(move=lambda t: (cam, me.world((0.0, 0.5, 1.05), t), 40))
    return race.camera_blur(s, me)


def scene_7b():
    """The bend through grandmother's eyes: Tam holds on for his life."""
    s = race.canal(race.Track(**BEND))
    race.green(s, -8, 110)
    me, _ = ours(s, tam=False, heel=0.30, slide=0.12)
    tam, g = crew(s, me)
    return race.through_eyes(s, me, vfov=90, eye=(0.04, 2.40, 1.18), shake=0.8, aim=lambda t: me.world((-0.42, -2.6, -0.16), t))


def scene_9():
    """The short cut under the washing line."""
    s = race.canal(race.Track(half=2.3, bend=0.8, wave=90.0))
    race.green(s, -6, 110, homes=((22, -1), (36, 1), (50, -1)), clear=((4, 17, 1),))
    s.exposure = 1.9
    me, tam = ours(s)
    y = eyes(me)[1]
    race.clothesline(s, y + 1.9, z=2.0, items=8)
    race.clothesline(s, y + 7.5, z=2.2, items=9, seed=5)
    things.shorts(me, (0.17, -2.42, 1.28), yaw=174)
    return race.through_eyes(s, me, tam)


def scene_10():
    """First over the line, and on."""
    s = race.canal(race.Track(half=5.2, bend=1.0, wave=160.0))
    race.green(s, -6, 150, homes=((46, -1), (64, 1), (92, -1)), clear=((10, 34, 1), (10, 34, -1)))
    y = V * NOW + 1.6
    names = ("chi-hai", "anh-tam", "ut", "di-bay", "lan", "chu-ba", "nam", "di-tu")
    place = race.jetty(s, 1, y + 4.5, y + 20, off=-2.6)
    race.crowd(s, place, 1, 0.75, names[:4], (0, y + 1, 1.2), start=5.4)
    race.podium(s, place(3.9, 0.2), 0.75, 1)
    place = race.jetty(s, -1, y + 5.0, y + 18, off=-2.6)
    race.crowd(s, place, -1, 0.75, names[4:], (0, y + 1, 1.2), seed=2, start=3.6)
    race.gate(s, y + 5.5, "ĐÍCH", z=3.9, half=2.5, h=1.2)
    race.confetti(s, (0, y + 4.0, 2.2), (6.5, 7.0, 4.0))
    me, tam = ours(s)
    return race.through_eyes(s, me, tam, aim=lambda t: (0.45, y + 13, 0.0))


def at_home(tam_at, tam_yaw):
    """The kitchen, the cooker, grandmother behind the table and Tam as the race left him."""
    s = race.canal(race.Track())
    floor = 1.25
    x, y = s.track.bank(1, 12.0, 1.2)
    race.green(s, -14, 60, homes=((34, 1), (44, -1)), clear=((6, 17.5, 1),))
    top, (cx, cy) = race.kitchen(s, (x, y), floor)
    bl.obj("pot", race.rice_cooker(lid=False), race.xform(None, (cx + 0.12, cy - 0.02, top)), lightgroup="glow")
    p = s.person("tam", clothes=[*race.vest(), *JEANS], head=dict(cast.CAST["tam"]["head"], style=("blown", {}), wear=[("lily", {})]))
    q = p.stand(at=(x + tam_at[0], y + tam_at[1]), yaw=tam_yaw, floor=floor, width=0.16)
    g = s.person("ba-ngoai", **race.NGOAI)
    at = (cx + 0.14, cy + 0.42)
    r = g.stand(at=at, yaw=0, floor=floor, width=0.14)
    here, way = moves.seen(at, 0, floor)
    r.reach("r", here(-0.17, -0.40, 1.16), palm=way(0.2, 0, -1), fingers=way(0.3, -1, -0.2), shape="grip")
    g.hold(race.cooker_lid(), "r", at=(0, 0.01, 0.055), turned=np.diag([1.0, -1.0, -1.0]))
    return s, (x, y, floor), (p, q), (g, r), np.array([cx + 0.12, cy, top + 0.12])


def scene_11():
    """The cooker was never plugged in."""
    s, (x, y, z), (p, q), (g, r), pot = at_home((-0.50, 0.46), 12)
    race.play(p, q, "deadpan", 1.0, (x + 0.1, y - 2.6, z + 1.5), eyeWide=0.6, eyeBlink=0.0, eyeSquint=0.0)
    race.play(g, r, "surprised", 0.55, pot, jawOpen=0.0)
    s.lamp((x + 1.2, y - 2.4, z + 2.9), (x, y + 1, z + 1.2), 1.1)
    return s.camera((x - 0.02, y - 2.55, z + 1.55), (x - 0.13, y + 1.0, z + 1.12), 50)


def scene_12():
    """And the rice stayed at the market."""
    s, (x, y, z), (p, q), (g, r), pot = at_home((-0.42, 1.52), 8)
    race.play(p, q, "crushed", 0.9, (x + 0.1, y - 2.6, z + 1.3))
    race.play(g, r, "caught", 1.0, (x + 0.2, y - 2.0, z + 1.35), jawOpen=0.22, mouthPress=0.0)
    s.lamp((x + 1.0, y - 1.6, z + 2.6), (x, y + 1.3, z + 1.3), 1.1)
    return s.camera((x + 0.10, y - 1.15, z + 1.50), (x - 0.10, y + 1.3, z + 1.30), 40)


def scene():
    return globals()[f"scene_{SHOT}"]()
