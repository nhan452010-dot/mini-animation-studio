"""Ride the shell. The tracking layer is ray traced in the moving frame of the ball."""
from dataclasses import replace
from functools import lru_cache

import cv2
import numpy as np

from film import Light, Segments, camera_at, shot, spark_at
from film.camera import Camera
from kits import world
from kits.pyro import api as pyro
from kits.world import valley
from kits.world.sky import directions

S = shot("S16")
MOON = np.array(S["look"]["moon"]["dir"])
MOON /= np.linalg.norm(MOON)
GOLD = np.array([1., .31, .046], np.float32)


def ease(a, b, t):
    f = np.clip((t-a)/(b-a), 0, 1)
    return f*f*(3-2*f)


@lru_cache(1)
def aerial():
    """Over the north bank, facing down. The launch field is at the village end of the plate."""
    cam = Camera.looking((410, -1380, 3200), (410, -1380, 0), 44)
    lamp = Light(np.array([0, -530, 460.]), np.ones(3), 160)
    return world.plates("valley", valley.build, cam, (2112, 1320), [lamp], heart=(0, -530, 0), spp=16)


def prepare(size, quality):
    aerial()


def ground(cam, d, t):
    p = aerial()
    z = cam.pos[2]/np.maximum(.0001, -d[..., 2])
    x = cam.pos[0] + z*d[..., 0]
    y = cam.pos[1] + z*d[..., 1]
    f = p.cam.focal(len(p.z))/p.cam.pos[2]
    u = (p.z.shape[1]/2 - (x + p.cam.pos[0])*f).astype(np.float32)
    v = (p.z.shape[0]/2 + (y + 530 + p.cam.pos[1])*f).astype(np.float32)
    draw = lambda layer: cv2.remap(layer, u, v, cv2.INTER_LINEAR)
    land = draw(p.dome)*[.038, .046, .084] + draw(p.own)*1.3
    land += draw(p.lit[0])*GOLD*(.4 + 7*np.exp(-6*(t-60)))
    land += draw(p.wet)[..., None]*[.003, .008, .025]
    land *= (1-ease(1050, 2110, z))[..., None]
    lamps = valley.lanterns(t, 1.2)
    a = lamps.a * [-1, -1, 1] - [0, 530, valley.height(0., -530.)+.3]
    fire = Segments(a, a, lamps.rgb, lamps.r, np.ones(len(a), np.uint8))
    return land, z, fire


def background(t, cam, size):
    d = directions(cam, size).astype(np.float32)
    h, w = d.shape[:2]
    sky = ease(-.025, .005, d[..., 2])
    land, z, lamps = np.zeros_like(d), np.full((h, w), 5000.), None
    if t < 61.65:
        land, z, lamps = ground(cam, d, t)
    above = ease(61.32, 61.6, t)
    z = np.minimum(z, np.maximum(cam.pos[2]-475., 1)/np.maximum(-d[..., 2], .0001)) if above else z
    land = land*(1-above) + np.array([.07, .095, .15])*above
    depth = np.where(sky >= 1, np.inf, z*(d@cam.forward))
    return world.View((land*(1-sky[..., None])).astype(np.float32), depth.astype(np.float32), sky, np.zeros_like(sky)), lamps


def shell(out, t, cam, size):
    """Exact nearest intersection with the 1.2 m paper sphere. It shares our velocity, so the valley streaks behind it."""
    point = spark_at(S, t)
    q = point["pos"] - cam.pos
    k = ease(63.2, 64.47, t)
    pole = (1-k)*np.array([.30, -.42, -.42]) - k*q/np.linalg.norm(q)*.666
    centre = q - .666*pole/np.linalg.norm(pole)
    d = directions(cam, size)
    along = d@centre
    delta = along*along - (centre@centre - .6**2)
    i = delta > 0
    dist = along[i] - np.sqrt(delta[i])
    n = (dist[:, None]*d[i] - centre)/.6
    shade = np.maximum(0, -n[:, 2])*(1-ease(61.4, 63.25, t))
    out.hdr[i] = [.011, .008, .006] + shade[:, None]*GOLD
    out.z[i] = dist*(d[i]@cam.forward)


def frame(t, size, quality):
    cam = camera_at(S, t)
    shutter = (1-.69*ease(61.48, 63.17, t))/58
    def lens(at):
        c = camera_at(S, np.clip(at, 60, 64.5), jolt=t)
        return replace(c, vfov=cam.vfov)
    view, lamps = background(t, cam, size)
    sparks = pyro.segments(S["pyro"], t, shutter)
    sparks.rgb *= 1-ease(61.4, 63.16, t)
    fire = Segments.join([lamps, sparks])
    move = (lens(t-shutter/2), lens(t+shutter/2))
    out = world.finish(S, t, cam, view, fire, own_spark=True, move=move)
    shell(out, t, cam, size)
    return out
