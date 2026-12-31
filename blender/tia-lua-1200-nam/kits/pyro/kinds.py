"""The kinds of fire. Each kind has three functions of (cue, film second): segments, lights, puffs. All closed formulas: any frame, any order.

A body with drag k (1/s) that starts at x0 with v0 is, s seconds later, at  x0 + vt s + (v0 - vt)(1 - e^(-k s)) / k,  vt = wind + g / k.
So a star thrown with v0 = k R ends about R metres from the burst, and then sinks with the speed g / k (or with `sink`, when the cue gives one).
"""
from types import SimpleNamespace

import numpy as np

from film.curves import sample
from film.types import Light, Puffs, Segments

from . import rnd, shell
from .flight import fly, smooth, wind
from .palette import black_body, colour


def _embers(age, life, hot):
    """Colour and brightness of a spark that cools: hot (K) at birth, dull red at the end."""
    u = np.clip(age / life, 0, 1)
    return black_body(hot * (1 - 0.42 * u)) * ((1 - u) ** 1.6)[..., None]


def _trail(at, t, born, life, tail, m, seed, rgb, power, size, kelvin):
    """Streaks behind bodies that move on `at(age (n, m+1)) -> (n, m+1, 3)`. born, life (n,): only bodies in the air now are drawn."""
    age = t - born
    n = len(born)
    back = tail * (np.arange(m + 1) / m) ** 1.2
    s = age[:, None] - back[None]
    ok = (s > 0) & (s < life[:, None])
    if not ok.any():
        return None
    p = at(np.clip(s, 0, life[:, None]))
    drift = rnd.gauss(seed + 31, np.arange(n * (m + 1) * 3), 1).reshape(n, m + 1, 3)
    p = p + (back[None, :, None] * np.array([0.25, 0.1, -1.3])) + drift * back[None, :, None] * 0.22
    e = _embers(np.broadcast_to(back, s.shape), tail * 1.02, kelvin)[:, :-1] * (np.diff(back) / tail)[None, :, None]
    e = e * power * (0.3 + 1.4 * rnd.uniform(seed + 32, np.arange(n * m), 2).reshape(n, m, 1)) * 2.4
    keep = ok[:, 1:] & ok[:, :-1]
    head = (age > 0) & (age < life)
    q = p[:, 0][head]
    return Segments.join([Segments(p[:, :-1][keep], p[:, 1:][keep], e[keep], np.full(keep.sum(), size)),
                          Segments(q, p[:, 0][head] + 1e-4, np.broadcast_to(colour(rgb), (head.sum(), 3)) * power, np.full(head.sum(), size * 1.2))])


def _comet_segments(c, t, shutter):
    a, b, sec, seed = np.array(c["pos"], float), np.array(c["to"], float), c["seconds"], c.get("seed", 1)
    wob = c.get("wobble", 0.0)

    def at(s):
        u = (s / sec)[..., None]
        return a + (b - a) * (1 - (1 - u) ** 2) + wob * np.stack([np.sin(9 * s), np.cos(7.3 * s), 0 * s], -1)
    return _trail(at, t, np.array([c["t"]]), np.array([sec]), c.get("tail", 0.8), 40, seed, c.get("colour", "gold"), c.get("power", 6.0), c.get("size", 0.25), c.get("kelvin", 2300))


def _comet_lights(c, t):
    u = (t - c["t"]) / c["seconds"]
    if not 0 <= u <= 1:
        return []
    a, b = np.array(c["pos"], float), np.array(c["to"], float)
    return [Light(a + (b - a) * (1 - (1 - u) ** 2), colour(c.get("colour", "gold")) * c.get("power", 6.0) * 2, 1.0)]


def _girandola_segments(c, t, shutter):
    """A palace full of rockets: `count` golden rockets from a line `width` wide, thrown up like a peacock's tail."""
    n, seed, sec = c["count"], c.get("seed", 1), c.get("seconds", 1.7)
    i = np.arange(n)
    waves = c.get("waves", 1)
    born = c["t"] + (c["t1"] - c["t"]) * (np.floor(rnd.uniform(seed, i, 1) * waves) + 0.22 * rnd.uniform(seed, i, 2) if waves > 1 else rnd.uniform(seed, i, 1)) / waves
    now = (t - born > 0) & (t - born < sec + c.get("tail", 0.9))
    if not now.any():
        return None
    i, born = i[now], born[now]
    x = 2 * rnd.uniform(seed, i, 3) - 1
    a = np.radians(c.get("fan", 55)) * (0.75 * x + 0.25 * (2 * rnd.uniform(seed, i, 4) - 1))
    wave = np.floor(rnd.uniform(seed, i, 1) * waves) / max(waves - 1, 1)
    h = c["height"] * (0.65 + 0.35 * rnd.uniform(seed, i, 5)) * (c.get("grow", 1) + (1 - c.get("grow", 1)) * wave)
    p0 = np.array(c["pos"], float) + np.stack([x * c["width"] / 2, (rnd.uniform(seed, i, 6) - 0.5) * c["width"] * 0.3, 0 * x], -1)
    k = 0.9
    v0 = (np.stack([np.sin(a), 0.25 * (rnd.uniform(seed, i, 7) - 0.5), np.cos(a)], -1) * (h * 1.45)[:, None])
    return _trail(lambda s: fly(p0[:, None], v0[:, None], k, s[..., None])[0], t, born, np.full(len(i), sec), c.get("tail", 0.9), 12, seed, "gold", c.get("power", 1.2), c.get("size", 0.3), 2250)


