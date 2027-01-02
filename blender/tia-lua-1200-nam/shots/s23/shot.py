"""There is no ignition. Growth and the two small gestures move the light."""

import cv2
import numpy as np

from film import Light, camera_at, shot
from kits import world
from shots.s22 import s22_river as river, s22_jetty as jetty
from shots.s23.s23_hands import actors
from shots.s23.s23_bloom import DYES, grow, show, soft

S = shot("S23")


def breath(t):
    beats = S["beats"]
    # Two smooth pressure waves per beat, with a longer release than attack.
    q = sum(
        amp * np.exp(-(((t - b - delay) / (0.093 if t > b + delay else 0.063)) ** 2))
        for b in beats
        for delay, amp in ((0, 1.0), (0.24, 0.51))
    )
    return 1 - 0.56 * soft((t - beats[0] + 0.37) / 0.30) + 1.46 * q


def field(t):
    pulse = breath(t)
    lights, blooms = [], []
    # The last flower opens around us. The others step back to let it be the nearest thing in the sky.
    behind = pulse * (1 - 0.42 * soft((t - S["near"]["t"]) / 0.9))
    for k, flower in enumerate(S["flowers"]):
        age = t - flower["t"]
        if age < 0:
            continue
        p = np.array(flower["pos"], float)
        r = flower["r"]
        pull = np.zeros(3)
        for hand, weight in zip(S["hands"], (0.44, 0.21) if k % 2 == 0 else (0.18, 0.47)):
            delta = np.array(hand["pos"]) - p
            pull += weight * soft((t - hand["t"]) / hand["duration"]) * delta / np.linalg.norm(delta)
        blooms.append(grow(flower, k, t, behind, pull))
        colour = np.array(DYES[flower["colour"]])
        lights.append(Light(p, colour * soft(age / 0.72) * r * r * behind * 0.6, 0.53 * r))
    near = S["near"]
    if t >= near["t"]:
        blooms.append(grow(near, len(S["flowers"]), t, 0.74 + 0.42 * pulse))
        lights.append(Light(np.array(near["pos"]), np.array([0.34, 0.52, 0.85]) * soft((t - near["t"]) * 1.4) * pulse, 1.3))
    return blooms, lights


def glints(frame, cam, wet, lights, t):
    """Outside the flat mirror's field, only the steeper facets return the high flowers."""
    rows = np.flatnonzero(wet.max(axis=1))
    if not len(rows):
        return
    h, w = wet.shape
    start = rows[0]
    x = (np.arange(w, dtype="f") + 0.5 - w / 2) / cam.focal(h)
    y = (np.arange(start, h, dtype="f")[:, None] - start) / cam.focal(h)
    # Each stripe follows a flower in azimuth. The small slopes catching the light move across it.
    band = np.zeros((w, 3), "f")
    for lamp in lights:
        d = lamp.pos - cam.pos
        along = d @ cam.forward - d[2] * cam.forward[2]
        if along < 2:
            continue
        spread = 0.043 + 0.54 * lamp.size / along
        offset = x - (d @ cam.right) * (1 - cam.forward[2] ** 2) / along
        band += np.exp(-0.5 * (offset / spread) ** 2)[:, None] * lamp.rgb / (d @ d)
    q = river.vapour(47 * x + 8 * y + 3 * t, 3100 * y + 0 * x - 14 * t)
    waves = river.vapour(320 * x + 4 * q + 3 * t, 8100 * y + q * 5 + 12 * t)
    ripple = np.maximum(0, 0.36 + 0.28 * waves + 0.25 * q) ** 3
    gain = wet[start:] * (1 - np.exp(-y * 74)) * (0.32 + ripple) * np.exp(-y * 3)
    frame.hdr[start:] += gain[..., None] * band * 1.85


def frame(t, size, quality):
    cam = camera_at(S, t)
    view = world.lake(cam, size)
    blooms, lights = field(t)
    # The beams of the shared jetty cross the near plane on the way up. Clip in world space.
    front = jetty.layer(cam, size, lights, S["look"], actors(t))
    view = world.over(front, view)
    power = sum((li.rgb / (li.pos @ li.pos + 2) for li in lights), np.zeros(3))

    # Grazing light around the fine hair and fingers, weighted by subpixel coverage.
    rim = (1 - front.sky) * cv2.GaussianBlur(front.sky, (0, 0), size[1] / 740)
    view.hdr += rim[..., None] * power * 0.24

    def paint(hdr, z, eye):
        river.banks(hdr, z, eye, t, np.array([0.004, 0.007, 0.013]) + 0.044 * power)
        for bloom in blooms:
            show(hdr, z, eye, bloom)

    result = world.finish(S, t, cam, view, lights=lights, paint=paint)
    glints(result, cam, view.wet, lights, t)
    return result
