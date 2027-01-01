"""The kinds of fire. Each kind has three functions of (cue, film second): segments, lights, puffs. All closed formulas: any frame, any order.

A body with drag k (1/s) that starts at x0 with v0 is, s seconds later, at  x0 + vt s + (v0 - vt)(1 - e^(-k s)) / k,  vt = wind + g / k.
So a star thrown with v0 = k R ends about R metres from the burst, and then sinks with the speed g / k (or with `sink`, when the cue gives one).
"""
from types import SimpleNamespace

import numpy as np

from film import camera_at, sample, shot_at
from film.types import Light, Puffs, Segments

from . import rnd, shell
from .flight import fly, smooth, strand, wind
from .palette import black_body, colour


def _embers(age, life, hot):
    """Colour and brightness of a spark that cools: hot (K) at birth, dull red at the end."""
    u = np.clip(age / life, 0, 1)
    return black_body(hot * (1 - 0.42 * u)) * ((1 - u) ** 1.6)[..., None]


def _each(seg):
    """Every row is one spark, not a piece of a glowing trail: a camera in flight draws it as a needle (kits/look/sweep.py)."""
    return Segments(seg.a, seg.b, seg.rgb, seg.r, np.ones(len(seg.r), np.uint8))


def _luck(seed, i):
    return 0.08 + 1.75 * rnd.uniform(seed, i, 21) ** 2                            # no two rockets are equally bright


def _trail(at, t, born, life, tail, m, seed, rgb, power, size, kelvin, shutter, i, air):
    """A rocket and the metal it shed. Keep the launch index even after earlier rockets go out."""
    age = t - born
    if not len(i) or not ((age >= 0) & (age < life + tail)).any():
        return None
    scale = 0.67 + 0.66 * rnd.uniform(seed, i, 20)
    bright = power * _luck(seed, i)
    glow = smooth(0, 0.035, age) * (1 - smooth(0.76, 1, age / life))
    on = glow > 0
    head = at(np.maximum(0, np.stack([age, age - shutter], -1)))
    body = _each(Segments(head[on, 0], head[on, 1], colour(rgb) * (bright * glow)[on, None], size * scale[on]))
    if tail <= 0:
        return body
    duration = tail * (0.72 + 0.28 * rnd.uniform(seed, i, 22))[:, None]
    phase = rnd.uniform(seed, i, 23)[:, None]
    step = duration / m
    lag = np.clip(np.arange(m + 2) - 1 + (age[:, None] / step - phase) % 1, 0, m) * step
    s = np.clip(age[:, None] - lag, 0, life[:, None])
    old = age[:, None] - s
    p = at(s) + old[..., None] * (air * 0.6 - np.array([0, 0, 1.3]))
    cell = i[:, None] * 65537 + np.rint(s / step - phase).astype(int)
    drift = rnd.directions(seed, cell, 24)
    p += drift * old[..., None] * (size * 0.46)
    dt = -np.diff(s, axis=1) / duration
    u = (old[:, :-1] + old[:, 1:]) / (2 * duration)
    heat = _embers(u, 1.0, kelvin * (0.86 + 0.14 * scale[:, None]))
    noise = 0.68 + 0.64 * rnd.uniform(seed, cell[:, 1:], 26)
    energy = heat * (2.5 * bright[:, None] * noise * dt)[..., None]
    keep = (dt > 0) & (u < 1)
    r = size * scale[:, None] * (0.6 - 0.42 * u)
    return Segments.join([body, strand(p[:, :-1][keep], p[:, 1:][keep], energy[keep], r[keep], camera_at(shot_at(t), t))])