def _girandola_lights(c, t):
    on = smooth(c["t"], c["t"] + 0.6, t) * (1 - smooth(c["t1"], c["t1"] + 1.2, t))
    if on <= 0:
        return []
    flick = 0.8 + 0.4 * float(rnd.uniform(c.get("seed", 1), np.array([int(t * 12)]), 8)[0])
    alive = c["count"] * c.get("seconds", 1.7) / max(c["t1"] - c["t"], 0.1)
    return [Light(np.array(c["pos"], float) + np.array([dx * c["width"], 0, c["height"] * 0.45]), colour("gold") * c.get("power", 1.2) * alive * on * flick / 3, c["height"] * 0.3) for dx in (-0.7, 0, 0.7)]


# ------------------------------------------------------------------------------------------------------------------------------------- fountain

def _born(c, t, life):
    """The sparks of a steady source that can be alive now: their numbers and ages."""
    rate = c["rate"]
    lo, hi = int(np.floor((max(t - life, c["t"]) - c["t"]) * rate)), int(np.ceil((min(t, c["t1"]) - c["t"]) * rate))
    i = np.arange(max(lo, 0), max(hi, 0))
    born = c["t"] + (i + rnd.uniform(c.get("seed", 1), i, 1)) / rate
    return i[born <= t], born[born <= t]


def _source(c, t):
    """Where the source is: a fixed place, a line, or a path."""
    if "path" in c:
        return sample([k["t"] for k in c["path"]], [k["pos"] for k in c["path"]], t)
    return np.array(c["pos"], float)


def _fountain_segments(c, t, shutter):
    life, seed = c.get("life", 0.8), c.get("seed", 1)
    i, born = _born(c, t, life)
    if not len(i):
        return None
    age, own = t - born, life * (0.45 + 0.55 * rnd.uniform(seed, i, 2))
    d = np.array(c.get("dir", (0, 0, 1)), float)
    d /= np.linalg.norm(d)
    if c.get("spin"):                                            # a ground rat: the jet turns with the body
        w = 2 * np.pi * c["spin"] * born
        d = np.stack([np.cos(w), np.sin(w), 0.25 + 0 * w], -1)
    v = d + np.tan(np.radians(min(c.get("cone", 25), 89))) * rnd.directions(seed, i, 3) * np.sqrt(rnd.uniform(seed, i, 6))[:, None]
    v = v / np.linalg.norm(v, axis=-1, keepdims=True) * (c.get("speed", 6.0) * (0.5 + 0.5 * rnd.uniform(seed, i, 7)))[:, None]
    if "path" in c:
        x0 = np.stack([_source(c, b) for b in born]) if len(born) < 4000 else _source(c, t)
    elif "along" in c:                                           # a curtain: sparks fall from a whole line
        x0 = np.array(c["pos"], float) + rnd.uniform(seed, i, 8)[:, None] * (np.array(c["along"], float) - np.array(c["pos"], float))
    else:
        x0 = _source(c, t)
    k = c.get("drag", 1.8)
    x, vel = fly(x0, v, k, age[:, None], wind(c) * c.get("windy", 1.0))
    floor = c.get("floor")
    if floor is not None:                                        # sparks bounce once and then lie on the ground
        x[:, 2] = np.where(x[:, 2] < floor, floor + 0.25 * (floor - x[:, 2]) * np.exp(-3 * age), x[:, 2])
    on = age < own
    e = _embers(age, own, c.get("kelvin", 2500)) if c.get("colour") is None else colour(c["colour"]) * ((1 - np.clip(age / own, 0, 1)) ** 1.4)[:, None]
    return Segments(x[on], (x - vel * (shutter + c.get("streak", 0.0)))[on], (e * c.get("power", 1.0))[on], np.full(on.sum(), c.get("size", 0.004)))


