"""Each plate tracks a different distance on the backward dolly."""
from functools import lru_cache

import cv2
import numpy as np

from film import Camera, Light, shot, spark_at
from kits import world
from s27_garden import decorate
from s27_people import adult, child
from s27_yard import house

S = shot("s27")
WINDOW = np.array([0., 7.45, 1.63])
TIP = spark_at(S, S["camera"][1]["t"])["pos"]
LAYERS = [(house, [0, 8, .6], 11, 6.2), (adult, [.47, .05, .74], 1.14, 1.44), (child, [-.32, -.54, .53], .65, 1.18)]


@lru_cache(6)
def plate(index, quality):
    build, centre, width, height = LAYERS[index]
    eye = np.array(centre) - [0, 2.45 if index else 10, 0]
    vfov = np.degrees(2 * np.arctan(.5 * height / (centre[1] - eye[1])))
    cam = Camera.looking(eye, centre, vfov)
    h = {"look": 432, "draft": 864, "final": 1728}[quality]
    spp = {"look": 24, "draft": 48, "final": 128}[quality]
    size = (round(h * width / height), h)
    lamps = [Light(TIP, np.ones(3), .022), Light(WINDOW, np.ones(3), .56)]
    return world.plates("s27-" + build.__name__, build, cam, size, lamps, heart=centre, spp=spp, shine=True)


def prepare(size, quality):
    for i in range(len(LAYERS)):
        plate(i, quality)


def courtyard(cam, size, quality, fire):
    w, h = size
    window = Light(WINDOW, np.array([1., .5, .2]) * 2.8, .56)
    hdr = np.zeros((h, w, 3), np.float32)
    z = np.full((h, w), np.inf, np.float32)
    for i, (_, centre, width, height) in enumerate(LAYERS):
        if centre[1] - cam.pos[1] < .18:
            continue
        corners = np.array(centre) + np.array([[-1,0,1], [1,0,1], [1,0,-1], [-1,0,-1]]) * [.5*width, 0, .5*height]
        x, y, d = cam.project(corners, size)
        if x.max() < 0 or x.min() > w:
            continue
        p = plate(i, quality)
        view = world.relit(p, [fire, window], p.cam, S["look"], own=.36)
        rows, cols = p.z.shape
        src = np.float32([[0,0], [cols,0], [cols,rows], [0,rows]]) - .5
        matrix = cv2.getPerspectiveTransform(src, np.float32(np.column_stack((x, y))) - .5)
        layer = cv2.warpPerspective(np.dstack((view.hdr, 1-view.sky)), matrix, size)
        alpha = layer[..., 3]
        hdr *= 1 - alpha[..., None]
        hdr += layer[..., :3]
        z[alpha > .5] = d.mean()
        if i == 0:
            decorate(hdr, z, cam, size)
    return hdr, z