def _comet_segments(c, t, shutter):
    a, b, sec, seed = np.array(c["pos"], float), np.array(c["to"], float), c["seconds"], c.get("seed", 1)

    def at(s):
        u = (s / sec)[..., None]
        wob = c.get("wobble", 0.0) * np.sin(np.pi * u)
        return a + (b - a) * (1 - (1 - u) ** 2) + wob * np.stack([np.sin(9 * s + seed), np.cos(7.3 * s), 0 * s], -1)

    tail, rate, power = c.get("tail", 0.8), c.get("grains", 0), c.get("power", 6.0)
    body = _trail(at, t, np.array([c["t"]]), np.array([sec]), 0 if rate else tail, 40, seed, c.get("colour", "gold"),
                  power, c.get("size", 0.25), c.get("kelvin", 2300), shutter, np.arange(1), wind(c))
    if not rate:
        return body
    # Seen from near, the trail is what it really is: single sparks that the body drops on its way up.
    when = np.linspace(0, sec, 13)
    shed = {"kind": "fountain", "t": c["t"], "t1": c["t"] + sec, "path": [{"t": c["t"] + s, "pos": p} for s, p in zip(when, at(when))], "dir": (0, 0, -1), "cone": 180, "speed": c.get("scatter", 2.0),
            "drag": 2.6, "rate": rate, "life": 1.5 * tail, "power": power * _luck(seed, 0) * c.get("tailPower", 1.0) / (98 * tail), "size": c.get("grain", 0.022), "kelvin": c.get("kelvin", 2300), "uneven": 1, "seed": seed + 1}
    return Segments.join([body, _fountain_segments({**c, **shed, "colour": None}, t, shutter)])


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
    air = wind(c)
    at = lambda s: fly(p0[:, None], v0[:, None], k, s[..., None], air)[0]
    life = sec * (0.74 + 0.26 * rnd.uniform(seed, i, 8))
    return _trail(at, t, born, life, c.get("tail", 0.9), 14, seed, c.get("colour", "gold"),
                  c.get("power", 1.2), c.get("size", 0.3), c.get("kelvin", 2250), shutter, i, air)


def _born(c, t, life):
    """The sparks of a steady source that can be alive now: their numbers and ages."""
    rate = c["rate"]
    lo, hi = int(np.floor((max(t - life, c["t"]) - c["t"]) * rate)), int(np.ceil((min(t, c["t1"]) - c["t"]) * rate))
    i = np.arange(max(lo, 0), max(hi, 0))
    born = c["t"] + (i + rnd.uniform(c.get("seed", 1), i, 1)) / rate
    keep = (born <= t) & (born < c["t1"])
    return i[keep], born[keep]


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
    along = "along" in c
    d = np.array(c.get("dir", (0, 0, -1 if c["kind"] == "waterfall" else 1)), float)
    d /= np.linalg.norm(d)
    curtain = along and d[2] < 0
    # Uniform solid angle also works for a sparkler's almost complete sphere.
    axis = np.cross(d, [0, 1, 0] if abs(d[1]) < 0.9 else [1, 0, 0])
    axis /= np.linalg.norm(axis)
    angle = 2 * np.pi * rnd.uniform(seed, i, 3)
    az = np.cos(angle)[:, None] * axis + np.sin(angle)[:, None] * np.cross(d, axis)
    cos = 1 - (1 - np.cos(np.radians(c.get("cone", 25)))) * rnd.uniform(seed, i, 4)
    v = d * cos[:, None] + az * np.sqrt(1 - cos ** 2)[:, None]
    if c.get("spin"):
        w = 2 * np.pi * c["spin"] * born
        up, side, forward = v.T
        forward, up = (forward - 0.25 * up) / np.hypot(1, 0.25), (up + 0.25 * forward) / np.hypot(1, 0.25)
        v = np.stack([np.cos(w) * forward - np.sin(w) * side, np.sin(w) * forward + np.cos(w) * side, up], -1)
    v *= (c.get("speed", 6.0) * (0.5 + 0.5 * rnd.uniform(seed, i, 7)))[:, None]
    if "path" in c:
        x0 = np.stack([_source(c, b) for b in born])
    elif along:
        start = np.asarray(c["pos"], float)
        x0 = start + rnd.uniform(seed, i, 8)[:, None] * (c["along"] - start)
    else:
        x0 = _source(c, t)
    k, air = c.get("drag", 1.8), wind(c) * c.get("windy", 1.0)
    streak = c.get("streak", 0.12 if curtain else 0.0)
    x, _ = fly(x0, v, k, age[:, None], air)
    back = np.maximum(0, age - shutter - streak)
    y, _ = fly(x0, v, k, back[:, None], air)
    if "floor" in c:
        # Clip both shutter endpoints. Reflect once with a rapidly diminishing height.
        for point, at in ((x, age), (y, back)):
            dz = point[:, 2] - c["floor"]
            point[:, 2] = c["floor"] + np.where(dz < 0, -0.25 * dz * np.exp(-3 * at), dz)
    wide = scale = 0.67 + 0.66 * rnd.uniform(seed, i, 9)
    u = np.clip(age / own, 0, 1)
    if c.get("colour") is None:
        e = _embers(age, own, c.get("kelvin", 2500) * (0.8 + 0.2 * scale))
    else:
        e = colour(c["colour"]) * (1 - u)[:, None] ** (0.8 if curtain else 1.4)
    # Calibrate against a full jet, fading with kinetic energy for a dying sparkler.
    # A falling curtain has many outlets along its length. Sampling rate adds no fuel.
    flow = np.clip((c.get("speed", 6.0) / 2) ** 2, 0.05, 1.0)
    if curtain:
        flow *= max(1, np.linalg.norm(np.subtract(c["along"], c["pos"])) / 50)
    if c.get("uneven"):                                                            # many faint sparks, a few that blaze; the sum stays
        scale = scale * (1 + c["uneven"] * (1.09 * (0.25 + 6 * rnd.uniform(seed, i, 12) ** 8) - 1))
    e *= (scale * c.get("power", 1.0) * 400 * flow / c["rate"])[:, None]
    on = age < own
    return _each(Segments(x[on], y[on], e[on], c.get("size", 0.004) * wide[on] * (1 - 0.4 * u[on])))


