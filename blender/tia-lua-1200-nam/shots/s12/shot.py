"""Three beats, a chord and the sphere that becomes the next shot."""
import cv2
import numpy as np

from film import camera_at, shot
from kits import world
from kits.pyro import api as pyro
from kits.pyro.palette import colour
from shots.s12.s12_audience import plates
from shots.s12.s12_cinders import shower

S = shot("S12")
CHORD = S["events"][-1]["t"]
ALONE = S["t1"] - 0.2


def smooth(u):
    x = np.clip(u, 0., 1.)
    return x * x * (3 - 2 * x)


def sky(t):
    # A star can shed a live grain on its very last frame. Fade the charge of
    # the side shells too, so neither their tails nor their lamps cross the cut.
    side = smooth((ALONE - t) / 0.56)
    cues = []
    for cue in S["pyro"]:
        if "pistil" in cue:
            cues.append(cue)
        elif side and cue["t"] <= t:
            cues.append(dict(cue, power=cue["power"] * side))
    fire = pyro.segments(cues, t)
    lamps = pyro.lights(cues, t)
    # The first three magnesium breaks take the colour of their coating.
    for cue in cues:
        age = t - cue["t"]
        if cue["t"] < CHORD and age < .12:
            tint = 1 + (colour(cue["colour"]) - 1) * smooth(1 - age / .12)
            near = np.linalg.norm(fire.a - cue["pos"], axis=1) < .25 * cue["radius"]
            fire.rgb[near] *= tint
            for lamp in lamps:
                if np.linalg.norm(lamp.pos - cue["pos"]) < .25 * cue["radius"]:
                    lamp.rgb *= tint
    smoke = pyro.puffs(cues, t)
    smoke.density *= .36 * smooth((t - CHORD) / .45) * side
    return fire, lamps, smoke


def prepare(size, quality):
    plates(size, quality)


def audience(t, cam, size, quality, lamps):
    view = world.relit(plates(size, quality), lamps, cam, S["look"])
    w, h = size
    # Fingers answer first, shoulders follow. Pin the bottom of the plate.
    y, x = np.indices((h, w), np.float32)
    u = x / w
    beat = t - S["t0"]
    lift = smooth((beat - .14 - .21*np.cos(14*u))/.62) + .75*smooth((t-CHORD)/.4)
    flex = np.clip((1-y/h)*3, 0, 1)
    dx = h*.011*flex*np.sin(4*beat+19*u)
    dy = h*(.012*np.cos(5*beat-12*u) + .029*(lift-1.85)*np.sin(4*np.pi*u)**4 - .014)
    def bend(a, mode=cv2.INTER_LINEAR):
        return cv2.remap(a, (x+dx).astype(np.float32), (y+dy).astype(np.float32), mode, borderMode=cv2.BORDER_REPLICATE)
    view.hdr = bend(view.hdr)*.53
    view.z = bend(view.z, cv2.INTER_NEAREST)
    view.sky = bend(view.sky)
    # Fine scattering at hair and hat edges, from the three banks of stars.
    mask = cv2.GaussianBlur(view.sky, (0, 0), h/650)
    nx = cv2.Sobel(mask, -1, 1, 0)*h/1080
    ny = -cv2.Sobel(mask, -1, 0, 1)*h/1080
    banks = np.zeros((3, 3), np.float32)
    for li in lamps:
        d = li.pos - cam.pos
        k = li.rgb / (d@d + li.size**2)
        slope = d@cam.right / np.linalg.norm(d)
        banks[0 if slope < -.13 else 2 if slope > .13 else 1] += k
    for slope, k in zip((-1, 0, 1), banks):
        light = np.maximum(0, nx*slope + ny*(.89-.81*abs(slope)))
        view.hdr += (light*(1-view.sky))[..., None] * (2.1*k / (1+4*k.max()))
    return view


def frame(t, size, quality):
    cam = camera_at(S, t)
    fire, lamps, smoke = sky(t)
    out = world.finish(S, t, cam, audience(t, cam, size, quality, lamps), fire, lamps, smoke)
    shower(out, cam, t - CHORD, ALONE - CHORD, S["camera"][0]["pos"])
    return out
