"""The fire that falls through the workshop."""
import numpy as np

from s01_workshop import trace
from film import Segments, Frame, sample, camera_at, lens_at, shot, spark_at
from kits import ember
from kits.pyro import api as pyro
from kits.look import api as look

S = shot("S01")


def prepare(size, quality):
    pass


def frame(t, size, quality):
    cam, k = camera_at(S, t), spark_at(S, t)
    w, h = size
    hdr = np.zeros((h, w, 3), np.float32)
    z = np.full((h, w), np.inf, np.float32)
    room = sample([p["t"] for p in S["room"]], [p["light"] for p in S["room"]], t)
    if room > 0:
        hdr, z = trace(t, cam, size, quality)
        hdr *= room
        lens = lens_at(S,t)
        look.sparks(hdr, z, cam, pyro.segments(S["pyro"], t), gain=.14, lens=lens)
        rng = np.random.default_rng(11)
        p = rng.uniform([-.53,-.1,0],[.4,.2,.41],(6000,3))
        p[:,2] += .009*np.sin(3*p[:,0]+t)
        d = np.linalg.norm(p-k["pos"],axis=1)
        p = p[d<.1]
        lit = (1-d[d<.1]/.1)**3
        dust = Segments(p,p+[.0001,0,.00015],lit[:,None]*[5e-8,2e-8,5e-9]*room,np.full(len(p),.0001))
        look.sparks(hdr, z, cam, dust, lens=lens)
    ember.draw(hdr, z, cam, k["pos"], k["r"], t, k["kelvin"], k["tint"], k["power"]*(1+10*np.clip(1-k["r"]*cam.focal(h)/cam.view(k["pos"])[2]/h/.036,0,1)**2))
    if t >= 2:
        return Frame(hdr, z)
    focus, aperture = lens_at(S, t)
    return Frame(look.defocus(hdr, z, cam, (focus, aperture*sample([0,.65,2],[1,.22,.21],t))), z)
