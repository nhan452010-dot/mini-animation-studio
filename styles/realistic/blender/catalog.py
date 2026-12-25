"""Contact sheets of the library: one small picture per item, to check a change and to choose from.

    python catalog.py buildings trees props waters skies effects --out sheets/
    python catalog.py river-houses boats goods headwear people portraits faces hands gestures --out sheets/

Tiles are kept in $REALISTIC_WORK/catalog; delete one, or pass --fresh, to make it again."""

import argparse, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from realkit import effects, sky, water
from realkit.delta import craft, goods, pieces
from realkit.geo import smooth
from realkit.native import WORK
from realkit.people import acting, cast, headwear, moves, rig
from realkit.scene import BUILDINGS, PROPS, TREES, Scene

TILE = (720, 900)


def building(name):
    hx, hy = BUILDINGS[name]
    tall = {"church": 25, "windmill": 20}.get(name, 9)
    s = Scene(sky="morning", size=TILE, clear=4000)
    s.ground("meadow", grass=9000, reach=40)
    d = max(hx * 3.1, tall * 1.45)
    s.house(name, at=(0 if name != "church" else -5, 20), yaw=-24, chimney=name in ("cottage", "farmhouse"))
    return s.camera(at=(0, 20 - d - hy, 1.7), to=(0, 20, tall * 0.43), vfov=42)


def river(seconds=2.0):
    """A brown river with its far bank from y = 17 on."""
    s = Scene(sky="hazy", size=TILE, seconds=seconds, wind=(0.9, -1.8))
    s.ground("mud", height=lambda x, y: -2.2 + 3.2 * smooth(14, 24, y + np.sin(x * 0.4)), grass=9000, reach=60).water("river")
    return s


def river_house(name):
    s = river()
    if name == "road-bridge":
        s.ground("mud", height=lambda x, y: -4 + 6 * smooth(48, 75, np.abs(x)), grass=0).water("river")
        s.house(name, at=(0, 90))
        return s.camera(at=(-9, 0, 5), to=(4, 90, 13), vfov=52)
    s.house(name, at=(0, 17))
    s.tree("coconut", at=(-6.0, 24), variant=1)
    s.tree("nipa", at=(5.4, 16.6))
    return s.camera(at=(-4.0, 0, 1.9), to=(0, 17, pieces.HOUSES[name].height * 0.46), vfov=44)


def boat(name):
    s = river()
    trading = name.startswith("ghe")
    cargo = {"ghe-awning": "pineapple", "ghe-house": "watermelon", "ghe-open": ["pumpkin", "potato"]}.get(name, "cabbage")
    d = {"sampan": 7.0, "canoe": 10.0}.get(name, 17.0)
    b = s.boat(name, (-0.12 * d, d), 38, cargo, 0.7 if trading else 0.16, seed=1, load=0.5)
    if trading:
        b.pole([cargo if isinstance(cargo, str) else cargo[0]] * 4)
    return s.camera(at=(0, 0, 1.2 + 0.12 * d), to=(0, d, 1.4 if trading else 0.2), vfov=50 if trading else 44)


def goods_of(name):
    """A small boat full of them, seen from the bank."""
    s = river()
    s.boat("sampan", (0, 4), 90, seed=1, load=0.5).heap(name, -0.75, 0.75, 0.20)
    return s.camera(at=(0, 1.75, 1.75), to=(0, 3.95, 0.28), vfov=36)


def tree(name):
    h = TREES[name]
    s = Scene(sky="morning", size=TILE)
    s.ground("meadow", grass=9000, reach=30)
    s.tree(name, at=(0, 14))
    return s.camera(at=(0, 14 - max(3.2, h * 1.75), min(1.7, h * 0.8)), to=(0, 14, h * 0.5), vfov=42)


def prop(name):
    s = Scene(sky="morning", size=TILE)
    if name in pieces.PROPS:
        p = pieces.PROPS[name]
        s.ground("earth", grass=0, hills=0)
        s.prop(name, at=(0, 6, 0.27) if name == "ladle" else (0, 6), yaw=25)
        k = 3.0 * max(*p.foot, 0.6 * p.height)
        return s.camera(at=(0, 6 - k * 1.3, 0.8 * k), to=(0, 6, p.height * 0.45), vfov=42)
    s.ground("earth", grass=20000, reach=14)
    s.prop(name, at=(0, 6), yaw=25)
    k = {"bucket": 1.0, "barrel": 1.8, "logs": 1.9, "haystack": 6.0, "well": 4.6}.get(name, 5.4)
    return s.camera(at=(0, 6 - k, 0.55 + k * 0.22), to=(0, 6, k * 0.19), vfov=42)


def shore(x, y):
    bank = -2.6 + 3.4 * smooth(26, 46, y + 3 * np.sin(x * 0.09)) + 2 * smooth(44, 110, y)
    return bank + 75 * smooth(130, 620, y + 60 * np.sin(x * 0.011 + 1))


