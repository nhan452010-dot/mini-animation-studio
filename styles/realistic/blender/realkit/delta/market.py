"""The floating market of Cai Rang as a ready-made setting: the lane between trading boats, buyers in small boats, the river front with
the road bridge behind it. The camera of its scenes stands near the origin and looks along +y.

    s = Scene(sky="hazy", wind=WIND)
    m = floating_market(s)
    p = crew(s, m)
    s.camera(**VIEWS["lane"])

Where things lie was laid out after photographs of the real market; numbers on the boats are invented."""

from types import SimpleNamespace
import numpy as np
from ..geo import rot
from ..people import acting, cast
from ..people.moves import seen as _seen, wave as _wave
from .bank import River
from .pieces import SHED, TOWN

WIND = (0.9, -1.8)  # down the river, towards the camera
VIEWS = {
    "lane": dict(at=(0.15, -3.5, 3.45), to=(0.05, 20.0, 2.25), vfov=58.0),
    "low": dict(at=(1.6, 1.2, 1.15), to=(-1.2, 14.0, 1.75), vfov=52.0),
    "noodles": dict(at=(-0.7, 1.7, 1.10), to=(1.15, 5.6, 1.12), vfov=46.0),
    "poles": dict(at=(-1.1, 3.2, 1.9), to=(-3.3, 9.5, 3.1), vfov=54.0),
    "above": dict(at=(-6.0, -16.0, 17.0), to=(1.0, 34.0, 0.0), vfov=50.0),
}
# the boats behind the first ones: place, yaw, cargo, finish, number, pole, length
ROWS = [
    ((-8.5, 17.6), 5, "watermelon", "dark", "CT - 08827", ["watermelon"] * 3, 14.0),
    ((-4.0, 35.5), 4, ["cabbage", "carrot"], "grey", "DT - 20415", ["cabbage", "carrot", "cabbage", "tomato"], 13.0),
    ((8.95, 21.3), -7, "coconut", "blue", "ST - 03378", ["coconut"] * 5, 14.0),
    ((5.6, 40.5), -4, ["jicama", "onion"], "pale", "HG - 09951", ["jicama", "onion", "jicama"], 13.5),
    ((-7.75, 36.8), 3, "pomelo", "grey", "VL - 04402", ["pomelo"] * 4, 14.0),
    ((-4.6, 57.0), 0, "potato", "dark", "CT - 15560", ["potato", "cassava", "potato", "potato", "cassava"], 14.0),
    ((9.35, 42.2), -5, "dragonfruit", "teal", "TG - 06613", ["dragonfruit"] * 3, 13.0),
    ((6.2, 66.0), -4, ["orange", "mango"], "dark", "CT - 02219", ["orange", "mango", "orange", "mango"], 14.0),
    ((-8.4, 58.4), 1, "cassava", "grey", "AG - 17350", ["cassava"] * 5, 14.0),
    ((-5.0, 84.0), 0, "pineapple", "blue", "HG - 01187", ["pineapple"] * 3, 14.0),
    ((10.0, 67.4), -5, "watermelon", "pale", "VL - 08034", ["watermelon"] * 4, 14.0),
    ((3.6, 108.0), 0, "pumpkin", "grey", "CT - 09006", ["pumpkin"] * 5, 14.0),
]
HOUSE = ("ghe-house", "ghe-open", "ghe-awning")
RAFTS = [
    ((-1.9, 4.4), 8, 0.5), ((-1.3, 9.3), 5, 0.45), ((3.4, 9.6), 6, 0.5), ((-7.4, 12.0), 9, 0.9), ((-1.7, 18.6), 4, 0.4),
    ((8.4, 24.0), 12, 1.2), ((-1.8, 41.0), 9, 1.1), ((2.5, 27.0), 3, 0.3), ((-1.6, 55.0), 10, 1.4), ((20.0, 60.0), 40, 3.5),
    ((-30.0, 70.0), 40, 5.0), ((0.5, 84.0), 8, 1.2), ((3.6, 3.0), 5, 0.5),
]  # fmt: skip


