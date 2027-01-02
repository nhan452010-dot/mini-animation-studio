"""A brocade valance, a tumbling cup, and repeated wooden lattice bays."""
import numpy as np

from s06_hall import GOLD, RED, WOOD


def bays(g):
    from realkit import geo
    for side in (-1, 1):
        x = side*5.24
        g.add(*geo.box(.09, 42, 8, center=(x, 14, 4)), mat=11)
        for y in np.arange(-4, 35, .29):
            g.add(*geo.box(.1, .032, 4.8, center=(x-side*.07, y, 2.4)), mat=WOOD)
        for z in [.16, .48, .58, 1.93, 2.06, 2.21, 3.8, 3.97, 4.06, 4.4, 4.55]:
            g.add(*geo.box(.09, 42, .044, center=(x-side*.08, 14, z)), mat=WOOD)
        for y in np.arange(-3, 34, 1.16):
            g.add(*geo.box(.23, .12, 7.4, center=(x-side*.1, y, 3.7)), mat=RED)
        for z in (.43, 4.43, 5.58):
            g.add(*geo.box(.38, 42, .18, center=(3.55*side if z>5 else x-side*.2, 14, z)), mat=WOOD)
    for y in np.arange(-2, 34, 1.025):
        g.add(*geo.box(11, .105, .18, center=(0, y, 6.7)), mat=RED)


def banquet(g, t):
    from realkit import geo
    # The jet pushes the silk up in an arch just before the lens brushes under it.
    x = np.linspace(-1.9, 1.9, 195)
    u = np.array([0, .18, .4, .62, .84, .89, .93, .95, .976, 1])[:, None]
    draft = np.exp(-((t-22.04)/.17)**2 - ((x-.12)/.56)**2)
    z = .79 - u*(.72 - .1*np.exp(-x*x*3) - .19*draft + .014*np.sin(22*x))
    y = 11.56 - .08*u*np.cos(23*x + u*1.7) + .22*u**2*draft + .023*np.sin(48*x)
    valance = np.stack((x+0*z, y, z), -1)
    g.add(valance, quads=geo.grid_quads(len(u), len(x), False), mat=np.repeat([RED]*5+[GOLD, RED, GOLD, RED], len(x)-1))
    for x0 in np.linspace(-1.72, 1.72, 8):
        g.add(*geo.tube([(x0, 12, .78), (x0, 12, .865)], [.05, .106], 24, cap=False), mat=9)
    # Land just left of the jet, 3.5 frames ahead of the original 22.35 cue.
    impact = 22.35-3.5/30
    fall = np.clip(t-impact+.374, 0, .374)
    dt = max(0, t-impact)
    # Keep a continuous rim until impact. Then each piece tumbles about its own centre.
    edges = np.linspace(0, 2*np.pi, 13)+.112*np.sin(np.arange(13)*5*np.pi/6)
    for i in range(12):
        a = np.linspace(edges[i], edges[i+1], 6)
        profile = np.array([[0, 0], [.04, 0], [.087, .044], [.105, .081], [.097, .082], [.083, .052], [.035, .013], [0, .013]])
        r, h = profile[:, :1], profile[:, 1:]
        v = np.stack((r*np.cos(a), r*np.sin(a), h+0*a), -1).reshape(-1, 3)
        v = v @ geo.rot([1, .24, .1], 8*fall).T
        centre = v.mean(0)
        spin = geo.rot([np.cos(i), np.sin(i), .4], dt*(12+15*np.sin(5*i)))
        v = (v-centre) @ spin.T+centre
        speed = 1.5+.65*np.sin(i*7)
        bounce = max(0, dt*(1.05+.76*np.cos(4*i)-4.905*dt))
        v += [-.09-.18*fall+dt*speed*np.cos(a[2]), 14.27+.38*fall-dt*speed*np.sin(a[2]), .78-4.905*fall**2+bounce]
        v[:, 2] = np.maximum(v[:, 2], .002)
        g.add(v, quads=geo.grid_quads(len(profile), len(a), False), mat=9)
