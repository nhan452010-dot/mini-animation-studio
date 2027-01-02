"""Three beats, a chord and the sphere that becomes the next shot."""
import numpy as np

from film import camera_at, shot
from kits import world
from kits.pyro import api as pyro
from kits.pyro.palette import colour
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


def frame(t, size, quality):
    cam = camera_at(S, t)
    fire, lamps, smoke = sky(t)
    out = world.finish(S, t, cam, world.lake(cam, size), fire, lamps, smoke)
    shower(out, cam, t - CHORD, ALONE - CHORD, S["camera"][0]["pos"])
    return out