def floating_market(s, banks=True):
    """Fill a scene with the market. Returns its boats by name: pineapple, pumpkin (large, left and right of the lane), noodles, coffee
    (hawkers), buyer, rower, canoe, rows (the boats behind) and rowers (small boats far away)."""
    river = River()
    s.ground("mud", height=river.height, grass=0).water("river")
    m = SimpleNamespace(river=river)
    m.pineapple = s.boat("ghe-awning", (-4.55, 15.6), 6, "pineapple", 0.62, None, "CT - 03609", "grey", load=0.55, seed=0)
    m.pineapple.pole(["pineapple"] * 4, height=5.2, lean=(0.07, -0.03))
    m.pumpkin = s.boat("ghe-open", (5.05, 19.2), -8, ["pumpkin", "potato"], 0.95, None, "VL - 11043", "pale", load=0.55, seed=1)
    m.pumpkin.pole(["pumpkin", "pumpkin", "potato", "pumpkin"], height=5.0, lean=(-0.26, -0.04))
    m.noodles = _noodles(s)
    m.rower = s.boat("sampan", (-0.45, 12.15), 52, load=0.3, speed=0.7, seed=21)
    m.rower.heap("cabbage", -0.75, 0.55, 0.16, 5)
    m.rower.heap("greens", -1.65, -0.85, 0.16, 6)
    m.buyer = s.boat("sampan", (2.35, 14.2), 8, finish="teal", length=5.0, load=0.3, seed=22)
    m.buyer.heap("pumpkin", -0.9, 0.5, 0.16, 9)
    m.coffee = _coffee(s)
    m.canoe = s.boat("canoe", (0.62, 33.0), -1, finish="blue", speed=3.4, seed=31)
    m.canoe.heap("coconut", -1.6, 1.2, 0.12, 4)
    m.rows = []
    for j, (at, yaw, cargo, finish, number, pole, length) in enumerate(ROWS):
        low = 0.35 + 0.15 * (j * 7 % 3)
        b = s.boat(
            HOUSE[j % 7 % 3], at, yaw, cargo, 0.55 + 0.1 * (j % 3), None, number, finish, length, low, j % 5 in (1, 2, 4), seed=j + 2
        )
        m.rows.append(b.pole(pole, height=4.3 + 0.3 * (j % 4)))
    m.rowers = []
    for j, (at, yaw, cargo) in enumerate((((-1.25, 31.2), -4, "greens"), ((2.0, 51.0), 30, "pomelo"), ((0.2, 68.0), -10, "cabbage"))):
        b = s.boat("sampan", at, yaw, finish=("grey", "teal", "dark")[j], length=5.0, load=0.3, speed=0.4, seed=25 + j)
        b.heap(cargo, -1.1, 0.5, 0.16, j)
        m.rowers.append(b)
    for at, n, spread in RAFTS:
        s.hyacinth(at, n, spread)
    if banks:
        river_front(s, river)
    return m


def _noodles(s):
    """The hu tieu boat: two stoves with pots, bowls, a glass case and a parasol over the cook, whose stool is in the middle."""
    b = s.boat("sampan", (1.55, 6.1), -66, finish="dark", length=5.6, load=0.6, seed=20)
    top = b.hull.top
    b.prop("stove", (0.05, -0.50))
    b.prop("noodle-pot", (0.05, -0.50, 0.17))
    b.prop("stove", (-0.10, -1.0))
    b.prop("lidded-pot", (-0.10, -1.0, 0.17))
    b.prop("glass-case", (0, -1.60, top + 0.02))
    b.prop("serving-board", (0.12, -0.10, top - 0.043))
    b.prop("bowls", (0.36, -0.10, top - 0.02))
    b.prop("bowls", (0.16, -0.10, top - 0.02))
    b.prop("plastic-bucket", (0.02, 1.32), variant=0)
    b.prop("stool", (0, 0.32), variant=1)
    b.prop("crate", (0, 1.76, 0.02), yaw=90, variant=1, scale=0.8)
    b.prop("plastic-bucket", (0.01, 1.78, 0.20), variant=2, scale=0.9)
    b.prop("parasol", (0.32, 0.62), yaw=80)
    b.basket("greens", (-0.18, 0.90), 0.17, 0.15, 3)
    b.basket("tomato", (0.17, 0.92), 0.17, 0.15, 4)
    return b


