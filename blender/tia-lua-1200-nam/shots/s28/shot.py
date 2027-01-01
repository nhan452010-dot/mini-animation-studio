"""The last bead, on the same clock as the first."""
import numpy as np

from film import Frame, camera_at, lens_at, sample, shot, spark_at
from kits import ember
from kits.look import api as look
from kits.pyro import api as pyro

S = shot("s28")
OPENING = shot("s01")
RELEASE = S["events"][0]["t"]


def prepare(size, quality):
    pass


def iron(hdr, z, cam, tip, room):
    """Oxidised iron. The rough crust near the coal gives way to bare wire above it."""
    h, w = z.shape
    x, y, d = cam.project(tip, (w, h))
    if y < 0:
        return
    stop = min(h, int(y)+1)
    rise = (y - np.arange(stop) - .5)[:, None] * d / cam.focal(h)
    scale = 1 + .19 * rise / d
    mm = 1000 * rise * scale
    centre = x + (.204 + .008*np.sin(mm*.24)) * rise * cam.focal(h)/d
    width = .65 + .26*np.exp(-mm/6) + .029*np.sin(17*mm) + .028*np.sin(6*mm)
    column = np.arange(w)[None, :] + .5
    u = (column-centre) * (1000*d/cam.focal(h)) * scale / width
    rng = np.random.default_rng(402)
    flecks = rng.uniform(.23, 1., (256, 64))
    oxide = flecks[(mm*11).astype(int)%256, ((u+1)*13).astype(int)%64]
    grain = .15 + oxide**2 + .31*np.sin(23*u+mm)**2
    heat = np.exp(-mm/3.3) * (.4 + 1.5*grain) + .018*grain
    lit = heat * (.17 + .8*np.exp(-3*(u+.27)**2) + 1.2*np.exp(-85*(u-.57)**2))
    on = np.abs(u) < 1
    hdr[:stop][on] = room * lit[on, None] * [1, .245, .045]
    z[:stop][on] = np.broadcast_to(d*scale, on.shape)[on]


def frame(t, size, quality):
    cam, k = camera_at(S, t), spark_at(S, t)
    w, h = size
    room = sample([p["t"] for p in S["room"]], [p["light"] for p in S["room"]], t)
    hdr = np.full((h, w, 3), S["look"]["zenith"], np.float32) * np.float32(room)
    z = np.full((h, w), np.inf, np.float32)
    if room:
        # The wire springs back after losing the bead. Its displacement goes to zero at release.
        dt = t - RELEASE
        offset = .00026 * np.sin(45*dt) * np.exp(-abs(dt)*2.7)
        tip = np.array(S["spark"][0]["pos"]) + [offset, 0, .00092 + .0016 * np.clip(dt*17, 0, 1)]
        iron(hdr, z, cam, tip, room)
        if dt < 0:
            k["pos"] += [offset, 0, .00013 * np.sin(32*dt)]
    # The kit wraps the rotation. Wrap its time explicitly too, avoiding roundoff at the seam.
    ember.draw(hdr, z, cam, k["pos"], k["r"], t - S["t1"], k["kelvin"], k["tint"], k["power"])
    focus, width = lens_at(S, t)
    aperture = width * (room + (1-room) * S["fstop"] / OPENING["fstop"])
    hdr = look.defocus(hdr, z, cam, (focus, min(aperture, .12 * focus)))
    if t < RELEASE:
        sparks = pyro.segments(S["pyro"], t, 1/250)
        sparks.one = np.full(len(sparks.r), 2, np.uint8)
        fade = np.clip((RELEASE-t)*15, 0, 1)
        look.sparks(hdr, z, cam, sparks, gain=.005*fade, lens=(focus, .00065))
    return Frame(hdr, z)