def _fountain_lights(c, t):
    if not c["t"] <= t <= c["t1"] + 0.2:
        return []
    alive = c["rate"] * c.get("life", 0.8) * 0.35
    flick = 0.75 + 0.5 * float(rnd.uniform(c.get("seed", 1), np.array([int(t * 30)]), 8)[0])
    rgb = (black_body(np.array(float(c.get("kelvin", 2500)))) if c.get("colour") is None else colour(c["colour"])) * c.get("power", 1.0) * alive * flick
    d = np.array(c.get("dir", (0, 0, 1)), float)
    if "along" in c:
        a, b = np.array(c["pos"], float), np.array(c["along"], float)
        drop = np.array([0, 0, -0.4 * c.get("life", 0.8) * 9.81 / c.get("drag", 1.8)])
        return [Light(a + (b - a) * u + drop, rgb / 4, np.linalg.norm(b - a) / 8) for u in (0.125, 0.375, 0.625, 0.875)]
    return [Light(_source(c, t) + d / np.linalg.norm(d) * c.get("speed", 6.0) * 0.12, rgb, c.get("speed", 6.0) * 0.05 + 0.01)]


# ----------------------------------------------------------------------------------------------------------------------------- blast, crackers

def _blast_segments(c, t, shutter):
    age, n, seed = t - c["t"], c.get("count", 400), c.get("seed", 1)
    life = c.get("life", 1.6)
    if not 0 <= age < life:
        return None
    i = np.arange(n)
    d = rnd.directions(seed, i, 1) + np.array(c.get("push", (0, 0, 0.6)), float)
    v = d / np.linalg.norm(d, axis=1, keepdims=True) * (c["speed"] * rnd.uniform(seed, i, 4) ** 0.6)[:, None]
    x, vel = fly(np.array(c["pos"], float), v, c.get("drag", 1.4), age, wind(c))
    own = life * (0.35 + 0.65 * rnd.uniform(seed, i, 5))
    on = age < own
    e = _embers(np.full(n, age), own, c.get("kelvin", 2600)) if c.get("colour") is None else colour(c["colour"]) * ((1 - np.clip(age / own, 0, 1)) ** 1.4)[:, None]
    return Segments(x[on], (x - vel * max(shutter, 0.02))[on], (e * c.get("power", 2.0))[on], np.full(on.sum(), c.get("size", 0.02)))


def _blast_lights(c, t):
    age = t - c["t"]
    if not 0 <= age < 2.5:
        return []
    p = c.get("power", 2.0) * c.get("count", 400)
    hot, late = (np.array([1.0, 0.86, 0.66]), colour("gold")) if c.get("colour") is None else (colour(c["colour"]),) * 2
    return [Light(np.array(c["pos"], float), p * (6 * np.exp(-age / c.get("flash", 0.09)) * hot + 0.35 * np.exp(-age / 0.7) * late), c.get("radius", 0.6))]


def _blast_puffs(c, t):
    age, n = t - c["t"], int(c.get("smoke", 0))
    if age < 0.05 or not n:
        return None
    i, seed = np.arange(n), c.get("seed", 1)
    d = rnd.directions(seed + 9, i) + np.array(c.get("push", (0, 0, 0.6)), float)
    R = c["speed"] * 0.35
    p = np.array(c["pos"], float) + d * (R * (1 - np.exp(-1.6 * age)) * (0.3 + 0.7 * rnd.uniform(seed + 9, i, 5)))[:, None] + np.array([0.3, 0, 0.5]) * age
    return Puffs(p, R * (0.22 + 0.16 * np.sqrt(age)) * (0.7 + 0.6 * rnd.uniform(seed + 9, i, 6)), np.full(n, 0.55 * smooth(0.05, 0.5, age) * (1 - smooth(3, 9, age))), seed * 100.0 + i)


def _crackers_each(c, t, reach):
    n = c["count"]
    lo, hi = (np.array([t - reach, t]) - c["t"]) / (c["t1"] - c["t"]) * n
    i = np.arange(max(int(np.floor(lo)), 0), min(int(np.ceil(hi)) + 1, n))
    at = c["t"] + (c["t1"] - c["t"]) * (i + 0.8 * rnd.uniform(c.get("seed", 1), i, 1)) / n
    keep = (at <= t) & (t - at < reach)
    a, b = np.array(c["pos"], float), np.array(c["along"], float)
    return i[keep], at[keep], a + (b - a) * ((i[keep] + 0.5) / n)[:, None]


