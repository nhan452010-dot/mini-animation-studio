"""Launch lip is the local origin. Small lights are kept in metres even when subpixel."""
from functools import lru_cache

import numpy as np

from film import Segments


def flash(land, x, y, t):
    # Flash scattered over the launch field. The tube itself lies below the crop in this lens.
    r = np.hypot(x, y)
    heat = np.exp(-17*(t-60))
    land += (heat*7*np.exp(-r/11))[..., None]*[1, .38, .065]
    near = r < 1.6
    if near.any():
        a, radius = np.arctan2(y[near], x[near]), r[near]
        metal = np.where(radius < .63, 40*heat, .085+.32*heat)
        # Sixteen hex heads with one on +X, ten tamped sacks around the tube.
        theta = (a+np.pi/16)%(np.pi/8)-np.pi/16
        u, v = abs(radius*np.cos(theta)-.71), abs(radius*np.sin(theta))
        metal[(u < .041) & (u*.5 + v*.866 < .041)] *= 2
        theta = (a+np.pi/10)%(np.pi/5)-np.pi/10
        sacks = ((radius-1.13)/.255)**4 + (theta/.29)**4 < 1
        colour = np.where(radius < .86, metal, np.where(sacks, .24, .03))
        land[near] = colour[:, None]*[1, .45, .16]


@lru_cache(1)
def festival():
    """Strings of hand lights along the approaches and around the safety perimeter."""
    rng = np.random.default_rng(216)
    points = []
    for r in (57, 63, 71, 93, 143, 177, 206):
        angle = rng.uniform(0, 2*np.pi, int(3.6*r))
        radius = r + rng.normal(0, .78, len(angle)) + .033*r*np.sin(5*angle)
        points.append(np.stack([radius*np.sin(angle), radius*np.cos(angle)], 1))
    for a in np.linspace(.12, 2*np.pi, 21):
        r = np.arange(83, 850, 3.6)
        turn = a + .088*np.sin(r/125+a*3)
        p = r[:, None]*np.stack([np.sin(turn), np.cos(turn)], 1)
        points.append(p+rng.normal(0, 1.3, p.shape))
    p = np.concatenate(points)
    p = p[p[:, 1] < 208 - 55*np.sin(p[:, 0]/340)]
    n = len(p)
    p = np.column_stack([p, rng.uniform(1.5, 3., n)])
    power = rng.uniform(.05, 1., n)**3
    rgb = power[:, None]*np.stack([np.ones(n), rng.uniform(.15, .54, n), rng.uniform(.02, .12, n)], 1)
    return Segments(p, p, rgb, np.full(n, .088), np.ones(n, np.uint8))
