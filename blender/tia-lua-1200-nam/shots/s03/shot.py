"""S03. Two exposures of a workshop caught between the pressure waves."""
from functools import lru_cache

import numpy as np

from film import Camera, Light, camera_at, shot
from kits import world
from kits.pyro import api as pyro
from shots.s03 import s03_workshop as workshop

S = shot("S03")
BANG, ROOF, *REST = S["pyro"]
LAMPS = [Light(np.array(p), np.ones(3), r) for p, r in [
    ((0, -2.65, 1.5), .85), ((-2, -2.39, 1.6), .65), ((2, -2.39, 1.6), .65), ((-.6, 0, 5), 2), ((0, 0, 1.8), 1)]]


@lru_cache(maxsize=2)
def plate(size, quality, opened):
    cam = camera_at(S, S["t0"], jolt=-1)
    return world.plates("kiln" + str(opened), workshop.broken if opened else workshop.whole, cam, size, LAMPS,
                        key=S["look"]["key"]["dir"], spp={"look": 12, "draft": 24, "final": 48}[quality])


def prepare(size, quality):
    for opened in (False, True):
        plate(size, quality, opened)


def frame(t, size, quality):
    cam = camera_at(S, t)
    p = plate(size, quality, t >= ROOF["t"])
    angle = 2 * np.degrees(np.arctan(np.tan(np.radians(cam.vfov / 2)) * cam.pos[1] / p.cam.pos[1]))
    cam = Camera(p.cam.pos, cam.right, cam.up, cam.forward, angle)
    lights = illumination(t)
    view = world.relit(p, lights, cam, S["look"])
    return world.finish(S, t, cam, view, embers(t, cam), lights, move=(cam, cam))


def illumination(t):
    # The quick white pressure front reaches the trees well before the red afterglow.
    a, b = t - BANG["t"], t - ROOF["t"]
    flash = lambda s: np.exp(-11*s) if s >= 0 else 0
    glow = 1 + .14*np.sin(17*a) + .09*np.sin(32*a)
    fire = np.array([1., .285, .043])
    hot = np.array([1., .79, .54])
    powers = [16, 7, 7, 108 if b >= 0 else 4, 90]
    bursts = [210*flash(a), 95*flash(a), 95*flash(a), 880*flash(b), 2100*flash(a)+350*flash(b)]
    return [Light(li.pos, k*glow*fire + v*hot, li.size) for li, k, v in zip(LAMPS, powers, bursts)]


def embers(t, cam):
    from film import Segments
    from kits.pyro import grains
    parts = []
    for cue in (BANG, ROOF, REST[-1]):
        age = t - cue["t"]
        if age <= 0:
            continue
        head = pyro.segments([cue], t, 1/100)
        head.rgb *= .016
        head.one = np.ones(len(head.r), np.uint8)
        parts.append(head)
        if cue is REST[-1] or age >= cue["life"]:
            continue
        # Recover the actual launch velocities, excluding the broad flash.
        start = pyro.segments([cue], cue["t"]+.001, .001)
        v = (start.a-start.b)[:cue["count"]:4]*1000
        n = len(v)
        parts.append(grains.shed(cue["pos"], v, 1.4, np.tile([1.2,.3,0], (n,1)), np.full(n, 7.), .72,
                                 np.full(n, cue["life"]*.66), np.full(n, .017), [1,.35,.04], [1,.07,.002], np.full(n,.4),
                                 age, .24, 1/90, cam.pos, cue["seed"], most=124, scatter=.3, grain=.0025))
    fire = Segments.join(parts)
    for p in (fire.a, fire.b):
        p[:,2] = np.maximum(p[:,2], -.23*p[:,2])
    return fire
