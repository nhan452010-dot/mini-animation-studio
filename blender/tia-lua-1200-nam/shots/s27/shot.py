"""Back from the stars to a single wire, suspended from above."""
import cv2
import numpy as np

from film import Frame, camera_at, shot, spark_at
from kits import ember
from kits.look import api as look
from kits.pyro import api as pyro

S = shot("s27")
GRIP = np.array([.055, .05, .90])


def prepare(size, quality):
    pass


def frame(t, size, quality):
    cam, k = camera_at(S, t), spark_at(S, t)
    w, h = size
    hdr = np.full((h, w, 3), .002, np.float32)
    z = np.full((h, w), np.inf, np.float32)
    pixel = lambda p: tuple(np.rint(cam.project(p, size)[:2]).astype(int))
    for x in (-2, 0, 2):
        cv2.rectangle(hdr, pixel([x-.5, 8, .8 if x else .1]), pixel([x+.5, 8, 2]), (.28, .108, .03), -1)
    for x, y, high in [(-.28, -.5, .88), (.62, .2, 1.28)]:
        if cam.view([x, y, high])[2] > .3:
            cv2.line(hdr, pixel([x, y, high]), pixel([x, y, 0]), (.005, .002, .001), int(.19 * cam.focal(h) / (y-cam.pos[1])))
    cv2.line(hdr, pixel(GRIP), pixel([.6, .2, 1.02]), (.035, .013, .007), int(.08 * cam.focal(h) / -cam.pos[1]))
    cv2.line(hdr, pixel(GRIP), pixel(k["pos"]), (.13, .06, .02), max(1, int(.002 * cam.focal(h) / -cam.pos[1])))
    ember.draw(hdr, z, cam, k["pos"], k["r"], t, k["kelvin"], power=k["power"] * 8)
    sparks = pyro.segments(S["pyro"], t)
    sparks.one = np.full(len(sparks.r), 2, np.uint8)
    look.sparks(hdr, z, cam, sparks, gain=.018)
    return Frame(hdr, z)