def _blast_segments(c, t, shutter):
    age, n, seed = t - c["t"], c.get("count", 400), c.get("seed", 1)
    life, flash = c.get("life", 1.6), c.get("flash", 0.09)
    if not 0 <= age < max(life, flash):
        return None
    mine = c["kind"] == "mine"
    power, size = c.get("power", 2.0), c.get("size", 0.02)
    pos = np.array(c["pos"], float)
    i = np.arange(n)
    push = c.get("push", (0, 0, 3 if mine else 0.6))
    d = rnd.directions(seed, i, 1) + np.array(push, float)
    v = d / np.linalg.norm(d, axis=1, keepdims=True) * (c["speed"] * rnd.uniform(seed, i, 4) ** 0.6)[:, None]
    x, vel = fly(pos, v, c.get("drag", 1.4), age, wind(c))
    own = life * (0.35 + 0.65 * rnd.uniform(seed, i, 5))
    on = age < own
    hue = c.get("colour")
    e = _embers(age, own, c.get("kelvin", 2600)) if hue is None else colour(hue) * (1 - np.clip(age / own, 0, 1))[:, None] ** 1.4
    scale = 0.67 + 0.66 * rnd.uniform(seed, i, 6)
    # A pinch of salt flashes in a much smaller volume than a mine.
    charge = power * 400 * min(1, c.get("radius", 0.6) / 0.6)
    e *= (charge * scale / max(n, 1))[:, None]
    parts = [_each(Segments(x[on], (x - vel * min(age, shutter))[on], e[on], size * scale[on]))]
    if age < flash:
        hot = colour("white" if hue is None else hue)
        peak = 5 * charge * (1 - age / flash) ** 2
        parts.append(Segments(pos[None], pos[None], hot[None] * peak, np.array([c.get("radius", 0.6)])))
    return Segments.join(parts)


def _blast_puffs(c, t):
    age, n = t - c["t"], int(c.get("smoke", 0))
    if not 0.05 < age < 9 or not n:
        return None
    i, seed = np.arange(n), c.get("seed", 1)
    d = rnd.directions(seed + 9, i) + np.array(c.get("push", (0, 0, 3 if c["kind"] == "mine" else 0.6)), float)
    reach = c["speed"] * 0.35
    p = c["pos"] + d * (reach * (1 - np.exp(-1.6 * age)) * (0.3 + 0.7 * rnd.uniform(seed + 9, i, 5)))[:, None]
    p += (wind(c) * 0.65 + [0, 0, 0.5]) * age
    r = reach * (0.22 + 0.16 * np.sqrt(age)) * (0.7 + 0.6 * rnd.uniform(seed + 9, i, 6))
    return Puffs(p, r, np.full(n, 0.55 * smooth(0.05, 0.5, age) * (1 - smooth(3, 9, age))), seed * 100.0 + i)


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
    power = c.get("power", 0.02) * 26
    charge = power * (0.65 + 0.7 * rnd.uniform(seed, i, 10))
    j = (i[:, None] * m + np.arange(m)).ravel()
    age = np.repeat(t - at, m)
    v = rnd.directions(seed, j, 2) * (c.get("speed", 9.0) * (0.3 + 0.7 * rnd.uniform(seed, j, 5)))[:, None]
    x, vel = fly(np.repeat(x0, m, 0), v, 4.0, age[:, None], wind(c))
    own = 0.34 * (0.4 + 0.6 * rnd.uniform(seed, j, 6))
    on = age < own
    scale = 0.67 + 0.66 * rnd.uniform(seed, j, 7)
    e = _embers(age, own, 2900 * (0.8 + 0.2 * scale)) * (np.repeat(charge / max(m, 1), m) * scale)[:, None]
    back = x - vel * np.minimum(shutter, age)[:, None]
    # A different two-frame flash for each cracker, independent of spark sample count.
    flash = charge * 3.5 * (1 - smooth(0, 0.065, t - at))
    core = flash > 0
    return Segments.join([_each(Segments(x[on], back[on], e[on], c.get("size", 0.0025) * scale[on])),
                          Segments(x0[core], x0[core], colour("white") * flash[core, None], np.full(core.sum(), 0.035))])


