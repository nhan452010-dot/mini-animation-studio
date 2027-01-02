"""Through a print on the engraver's bench, from Rome to Green Park."""
from functools import lru_cache

import cv2
import numpy as np

from film import Puffs, Segments, camera_at, shot, spark_at
from kits import world
from kits.pyro import api as pyro
from kits.pyro import grains
from kits.pyro.palette import black_body, colour
from shots.s09.s09_bench import furniture, tongues
from shots.s09.s09_intaglio import SCALE, impression

S = shot("S09")
JETS = [dict(c, uneven=.95) for c in S["pyro"][:2]]
FLAME = S["pyro"][-1]


@lru_cache(3)
def prepare(size, quality):
    return [impression(london, size[1]) for london in (False, True)]


def jump(t, eye):
    """Each jet spits out a few larger coals. Solve their wakes in centimetres."""
    parts = []
    for c in JETS:
        for pulse in range(4):
            age = t - c["t"] - pulse * .31
            if not 0 < age < .44:
                continue
            seed = c["seed"] * 31 + pulse
            rng = np.random.default_rng(seed)
            n = 6
            velocity = rng.normal([0, 0, 118], [48, 24, 26], (n, 3))
            origin = np.array(c["pos"]) * 100
            life = rng.uniform(.14, .26, n)
            power = rng.uniform(.4, 1.4, n) * c["power"]
            sink = np.full(n, 981 / c["drag"])
            tail = grains.shed(origin, velocity, c["drag"], np.zeros_like(velocity), sink, 1 / c["drag"], life, power, colour("gold"), colour("amber"),
                               np.full(n, .43), age, .18, 1 / 60, eye * 100, seed, near=310, scatter=11, grain=.018, short=1.45)
            tail.a /= 100
            tail.b /= 100
            tail.r /= 100
            for p in (tail.a, tail.b):
                p[:, 2] = np.maximum(p[:, 2], -.18 * p[:, 2])
            parts.append(tail)
    jet = pyro.segments(JETS, t)
    # Resolve the short wakes too. The horizontal bearing stays fixed under
    # gravity and drag, so each fragment keeps its place as its parent flies.
    back = jet.b - jet.a
    az = np.arctan2(back[:, 1], back[:, 0])
    tips = Segments(jet.a, jet.a + .085 * back, jet.rgb * [.53, .76, 1.15], jet.r * .78)
    for i in range(9):
        phi = az * (17 + i ** 2 * 13) + i * 2.4
        u = ((i + .57 + .42 * np.sin(phi)) / 9) ** 1.45
        cross = np.column_stack((np.cos(phi), np.sin(phi), np.sin(3 * phi)))
        dust = jet.a + u[:, None] * (back + .0023 * cross)
        dust[:, 2] = np.maximum(0, dust[:, 2])
        heat = .17 * (1 - u) ** 1.3 * (1 + .75 * np.sin(4 * phi))
        parts.append(Segments(dust, dust + .04 * (jet.b - dust), jet.rgb * heat[:, None] * [1., .76, .47], jet.r * (.63 - .4 * u)))
    hero = spark_at(S, t)
    p = hero["pos"][None]
    point = Segments(p, p, colour("gold")[None] * .00092 * hero["power"], np.array([hero["r"] * .52]))
    return Segments.join([tips, point, *parts])


def convection(t):
    """Soot and bits of glowing paper lift off the advancing right edge."""
    rng = np.random.default_rng(FLAME["seed"])
    born = rng.uniform(0, S["t1"] - FLAME["t"], 286)
    age = t - FLAME["t"] - born
    phase = rng.uniform(1.32, 3.21, len(age))
    radius = .098 * (born + .1)**.76
    cx, cy, _ = FLAME["pos"]
    base = np.column_stack((cx + .038 + radius * np.cos(phase), cy - .035 + .87 * radius * np.sin(phase), .006 + born * 0))
    drift = rng.normal([.065, .012, .41], [.09, .064, .12], base.shape)
    p = base + drift * age[:, None]
    life = rng.uniform(.085, .47, len(age))
    live = (age > 0) & (age < life)
    heat = (1 - age[live] / life[live]) * np.minimum(1, born[live] * 7)
    flux = heat**2 * rng.uniform(.000002, .000034, len(age))[live]
    flakes = Segments(p[live], p[live] - drift[live] / 60, flux[:, None] * black_body(1160 + 1490 * heat),
                      .00011 * (1 + heat), np.ones(len(heat), np.uint8))
    old = age[::8]
    smoke = Puffs(base[::8] + .61 * drift[::8] * old[:, None], .018 + .072 * old,
                  .17 * np.clip(6 * old, 0, 1) * np.clip(1 - old, 0, 1), FLAME["seed"] + np.arange(len(old)))
    return flakes, smoke


