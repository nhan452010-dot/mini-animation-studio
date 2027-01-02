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


def outside(rgb, scale):
    """Gaps beyond the two ends of the facade and warm spill on the yard."""
    h, w = rgb.shape[:2]
    x = (np.arange(w, dtype=np.float32) - w/2) / scale
    up = .6 + (h/2 - np.arange(h, dtype=np.float32)[:, None]) / scale
    sky = (abs(x) > 3.04) & (up > .55 + .12*np.sin(8*x) + .09*np.cos(21*x))
    rgb[sky] = S["look"]["zenith"]
    rng = np.random.default_rng(827)
    for horizontal, vertical, flux in rng.uniform([-5, 1.1, .3], [5, 2.55, 7], (95, 3)):
        if abs(horizontal) > 3.1:
            pos = int(w/2 + horizontal*scale), int(h/2 + (.6-vertical)*scale)
            cv2.circle(rgb, pos, max(1, round(.006*scale)), tuple(flux*np.array([.55, .67, 1.])), -1)
    # The threshold reflects a widening strip of window light towards the camera.
    depth = np.maximum(0, -up)
    bounce = np.exp(-depth*1.75 - (x/(.65 + depth*1.65))**4)
    bounce *= np.clip(depth*15, 0, 1) * (.42 + .58*np.sin(5*x)**2)
    rgb += bounce[..., None] * np.float32([.064, .023, .008])


def rim(view, index, width, fire):
    """Scatter light just inside the silhouette on the side facing the spark."""
    h, w = view.sky.shape
    scale = w/width
    alpha = 1-view.sky
    child_side = index == 2
    step = round(scale*(.012 if child_side else -.004))
    spread = cv2.GaussianBlur(alpha, (0, 0), abs(step)*.85)
    edge = alpha * (1 - np.roll(spread, -step, axis=1))
    x = (np.arange(w, dtype=np.float32) - w/2)/scale + LAYERS[index][1][0]
    up = (h/2 - np.arange(h, dtype=np.float32)[:, None])/scale + LAYERS[index][1][2]
    if child_side:
        cheek = np.exp(-((up-.83)/.138)**2)
        scatter = edge * (.13 + .94*cheek) + alpha * .031 * np.exp(-((x+.235)/.09)**2)
        view.hdr *= .68
    else:
        fingers = np.exp(-((up-.89)/.11)**4 - ((x-.065)/.106)**4)
        scatter = edge * (.058 + fingers*1.17)
        view.hdr *= (.56 + 1.39*fingers)[..., None]
    view.hdr += (scatter*fire.rgb[0])[..., None] * np.float32([1., .34, .082])


def courtyard(cam, size, quality, fire):
    w, h = size
    window = Light(WINDOW, np.array([1., .5, .2]) * 2.8, .56)
    hdr = np.zeros((h, w, 3), np.float32)
    z = np.full((h, w), np.inf, np.float32)
    for i, (_, centre, width, height) in enumerate(LAYERS):
        if centre[1] - cam.pos[1] < .18:
            continue
        corners = np.array(centre) + np.array([[-1,0,1], [1,0,1], [1,0,-1], [-1,0,-1]]) * [.5*width, 0, .5*height]
        if i == 0:
            # Keep the figures inside the doorway clear of the foreground grip.
            corners[:, 0] -= .69
        x, y, d = cam.project(corners, size)
        if x.max() < 0 or x.min() > w:
            continue
        p = plate(i, quality)
        view = world.relit(p, [fire, window], p.cam, S["look"], own=.36)
        rows, cols = p.z.shape
        if i == 0:
            outside(view.hdr, cols/width)
        else:
            rim(view, i, width, fire)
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