def _flame_segments(c, t, shutter):
    """Hot gas rolls up in tongues. The salt may change while the same eddy moves through it."""
    c = {"rate": 90, **c}
    life, seed = c.get("life", 0.5), c.get("seed", 1)
    if t < c["t"] or (c.get("whole") or c.get("snuff")) and t >= c["t1"]:
        return None
    if c.get("whole"):
        c = {**c, "t": -life, "t1": np.inf}
    i, born = _born(c, t, life)
    u = (t - born) / life
    i, u = i[u < 1], u[u < 1]
    if not len(i):
        return None
    grow = 1 if c.get("whole") else smooth(c["t"], c["t"] + max(c.get("grow", 0.3), 1e-6), t)
    if c.get("snuff"):
        grow *= 1 - smooth(c["t1"] - 0.03, c["t1"], t)
    w, h = c["width"], c["height"] * grow
    side = np.stack([rnd.gauss(seed, i, 2), rnd.gauss(seed, i, 3)], -1) * 0.23 * w
    speed = 0.76 + 0.38 * rnd.uniform(seed, i, 4)

    def at(q):
        phase = 7.2 * t - 4.3 * q + seed
        swirl = np.stack([np.sin(phase) + 0.38 * np.cos(2.23 * phase), np.cos(phase)], -1)
        offset = side * (1 - 0.72 * q[:, None]) + swirl * (0.105 * h * q ** 1.5)[:, None]
        return _source(c, t) + np.column_stack((offset, h * q * speed))

    if c.get("colour") is None:
        hot = black_body(c.get("kelvin", 2480) - 950 * u)
    else:
        hot = colour(c["colour"]) + (0.09 * (1 - u) ** 2)[:, None]
    glow = np.sin(np.pi * u) ** 0.8 * (1 - 0.5 * u)
    e = hot * (glow * c.get("power", 1.0) * grow / (life * c["rate"]))[:, None]
    r = w * (0.25 * (1 - u) ** 0.8 + 0.035)
    return Segments(at(u), at(np.minimum(u + 0.16, 1.0)), e, r)


def _none(c, t):
    return None


def _lamps(make, c, t):
    """Reduce the actual streaks to extended lights. Never invent a second flicker or leave light after extinction."""
    seg = make(c, t, 1 / 60)
    if seg is None or not len(seg.a):
        return []
    p = (seg.a + seg.b) * 0.5
    if "along" in c or c["kind"] == "girandola":
        origin = np.asarray(c["pos"])
        if "along" in c:
            axis = c["along"] - origin
            u = (p - origin) @ axis / max(axis @ axis, 1e-10)
        else:
            u = 0.5 + (p[:, 0] - origin[0]) / max(c["width"] * 1.8, 1e-5)
        # A spark crossing a bin boundary dissolves into the next lamp.
        weights = np.maximum(1 - abs(np.clip(u * 4 - 0.5, 0, 3)[:, None] - np.arange(4)), 0).T
    else:
        weights = [np.ones(len(p))]
    lamps = []
    for w in weights:
        energy = w * seg.rgb.sum(1)
        if not energy.sum():
            continue
        centre = np.average(p, axis=0, weights=energy)
        spread = ((p - centre) ** 2).sum(1) + seg.r ** 2
        size = np.sqrt(np.average(spread, weights=energy))
        lamps.append(Light(centre, (w[:, None] * seg.rgb).sum(0), float(size)))
    return lamps


def _kind(make, smoke=_none):
    return SimpleNamespace(segments=make, lights=lambda c, t: _lamps(make, c, t), puffs=smoke)