def scorch(x, y, hdr, z, t, pos):
    age = t - FLAME["t"] + .1
    if age <= 0:
        return
    cx, cy, _ = FLAME["pos"]
    radius = .098 * age ** .76
    d = np.hypot((x - cx - .038) * 1.02, (y - cy + .035) * 1.15)
    region = (d < radius + .038) & (x > .094) & (x < .31)
    p = np.column_stack((x[region], y[region]))
    spread = np.minimum(radius - d[region], p[:, 0] - .112)
    b = world.burn(p, spread, t, seed=FLAME["seed"])
    h = hdr[region] * b.shade[:, None] * (1 - b.toast[:, None] * [.45, .77, .95])
    h = h * (1 - b.char[:, None]) + .008 * b.char[:, None]
    h = h * (1 - b.hole[:, None]) + .00065 * b.hole[:, None]
    heat = .55 + .45 * np.sin(p[:, 0] * 277 + p[:, 1] * 329 - 12 * t)
    h += (b.rim * (3 + 22 * heat))[:, None] * black_body(1370 + 640 * heat)
    h += ((1 - b.hole) * np.exp(-abs(spread) * 85))[:, None] * [.23, .053, .004]
    hdr[region] = h * (1 - b.flakes[:, None]) + b.flakes[:, None] * [.15, .061, .01]
    z[region] -= b.lift + b.flake_lift
    tongues(hdr, x, y, pos, t, t - FLAME["t"], cx + .038, cy - .035, radius, FLAME["height"])


def bench(cam, size, quality, t, lights):
    w, h = size
    f = float(cam.focal(h))
    u = (np.arange(w, dtype=np.float32) + .5 - w / 2) / f
    v = (h / 2 - .5 - np.arange(h, dtype=np.float32)[:, None]) / f
    dx, dy, dz = [float(a) * u + float(b) * v + float(c) for a, b, c in zip(cam.right, cam.up, cam.forward)]
    z = -float(cam.pos[2]) / dz
    x, y = float(cam.pos[0]) + dx * z, float(cam.pos[1]) + dy * z
    empty = np.zeros_like(z)
    grain = np.sin(x * 1917 + y * 4677) + np.sin(x * 3319 - y * 2155)
    edge = np.maximum(abs(x) - .31, np.minimum(abs(y + .42), abs(y - .52)) - .43)
    paper = edge + .00023 * grain + .00034 * np.sin(142 * (x + y)) < 0
    texture = np.zeros((*z.shape, 2), np.float32)
    for cy, drawing in zip((-.42, .52), prepare(size, quality)):
        texture += cv2.remap(drawing, (.31 + x) * (1000 * SCALE), (.43 + cy - y) * (1000 * SCALE), cv2.INTER_LINEAR)
    key = S["look"]["key"]
    sepia = np.array(key["rgb"], np.float32)
    candle = (1 + .04 * np.sin(17 * t)) * .53 / (.16 + (x - .46)**2 + (y - .14)**2)
    illumination = candle[..., None] * sepia + np.array(S["look"]["ambient"], np.float32)
    # Light reaches the two leaves in narrow pools, raking along the ridges of ink.
    gap = np.minimum(abs(y + .32), abs(y - .52))
    illumination *= (.026 + 1.14 * np.exp(-((x - .042)**2 / .032 + gap**2 / .049)))[..., None]
    # Stop down slightly once the wing catches.
    illumination *= 1 - .39 * float(np.clip((t - FLAME["t"]) * 1.7, 0, 1))
    for li in lights:
        a, b, height = map(float, li.pos)
        falloff = height / ((x - a)**2 + (y - b)**2 + height**2 + float(li.size)**2 + .0001)**1.5
        illumination += .62 * falloff[..., None] * li.rgb.astype(np.float32) / np.pi
    hero = spark_at(S, t)
    a, b, height = map(float, hero["pos"])
    pool = .0011 / ((x - a)**2 + (y - b)**2 + height**2 + .0006)
    illumination += pool[..., None] * colour("amber")
    glint = np.exp(-((x - .3 * y - .26 + float(cam.pos[0])) / .09)**2)
    alb = np.where(paper, texture[..., 0] + 2.7 * glint * texture[..., 1], .034)
    hdr = (alb[..., None] * illumination).astype(np.float32)
    hdr *= (1 + .043 * grain + .27 * np.exp(-abs(edge) * 721))[..., None]
    furniture(hdr, z, x, y, cam.pos, t)
    scorch(x, y, hdr, z, t, cam.pos)
    return world.View(hdr, z, empty, empty)


def frame(t, size, quality):
    cam = camera_at(S, t)
    lights = pyro.lights([*JETS, FLAME], t)
    view = bench(cam, size, quality, t, lights)
    flakes, smoke = convection(t)
    fire = Segments.join([jump(t, cam.pos), flakes])
    move = tuple(camera_at(S, np.clip(t + dt, S["t0"], S["t1"])) for dt in (-1 / 1000, 1 / 1000))
    return world.finish(S, t, cam, view, fire, lights, smoke, own_spark=True, move=move)
