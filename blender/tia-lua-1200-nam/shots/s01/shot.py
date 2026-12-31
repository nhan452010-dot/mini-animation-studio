"""The fire that falls through the workshop."""
import numpy as np

from film import Frame, camera_at, lens_at, shot, spark_at
from kits import ember
from kits.look import api as look

S = shot("S01")


def prepare(size, quality):
    pass


def frame(t, size, quality):
    cam, k = camera_at(S, t), spark_at(S, t)
    w, h = size
    hdr = np.zeros((h, w, 3), np.float32)
    z = np.full((h, w), np.inf, np.float32)
    ember.draw(hdr, z, cam, k["pos"], k["r"], t, k["kelvin"], k["tint"], k["power"])
    focus, aperture = lens_at(S, t)
    return Frame(look.defocus(hdr, z, cam, (focus, aperture*.21)), z)