def waters(name):
    s = Scene(sky="golden", size=TILE, wind=(1.6, -1.2))
    if name == "sea":
        s.ground("sand", height=lambda x, y: -12.0 + 0.0 * x, grass=0).water(name, 0.0)
        return s.camera(at=(0, 0, 3.4), to=(0, 40, 4.4), vfov=40)
    s.ground("meadow", height=shore, grass=6000, reach=75).water(name, 0.0)
    s.house("cottage", at=(4, 50), yaw=-15)
    s.tree("oak", at=(-8, 51))
    s.tree("poplar", at=(14, 56))
    s.woods(lambda x, y: y > 150 + 40 * np.sin(x * 0.03), n=900, area=(-160, 160, 110, 420))
    return s.camera(at=(0, 0, 2.2), to=(0, 40, 2.4), vfov=36)


def skies(name):
    s = Scene(sky=name, size=TILE)
    s.ground("meadow", grass=9000, reach=50)
    s.house("cottage", at=(4.5, 24), yaw=-18, lit=name in ("dusk", "moonlight"))
    s.tree("oak", at=(-6, 26))
    return s.camera(at=(0, 0, 1.7), to=(0, 24, 7.2), vfov=58)


def effect(name):
    s = Scene(
        sky="storm" if name in ("roof-fire", "wildfire", "window-fire") else "dusk" if name == "campfire" else "morning",
        size=TILE,
        wind=(1.4, 0.3),
    )
    s.ground("dry-grass" if name == "wildfire" else "earth" if name in ("dust-burst", "campfire") else "meadow", grass=9000, reach=60)
    if name == "campfire":
        s.prop("logs", at=(0, 6))
        s.effect(name, at=(0, 6))
        return s.camera(at=(0, 1.6, 1.3), to=(0, 6, 0.62), vfov=34)
    if name == "roof-fire":
        s.house("cottage", at=(0, 24), yaw=-15, burnt=0.9, fire=True)
        return s.camera(at=(0, 3, 1.7), to=(0, 24, 7), vfov=52)
    if name == "window-fire":
        s.house("cottage", at=(0, 15), yaw=0)
        [s.effect(name, at=(x, 12.25, s.z(0, 15) + 1.15), offset=x + 2) for x in (-1.7, 1.7)]
        return s.camera(at=(0, 3, 1.7), to=(0, 15, 2.6), vfov=42)
    if name == "chimney-smoke":
        s.house("cottage", at=(0, 20), yaw=-15, chimney=True)
        return s.camera(at=(0, 3, 1.7), to=(1.5, 20, 8), vfov=44)
    if name == "smoke-column":
        s.effect(name, at=(-8, 260, -9))
        s.tree("oak", at=(8, 26))
        return s.camera(at=(0, 0, 1.7), to=(0, 260, 62), vfov=48)
    if name == "wildfire":
        [s.effect(name, at=(x, 24 + abs(x) * 0.1), offset=x * 0.3 + 3, mirror=i % 2 == 1) for i, x in enumerate((-9, 0, 9))]
        return s.camera(at=(0, 4, 1.7), to=(0, 24, 4), vfov=46)
    s.effect(name, at=(0, 18))
    return s.camera(at=(0, 3, 1.7), to=(0, 18, 1.6), vfov=42)


def studio(name, **changes):
    """Someone on bare earth in soft light, for a picture. changes: to their entry in the cast."""
    s = Scene(sky="overcast", size=TILE, seconds=0.5, wind=(0.5, 0.2))
    s.ground("earth", grass=0, hills=0)
    s.woods(lambda x, y: y > 40, n=300, area=(-90, 90, 40, 120))
    s.lamp(at=(-1.4, -0.6, 2.2), to=(0, 3, 1.3), strength=1.3)
    return s, s.person(name, **changes)


def person(name):
    s, p = studio(name)
    m = p.stand(at=(0, 3.6), yaw=-18).breathe().look((-0.2, 0, 1.4)).plant().fingers()
    p.act(m, acting.Face(m.t, seed=3, blinks=0).look(m.gaze).feel("friendly", amount=0.6))
    return s.camera(at=(0, 0, 1.2), to=(0, 3.6, 0.87), vfov=30)


def portrait(name, **changes):
    s, p = studio(name, **changes)
    m = p.stand(at=(0, 3), yaw=-18).look((0, 0, 1.5)).plant()
    e = m.eyes().mean(0)
    p.act(m, acting.Face(m.t, seed=3, blinks=0).look(m.gaze).feel("friendly", amount=0.6))
    return s.camera(at=(0, 1.55, e[2] + 0.02), to=(0, 3, e[2] - 0.05), vfov=21)


