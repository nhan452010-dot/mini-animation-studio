"""There is no ignition. Growth and the two small gestures move the light."""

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
        amp * np.exp(-(((t - b - delay) / (0.093 if t > b + delay else 0.063)) ** 2)) for b in beats for delay, amp in ((0, 1.0), (0.24, 0.51))
    )
    return 1 - 0.56 * soft((t - beats[0] + 0.37) / 0.30) + 1.46 * q


def field(t):
    pulse = breath(t)
    lights, blooms = [], []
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
        blooms.append(grow(flower, k, t, pulse, pull))
        colour = np.array(DYES[flower["colour"]])
        lights.append(Light(p, colour * soft(age / 0.72) * r * r * pulse * 1.5, 0.53 * r))
    near = S["near"]
    if t >= near["t"]:
        blooms.append(grow(near,len(S["flowers"]),t,.52+.46*pulse))
        lights.append(Light(np.array(near["pos"]),np.array([.34,.52,.85])*soft((t-near["t"])*1.4)*pulse,1.3))
    return blooms, lights


def frame(t, size, quality):
    cam = camera_at(S, t)
    view = world.lake(cam, size)
    blooms, lights = field(t)
    front = jetty.layer(cam, size, lights, S["look"], actors(t))
    view = world.over(front, view)
    power = sum((li.rgb / (li.pos @ li.pos + 2) for li in lights), np.zeros(3))

    def paint(hdr, z, eye):
        river.banks(hdr, z, eye, t, np.array([0.004, 0.007, 0.013]) + 0.044 * power)
        for bloom in blooms:
            show(hdr, z, eye, bloom)

    return world.finish(S, t, cam, view, lights=lights, paint=paint)
