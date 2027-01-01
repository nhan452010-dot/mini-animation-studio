"""Kraft strips, a ring seam and the last glowing grains moving with the shell."""
import numpy as np

from film import Segments, lens_at
from kits.look import api as look


def overlaps(n, t):
    # Seven courses of lapped paper, as on the Katakai shell. Spin dies out at the apex.
    x, y, z = n.T
    spin = 2*np.pi*(1-((64.5-t)/4.5)**2)
    latitude = (np.arcsin(z)/np.pi+.5)*7
    row = np.floor(latitude)
    count = np.rint(63*np.sin((row+.5)*np.pi/7))
    length = (np.arctan2(y, x)+spin)/(2*np.pi)
    u = (length*count + .5*row + .13*np.sin(latitude*2.2))%count
    tone = 1 + .26*np.cos(12.76*row+47*np.floor(u))
    lap = np.exp(-22*(u%1)) + np.exp(-46*(latitude%1))
    tooth = np.sin(333*u+47*latitude)*np.sin(720*z+31*np.cos(25*length))
    fibres = np.sin(u*127 + np.sin(z*40))*np.cos(352*z + np.sin(51*u))
    paper = tone*(1-.36*lap)*(.93 + .19*tooth + .17*fibres)
    paper[abs(z-.362) < .011] *= .49
    return paper[:, None]


def embers(out, shot, cam, centre, pole, t, size):
    """A sparse fringe breaks free of the shower, drifting in the same updraft."""
    rng = np.random.default_rng(166)
    n = 360
    age = t-rng.uniform(61.26, 62.88, (n, 1))
    speed = rng.normal(0, 1, (n, 3))*[.97, .63, .86]
    speed[:, 2] += .45
    age = np.maximum(0., age)
    p = centre + [0, 0, -.63] + speed*(1-np.exp(-age*2.1))
    p[:, 2] -= .12*age[:, 0]**2
    hold = np.clip(age*6, 0, 1)*np.clip(1-age/rng.uniform(.48, 2.6, (n, 1)), 0, 1)
    hot = rng.uniform(.05, 1, (n, 1))**3*hold*(1+.44*np.sin(17*age))
    rgb = hot*np.column_stack([np.ones(n), .12+.53*hold, .024+.14*hold])*.0017
    tip = centre + pole
    fan = rng.normal(0, 1, (58, 3))*[.026, .021, .032]
    flicker = (.54+.46*np.sin(np.arange(58)*2.4+t*31))[:, None]
    charge = flicker**2*.0025*np.array([1, .34, .05])
    a = np.vstack([p, tip+fan*flicker])
    b = np.vstack([p-speed*(.008+.032*np.exp(-age*3)), tip+fan*.24])
    fade = np.clip((64.41-t)/.19, 0, 1)
    sparks = Segments(a, b, np.vstack([rgb, charge])*fade, rng.uniform(.0008, .003, len(a)), np.ones(len(a), np.uint8))
    look.sparks(out.hdr, out.z, cam, sparks, lens=lens_at(shot, t))
