"""A shell opens once. Its stars, shed metal and smoke can be sampled in any order."""
import numpy as np

from film import Light, Puffs, Segments, camera_at, shot_at

from . import grains, rnd
from .flight import fly, smooth, strand, wind
from .palette import colour


def _style(c):
    style = c.get("style")
    if not style:
        return c
    life = c.get("life", 2.6)
    defaults = {
        "peony": dict(tail=0, spread=0.035),
        "chrysanthemum": dict(tail=0.52 * life, nodes=18),
        "willow": dict(tail=0.65 * life, nodes=22, stars=650, glitter=0.5, sink=0.85 * c["radius"] / life),
        "kamuro": dict(tail=0.85 * life, nodes=26, stars=850, glitter=0.9, kelvin=2150, sink=0.53 * c["radius"] / life),
        "palm": dict(tail=0.7 * life, stars=9, size=c["radius"] * 0.017, tailPower=1.6),
        "crossette": dict(tail=0.16 * life, stars=52),
        "strobe": dict(tail=0, glitter=1.0),
        "pistil": dict(pistil={"radius": c["radius"] * 0.46, "stars": 80, "colour": "teal"}),
    }
    return {**defaults[style], **c}


def _charge(c):
    # Calibrate against the original shells. Distributing the same charge over more stars does not add fuel.
    return c.get("power", 2.0) * (0.9 if c.get("style") == "palm" else 2.3) * c["radius"]