def _coffee(s):
    b = s.boat("sampan", (-1.95, 23.6), 14, finish="green", length=5.0, load=0.3, seed=23)
    b.prop("kettle", (0.1, -0.3), yaw=-90)
    b.prop("kettle", (-0.2, -0.55), yaw=-70)
    b.prop("stove", (0, -0.9))
    b.prop("kettle", (0, -0.9, 0.17), yaw=-90)
    b.prop("crate", (0, -1.36, 0.02), yaw=-90, variant=0, scale=0.85)
    b.prop("crate", (0, -1.36, 0.24), yaw=-84, variant=1, scale=0.85)
    b.prop("parasol", (0.35, 0.1), yaw=-60, variant=1)
    b.prop("plastic-bucket", (0.10, 1.0), variant=1)
    return b


def river_front(s, river, length=330.0, bridge=300.0, seed=3):
    """Both banks: sheds on stilts, town houses, gaps with nipa and trees; a road bridge at y = bridge and woods behind it."""
    rng = np.random.default_rng(seed)
    any_yaw = lambda: rng.uniform(0, 360)
    for side in (1, -1):
        edge = lambda y: float(river.edge(side, y))

        def row(name, i, width, y, back):
            at = side * (edge(y + 3.0) - 0.6 + back), y + width / 2
            s.house(name, at, yaw=-90 * side + rng.normal(0, 1.7), variant=i)

        def plant(name, variants, y, near, far, reach, lo, hi):
            at = side * (edge(y + 3.0) + rng.uniform(near, far)), y + rng.uniform(*reach)
            s.tree(name, at, any_yaw(), rng.uniform(lo, hi), rng.integers(variants))

        y = -8.0
        while y < length:
            kind = rng.uniform()
            if kind < 0.78:
                i = int(rng.integers(9))
                row("river-shed", i, SHED[i], y, rng.uniform(-0.5, 0.8))
                y += SHED[i] + rng.uniform(-0.1, 0.35)
            elif kind < 0.88:
                i = int(rng.integers(5))
                row("town-house", i, TOWN[i][0], y, 0.9)
                y += TOWN[i][0] + 0.3
            else:
                for _ in range(4):
                    plant("nipa", 4, y, -1.2, 1.2, (0, 5), 0.8, 1.25)
                plant("coconut", 4, y, 2, 6, (1, 4), 0.9, 1.2)
                y += 5.0
            if rng.uniform() < 0.62:
                i = int(rng.integers(5))
                row("town-house", i, TOWN[i][0], y + rng.uniform(-3, 3), rng.uniform(8.5, 11.0))
            if rng.uniform() < 0.30:
                plant("coconut", 4, y, 8, 20, (-4, 4), 1.0, 1.35)
            if rng.uniform() < 0.8:
                plant("bank-tree", 3, y, 10, 32, (-4, 4), 0.9, 1.4)
    if bridge:
        s.house("road-bridge", (-9.0, bridge), yaw=3)
        for _ in range(170):
            x = rng.uniform(-150, 130)
            s.tree("bank-tree", (x, bridge + rng.uniform(45, 120) + abs(x) * 0.1, 0.5), any_yaw(), rng.uniform(1.0, 1.7), rng.integers(3))


# ---------------------------------------------------------------- the people on board
UPRIGHT = np.array([[0, 0, 1.0], [0, -1, 0], [1, 0, 0]])  # a thing in a right fist that points at the person's left stands as it was made


def passes(p, at, yaw, z=None, period=3.0):
    """Stands and passes things on with both hands. Give it something with p.hold(mesh, "both")."""
    z = p.boat.floor(*at) if z is None else z
    here, way = _seen(at, yaw, z)
    m = p.stand(at=at, yaw=yaw, floor=z, width=0.15, step=0.10)
    a, k = _wave(m, period), p.sk["upperarm_l"][2] / 1.30
    m.lean(1 + 0 * a, pitch=0.10).sway(0.6, 1)
    for s, x in (("l", 1), ("r", -1)):
        goal = here(x * 0.11, -0.40 - 0.06 * a, k * (1.04 + 0.12 * a))
        m.reach(s, goal, palm=way(-x, 0.1, 0.25), fingers=way(-x * 0.1, -1, 0.15), shape="claw")
    return m


