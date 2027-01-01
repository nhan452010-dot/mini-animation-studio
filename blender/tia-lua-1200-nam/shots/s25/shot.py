"""Midnight advances in longitude, with a little time for the last lights to fall."""
import numpy as np
from s25_globe import R, globe, seed

from film import Segments, camera_at, shot, spark_at
from kits.look.api import sparks

S = shot("S25")
MID = S["midnight"]
TINTS = np.array([[1, .62, .23], [1, .23, .39], [1, .83, .68], [.59, .37, 1], [.25, .8, 1]])


def wave(t):
    lamps, fire = [], []
    for j in range(MID["count"]):
        rng = np.random.default_rng(250+j)
        k = (j+.5)/MID["count"]
        age = t - (MID["t0"]+k*(MID["t1"]-MID["t0"]))
        if not 0 < age < 2.2:
            continue
        lon, lat = np.radians([(1-k)*MID["from"] + k*MID["to"], 13+51*((j*.381966+rng.uniform(-.08, .08)) % 1)])
        up = np.array([np.cos(lon)*np.cos(lat), np.sin(lon)*np.cos(lat), np.sin(lat)])
        east = np.array([-np.sin(lon), np.cos(lon), 0])
        north = np.cross(up, east)
        tint = np.array([np.interp(k*4, np.arange(5), c) for c in TINTS.T])
        radius = rng.uniform(.24, .67)
        fade = np.exp(-age*1.85)*min(1., age*25)*min(1., (2.2-age)*4)
        lamps.append([*(up*R), 1/(radius*.84)**2, *(tint*fade*1.6)])
        n = rng.integers(93, 172)
        d = rng.normal(size=(n, 3))
        d /= np.linalg.norm(d, axis=1)[:, None]
        direction = d[:, :1]*east + d[:, 1:2]*north + .64*np.abs(d[:, 2:])*up
        length = radius*(1-np.exp(-age*4.7))*rng.uniform(.78, 1.07, (n, 1))
        tail = np.linspace(.07, 1, 24)[None, :, None]
        p = up*(R+.042) + length[:, None]*tail*direction[:, None]
        p -= up*(length[:, None]*tail)**2*(.08+.19*age)
        rgb = tint*fade*rng.uniform(.25, 1.6, (n, 1, 1))*tail[:, 1:]**1.3*.000047
        fire.append(Segments(p[:, 1:].reshape(-1, 3), p[:, :-1].reshape(-1, 3), rgb.reshape(-1, 3), np.full(n*23, .004)))
    return lamps, Segments.join(fire)


def frame(t, size, quality):
    cam = camera_at(S, t)
    lamps, fire = wave(t)
    view = globe(cam, size, lamps)
    sparks(view.hdr, view.z, cam, fire)
    seed(view, cam, spark_at(S, t))
    return view
