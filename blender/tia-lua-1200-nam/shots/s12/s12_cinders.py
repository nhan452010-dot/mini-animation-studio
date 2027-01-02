"""Loose pieces of burning metal passing the camera in small showers."""
import numpy as np

from film import Segments
from kits.look.api import sparks
from kits.pyro.palette import colour


def shower(frame, cam, age, span, origin, gold=False):
    if not 0 <= age < span:
        return
    rng = np.random.default_rng(710 if gold else 912)
    n = 124 if gold else 166
    side = np.where(np.arange(n) % 2, 1, -1)
    y = rng.uniform(9, 38, n) if gold else rng.uniform(1.55, 6.4, n)
    x = side * y * rng.uniform(.07 if gold else .35, .91 if gold else 1.42, n)
    speed = rng.uniform(6, 15, n)
    v = np.column_stack((side*rng.uniform(-1, 2, n), rng.uniform(-3, .3, n), -speed))
    # Stagger the times at which the stars pass head height. Drag gives the
    # smaller pieces a slower fall and the wind separates them from the core.
    dt = age - rng.uniform(.03, span + .38, n)
    head = origin + np.column_stack((x, y, np.full(n, .86))) + v * dt[:, None]
    tints = ["gold", "amber"] if gold else ["pink", "gold", "teal", "violet", "red", "green", "blue"]
    rgb = np.array([colour(c) for c in tints])[rng.integers(len(tints), size=n)]
    base = rng.lognormal(-6.9 if gold else -6.35, .86, n)
    count = 72
    lag = rng.exponential(.105, (n, count))
    lag[:, 0] = 0
    drift = rng.normal(0, .48, (n, count, 3)) - .54*v[:, None]
    a = head[:, None] + drift * lag[..., None]
    b = a - (v[:, None] + drift * np.minimum(1, lag[..., None]*9)) / 70
    hot = np.exp(-lag*7)
    energy = hot * rng.uniform(.025, .34, lag.shape) * (.64 + .36*np.sin(74*age + 913*lag))
    energy[:, 0] = 1.7
    fade = min(1, (span-age)/.42)**2 * np.clip(a[..., 2] - .12, 0, 1)
    tint = rgb[:, None]*hot[..., None] + colour("ember")*(1-hot[..., None])
    light = tint * (base[:, None]*energy*fade)[..., None]
    keep = (a[..., 2] > .12) & (a[..., 2] < 18) & (a[..., 1] > origin[1]+.75)
    radii = rng.uniform(.001, .006, lag.shape)
    # The short exposure resolves these grains even where the distant
    # shell pass culls fire closer than a fraction of the focus distance.
    sparks(frame.hdr, frame.z, cam, Segments(a[keep], b[keep], light[keep], radii[keep], np.full(keep.sum(), 2, np.uint8)))
