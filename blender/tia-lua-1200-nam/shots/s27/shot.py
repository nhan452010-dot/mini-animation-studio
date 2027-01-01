"""Back from the stars to a single wire, suspended from above."""
import cv2
import numpy as np

from film import Frame, Light, camera_at, lens_at, shot, spark_at
from kits import ember
from kits.look import api as look
from kits.pyro import api as pyro
from s27_people import GRIP
from s27_plates import courtyard, prepare as prepare

S = shot("s27")


def frame(t, size, quality):
    cam, k = camera_at(S, t), spark_at(S, t)
    w, h = size
    end = S["pyro"][0]["t1"]
    live = np.clip((end-t)/.55, 0, 1)
    fire = Light(k["pos"], np.array([1, .54, .21]) * (.012 + .24 * live * (1+.1*np.sin(t*31))), .022)
    hdr, z = courtyard(cam, size, quality, fire)
    pixel = lambda p: tuple(np.rint(cam.project(p, size)[:2]).astype(int))
    cv2.line(hdr, pixel(GRIP), pixel(k["pos"]), (.13, .06, .02), max(1, int(.002 * cam.focal(h) / -cam.pos[1])))
    ember.draw(hdr, z, cam, k["pos"], k["r"], t, k["kelvin"], power=k["power"] * (1 + live * 12))
    hdr = look.defocus(hdr, z, cam, lens_at(S, t))
    sparks = pyro.segments(S["pyro"], t, 1/125)
    sparks.one = np.full(len(sparks.r), 2, np.uint8)
    look.sparks(hdr, z, cam, sparks, gain=.012, lens=(lens_at(S,t)[0], .002))
    return Frame(hdr, z)