def _crackers_segments(c, t, shutter):
    i, at, x0 = _crackers_each(c, t, 0.34)
    if not len(i):
        return None
    m, seed = c.get("sparks", 26), c.get("seed", 1)
    j = (i[:, None] * 101 + np.arange(m)).ravel()
    age = np.repeat(t - at, m)
    v = rnd.directions(seed, j, 2) * (c.get("speed", 9.0) * (0.3 + 0.7 * rnd.uniform(seed, j, 5)))[:, None]
    x, vel = fly(np.repeat(x0, m, 0), v, 4.0, age[:, None])
    own = 0.34 * (0.4 + 0.6 * rnd.uniform(seed, j, 6))
    on = age < own
    e = _embers(age, own, 2900) * c.get("power", 0.02)
    core = (t - at) < 0.045
    return Segments.join([Segments(x[on], (x - vel * max(shutter, 0.012))[on], e[on], np.full(on.sum(), 0.0025)),
                          Segments(x0[core], x0[core] + 1e-4, np.tile(np.array([1.0, 0.9, 0.7]) * c.get("power", 0.02) * m * 2.5, (core.sum(), 1)), np.full(core.sum(), 0.035))])


def _crackers_lights(c, t):
    i, at, x0 = _crackers_each(c, t, 0.12)
    p = c.get("power", 0.02) * c.get("sparks", 26) * 6
    return [Light(x, np.array([1.0, 0.8, 0.5]) * p * float(np.exp(-(t - a) / 0.035)), 0.12) for a, x in zip(at, x0)]


# ---------------------------------------------------------------------------------------------------------------------------------------- flame

def _flame_segments(c, t, shutter):
    """A burning flame: soft tongues that rise, thin out and flicker. `height` m tall, `width` m wide at the foot."""
    life = c.get("life", 0.5)
    c = {"rate": 90, **c}
    if c.get("whole"):                                          # complete in its first picture, gone after its last: cues with one seed look like one flame that changes its colour
        if not c["t"] <= t < c["t1"]:
            return None
        c = {**c, "t": 0.0, "t1": np.inf}
    i, born = _born(c, t, life)
    if not len(i):
        return None
    u, seed = (t - born) / life, c.get("seed", 1)
    grow = smooth(c["t"], c["t"] + c.get("grow", 0.3), t) * (1 - smooth(c["t1"] - 0.03, c["t1"], t) if c.get("snuff") else 1)
    w, h = c["width"], c["height"] * grow
    side = np.stack([rnd.gauss(seed, i, 2), rnd.gauss(seed, i, 3)], -1) * 0.30 * w * (1 - 0.75 * u)[:, None]
    sway = 0.10 * h * u ** 1.5 * np.sin(5.1 * t + 2.2 * u + seed)
    x = _source(c, t) + np.stack([side[:, 0] + sway, side[:, 1], h * u * (0.75 + 0.4 * rnd.uniform(seed, i, 4))], -1)
    base = colour(c["colour"]) if c.get("colour") else None
    hot = black_body(2350 - 750 * u) if base is None else base * (0.75 + 0.25 * u)[:, None] + 0.10 * (1 - u)[:, None]
    e = hot * (np.sin(np.pi * np.clip(u, 0, 1)) ** 0.8 * (1 - 0.5 * u))[:, None] * c.get("power", 1.0) * grow / max(len(i), 1)
    r = w * (0.26 * np.clip(1 - u, 0, 1) ** 0.7 + 0.05)
    return Segments(x, x + np.stack([0 * u, 0 * u, 0.10 * h + 0 * u], -1), e, r)


def _flame_lights(c, t):
    if not c["t"] <= t < c["t1"]:
        return []
    grow = 1.0 if c.get("whole") else smooth(c["t"], c["t"] + c.get("grow", 0.3), t)
    flick = 0.8 + 0.4 * float(rnd.uniform(c.get("seed", 1), np.array([int(t * 15)]), 8)[0])
    rgb = colour(c["colour"]) if c.get("colour") else black_body(np.array(2000.0))
    return [Light(_source(c, t) + np.array([0, 0, 0.4 * c["height"]]), rgb * c.get("power", 1.0) * grow * flick * 0.6, c["width"] * 0.5)]


def _none(c, t):
    return None


KINDS = {
    "shell": shell,
    "comet": SimpleNamespace(segments=_comet_segments, lights=_comet_lights, puffs=_none),
    "girandola": SimpleNamespace(segments=_girandola_segments, lights=_girandola_lights, puffs=_none),
    "fountain": SimpleNamespace(segments=_fountain_segments, lights=_fountain_lights, puffs=_none),
    "blast": SimpleNamespace(segments=_blast_segments, lights=_blast_lights, puffs=_blast_puffs),
    "crackers": SimpleNamespace(segments=_crackers_segments, lights=_crackers_lights, puffs=_none),
    "flame": SimpleNamespace(segments=_flame_segments, lights=_flame_lights, puffs=_none),
}
