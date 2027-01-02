"""Midnight advances in longitude, with a little time for the last lights to fall."""
import numpy as np
from s25_globe import R, globe, seed, smooth

from film import Segments, camera_at, shot, spark_at
from kits.look.api import sparks

S = shot("S25")
MID = S["midnight"]
TINTS = np.array([[1, .62, .23], [1, .16, .33], [1, .82, .74], [.48, .28, 1], [.25, .8, 1]])


def wave(t):
    lamps, fire = [], []
    for j in range(MID["count"]):
        rng = np.random.default_rng(250+j)
        k = (j+.5)/MID["count"]
        age = t - (MID["t0"]+k*(MID["t1"]-MID["t0"]))
        if not 0 < age < 2.2:
            continue
        lon, lat = np.radians([(1-k)*MID["from"] + k*MID["to"], 13+50*((j*.381966+rng.uniform(-.08, .08)) % 1)])
        up = np.array([np.cos(lon)*np.cos(lat), np.sin(lon)*np.cos(lat), np.sin(lat)])
        east = np.array([-np.sin(lon), np.cos(lon), 0])
        north = np.cross(up, east)
        tint = np.array([np.interp(k, [0., .31, .427, .67, 1.], c) for c in TINTS.T])
        radius = rng.uniform(.23, .65)
        fade = np.exp(-age*2.03)*min(1., age*25)*min(1., (2.2-age)*4)
        lamps.append([*(up*R), 1/(radius*.97)**2, *(tint*fade*2.05)])
        n = rng.integers(56, 100)
        d = rng.normal(size=(n, 3))
        d /= np.linalg.norm(d, axis=1)[:, None]
        direction = d[:, :1]*east + d[:, 1:2]*north + d[:, 2:]*up
        length = radius*(1-np.exp(-age*5.7))*rng.uniform(.78, 1.07, (n, 1))
        # Lift the centre above the cloud, let the lower sparks fall against it.
        m = 29
        u = rng.uniform(.09, 1., (n, m, 1))
        u[:, 0] = 1
        path = length[:, None]*u
        p = up*(R+.04+.45*length.mean()) + path*direction[:, None]
        p -= up*path**2*(.08+.24*age)
        p += rng.normal(size=p.shape)*(.001+(.008+.006*age)*(1-u))
        strength = rng.lognormal(-.48, 1.1, u.shape)*u**1.15
        strength[:, 0] += 3
        pulse = .72+.28*np.sin(27*age + u*41 + rng.uniform(0, 6, u.shape))
        light = tint*fade*strength*pulse*.00043*min(1., age*7)
        end = p - direction[:, None]*u*.024
        fire.append(Segments(p.reshape(-1, 3), end.reshape(-1, 3), light.reshape(-1, 3), np.full(n*m, .003), np.full(n*m, 2, np.uint8)))
        heart = up[None]*(R+.05+.45*length.mean())
        fire.append(Segments(heart, heart, tint[None]*fade*(.018+.12*np.exp(-age*11)), np.array([.011])))
    return lamps, Segments.join(fire)


def frame(t, size, quality):
    cam = camera_at(S, t)
    lamps, fire = wave(t)
    view = globe(cam, size, lamps)
    sparks(view.hdr, view.z, cam, fire)
    close = flyby(t, cam)
    if close is not None:
        sparks(view.hdr, view.z, cam, close)
    view.hdr *= smooth(S["t1"], S["spark"][-2]["t"], t)
    sp = spark_at(S, t)
    seed(view, cam, {**sp, "power": sp["power"]*6, "r": sp["r"]*.77})
    return view


def flyby(t, cam):
    """One high flower on our orbital path. Evaluate each end of the exposure in its own camera."""
    cue = S["flyby"]
    age = t-cue["t"]
    if not -.08 < age < .63:
        return None
    base = camera_at(S, cue["t"])
    centre = base.pos + .64*base.forward - .137*base.up + .056*base.right
    rng = np.random.default_rng(cue["seed"])
    n, m = cue["stars"], 350
    axis = rng.normal(size=(n, 3))
    axis /= np.linalg.norm(axis, axis=1)[:, None]
    axis *= rng.uniform(.64, 1.13, (n, 1))
    tint = np.array([[.45, .75, 1], [1, .49, .61], [.59, .38, 1], [1., .78, .42]])[rng.integers(4, size=n)]
    lag = rng.uniform(0, .36, (n, m, 1))**1.25
    lag[:, 0] = 0
    speed = rng.normal(size=(n, m, 3))*.112
    beat = rng.uniform(0, 6, lag.shape)
    bright = rng.lognormal(-.85, 1.35, lag.shape)
    bright[:, 0] += 4
    born = age + .067 - lag
    live = (born > 0) & (lag < .21)

    def project(dt):
        spread = cue["radius"]*(1-np.exp(-6*np.maximum(0, born+dt)))
        p = centre + axis[:, None]*spread + lag*speed
        p[..., 2] -= .67*(age+.067+dt)**2
        return camera_at(S, t+dt).view(p.reshape(-1, 3)).reshape(p.shape)

    a, b = project(.003), project(-.003)
    # Only a fraction of the shutter catches any particular grain alight.
    delta = (a-b)*rng.uniform(.026, .21, lag.shape)
    a, b = (a+b+delta)*.5, (a+b-delta)*.5
    depth = (a[..., 2:] + b[..., 2:])*.5
    live &= (depth > .045) & (np.abs(a[..., :1]) < .54*depth) & (np.abs(a[..., 1:2]) < .35*depth)
    light = bright*np.exp(-lag*17)*(.64+.36*np.sin(beat+age*62))
    light *= min(1., max(0., (.63-age)*4))*min(1., max(0., (age+.067)*18))
    rgb = light*(tint[:, None]+.27*np.exp(-lag*36))*1.06e-6
    visible = live[..., 0]
    axes = np.array([cam.right, cam.up, cam.forward])
    return Segments(cam.pos+a[visible]@axes, cam.pos+b[visible]@axes, rgb[visible], np.full(visible.sum(), .000072), np.full(visible.sum(), 2, np.uint8))
