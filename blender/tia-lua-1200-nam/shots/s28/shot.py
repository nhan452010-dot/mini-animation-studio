"""The last bead, on the same clock as the first."""
import cv2
import numpy as np

from film import Frame, camera_at, lens_at, sample, shot, spark_at
from kits import ember
from kits.look import api as look
from kits.pyro import api as pyro

S = shot("s28")
OPENING = shot("s01")


def prepare(size, quality):
    pass


def frame(t, size, quality):
    cam, k = camera_at(S, t), spark_at(S, t)
    w, h = size
    room = sample([p["t"] for p in S["room"]], [p["light"] for p in S["room"]], t)
    hdr = np.full((h, w, 3), S["look"]["zenith"], np.float32) * np.float32(room)
    z = np.full((h, w), np.inf, np.float32)
    release = S["events"][0]["t"]
    if t <= release + .3:
        x, y, depth = cam.project(S["spark"][0]["pos"], size)
        cv2.line(hdr, (int(x), int(y)), (int(x+.18*y), 0), (.22, .062, .008), max(1, int(.0016 * cam.focal(h)/depth)))
    ember.draw(hdr, z, cam, k["pos"], k["r"], t, k["kelvin"], k["tint"], k["power"])
    focus, width = lens_at(S, t)
    # By the time the room has gone the opening lens must see the same fissures.
    aperture = width * (room + (1-room) * S["fstop"] / OPENING["fstop"])
    hdr = look.defocus(hdr, z, cam, (focus, min(aperture, .12 * focus)))
    if t < release:
        sparks = pyro.segments(S["pyro"], t)
        sparks.one = np.full(len(sparks.r), 2, np.uint8)
        look.sparks(hdr, z, cam, sparks, gain=.01)
    return Frame(hdr, z)