def sorts(p, at, yaw, z=None, period=2.6):
    """Squats in front of the goods and turns them over with both hands."""
    z = p.boat.floor(*at) if z is None else z
    here, way = _seen(at, yaw, z)
    m = p.squat(at=at, yaw=yaw, floor=z)
    a = _wave(m, period)
    m.reach("l", here(0.15 + 0.03 * a, -0.44, 0.16 + 0.05 * a), palm=way(-0.4, 0, -1), fingers=way(0, -1, -0.4), shape="claw")
    m.reach("r", here(-0.14, -0.42 - 0.04 * a, 0.19 - 0.05 * a), palm=way(0.4, 0, -1), fingers=way(0, -1, -0.4), shape="claw")
    return m.look(here(0.05, -0.55, 0.1))


def shows(p, at, yaw, z=None, period=3.4):
    """Stands and points out the goods with an open hand, the other on the hip."""
    z = p.boat.floor(*at) if z is None else z
    here, way = _seen(at, yaw, z)
    m = p.stand(at=at, yaw=yaw, floor=z, width=0.13, step=0.04)
    a, k = _wave(m, period), p.sk["upperarm_l"][2] / 1.30
    m.sway(1.0, 4)
    m.reach("r", here(-0.22 - 0.03 * a, -0.46, k * (1.20 + 0.05 * a)), palm=way(0.5, 0, 1), fingers=way(-0.2, -1, 0.1), shape="open")
    return m


def rests(p, at, yaw, z=None, seat=0.27):
    """Sits on a stool with the hands on the thighs."""
    z = p.boat.floor(*at) if z is None else z
    return p.sit(at=at, yaw=yaw, floor=z, seat=seat, forward=0.34, spread=0.15).sway(0.7, 3).breathe()


def cooks(p, at, yaw, z=None, period=2.4):
    """Sits behind the pot and ladles soup into a bowl. Give it p.hold(ladle, "r", turned=UPRIGHT) and p.hold(bowl, "l")."""
    z = p.boat.floor(*at) if z is None else z
    here, way = _seen(at, yaw, z)
    m = p.sit(at=at, yaw=yaw, floor=z, seat=0.26, forward=0.30, spread=0.20, lean=0.22, hands=None)
    a = _wave(m, period)
    m.reach("l", here(0.17, -0.42, 0.50), palm=way(0, 0, 1), fingers=way(-0.8, -1, 0), shape="open")
    m.reach("r", here(-0.10 + 0.02 * a, -0.55 + 0.03 * a, 0.68 + 0.05 * a), palm=way(1, 0, 0), fingers=way(0, -1, 0), shape="grip")
    return m.look(here(0.0, -0.8, 0.35)).look(here(1.2, -4.0, 1.1), 1.6, 4.2, ease=0.5)


def steers(p, at, yaw, z=None):
    """Sits at the stern with a hand on the tiller of the long-tail engine behind."""
    z = p.boat.floor(*at) if z is None else z
    here, way = _seen(at, yaw, z)
    m = p.sit(at=at, yaw=yaw, floor=z, seat=0.26, forward=0.36, spread=0.16, lean=0.05)
    return m.reach("r", here(-0.22, 0.12, 0.54), palm=way(0.2, 0, -1), fingers=way(-0.5, 0.8, -0.2), shape="grip").breathe()


