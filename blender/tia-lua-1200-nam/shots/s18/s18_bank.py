"""A child held over the crowd at the lip of a grassy bank."""
import numpy as np

from kits.world import people


def build(scene):
    from realkit import bl

    cast = people.figures(["watch", "watch2", "point", "cheer", "wide", "child", dict(who="mai", size=.68, pose="sit", arms="wide")])
    rng = np.random.default_rng(118)
    x = np.r_[np.linspace(-13, 13, 33), np.linspace(-16, 16, 36)]
    y = np.repeat([-286., -282.], [33, 36]) + rng.uniform(-.6, .6, len(x))
    p = np.stack([x, y, .18 + .14 * np.sin(.85*x)], 1)
    people.crowd("along the bank", cast[:6], p[np.abs(x) > 1.7], yaw=-x[np.abs(x) > 1.7]*2, seed=50)

    group = []
    for i, x, y, z, yaw in [(1, -3, -293, .45, -16), (2, -2, -293, .44, -24), (0, -.96, -293, .48, -5),
                            (6, -.96, -293, 1.48, -5), (3, .96, -293.6, .46, 12), (5, 1.8, -293, .54, 20), (4, 3, -292.9, .4, 15)]:
        ob = bl.obj("watcher", cast[i])
        ob.location = (x, y, z)
        ob.rotation_euler.z = np.radians(yaw)
        group.append(ob)

    def update(t):
        hit = .55 * np.exp(-(t-70.5)/.8)
        for ob in group:
            ob.scale.z = 1 - .15*hit
        group[3].location.z = 1.48 - .15*hit

    return update
