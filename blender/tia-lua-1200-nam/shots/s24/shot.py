"""From inside broken cloud to the ordered fan above the sea."""
import math

import cv2
import numpy as np
from numba import njit
from s24_globe import R, field, globe, seed, smooth

from film import Segments, camera_at, shot, spark_at
from kits.look.api import sparks
from kits.pyro.palette import colour

S = shot("S24")
CUE = S["meteors"]
METALS = [colour(k) for k in ("white", "gold", "pink", "violet", "teal", "green")]


@njit(cache=True)
def banks(h, w, basis, eye, source, decks):
    """Integrate torn layers from the lens out. The seed illuminates their inner edges."""
    out = np.empty((h, w, 4), np.float32)
    for i in range(h):
        for j in range(w):
            x, y = (j+.5-w*.5)/h, (.5*h-i-.5)/h
            dx = basis[0,0]+x*basis[1,0]+y*basis[2,0]
            dy = basis[0,1]+x*basis[1,1]+y*basis[2,1]
            dz = basis[0,2]+x*basis[1,2]+y*basis[2,2]
            tr, dark, lit = 1., 0., 0.
            for k, deck in enumerate(decks):
                height = deck-eye
                if height < -130 or dz < .02:
                    continue
                dist = max(9., height/dz)
                px, py = dx*dist, dy*dist
                scale = 1/(53+16*(k%3))
                a = px*scale+13*k
                b = py*scale-21*k
                n = field(a, b, 6)
                hole = smooth(530, 0, height)*smooth(220, 28, math.sqrt(px*px+(py-80)**2))
                density = smooth(-.22, .48, n+.04-1.08*hole)
                alpha = density*.76*smooth(-130, 40, height)*smooth(1820, 480, dist)
                rr = (px-source[0])**2+(py-source[1])**2+(height-source[2])**2
                lit += tr*alpha*(2.25/(1+rr/16200))*(1.2-density*.72)
                dark += tr*alpha*(.019+.068*density)
                tr *= 1-alpha
            out[i,j,0] = dark*.34+lit*.14
            out[i,j,1] = dark*.52+lit*.59
            out[i,j,2] = dark+lit
            out[i,j,3] = tr
    return out


def ascent(view, cam, size, t, sp):
    w, h = size
    clear = S["events"][0]["t"]
    haze = smooth(clear+.86, clear-.2, t)
    view.hdr *= 1-.28*haze
    view.hdr += np.array([.002, .007, .023])*haze
    if t >= clear:
        return
    decks = np.linspace(S["camera"][0]["pos"][2]+215, camera_at(S, clear).pos[2]-270, 19)
    basis = np.array([cam.forward*cam.focal(h)/h, cam.right, cam.up])
    cloud = banks(h//2, w//2, basis, cam.pos[2], sp["pos"]-cam.pos, decks)
    cloud = cv2.resize(cloud, (w, h), interpolation=cv2.INTER_CUBIC)
    cloud = np.maximum(cloud, 0)
    view.hdr *= cloud[:, :, 3:]
    view.hdr += cloud[:, :, :3]
    # A shaft cuts through the last shreds surrounding the blue seed.
    sx, sy, _ = cam.project(sp["pos"], size)
    yy, xx = np.ogrid[:h, :w]
    shaft = .12 / (1+((xx-sx)**2+(yy-sy)**2)/(.1*h)**2)
    view.hdr += (shaft*(1-cloud[..., 3]))[..., None]*[.09, .5, 1.]
    whiteout = .82*np.exp(-((t-clear+.20)/.087)**2)
    view.hdr *= 1-whiteout
    view.hdr += whiteout*np.array([.14, .17, .20])


def fan(t, cam):
    lamps, fire = [], []
    first = CUE["count"]-12
    for j in range(CUE["count"]):
        if j < first:
            offset = (j//2+.63)*(-1)**j*5.85
            start = CUE["t0"]+.265*(j//2)+.009*(j%2)
        else:
            offset = (j-first-5.5)*7.05
            start = CUE["full"]
        age = t-start
        if not 0 < age < 1.24:
            continue
        rng = np.random.default_rng(2400+j)
        metal = METALS[min(5, int(abs(offset)/6.5))]
        near = j in (8, 9)
        angle = np.radians(offset)
        axis = cam.right*np.sin(angle)-cam.up*np.cos(angle)
        normal = cam.right*np.cos(angle)+cam.up*np.sin(angle)
        fade = smooth(0, .06, age)*smooth(1.24, .86, age)
        reach = rng.uniform(.93, 1.07)
        if j < first:
            fade *= smooth(.916, .76, age)
        s = .239+reach*(.79*age+.17*age**2)
        # The radiant stays just above frame as the camera pitches down.
        if near:
            s += .29*age**4
        direction = cam.forward+.61*cam.up+axis*s
        altitude = .080-.019*min(1., age)
        h = R+cam.pos[2]*1e-6
        b = direction[2]*h
        c = h*h-(R+altitude)**2
        q = b*b-c*(direction@direction)
        depth = 1e6*(-b+np.copysign(np.sqrt(max(q, 0)), -c))/(direction@direction)
        # The first pairs cross the lower frame before we have climbed to their
        # shell. When the prescribed ray points into the sea, stage the end
        # of the wake on a nearer plane, clear of the surface.
        ground = b*b-(h*h-R*R)*(direction@direction)
        if b < 0 and ground > 0:
            limit = 1e6*(-b-np.sqrt(ground))/(direction@direction)
            depth = min(depth, .56*limit) if h < R+altitude else depth
        depth = np.clip(depth, 12000, 220000)
        close = np.exp(-((age-.755)/.195)**2) if near else 0.
        depth = (1-close)*depth + close*650
        head = cam.pos + depth*direction
        lamps.append([head[0]*1e-6, head[1]*1e-6, R, 160, *(metal*fade*.19)])
        n = 14500 if near else 5400
        lag = rng.uniform(size=(n, 1))**1.22*.77
        hot = np.exp(-lag*24)
        scatter = (.00046+lag*.009)*(1+close*6)
        side = rng.normal(size=(n, 1))*scatter
        a = head + depth*(normal*side-axis*lag)
        length = rng.uniform(.0003, .0045, lag.shape)*(1+close*3)
        end = a-depth*(axis*length+normal*side*.1)
        heat = metal + hot*.37 + (rng.random(lag.shape)<.042)*[1., .61, .27]
        heat += (rng.random(lag.shape)<.012)*[1.8, .52, .08]
        beat = rng.uniform(0, 6, lag.shape)
        light = rng.lognormal(-.7, 1.24, lag.shape)*(.58+.42*np.sin(beat+age*61))
        light *= np.exp(-lag*4.3)*fade*(1+close*1.7)*depth**2*1.71e-6
        fire.append(Segments(a, end, heat*light, depth*(.00058+close*.00034)*np.ones(n), np.full(n, 2, np.uint8)))
        fire.append(Segments(head[None], head[None]-.008*axis*depth, np.ones((1, 3))*fade*depth**2*.0032, np.array([.0015*depth]), np.array([2])))
    return lamps, Segments.join(fire)


def frame(t, size, quality):
    cam = camera_at(S, t)
    sp = spark_at(S, t)
    lamps, fire = fan(t, cam)
    view = globe(cam, size, lamps, low=True)
    ascent(view, cam, size, t, sp)
    sparks(view.hdr, view.z, cam, fire)
    seed(view, cam, {**sp, "power": sp["power"]*120})
    return view
