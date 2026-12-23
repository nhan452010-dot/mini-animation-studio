"""Demo of the library: a lit cottage at a lake in the blue hour, with a camp fire, chimney smoke and the fire mirrored in the water."""

import numpy as np
from realkit import Scene
from realkit.geo import fbm, smooth
from realkit.ground import rolling


def land(x, y):
    """A bay in front of the camera, a bank behind it, hills far away."""
    shore = 11.5 + 1.6 * np.sin(x * 0.16 + 0.6) + 0.8 * fbm(np.stack([x * 0.25, y * 0 + 2, x * 0], -1), 3)
    return (
        -1.6
        + 1.75 * smooth(-3.5, 1.2, y - shore)
        + 1.5 * smooth(2, 22, y - shore)
        + rolling(x, y, 0.8, 2.0) * smooth(0, 30, y - shore)
        + 26 * smooth(90, 420, y)
    )


def scene():
    s = Scene(sky="dusk", seconds=5, exposure=1.2, wind=(-1.4, 0.35), seed=2)
    s.ground("meadow", height=land, paths=[[(-1.0, 13), (0.8, 17), (2.4, 24.5)]], width=1.3, grass=22000, reach=60).water("pond", 0.0)
    s.house("cottage", at=(2.6, 27.5), yaw=-14, lit=True, chimney=3.0)
    s.tree("oak", at=(-6.4, 25), scale=1.05)
    s.tree("ash", at=(10.5, 31))
    s.tree("bush", at=(-2.6, 23.5))
    s.tree("shrub", at=(8.2, 21.8))
    s.tree("poplar", at=(-12, 38))
    s.tree("apple", at=(-9.5, 20))
    s.prop("logs", at=(-1.9, 15.6))
    s.effect("campfire", at=(-1.9, 15.6), scale=1.0, light=6.5)
    s.prop("barrel", at=(6.2, 23.6))
    s.prop("cart-empty", at=(-4.6, 21.0), yaw=30)
    s.woods(lambda x, y: (y > 75) & (fbm(np.stack([x / 60, y / 60, 0 * x], -1), 3) > -0.10), n=1400, area=(-220, 220, 75, 420))
    return s.camera(at=(-0.2, -1.5, 1.75), to=(0.1, 18, 3.0), vfov=54)
