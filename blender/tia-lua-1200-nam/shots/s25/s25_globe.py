"""One night hemisphere. Distances here are in thousands of kilometres."""
import math

import numpy as np
from numba import njit

from film import Frame, Segments
from kits.look.api import sparks

R = 6.371
AIR = .015 * R


@njit(cache=True)
def smooth(a, b, x):
    u = min(1., max(0., (x - a) / (b - a)))
    return u * u * (3 - 2 * u)


@njit(cache=True)
def noise(x, y):
    i, j = math.floor(x), math.floor(y)
    x, y = x - i, y - j
    x, y = x*x*(3-2*x), y*y*(3-2*y)
    k = 3187*i + 997*j
    a = 0.
    for m in range(4):
        v = (k + 3187*(m & 1) + 997*(m >> 1)) * 1597334677
        v = ((v ^ (v >> 16)) * 2246822519) & 0xffffffff
        a += (v / 2147483648. - 1) * (x if m & 1 else 1-x) * (y if m >= 2 else 1-y)
    return a


@njit(cache=True)
def field(x, y, n):
    v, a = 0., .69
    for _ in range(n):
        v += a * noise(x, y)
        x, y = 1.64*x - 1.25*y + 52.2, 1.25*x + 1.64*y
        a *= .57
    return v


@njit(cache=True)
def cities(x, y):
    coast = field(x*.74+24, y*.74+19, 8)
    density = smooth(-.18, .36, field(3*x, 3*y, 4) + .28 - abs(coast)*.8) * smooth(-.12, .03, coast)
    district = field(14*x, 14*y, 4)
    roads = abs(noise(24*x+district, 24*y))
    grid = smooth(.16, .01, roads) * (.5 + .5*noise(x*260, y*260))
    knots = smooth(.07, .55, district)
    windows = smooth(.08, .8, noise(185*x, 185*y))
    return density * (.014 + .15*knots + .48*grid + windows**2 * (.09 + 4*knots**2))


@njit(cache=True)
def weather(x, y):
    curl = field(1.5*x, 1.5*y, 5)
    return smooth(-.19, .64, field(2*x+curl, 5*y+1.8*curl, 8) + .25*curl)


@njit(cache=True)
def trace(hdr, z, eye, f, r, u, lamps, low):
    h, w = z.shape
    ox, oy, oz = eye
    c = ox*ox + oy*oy + oz*oz - R*R
    for i in range(h):
        for j in range(w):
            a, b = j+.5-w*.5, h*.5-i-.5
            inv = 1/math.sqrt(f[3]**2 + a*a + b*b)
            dx = (f[0]+r[0]*a+u[0]*b)*inv
            dy = (f[1]+r[1]*a+u[1]*b)*inv
            dz = (f[2]+r[2]*a+u[2]*b)*inv
            d = -(ox*dx + oy*dy + oz*dz)
            q = d*d-c
            if d <= 0 or q < -2*R*AIR:
                continue
            # Tangent column of an exponentially stratified atmosphere.
            altitude = -q/(2*R)
            edge = math.exp(-abs(altitude)/(.147*AIR))
            blue = 1.05*edge + .047*math.exp(-abs(altitude)/(.44*AIR))
            if low:
                blue = .36*math.exp(-abs(altitude)/(.061*AIR)) + .059*edge
            if q < 0:
                if low:
                    blue *= smooth(0., .39, d)
                blue *= smooth(AIR, .55*AIR, altitude)
                hdr[i,j,0], hdr[i,j,1], hdr[i,j,2] = blue*.12, blue*.55, blue
                continue
            dist = d-math.sqrt(q)
            z[i,j] = dist*f[3]*inv
            x, y, p = ox+dx*dist, oy+dy*dist, oz+dz*dist
            # Project onto the local tangent chart. A second shell slips over the coasts.
            tx, ty = (x*20, y*20) if low else (x*R/(R-y)*2, p*R/(R-y)*2)
            lights = cities(tx, ty)
            if low:
                lights *= smooth(.12, .46, abs(x)/dist) * math.exp(-dist*2)
            gap = math.sqrt(q+.012*R)-math.sqrt(q)
            cloud = weather(tx-gap*dx*(20 if low else 1), ty-gap*(dy*20 if low else dz))
            air = (1-math.sqrt(q)/R)**(14 if low else 5)
            blue += .115*air + .004 + .015*cloud
            lights *= (1-.86*cloud)*(1-air)
            red, green = lights + .14*blue, lights*.52 + (.51 if low else .39)*blue
            blue += lights*.123
            for k in range(len(lamps)):
                lamp = lamps[k]
                rr = ((x-lamp[0])**2 + (y-lamp[1])**2 + (p-lamp[2])**2)*lamp[3]
                glow = (.025+cloud**2*.42+air*.25)/(1+rr)**2
                red += lamp[4]*glow
                green += lamp[5]*glow
                blue += lamp[6]*glow
            hdr[i,j,0], hdr[i,j,1], hdr[i,j,2] = red, green, blue


def stars(view, cam, gain=1):
    rng = np.random.default_rng(241)
    n = 42000
    p = rng.normal(size=(n, 3))
    p *= 100 / np.linalg.norm(p, axis=1)[:, None]
    p = p[p @ cam.forward > .66]
    power = .00011 * rng.pareto(.98, len(p)).clip(0, 140)
    tint = np.array([.7, .84, 1.]) + rng.random((len(p), 1))*[.65, .14, -.38]
    sparks(view.hdr, view.z, cam, Segments(p+cam.pos, p+cam.pos, tint*power[:, None]*gain, np.full(len(p), .049)))


def globe(cam, size, lamps, low=False):
    w, h = size
    origin = np.array([0., 0., R]) if low else np.zeros(3)
    scale = 1e6 if low else 1
    focal = cam.focal(h)
    view = Frame(np.zeros((h, w, 3), np.float32), np.full((h, w), np.inf, np.float32))
    trace(view.hdr, view.z, cam.pos/scale+origin, np.r_[cam.forward*focal, focal], cam.right, cam.up, np.asarray(lamps, float).reshape(-1, 7), low)
    stars(view, cam)
    view.z *= scale
    return view


def seed(view, cam, sp):
    if sp and sp["power"] > 0:
        p = sp["pos"][None]
        sparks(view.hdr, view.z, cam, Segments(p, p, sp["tint"][None]*sp["power"]*.14*sp["r"]**2, np.array([sp["r"]])))