def _break(c, age, shutter, power):
    """A magnesium core for three frames and a spray of fine hot metal just inside the stars."""
    if age >= 0.45:
        return None
    pos, radius = np.array(c["pos"], float), c["radius"]
    seed, n = c.get("seed", 1), max(40, c.get("stars", 220) // 2)
    i = np.arange(n)
    k = c.get("drag", 1.7)
    speed = radius * k * (0.25 + 0.67 * rnd.uniform(seed, i, 60))
    p, v = fly(pos, rnd.directions(seed, i, 61) * speed[:, None], k * 1.8, age, wind(c))
    life = 0.12 + 0.33 * rnd.uniform(seed, i, 63)
    u = np.clip(age / life, 0, 1)
    hot = colour("white") + u[:, None] * (colour("amber") - colour("white"))
    energy = hot * (0.35 * power / n * (1 - u) ** 2)[:, None]
    core = 4.5 * power * (1 - smooth(0, 0.09, age)) ** 2
    return Segments.join([
        Segments(pos[None], pos[None], colour("white")[None] * core, np.array([radius * 0.025])) if core else None,
        Segments(p, p - v * min(shutter, age), energy, radius * 0.001 * (1.5 - u)),
    ])


def _arms(c, seed, i, d, life):
    # Each parent splits into a cross in its own tangent plane. The four children share its trajectory up to the split.
    normal = np.cross(d, rnd.directions(seed, i, 55))
    normal /= np.linalg.norm(normal, axis=1, keepdims=True)
    side = np.cross(normal, d)
    cross = np.stack([normal, side, -normal, -side], 1).reshape(-1, 3)
    split = life * (0.34 + 0.09 * rnd.uniform(seed, i, 57))
    return cross * c["radius"] * 0.38, split.repeat(4)


def _layer(c, age, shutter):
    life, k, radius = c.get("life", 2.6), c.get("drag", 1.7), c["radius"]
    tail, seed, n = c.get("tail", 0.35), c.get("seed", 1), c.get("stars", 220)
    if age >= 1.12 * life + tail or not n:
        return None
    style, single = c.get("style"), c.get("grains") is not None               # {} means grains with the usual numbers
    i = np.arange(n)
    d = rnd.sphere(n, seed, c.get("disorder", 0.25))
    if "ring" in c:
        a = 2 * np.pi * i / n
        d = np.stack([np.cos(a), np.sin(a) * c["ring"], np.sin(a) * np.sqrt(1 - c["ring"] ** 2)], -1)
    elif style == "palm":
        d[:, 2] = 0.45 + 0.55 * abs(d[:, 2])
        d /= np.linalg.norm(d, axis=1, keepdims=True)

    spread = rnd.gauss(seed, i, 3)
    v0 = d * (radius * k * (1 + c.get("spread", 0.05) * spread))[:, None]
    draw = rnd.uniform(seed, i, 4)
    lives = life * (0.88 + 0.24 * rnd.uniform(seed, i, 5)) * np.where(draw < 0.08, 0.45, 1)
    size = c.get("size", max(0.12, radius * 0.004)) * (0.67 + 0.66 * rnd.uniform(seed, i, 6))
    power = (0.003 + rnd.uniform(seed, i, 7) ** 3.8) * (draw >= 0.03)
    if single:                                                                # seen from inside, stars of one kind burn alike
        power = (0.35 + rnd.uniform(seed, i, 7) ** 2) * (draw >= 0.03)
    power *= _charge(c) / max(power.sum(), 1e-9)
    sink = c.get("sink", 9.81 / k) * (0.78 + 0.44 * rnd.uniform(seed, i, 8))
    # Upper stars lose more height than lower ones: a slightly compressed sphere as it falls.
    sink += d[:, 2] * (0.09 * radius / life)
    split = style == "crossette" and (single or age >= 0.34 * life)           # grains keep their place in line only if the four arms exist from the start
    if split:
        impulse, when = _arms(c, seed, i, d, life)
        i, v0, spread, lives, size, power, sink = (np.repeat(a, 4, axis=0) for a in (i, v0, spread, lives, size, power / 4, sink))
        # Vary the fragments only after they separate. The four shares always sum to their parent's energy.
        raw = 0.4 + rnd.uniform(seed, np.arange(4 * n), 56).reshape(-1, 4)
        gain = (raw / raw.mean(1, keepdims=True)).ravel()
        factor = 1 + (gain - 1) * smooth(0, 0.08, age - when)
        power *= factor
        size *= np.sqrt(factor)
    origin = np.asarray(c["pos"], float)
    # Small eddies bend the falling ends independently. The bulk still follows the cue wind.
    breeze = wind(c) + rnd.directions(seed, i, 28)[:, None] * (0.09 * radius / life)

    def at(s):
        p, v = fly(origin, v0[:, None], k, s[..., None], breeze, sink[:, None, None], c.get("settle"))
        if split:
            dt = np.maximum(s - when[:, None], 0)[..., None]
            kick = np.exp(-grains.BREAK * dt)
            p += impulse[:, None] * (1 - kick)
            v += impulse[:, None] * (grains.BREAK * kick) * (dt > 0)
        return p, v

    first = colour(c.get("colour", "gold"))

    def tint(s):
        if "to" not in c:
            return first
        # Stars on the outside burn through the coating first.
        change = c.get("change", 0.5) * np.clip(1 - 0.14 * spread, 0.55, 1.45)
        w = smooth(-0.035, 0.035, s / life - change[:, None])
        return first + (colour(c["to"]) - first) * w[..., None]

    x, v = at(np.array([[age]]))
    glow = smooth(0, 0.055, age) * (1 - smooth(0.72, 1, age / lives)) * (0.38 + 1.6 * np.exp(-age / 0.25))
    willow = style in ("willow", "kamuro") or (style is None and tail > 1.2)
    glitter = c.get("glitter", 0.75 if willow else 0.0)
    if glitter:
        phase = rnd.uniform(seed, i, 10) + age * (2.2 + 4.8 * rnd.uniform(seed, i, 11))
        pulse = (0.5 + 0.5 * np.sin(2 * np.pi * phase)) ** 4
        glow *= 1 + glitter * (3.6 * pulse - 1) * (smooth(0.42, 0.84, age / lives) if willow else 1)
    # Fuel pellets do not burn at a constant rate.
    phase = rnd.uniform(seed, i, 31) * 2 * np.pi
    glow *= 1 + 0.22 * np.sin(phase + age * (4 + 9 * rnd.uniform(seed, i, 32)))
    rgb = tint(age) * (power * glow)[:, None, None]
    on = (power * glow) > 0
    head = Segments(x[on, 0], (x - v * min(age, shutter))[on, 0], rgb[on, 0], size[on], np.ones(on.sum(), np.uint8))
    if tail <= 0 or not age:
        return head

    if single:
        eye = camera_at(shot_at(c["t"] + age), c["t"] + age).pos
        second = colour(c["to"]) if "to" in c else first
        turn = c.get("change", 0.5) * np.clip(1 - 0.14 * spread, 0.55, 1.45)
        steady = smooth(0, 0.055, age) * (1 - smooth(1.0 * life, 1.0 * life + tail, age))
        return Segments.join([head, grains.shed(origin, v0, k, breeze[:, 0], sink, c.get("settle", 1 / k), lives, power * c.get("tailPower", 0.55) * steady, first, second, turn, age, tail,
                                                min(shutter, age), eye, seed, arms=(impulse, when) if split else None, **c["grains"])])

    # Pin the emission times to each star. Only the partial first and last intervals change length as the shutter advances.
    m = c.get("nodes", 12)
    phase = rnd.uniform(seed, i, 12)[:, None]
    duration = tail * (0.58 + 0.42 * rnd.uniform(seed, i, 18))[:, None]
    step = duration / m
    lag = np.clip(np.arange(m + 2) - 1 + (age / step - phase) % 1, 0, m) * step
    born = np.clip(age - lag, 0, lives[:, None])
    old = age - born
    p, vel = at(born)
    u = (old[:, 1:] + old[:, :-1]) / (2 * duration)
    dt = -np.diff(born, axis=1) / duration
    # Metal slows in the wake. Its drift grows with time out of the star.
    p, _ = fly(p, vel * 0.12, 3.2, old[..., None], breeze)
    ember = c.get("sparks", True)
    if ember:
        heat = c.get("kelvin", 2300) / 2450 * (1 + 0.09 * spread[:, None])
        h = np.clip((1 - u) * heat, 0, 1.2)
        warm = np.stack([np.ones_like(h), 0.014 + 0.53 * h ** 1.05, 0.004 + 0.17 * h ** 2.5], -1)
    else:
        warm = tint((born[:, :-1] + born[:, 1:]) * 0.5)
    fraction = (1 - np.clip(u, 0, 1)) ** 1.55
    # Less metal is shed in the first instant. Leave room to see into the heart of the shell.
    fraction *= smooth(0, min(0.38, life * 0.07), born[:, :-1] - 0.5 * dt * duration)
    amount = power[:, None] * c.get("tailPower", 0.55) * dt * (1.30 if ember else 2.05) * fraction
    if c.get("speckle", True):
        cell = i[:, None] * 65537 + np.rint(born[:, 1:] / step - phase).astype(int)
        amount *= 0.74 + 0.78 * rnd.uniform(seed, cell, 13) ** 2
    e = warm * amount[..., None]
    keep = amount > 0
    a, b = p[:, :-1][keep], p[:, 1:][keep]
    r = (size[:, None] * (0.42 - 0.24 * u))[keep]
    t = c["t"] + age
    cam = camera_at(shot_at(t), t)
    width = np.broadcast_to(size[:, None], amount.shape)[keep]
    if not ember or not c.get("speckle", True):
        return Segments.join([head, strand(a, b, e[keep], r, cam)])
    # Split the light between a continuous strand and detached, short-lived glints.
    shear = rnd.directions(seed, i, 15)[:, None]
    drift = shear * (size[:, None] * (old / duration) * 5.0)[..., None]
    # A lighter ribbon breaks into cooling grains in the wake.
    waviness = np.sin(5.0 * born + phase * 19) + 0.45 * np.sin(10.0 * born + phase * 53)
    q = p + drift * (1 + 0.17 * waviness[..., None])
    j = rnd.uniform(seed, cell[keep], 17)
    share = (0.045 + 0.23 * j)[:, None]
    loose = smooth(0.035, 0.31, u[keep]) * j ** 0.35
    start, end = q[:, :-1][keep], q[:, 1:][keep]
    # Cold grains move apart as drag takes hold, not in evenly spaced dashes.
    delta = end - start
    drift = rnd.directions(seed, cell[keep], 36) * (width * loose * 4.8)[:, None]
    start += drift + delta * (loose * j)[:, None]
    end += drift - delta * (loose * (1 - j))[:, None]
    return Segments.join([head, strand(a, b, e[keep] * (1 - share), r, cam),
                          strand(start, end, e[keep] * share, r * 0.65, cam)])


def segments(c, t, shutter):
    age = t - c["t"]
    if age < 0:
        return None
    c = _style(c)
    power = _charge(c)
    parts = [_break(c, age, shutter, power), _layer(c, age, shutter)]
    if c.get("pistil"):
        inner = {**c, "style": None, "pistil": None, "seed": c.get("seed", 1) + 71, **c["pistil"]}
        if "to" not in c["pistil"]:
            inner.pop("to", None)
        parts.append(_layer(_style(inner), age, shutter))
    return Segments.join(parts)


def lights(c, t):
    grains_ = c.get("grains")
    fire = segments({**c, "grains": {**grains_, "most": 200}} if grains_ is not None else c, t, 1 / 60)          # as a lamp a trail needs few grains, and the same number from everywhere
    if fire is None or not len(fire.a):
        return []
    rgb = fire.rgb.sum(0)
    weight = fire.rgb.sum(1)
    if not weight.sum():
        return []
    mid = (fire.a + fire.b) * 0.5
    centre = np.average(mid, 0, weights=weight)
    radius = np.sqrt(np.average(((mid - centre) ** 2).sum(1), weights=weight))
    # A cut can jump from a hill to the bank under the same shell. Fade the lamp weights across it.
    def extent(view):
        distance = np.linalg.norm(centre - view.pos)
        return 0.8 * smooth(0.18, 0.46, radius / max(distance, 0.001))

    shot = shot_at(t)
    share = extent(camera_at(shot, t))
    cut = shot["t0"]
    if c["t"] < cut <= t < cut + 0.35:
        before = extent(camera_at(shot_at(np.nextafter(cut, -np.inf)), cut))
        share = before + (share - before) * smooth(0, 0.35, t - cut)
    size = max(0.55 * radius, 0.024 * c["radius"])
    lamps = [Light(centre, rgb * (1 - share), size)]
    if share:
        for direction in ((1, 1, 1), (-1, 1, -1), (1, -1, -1), (-1, -1, 1)):
            lamps.append(Light(centre + 0.36 * radius * np.array(direction), rgb * (share / 4), size * 0.73))
    return lamps


def puffs(c, t):
    age, n, seed, radius = t - c["t"], int(c.get("smoke", 16)), c.get("seed", 1), c["radius"]
    if not 0 < age < 16 or not n:
        return None
    i = np.arange(n)
    reach = 0.08 + 0.77 * rnd.uniform(seed, i, 45)
    d = rnd.directions(seed, i, 43) * reach[:, None]
    spread = 1 - np.exp(-c.get("drag", 1.7) * age)
    p = c["pos"] + d * radius * spread + wind(c) * age * (0.65 + 0.45 * reach)[:, None]
    p[:, 2] += age * (0.7 - 1.6 * reach)
    r = radius * (0.12 + 0.11 * np.sqrt(age)) * (0.62 + 0.68 * rnd.uniform(seed, i, 46))
    fade = smooth(0.04, 0.65, age) * (1 - smooth(3, 16, age))
    density = c.get("smokiness", 1) * fade * (0.16 + 0.24 * rnd.uniform(seed, i, 47)) / (1 + age * 0.2)
    return Puffs(p, r, density, seed * 100.0 + i)