def crew(s, m, far=True, close=("chi-hai",)):
    """People for floating_market: who sells, buys, cooks and rows. Returns them by name. far: also some in the boats behind. close: who
    is near the camera and gets full detail, which takes half a gigabyte of memory for each of them."""
    who = SimpleNamespace()

    def takes_part(name, boat, make, *where, mood="friendly", look=None, hold=(), key=None, **how):
        p = s.person(name, on=boat, detail=int(name in close and not key), **how)
        q = boat.row(p) if make is None else make(p, *where)
        for h in hold:
            p.hold(*h[:2], **(h[2] if len(h) > 2 else {}))
        if look is not None:
            q.look(boat.here(look))
        face = acting.Face(q.t, seed=len(s.people)).look(q.gaze).feel(mood, amount=0.7)
        p.act(q, face, floor=where[2] if len(where) > 2 else None)
        setattr(who, key or name.replace("-", "_"), p)
        return p

    fruit = lambda kind, i=0: s.goods(kind)[i]
    shade = lambda name, ribbon: dict(cast.CAST[name]["head"], wear=[("non-la", dict(ribbon=ribbon))])
    eye = (0.0, -2.0, 2.6)  # about where the cameras are

    b = m.pineapple
    x, y, z = b.spot("bow")
    lying = rot((0, 1, 0), 1.35) @ np.diag([0.94] * 3)
    takes_part("anh-bay", b, passes, (x - 0.10, y - 0.05), 31, look=(-0.45, 12.1, 1.2), hold=[(fruit("pineapple"), "both", dict(at=(-0.10, 0, 0), turned=lying))])  # fmt: skip
    takes_part("di-tu", b, sorts, (0.55, -b.hull.hold["x1"] + 0.55), -29, b.hull.top + 0.34, mood="neutral")
    b = m.pumpkin
    x, y, z = b.spot("bow")
    takes_part("chu-ba", b, shows, (x + 0.12, y), -26, look=eye, mood="happy")
    x, y, z = b.spot("house")
    takes_part("ba-ngoai", b, rests, (-0.45, y - 0.06), 11, look=eye)
    b = m.noodles
    kit = [(s.piece("ladle"), "r", dict(turned=UPRIGHT)), (s.piece("bowl"), "l", dict(at=(0, 0, 0.004)))]
    takes_part("chi-hai", b, cooks, (0.0, 0.32), 0, hold=kit)
    takes_part("ut", m.rower, None, look=(3.0, -2.0, 1.4))
    b = m.buyer
    takes_part("anh-tam", b, passes, (0.0, -1.25), 77, look=(4.2, 15.5, 2.6), hold=[(fruit("pumpkin", 1), "both")])
    takes_part("di-bay", b, rests, (0.0, 1.72), 0, None, 0.24, look=(3.6, 15.0, 2.4))
    takes_part("lan", m.coffee, rests, (0.0, 0.5), 0, None, 0.24, look=eye, head=shade("lan", cast.WHITE))
    b = m.canoe
    helmsman = (0.02, -b.hull.engine[0] - 0.35)
    takes_part("nam", b, steers, helmsman, 0, head=dict(cast.CAST["nam"]["head"], wear=[("cap", dict(colour=cast.KHAKI))]))
    if far:
        cast_of_rows = ("chu-ba", "di-tu", "anh-bay", "di-bay", "chi-hai", "ut", "anh-tam")
        for j, b in enumerate(m.rows[:7]):
            x, y, _ = b.spot("bow")
            way = (-1) ** j
            make = (shows, sorts, passes, sorts, shows, shows, passes)[j]
            takes_part(cast_of_rows[j * 3 % 7], b, make, (-0.15 * way, y), 29 * way, key=f"trader{j}")
        for j, b in enumerate(m.rowers):
            takes_part(("di-bay", "ut", "chi-hai")[j], b, None, key=f"rower{j}")
    return who


# ---------------------------------------------------------------- the market as the place of a story
SMALL = ("noodles", "buyer", "rower", "canoe")  # boats in the lane between the camera and the large ones


def stage(s, keep=(), traders=(0, 1, 2, 3), rowers=(0,)):
    """The market with room in front for a story: small boats that are not in `keep` lie behind the camera, a few people trade and row in
    the boats behind. traders, rowers: which of them; each costs memory and a little time. Large boats at the front: m.pineapple (left)
    and m.pumpkin (right), both without people."""
    m = floating_market(s)
    for i, name in enumerate(SMALL):
        if name not in keep:
            getattr(m, name).move_to((30.0 * (-1) ** i, -60.0 - 12 * i), 0)
    names, make = ("chu-ba", "di-tu", "anh-bay", "di-bay", "chi-hai", "ut", "anh-tam"), (shows, sorts, passes, sorts, shows, shows, passes)
    m.people = []
    for j in traders:
        b, way = m.rows[j], (-1) ** j
        p = s.person(names[j * 3 % 7], on=b, detail=0)
        m.people.append(p.perform(make[j](p, (-0.15 * way, b.spot("bow")[1]), 29 * way), ("friendly", None, None, 0.7)))
    for j in rowers:
        p = s.person(("di-bay", "ut", "chi-hai")[j], on=m.rowers[j], detail=0)
        m.people.append(p.perform(m.rowers[j].row(p), ("friendly", None, None, 0.7)))
    return m


def skiff(s, at, yaw, speed=0.0, seed=24):
    """An empty small boat with room for two to stand: where a hero of the story comes along."""
    return s.boat("sampan", at, yaw, load=0.3, speed=speed, seed=seed)
