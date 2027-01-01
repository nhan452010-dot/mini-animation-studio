"""The seats of the storyboard, including the eye and all fifteen feathers."""
from functools import lru_cache

import numpy as np

from kits.pyro import rnd
from kits.pyro.palette import colour


def smooth(a, b, x):
    u = np.clip((x - a) / (b - a), 0, 1)
    return u*u*(3 - 2*u)


@lru_cache(1)
def _bird():
    """Outline and feathers of the Lạc bird of the Đông Sơn drums, wings in three positions. Units: wing span 1. Threads as (body, wing) lists."""
    body = [[(-.50, .020), (-.36, .034), (-.27, .055), (-.21, .085), (-.15, .080), (-.10, .055), (0, .050), (.12, .040), (.20, .020), (.34, .012), (.50, -.030)],
            [(-.50, .020), (-.35, .018), (-.26, .022), (-.20, .030), (-.12, .000), (0, -.028), (.12, -.020), (.20, -.004), (.34, -.030), (.50, -.030)],
            [(-.21, .085), (-.14, .118), (-.05, .128), (.02, .118)], [(-.20, .078), (-.12, .098), (-.04, .104)], [(.20, .008), (.36, -.006), (.50, -.030)], [(.18, -.002), (.34, -.020), (.48, -.060)], [(.17, .014), (.34, .030), (.50, .010)]]
    root0, root1 = np.array([-.09, .045]), np.array([.10, .035])
    return body, root0, root1


@lru_cache(1)
def _drone_plan(n):
    """33 615 seats: a share of the body, a share of the wing (which feather, how far out)."""
    i = np.arange(n)
    part = rnd.uniform(77, i, 1)
    return n, i, part, rnd.uniform(77, i, 2), rnd.uniform(77, i, 3), rnd.gauss(77, i, 4), rnd.gauss(77, i, 5)


def drones(t, d):
    """Positions (33615, 3) and colours (33615, 3) of the drones at film second t."""
    n, i, part, u, v, ja, jb = _drone_plan(d["count"])
    body, r0, r1 = _bird()
    flap = np.sin(2 * np.pi * (np.clip(t, d["form"], d["open"]) - d["t0"]))
    x, z, rgb = np.zeros(n), np.zeros(n), np.zeros((n, 3))
    onbody = part < .40
    which = (u * len(body)).astype(int)
    for k, path in enumerate(body):
        m = onbody & (which == k)
        q = np.array(path)
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]
        x[m], z[m] = np.interp(v[m] * s[-1], s, q[:, 0]), np.interp(v[m] * s[-1], s, q[:, 1])
    rgb[onbody] = colour("gold") * 1.3
    wing = ~onbody
    f = np.floor(u[wing] * 15) / 14                                                   # 15 feathers, from the front edge to the back
    root = r0 + (r1 - r0) * f[:, None]
    ang = np.radians(94 - 34 * f + flap * (30 - 8 * f))
    reach = (.40 - .13 * f) * (1 - .10 * abs(flap))
    w = v[wing] ** .85
    curl = .10 * w ** 2 * (1 - flap * .5)
    x[wing], z[wing] = root[:, 0] + reach * w * np.cos(ang) + curl, root[:, 1] + reach * w * np.sin(ang)
    mix = w[:, None]
    rgb[wing] = colour("gold") * (1 - mix) + np.array([1.0, .97, .90]) * 1.15 * mix
    eye = (part > .398) & (part < .40)
    x[eye], z[eye], rgb[eye] = -.225 + .004 * ja[eye], .062 + .004 * jb[eye], (.9, 1, 1)
    p = np.stack([x * d["width"] + ja * .8, jb * 3.0, z * d["width"] + jb * .8], -1) + np.array(d["centre"], float)
    # Scattered lights find their places, later they drift apart again. Time is compressed: a real swarm needs about a minute.
    stray = np.stack([np.clip(rnd.gauss(79, i, 1), -1.9, 1.9) * 62, rnd.gauss(79, i, 2) * 12, np.clip(rnd.gauss(79, i, 3), -1.7, 1.7) * 52], -1)
    seat = rnd.uniform(78, i, 1)
    own = smooth(0, 1, np.clip(smooth(d["t0"], d["form"], t) * 1.5 - .5 * seat, 0, 1))[:, None]
    away = smooth(0, 1, np.clip(1.6 * (t - d["open"]) / (d["opened"] - d["open"]) - .6 * seat, 0, 1))[:, None]
    shine = .10 + 1.6 * rnd.uniform(80, i, 1) ** 6                                      # single lights are of uneven brightness, the bird is even
    return p + stray * (1 - own) + stray * (.9, 1, .9) * away, rgb * (own * (1 - away) + (1 - own) * shine[:, None] + away * shine[:, None] * (1 - .7 * away))



def leds(t, d):
    """Integrate a subpixel LED over the four pixel centres it overlaps, conserving flux."""
    pos, colour = drones(t, d)
    _, _, part, u, *_ = _drone_plan(d["count"])
    # The two longest paths have fewer lights per metre than the crest and tail.
    boost = np.where((part < .4) & (u < 2/7), 2.8, 1.)
    boost[(part > .398) & (part < .4)] = 4.
    loose = 1 - smooth(d["t0"]+.3, d["form"], t) + smooth(d["open"], d["opened"], t)
    intensity = colour * (boost[:, None] + 1.2*loose) * (.10 * d["power"] * smooth(d["t0"]-.14, d["t0"]+.4, t))

    def paint(image, depth, camera):
        h, w = depth.shape
        x, y, z = camera.project(pos, (w, h))
        u, v = x-.5, y-.5
        a, b = np.floor(u).astype(int), np.floor(v).astype(int)
        light = intensity * (camera.focal(h)/z[:, None])**2
        for i in (a, a+1):
            for j in (b, b+1):
                inside = np.flatnonzero((i >= 0) & (i < w) & (j >= 0) & (j < h) & (z > 0))
                k = inside[z[inside] < depth[j[inside], i[inside]]]
                weight = (1-abs(i[k]-u[k])) * (1-abs(j[k]-v[k]))
                np.add.at(image, (j[k], i[k]), light[k]*weight[:,None])

    return paint
