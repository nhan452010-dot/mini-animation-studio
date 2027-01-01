"""Through a print on the engraver's bench, from Rome to Green Park."""
from functools import lru_cache

import cv2
import numpy as np

from film import Segments, camera_at, shot, spark_at
from kits import world
from kits.pyro import api as pyro
from kits.pyro import grains
from kits.pyro.palette import black_body, colour
from shots.s09.s09_intaglio import SCALE, impression

S = shot("S09")
JETS = S["pyro"][:2]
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
                               np.full(n, .43), age, .18, 1 / 60, eye * 100, seed, near=175, scatter=6, grain=.018, short=1.45)
            tail.a /= 100
            tail.b /= 100
            tail.r /= 100
            for p in (tail.a, tail.b):
                p[:, 2] = np.maximum(p[:, 2], -.18 * p[:, 2])
            parts.append(tail)
    jet = pyro.segments(JETS, t)
    jet.one = np.ones(len(jet.a), np.uint8)
    return Segments.join([jet, *parts])


def scorch(x, y, hdr, z, t):
    age = t - FLAME["t"] + .1
    if age <= 0:
        return
    cx, cy, _ = FLAME["pos"]
    radius = .112 * age ** .76
    d = np.hypot((x - cx - .038) * 1.02, (y - cy + .035) * 1.15)
    region = (d < radius + .038) & (x > .094) & (x < .31)
    p = np.column_stack((x[region], y[region]))
    spread = np.minimum(radius - d[region], p[:, 0] - .112)
    b = world.burn(p, spread, t, seed=FLAME["seed"])
    h = hdr[region] * b.shade[:, None] * (1 - b.toast[:, None] * [.45, .77, .95])
    h = h * (1 - b.char[:, None]) + .008 * b.char[:, None]
    h = h * (1 - b.hole[:, None]) + .00065 * b.hole[:, None]
    h += b.rim[:, None] * 19 * black_body(1780)
    hdr[region] = h * (1 - b.flakes[:, None]) + b.flakes[:, None] * [.15, .061, .01]
    z[region] -= b.lift + b.flake_lift


def bench(cam, size, quality, t, lights):
    w, h = size
    f = float(cam.focal(h))
    u = (np.arange(w, dtype=np.float32) + .5 - w / 2) / f
    v = (h / 2 - .5 - np.arange(h, dtype=np.float32)[:, None]) / f
    dx, dy, dz = [float(a) * u + float(b) * v + float(c) for a, b, c in zip(cam.right, cam.up, cam.forward)]
    z = -float(cam.pos[2]) / dz
    x, y = float(cam.pos[0]) + dx * z, float(cam.pos[1]) + dy * z
    empty = np.zeros_like(z)
    paper = (abs(x) < .31) & ((abs(y + .42) < .43) | (abs(y - .52) < .43))
    texture = np.zeros((*z.shape, 2), np.float32)
    for cy, drawing in zip((-.42, .52), prepare(size, quality)):
        texture += cv2.remap(drawing, (.31 + x) * (1000 * SCALE), (.43 + cy - y) * (1000 * SCALE), cv2.INTER_LINEAR)
    key = S["look"]["key"]
    sepia = np.array(key["rgb"], np.float32)
    candle = (1 + .04 * np.sin(17 * t)) * .53 / (.16 + (x - .46)**2 + (y - .14)**2)
    illumination = candle[..., None] * sepia + np.array(S["look"]["ambient"], np.float32)
    for li in lights:
        a, b, height = map(float, li.pos)
        falloff = height / ((x - a)**2 + (y - b)**2 + height**2 + float(li.size)**2 + .0001)**1.5
        illumination += falloff[..., None] * li.rgb.astype(np.float32) / np.pi
    hero = spark_at(S, t)
    a, b, height = map(float, hero["pos"])
    pool = .0017 / ((x - a)**2 + (y - b)**2 + height**2 + .0006)
    illumination += pool[..., None] * colour("amber")
    glint = np.exp(-((x - .3 * y - .26 + float(cam.pos[0])) / .09)**2)
    alb = np.where(paper, texture[..., 0] + 2.7 * glint * texture[..., 1], .034)
    hdr = (alb[..., None] * illumination).astype(np.float32)
    scorch(x, y, hdr, z, t)
    return world.View(hdr, z, empty, empty)


def frame(t, size, quality):
    cam = camera_at(S, t)
    lights = pyro.lights(S["pyro"], t)
    view = bench(cam, size, quality, t, lights)
    fire = jump(t, cam.pos)
    move = tuple(camera_at(S, np.clip(t + dt, S["t0"], S["t1"])) for dt in (-1 / 120, 1 / 120))
    return world.finish(S, t, cam, view, fire, lights, move=move)