def hat(name):
    who = {"cap": "nam", "khan-ran": "ba-sau"}.get(name, "lan")
    return portrait(who, head=dict(cast.CAST[who]["head"], wear=[(name, {})]))


def mood(name):
    s, p = studio("lan" if list(acting.MOODS).index(name) % 2 else "nam")
    m = p.stand(at=(0, 3)).look((0, 0, 1.5)).plant()
    e = m.eyes().mean(0)
    p.act(m, acting.Face(m.t, seed=3, blinks=0).look(m.gaze).feel(name))
    return s.camera(at=(-0.25, 1.75, e[2] + 0.02), to=(0, 3, e[2] - 0.02), vfov=17)


def hand(name):
    s, p = studio("nam")
    m = p.stand(at=(0, 3))
    c = np.array([-0.16, 2.52, s.z(0, 3) + 1.18])
    m.reach("r", c, palm=(0.5, -0.8, 0.1), fingers=(0.25, 0.1, 1), shape=name).plant()
    p.act(m)
    return s.camera(at=c + [0.12, -1.1, 0.12], to=c + [0, 0, 0.06], vfov=17)


def gesture(name):
    s, p = studio("anh-bay" if list(moves.GESTURES).index(name) % 2 else "tam")
    if name == "hug-knees":
        m = p.sit(at=(0, 3.4), yaw=-12, seat=0.05, forward=0.36, spread=0.10, lean=0.32, hands=None)
    else:
        m = p.stand(at=(0, 3.4), yaw=-12)
    if name == "weigh":
        for side, i in (("r", 0), ("l", 1)):
            p.hold(s.goods("orange")[i], side, at=(0, 0.02, 0.035))
    moves.GESTURES[name][1](p, m)
    p.perform(m, "friendly", blinks=0)
    if off := m.misses():
        print(f"{name}: hands off their goal {off}", flush=True)
    return s.camera(at=(0, -0.3, 1.25), to=(0, 3.4, 0.45 if name == "hug-knees" else 0.98), vfov=33)


SHEETS = {
    "people": (cast.CAST, person, 0.2),
    "portraits": (cast.CAST, portrait, 0.2),
    "faces": (acting.MOODS, mood, 0.2),
    "hands": (rig.HANDS, hand, 0.2),
    "gestures": (moves.GESTURES, gesture, 0.2),
    "headwear": (headwear.WEAR, hat, 0.2),
    "buildings": ([k for k in BUILDINGS if k not in pieces.HOUSES], building, 1.0),
    "river-houses": (pieces.HOUSES, river_house, 1.0),
    "boats": (craft.BOATS, boat, 1.0),
    "goods": (goods.KINDS, goods_of, 1.0),
    "trees": (TREES, tree, 1.0),
    "props": (PROPS, prop, 1.0),
    "waters": (water.WATERS, waters, 1.0),
    "skies": (sky.SKIES, skies, 1.0),
    "effects": (effects.EFFECTS, effect, 3.0),
}


def main():
    from PIL import Image, ImageDraw, ImageFont

    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("sheets", nargs="+", choices=SHEETS)
    a.add_argument("--out", default=".")
    a.add_argument("--only")
    a.add_argument("--fresh", action="store_true")
    a.add_argument("--scale", type=float, default=0.6)
    a.add_argument("--spp", type=int, default=20)
    a = a.parse_args()
    os.makedirs(a.out, exist_ok=True)
    os.makedirs(f"{WORK}/catalog", exist_ok=True)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 20)
    except OSError:
        font = ImageFont.load_default(20)
    for sheet in a.sheets:
        items, make, t = SHEETS[sheet]
        names = [k for k in items if not a.only or k in a.only.split(",")]
        tiles = []
        for k in names:
            f = f"{WORK}/catalog/{sheet}_{k}.png"
            if a.fresh or not os.path.exists(f):
                t0 = time.time()
                Image.fromarray(make(k).picture(0.5 if k == "dust-burst" else t, a.scale, a.spp)).save(f)
                print(f"{sheet}/{k}: {time.time() - t0:.0f} s", flush=True)
            tiles.append(Image.open(f))
        w, h = tiles[0].size
        n = (6 if len(tiles) == 6 else 5 if len(tiles) > 8 else 4) if len(tiles) > 3 else len(tiles)
        rows = -(-len(tiles) // n)
        o = Image.new("RGB", (n * (w + 8) + 8, rows * (h + 38) + 8), (18, 18, 20))
        d = ImageDraw.Draw(o)
        for i, (k, im) in enumerate(zip(names, tiles)):
            x, y = 8 + i % n * (w + 8), 8 + i // n * (h + 38)
            o.paste(im, (x, y))
            d.text((x + 4, y + h + 5), k, font=font, fill=(225, 225, 225))
        o.save(f"{a.out}/{sheet}.jpg", quality=90)
        print(f"{a.out}/{sheet}.jpg", flush=True)


if __name__ == "__main__":
    main()
