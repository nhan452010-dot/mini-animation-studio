"""Midnight advances in longitude, with a little time for the last lights to fall."""
import numpy as np
from s25_globe import R, globe, seed

from film import Segments, camera_at, shot, spark_at
from kits.look.api import sparks

S = shot("S25")
MID = S["midnight"]
TINTS = np.array([[1, .62, .23], [1, .14, .35], [1, .74, .61], [.48, .28, 1], [.25, .8, 1]])


def wave(t):
    lamps, fire = [], []
    for j in range(MID["count"]):
        rng = np.random.default_rng(250+j)
        k = (j+.5)/MID["count"]
        age = t - (MID["t0"]+k*(MID["t1"]-MID["t0"]))
        if not 0 < age < 2.2:
            continue
        lon, lat = np.radians([(1-k)*MID["from"] + k*MID["to"], 15+52*((j*.381966+rng.uniform(-.08, .08)) % 1)])
        up = np.array([np.cos(lon)*np.cos(lat), np.sin(lon)*np.cos(lat), np.sin(lat)])
        east = np.array([-np.sin(lon), np.cos(lon), 0])
        north = np.cross(up, east)
        tint = np.array([np.interp(k*4, np.arange(5), c) for c in TINTS.T])
        radius = rng.uniform(.26, .76)
        fade = np.exp(-age*1.55)*min(1., age*25)*min(1., (2.2-age)*4)
        lamps.append([*(up*R), 1/(radius*.84)**2, *(tint*fade*1.6)])
        n = rng.integers(93, 172)
        d = rng.normal(size=(n, 3))
        d /= np.linalg.norm(d, axis=1)[:, None]
        direction = d[:, :1]*east + d[:, 1:2]*north + d[:, 2:]*up
        length = radius*(1-np.exp(-age*4.7))*rng.uniform(.78, 1.07, (n, 1))
        # Lift the centre above the cloud, let the lower sparks fall against it.
        m = 29
        u = rng.uniform(.09, 1., (n, m, 1))
        u[:, 0] = 1
        path = length[:, None]*u
        p = up*(R+.04+.48*length[:, None]) + path*direction[:, None]
        p -= up*path**2*(.08+.24*age)
        p += rng.normal(size=p.shape)*(.001+(.014+.009*age)*(1-u))
        strength = rng.lognormal(-.48, 1.1, u.shape)*u**1.15
        strength[:, 0] += 3
        pulse = .72+.28*np.sin(27*age + u*41 + rng.uniform(0, 6, u.shape))
        light = tint*fade*strength*pulse*.00042*min(1., age*7)
        end = p - direction[:, None]*u*.014
        fire.append(Segments(p.reshape(-1, 3), end.reshape(-1, 3), light.reshape(-1, 3), np.full(n*m, .003), np.full(n*m, 2, np.uint8)))
        heart = up[None]*(R+.05+.33*length.mean())
        fire.append(Segments(heart, heart, tint[None]*fade*(.003+.09*np.exp(-age*11)), np.array([.011])))
    return lamps, Segments.join(fire)


def frame(t, size, quality):
    cam = camera_at(S, t)
    lamps, fire = wave(t)
    view = globe(cam, size, lamps)
    sparks(view.hdr, view.z, cam, fire)
    seed(view, cam, spark_at(S, t))
    return view