def flowers(c):
    """The small shells inside a large one ("a thousand wheels"): the same list at every moment."""
    seed, n = c.get("seed", 1), c["count"]
    i = np.arange(n)
    d = rnd.sphere(n, seed, 0.6)
    away = c["radius"] * (0.28 + 0.72 * rnd.uniform(seed, i, 71) ** 0.6)
    size = c.get("each", 0.12 * c["radius"]) * (0.7 + 0.6 * rnd.uniform(seed, i, 72))
    when = c["t"] + c.get("seconds", 0.8) * rnd.uniform(seed, i, 73)
    own = {k: c[k] for k in ("wind", "drag", "nodes", "tail", "sparks", "size", "life", "sink", "settle", "kelvin", "speckle", "grains", "tailPower") if k in c}
    return [{**own, "kind": "shell", "t": float(when[k]), "pos": (np.array(c["pos"], float) + d[k] * away[k]).tolist(), "radius": float(size[k]), "stars": c.get("stars", 46),
             "colour": c["colours"][k % len(c["colours"])], "power": c.get("power", 1.0), "smoke": 0, "seed": seed * 1000 + k} for k in range(n)]


def _flowers_segments(c, t, shutter):
    return Segments.join([shell.segments(f, t, shutter) for f in flowers(c) if 0 <= t - f["t"] < 1.3 * f.get("life", 2.6)]) if t >= c["t"] else None


def _dust_segments(c, t, shutter):
    """Single sparks that hang in the air round the camera, for a flight through a burst. They stand on a grid in space, so they never jump: only those near the lens are drawn."""
    if not c["t"] <= t < c["t1"]:
        return None
    cam, seed, step, far = camera_at(shot_at(t), t).pos, c.get("seed", 1), c.get("spacing", 6.0), c.get("range", 90.0)
    fall = np.array([wind(c)[0], wind(c)[1], -c.get("sink", 6.0)]) * (t - c["t"])
    n = int(np.ceil(far / step))
    mid = np.floor((cam - fall) / step).astype(int)
    g = np.stack(np.meshgrid(*[np.arange(-n, n + 1)] * 3, indexing="ij"), -1).reshape(-1, 3) + mid
    key = (g[:, 0] * 73_856_093) ^ (g[:, 1] * 19_349_663) ^ (g[:, 2] * 83_492_791)
    p = (g + np.stack([rnd.uniform(seed, key, k) for k in (81, 82, 83)], -1)) * step + fall
    near = np.linalg.norm(p - cam, axis=1) / far
    out = np.linalg.norm(p - np.array(c["pos"], float) - fall, axis=1) / c["radius"]
    keep = (near < 1) & (out < 1)
    p, key, near, out = p[keep], key[keep], near[keep], out[keep]
    rings = np.array([colour(k) for k in c["colours"]])                        # from the edge to the heart
    at = np.clip((1 - out) * len(rings) - 0.5 + 0.35 * rnd.gauss(seed, key, 84), 0, len(rings) - 1)
    k = np.minimum(at.astype(int), len(rings) - 2)
    rgb = rings[k] + (rings[k + 1] - rings[k]) * (at - k)[:, None]
    glint = rnd.uniform(seed, key, 86) < c.get("glints", 0.15)
    rgb[glint] = colour("white")
    beat = 0.35 + 1.3 * (0.5 + 0.5 * np.sin(2 * np.pi * (rnd.uniform(seed, key, 87) + (t - c["t"]) * (2 + 5 * rnd.uniform(seed, key, 88))))) ** 3
    light = c.get("power", 1.0) * (0.05 + rnd.uniform(seed, key, 89) ** 5) * beat * (1 - near ** 2) ** 2 * smooth(2.5, 14, near * far) * smooth(0, c.get("grow", 0.3), t - c["t"]) * (1 - smooth(c["t1"] - 0.8, c["t1"], t)) * (1 - smooth(0.85, 1, out))
    size = c.get("size", 0.06) * (0.6 + 0.8 * rnd.uniform(seed, key, 90))
    return Segments(p, p + (wind(c) - [0, 0, c.get("sink", 6.0)]) * min(shutter, 0.02), rgb * light[:, None], size, np.ones(len(p), np.uint8))


KINDS = {
    "shell": shell,
    "flowers": _kind(_flowers_segments),
    "dust": SimpleNamespace(segments=_dust_segments, lights=lambda c, t: [], puffs=_none),       # it follows the camera: it must not light the land
    "comet": _kind(_comet_segments),
    "girandola": _kind(_girandola_segments),
    "mine": _kind(_blast_segments, _blast_puffs),
    "waterfall": _kind(_fountain_segments),
    "fountain": _kind(_fountain_segments),
    "blast": _kind(_blast_segments, _blast_puffs),
    "crackers": _kind(_crackers_segments),
    "flame": _kind(_flame_segments),
}
