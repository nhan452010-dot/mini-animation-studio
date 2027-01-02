"""One river, four centuries of spectators, always the same gold."""
import cv2
import numpy as np

from film import Segments, camera_at, shot, spark_at
from kits import world
from kits.pyro import api as pyro
from shots.s10.s10_bank import eye, plates, spectators
from shots.s12.s12_cinders import shower

S = shot("S10")
RAIN = S["events"][-1]["t"] - .4


def prepare(size, quality):
    for era in range(4):
        plates(era, size, quality)


def town(view, cam, size, lamps):
    """Moonless far shore. Broken rooflines, lit upper storeys and shutters."""
    w, h = size
    rng = np.random.default_rng(103)
    f = cam.focal(h)
    glow = sum(li.rgb[0]/(np.sum((li.pos-[0, -40, 5])**2)+li.size**2) for li in lamps)
    strip = np.zeros((h, w), np.float32)
    for y in (15, -38):
        def point(x, z):
            d = (y-cam.pos[1])*cam.forward[1] + (z-cam.pos[2])*cam.forward[2]
            return (round(w/2 + x*f/d), round(h/2-f*((y-cam.pos[1])*cam.up[1]+(z-cam.pos[2])*cam.up[2])/d))
        x = -260.
        while x < 260:
            span = rng.uniform(5, 14)
            top = rng.integers(2, 6 if y > 0 else 4)*3.
            b = x+span
            light = (.009+.19*glow)*rng.uniform(.42, 1.18)
            cv2.rectangle(strip, point(x, top), point(b, 0), light, -1)
            ridge = top+rng.uniform(1, 3)
            roof = [point(x-.6, top), point(x+span*.34, ridge), point(b-span*.24, ridge), point(b+.6, top)]
            cv2.fillConvexPoly(strip, np.array(roof, np.int32), light*.34)
            cv2.line(strip, roof[1], roof[2], light*1.4)
            if rng.random() < .26:
                cv2.rectangle(strip, point(x+1, top), point(x+1.65, ridge+1), light*.48, -1)
            for z in np.arange(1.2, top, 3):
                for a in np.arange(x+1, b-1, 2.15):
                    window = rng.uniform(.09, .65) if rng.random() < .19 else light*.2
                    cv2.rectangle(strip, point(a, z), point(a+.69, z+1.2), window, -1)
            x = b+rng.uniform(-.3, .6)
    mask = strip > 0
    view.hdr[mask] = strip[mask, None]*[1, .43, .12]
    view.z[mask] = 215
    view.sky[mask] = view.wet[mask] = 0


def thread(t):
    # The moving coal sheds smaller grains along its path, including the
    # rising tail before the first break.
    rise = t < S["pyro"][0]["t"]
    if not rise and t < RAIN:
        return None
    rng = np.random.default_rng(101)
    age = rng.exponential(.054, 380)
    keys = np.linspace(max(S["t0"], t-.36), t, 24)
    path = np.array([spark_at(S, s)["pos"] for s in keys])
    a = np.stack([np.interp(t-age, keys, p) for p in path.T], 1)
    a += rng.normal(size=a.shape)*(.04+age[:, None]*3)
    k = spark_at(S, t)
    energy = k["power"]*k["r"]**2 * np.exp(-age*16)*rng.uniform(.02, .56, len(a))
    return Segments(a, a+[.014, .02, .21], energy[:, None]*[1, .32, .045], np.full(len(a), .018), np.full(len(a), 2, np.uint8))


def frame(t, size, quality):
    cam = camera_at(S, t)
    cues = S["pyro"]
    lamps = pyro.lights(cues, t)
    fire = Segments.join([pyro.segments(cues, t), thread(t)])
    smoke = pyro.puffs(cues, t)
    smoke.density *= .33
    lake = world.lake(cam, size)
    town(lake, cam, size, lamps)
    people = spectators(t, size, quality, cam, lamps)
    view = world.over(people, lake)
    out = world.finish(S, t, cam, view, fire, lamps, smoke)
    shower(out, cam, t-RAIN, S["t1"]-RAIN+.45, eye, gold=True)
    # Even magnesium, reflected light and the brightest haze stay in the
    # warm gamut before the film shoulder brings hot points to white.
    r, g, b = np.moveaxis(out.hdr, 2, 0)
    np.minimum(g, .61*r, out=g)
    np.minimum(b, .46*g, out=b)
    return out
