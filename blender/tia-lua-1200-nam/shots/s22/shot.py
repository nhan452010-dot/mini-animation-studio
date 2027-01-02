"""The last coal. The same relief is seen directly and from under the lake."""

import numpy as np

from film import Light, camera_at, shot, spark_at
from kits import world
from shots.s22 import s22_jetty as jetty, s22_river as river
from kits.ember import api as ember
from kits.pyro.palette import black_body

S = shot("S22")


def prepare(size, quality):
    ember.skin()


def frame(t, size, quality):
    cam = camera_at(S, t)
    view = world.lake(cam, size)
    coal = spark_at(S, t)
    haze = np.interp(cam.pos[2], [0.055, 0.16, 1.3], [0.32, 1.0, 1.65])
    air = np.array([0.003, 0.005, 0.010]) * haze
    if t < S["camera"][3]["t"]:
        lamp = world.api.the_spark(S, t, cam, size)[1]
        view = world.over(jetty.layer(cam, size, [lamp] if lamp else [], S["look"]), view)
    if coal is None:
        return world.finish(S, t, cam, view, paint=lambda hdr, z, eye: river.banks(hdr, z, eye, t, air))

    p, r = coal["pos"], coal["r"]
    heat = black_body(coal["kelvin"]) * coal["tint"] * coal["power"]
    lamp = Light(p, heat * (650 * r * r), 2 * r)

    # The surface swells under the returning light. A horizontal tangent on a crest of height h
    # lifts the virtual image by 2h. Only the local reflection moves, never the far bank.
    crest = 0.0235 * np.clip((t - 86.95) / 2.05, 0, 1) ** 1.7

    def paint(hdr, z, eye):
        river.banks(hdr, z, eye, t, air + 0.002 * heat * haze)
        # Unresolved cracks subtend only a fraction of a pixel on the way down.
        px = r * eye.focal(size[1]) / eye.view(p)[2]
        gain = 1 + 19 / (1 + (px * 1080 / size[1] / 7) ** 3)
        centre = p if eye.pos[2] > 0 else p - [0, 0, 2 * crest]
        ember.draw(hdr, z, eye, centre, r, t, coal["kelvin"], coal["tint"], gain * coal["power"], np.array(S["look"]["ambient"]) * 3)

    result = world.finish(S, t, cam, view, lights=[lamp], own_spark=True, paint=paint)
    river.pool(result, cam, t, Light(p, lamp.rgb * (1 - 0.66 * crest / 0.0235), 2 * r))
    return result
