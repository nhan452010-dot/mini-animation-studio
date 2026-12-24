"""The floating market of Cai Rang as a ready-made setting: the lane between trading boats, buyers in small boats, the river front with
the road bridge behind it. The camera of its scenes stands near the origin and looks along +y.

    s = Scene(sky="hazy", wind=WIND)
    m = floating_market(s)
    s.camera(**VIEWS["lane"])

Where things lie was laid out after photographs of the real market; numbers on the boats are invented."""

from types import SimpleNamespace
import numpy as np
from .bank import River
from .pieces import SHED, TOWN

WIND = (0.9, -1.8)  # down the river, towards the camera
VIEWS = {
    "lane": dict(at=(0.15, -3.5, 3.45), to=(0.05, 20.0, 2.25), vfov=58.0),
    "low": dict(at=(1.6, 1.2, 1.15), to=(-1.2, 14.0, 1.75), vfov=52.0),
    "noodles": dict(at=(-0.9, 1.3, 1.45), to=(1.25, 5.2, 0.72), vfov=46.0),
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
    b.prop("plastic-bucket", (0.22, 1.35), variant=0)
    b.prop("plastic-bucket", (-0.24, 1.30), variant=2)
    b.prop("stool", (0, 0.32), variant=1)
    b.prop("crate", (0, 1.85), variant=1)
    b.prop("parasol", (0.43, 0.66), yaw=80)
    b.basket("greens", (-0.20, 0.90), 0.18, 0.15, 3)
    b.basket("tomato", (0.20, 0.90), 0.18, 0.15, 4)
    return b


def _coffee(s):
    b = s.boat("sampan", (-1.95, 23.6), 14, finish="green", length=5.0, load=0.3, seed=23)
    b.prop("kettle", (0.1, -0.3), yaw=-90)
    b.prop("kettle", (-0.2, -0.55), yaw=-70)
    b.prop("stove", (0, -0.9))
    b.prop("kettle", (0, -0.9, 0.17), yaw=-90)
    b.prop("crate", (0, -1.4), yaw=-90, variant=0)
    b.prop("crate", (0, -1.4, 0.23), yaw=-84, variant=1)
    b.prop("parasol", (0.4, 0.1), yaw=-60, variant=1)
    b.prop("plastic-bucket", (0.2, 1.0), variant=1)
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
