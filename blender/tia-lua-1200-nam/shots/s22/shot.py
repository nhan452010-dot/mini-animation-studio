"""The last coal. The same relief is seen directly and from under the lake."""
import numpy as np

from film import Light, camera_at, shot, spark_at
from kits import world
from kits.ember import api as ember
from kits.pyro.palette import black_body

S = shot("S22")


def prepare(size, quality):
    ember.skin()


def frame(t, size, quality):
    cam = camera_at(S, t)
    view = world.lake(cam, size)
    coal = spark_at(S, t)
    if coal is None:
        return world.finish(S, t, cam, view)

    p, r = coal["pos"], coal["r"]
    heat = black_body(coal["kelvin"]) * coal["tint"] * coal["power"]
    lamp = Light(p, heat * (650 * r*r), 2*r)

    def paint(hdr, z, eye):
        # Unresolved cracks subtend only a fraction of a pixel on the way down.
        px = r * eye.focal(size[1]) / eye.view(p)[2]
        gain = 1 + 19 / (1 + (px * 1080 / size[1] / 7)**3)
        ember.draw(hdr, z, eye, p, r, t, coal["kelvin"], coal["tint"], gain * coal["power"], np.array(S["look"]["ambient"]) * 3)

    return world.finish(S, t, cam, view, lights=[lamp], own_spark=True, paint=paint)
