"""A shot of a story at the floating market, made from the library alone: a buyer in a small boat asks, the trader names the price.

Copy this file to begin a shot of your own; docs/CLIPS.md explains the steps."""

from realkit import Scene, shots
from realkit.delta.market import WIND, skiff, stage
from realkit.people import moves


def scene():
    s = Scene(sky="hazy", seconds=3.0, wind=WIND, size=(1080, 1920))
    m = stage(s, traders=(1, 3), rowers=(0,))  # the market, with room in front

    b = m.pineapple.without("anchor")  # the trader's boat
    x, y, _ = b.spot("bow")
    a = skiff(s, (-1.2, 8.1), 25)  # the buyer's boat
    spot = a.spot("middle") - [0, 0.4, 0]

    bay = s.person("anh-bay", on=b)
    q = bay.stand(at=(x + 0.55, y - 0.35), yaw=moves.aim((x + 0.55, y - 0.35), b.here((0.2, 2.0, 0))), width=0.14)
    q.sway(1.0, 2).look(b.here((-1.0, 7.6, 1.6)))
    moves.on_hips(q, sides="l")
    moves.count_two(q, 0.9, 1.9)
    moves.offer(q, 2.1)
    bay.perform(q, ("happy", None, None, 1.3))

    tam = s.person("tam", on=a)
    r = tam.stand(at=spot[:2], yaw=moves.aim(spot, a.here((0.9, 3.0, 0))), width=0.14).sway(0.8, 4)
    r.look(a.here(bay.eyes())).look(a.here((0.6, 2.8, 1.5)), 1.5, 9)  # to the trader, then to us
    moves.on_heart(r, 1.4)
    tam.perform(r, ("enchanted", None, 1.1), ("caught", 1.3))

    s.lamp(**shots.key(tam.eyes(), 0.5)).lamp(**shots.key(bay.eyes(), 1.6))  # his face lies in the shadow of the cap
    return s.camera(**shots.past(tam.eyes(), bay.eyes()))
