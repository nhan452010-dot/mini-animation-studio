"""Ride the shell. The tracking layer is ray traced in the moving frame of the ball."""
from dataclasses import replace
from functools import lru_cache

import cv2
import numpy as np

from film import Light, Segments, camera_at, path_at, shot, spark_at
from film.camera import Camera
from kits import world
from kits.pyro import api as pyro
from kits.world import valley
from kits.world.sky import directions
from s16_cloud import cloud, crossing
from s16_field import festival, flash
from s16_paper import embers, overlaps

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
    wet = draw(p.wet)[..., None]
    wave = .45 + .2*np.sin(x*.45 + y*2-t*4) + .19*np.sin(y*5 + x*.13 + t*2)
    land *= 1 - .94*wet
    land += wet*wave[..., None]*[.006, .013, .037]
    flash(land, x, y, t)
    land *= (1-ease(1050, 2110, z))[..., None]
    lamps = valley.lanterns(t, 2.7)
    a = lamps.a * [-1, -1, 1] - [0, 530, valley.height(0., -530.)+.3]
    fire = Segments(a, a, lamps.rgb, lamps.r, np.ones(len(a), np.uint8))
    return land, z+10, Segments.join([fire, festival()])


def background(t, cam, size):
    d = directions(cam, size).astype(np.float32)
    h, w = d.shape[:2]
    sky = ease(-.025, .005, d[..., 2])
    land, z, lamps = np.zeros_like(d), np.full((h, w), 5000.), None
    if t < 61.65:
        land, z, lamps = ground(cam, d, t)
    if t > 61.26:
        above = ease(61.26, 61.58, t)
        if lamps is not None:
            lamps.rgb *= 1-above
        silver, alpha = cloud(cam, d, t)
        sky = (1-above)*sky + above*(1-alpha)
        land = land*(1-above) + silver*above
        cloud_z = np.maximum(cam.pos[2]-481., 9)/np.maximum(-d[..., 2], .023)
        z = np.minimum(z, cloud_z)
    depth = np.where(sky >= 1, np.inf, z*(d@cam.forward))
    view = world.View((land*(1-sky[..., None])).astype(np.float32), depth.astype(np.float32), sky, np.zeros_like(sky))
    return view, lamps


def shell(out, t, cam, size):
    """Exact nearest intersection with the 1.2 m paper sphere. It shares our velocity, so the valley streaks behind it."""
    point = spark_at(S, t)
    q = point["pos"] - cam.pos
    # The two paths overshoot by 1.5 m between their last keys in world
    # space. Interpolate the remaining separation in the tracking frame.
    stop = ease(63.7, 64.4, t)
    if t > 63.7:
        start = spark_at(S, 63.7)["pos"] - camera_at(S, 63.7).pos
        end = spark_at(S, 64.5)["pos"] - camera_at(S, 64.5).pos
        q = start*(1-stop) + end*stop
    k = ease(63.2, 64.4, t)
    pole = (1-k)*np.array([.30, -.42, -.42]) - k*q/np.linalg.norm(q)*.666
    centre = q - .666*pole/np.linalg.norm(pole)
    d = directions(cam, size)
    along = d@centre
    delta = along*along - (centre@centre - .6**2)
    i = delta > 0
    dist = along[i] - np.sqrt(delta[i])
    n = (dist[:, None]*d[i] - centre)/.6
    fade = 1-ease(61.38, 62.6, t)
    under = np.maximum(0, .32-n[:, 2])**2
    light = np.maximum(0., n@MOON)
    limb = np.sqrt(delta[i])/.6
    silver = np.exp(-7*limb)*(.67 + .6*light) + .7*light**2
    rgb = np.array([.024, .013, .007])*(1-ease(63, 64.39, t)) + (under*fade)[:, None]*GOLD
    rgb += silver[:, None]*np.array([.68, .81, 1.2])
    dist_to_fuse = np.linalg.norm(.6*n + centre-q, axis=1)
    glow = (point["power"]*(1-ease(64.22, 64.41, t)))*.0035/(dist_to_fuse**2+.0001)
    out.hdr[i] = (rgb + glow[:, None]*GOLD)*overlaps(n, t) + .003*(1-stop)
    out.z[i] = dist*(d[i]@cam.forward)
    embers(out, S, cam, centre+cam.pos, .666*pole/np.linalg.norm(pole), t, size)


def frame(t, size, quality):
    # Settle into the last orientation by fuse-out. Keep all positional keys.
    cam = camera_at(S, t)
    if t > 63.8:
        end = camera_at(S, 64.5)
        k = ease(63.8, 64.4, t)
        axis = cam.forward*(1-k) + end.forward*k
        cam = Camera.looking(cam.pos, cam.pos+axis, cam.vfov*(1-k)+end.vfov*k)
    shutter = (1-.93*ease(61.43, 61.83, t))*(1-ease(64., 64.4, t))/108
    def lens(at):
        c = camera_at(S, np.clip(at, 60, 64.5), jolt=t)
        return replace(c, vfov=cam.vfov) if t <= 63.8 else replace(cam, pos=c.pos)
    view, lamps = background(t, cam, size)
    jet, dust = S["pyro"]
    # Solve in the translating frame: fresh shavings inherit most of the shell's
    # speed. The detached grains in the air get the full shutter travel.
    source = {**jet, "pos": [0, 0, 0]}
    path = source.pop("path")
    sparks = pyro.segments([source], t, shutter)
    here = path_at(path, t)
    move = (lens(t-shutter/2), lens(t+shutter/2))
    # The two ends are sampled on either side of the frame, including
    # the motion of the source. Keep the nozzle just inside the paper.
    here[2] += .12
    sparks.a += here + move[1].pos-cam.pos
    sparks.b += here + move[0].pos-cam.pos
    sparks.rgb *= .024*(1-ease(61.36, 61.77, t))**2
    haze = pyro.segments([dust], t, shutter)
    fire = Segments.join([lamps, sparks, haze])
    out = world.finish(S, t, cam, view, fire, own_spark=True, move=move)
    if 61.12 < t < 61.72:
        crossing(out, cam, directions(cam, size))
    shell(out, t, cam, size)
    return out
