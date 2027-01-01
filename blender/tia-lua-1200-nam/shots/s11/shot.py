"""S11. The first three pure colours in the film."""
from functools import lru_cache

import numpy as np

from film import FILM, Frame, Light, Segments, camera_at, lens_at, shot, spark_at
from kits import world
from kits.look import api as look
from kits.pyro.flight import smooth
from kits.pyro.palette import colour
from shots.s11 import s11_bench as bench
from shots.s11 import s11_spatula as spatula
from shots.s11.s11_gas import march
from shots.s11.s11_sparks import spray

S = shot("S11")
FLAMES = [c for c in S["pyro"] if c["kind"] == "flame"]
BLASTS = [c for c in S["pyro"] if c["kind"] == "blast"]
LAMP = Light(np.array(BLASTS[0]["pos"]), np.ones(3), .014)
SAMPLES = {"look": 24, "draft": 48, "final": 128}


@lru_cache(1)
def prepare(size, quality):
    cam = camera_at(S, S["t0"])
    tool = spatula.plate(size, SAMPLES[quality], cam, LAMP)
    return world.plates("s11", bench.build, cam, size, [LAMP], heart=(0, 0, 0), spp=SAMPLES[quality], shine=True), tool


def frame(t, size, quality):
    cam = camera_at(S, t)
    if any(a <= t < b for a, b in S["black"]):
        return Frame(np.zeros((*size[::-1], 3), np.float32), np.full(size[::-1], np.inf, np.float32))
    cue = next((c for c in FLAMES if c["t"] <= t < c["t1"]), None)
    lights = []
    if cue:
        hue = colour(cue.get("colour", "amber"))
        age = t - cue["t"]
        gain = smooth(0, cue["grow"], age) if "grow" in cue else 1
        flash = max(0, 1 - age*FILM["fps"]/4)**2 if cue.get("whole") else 0
        breath = 1 + .045*np.sin(21*t) + .032*np.sin(32*t)
        lights.append(Light(LAMP.pos, hue * cue["power"] * gain * breath * (.85 + 1.7*flash), LAMP.size))
    spark = spark_at(S, t)
    if spark:
        proximity = np.linalg.norm(spark["pos"]-np.array(FLAMES[0]["pos"]))
        lights.append(Light(LAMP.pos, colour("ember")*.004/(1+(proximity/.035)**2), LAMP.size))
    room, tool = prepare(size, quality)
    view = world.relit(room, lights, cam, S["look"])
    if cue:
        # Reflections in the thin walls of the glassware survive more bounces than the brass.
        # A blue flame loses more light to the warm brass and wood.
        reflection = 4.8 if "colour" not in cue else 3.18 + 1.02*hue[2]
        view.hdr *= (1 + (reflection-1)*smooth(.55, .63, view.z))[..., None]
    # The back of the room stays out of focus even through transparent gas.
    image = world.finish(S, t, cam, view, lights=lights)
    if cue:
        x, y, depth = cam.project(cue["pos"], size)
        radius = cue["width"] * .5 * (.2 + .8*gain)
        height = cue["height"] * (.04 + .96*gain) * breath
        march(image.hdr, image.z, x, y, depth, cam.focal(size[1])/depth, radius, height, t, hue, "colour" in cue, flash,
              {"look": 56, "draft": 84, "final": 144}[quality], -cam.forward[2])
    spatula.lay(image, cam, size, tool, lights, S["look"], t, [c["t"] for c in BLASTS])
    sparks = Segments.join([spray(c, t, cam) for c in BLASTS])
    look.sparks(image.hdr, image.z, cam, sparks, lens=lens_at(S, t))
    return image
