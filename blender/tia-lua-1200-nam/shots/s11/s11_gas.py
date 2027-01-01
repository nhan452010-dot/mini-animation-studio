"""Integrate the emissive sheets where alcohol vapour meets air."""
from math import exp, sin, sqrt

import numba as nb


@nb.njit(cache=True, inline="always")
def bell(x):
    return exp(-x*x) if abs(x) < 4 else 0.


@nb.njit(cache=True, parallel=True)
def march(hdr, z, cx, cy, depth, scale, radius, height, time, hue, salt, flash, steps, slope):
    # March along the lens ray in units of mantle radius. Vortices rise faster at the tip.
    for row in nb.prange(len(z)):
        v = (cy - row - .5) / (scale * height)
        if v < -.15 or v > 1.4:
            continue
        rise = 1.35*v - .35*v*v
        a = 12*rise - 19*time
        b = 21*rise - 32*time
        drift = v*(.55*sin(6*time - 3*v) + .29*sin(a*.62) + .12*sin(b))
        width = .92 + .08*sin(a) + .045*sin(b) + flash*.32
        for col in range(max(0, int(cx - 2.6*scale*radius)), min(z.shape[1], int(cx + 2.6*scale*radius))):
            x = (col + .5 - cx) / (scale*radius)
            u = x - drift
            if abs(u) > 1.82 + .26*flash:
                continue
            hot = base = fringe = filament = 0.
            # Interleave the depth samples of neighbouring rays. Otherwise a thin
            # shear layer can leave a regular comb across the moving flame.
            phase = (.754877666*col + .569840296*row) % 1
            for k in range(steps):
                y = 3.4*((k+phase)/steps - .5)
                if depth + y*radius > z[row, col]:
                    break
                h = v - y*slope*radius/height
                if h < -.06:
                    continue
                # Wrinkle the reaction front in depth. Its tangent is brighter than its centre.
                p = sin(a + 3*y + 2*u)
                q = sin(b - 4*u + 2.4*p - 3*y)
                eddy = p + .46*q + .19*sin(2*b + 5*q - 7*y + 2*u)
                h += (.012 + .079*h)*eddy
                dx = u + (.055 + .12*h)*eddy
                dy = y + .20*h*sin(a + 5*x)
                r = sqrt(dx*dx + dy*dy) / width
                cone = .29 + .52*(1 - exp(-10*max(h, 0.))) - .79*h*h
                d = r - cone
                if d > .98:
                    continue
                gas = bell((h-.096)/.108)
                base += gas * (bell(d/.042) + .10*bell(d/.15)) * min(1., max(0., (h+.05)*14))
                if h < .045 or h > 1.16:
                    continue
                front = d + .052 + .069*sin(b + x*6 + 3*y)
                mix = min(1., (h-.045)*4) * min(1., (1.16-h)*3)
                hollow = max(0., .77 - 1.22*h)
                burn = min(1., max(0., (r - hollow)*9))
                hot += mix * burn * (bell(front/.047) + .085*bell(front/.175)) * (.88 + .71*q)
                # Hot folds glow almost white where the curved sheet is tangent to the lens.
                ribbon = d + .073 + .026*sin(7*u - 3*y + p)
                filament += mix * burn * bell(ribbon/.039) * (.52 + .48*p)**2
                fringe += mix * (bell((d-.066)/.16) + .12*bell(d/.39))
            if hot + base + fringe + filament < 1e-5:
                continue
            energy = (1 + .88*flash)*3.4/steps
            for c in range(3):
                foot = hue[c] if salt else (.055, .25, 1.)[c]
                edge = hue[c] if salt else (1., .175, .013)[c]
                core = hue[c] if salt else (1., .63, .23)[c]
                hdr[row, col, c] += energy * (1.9*base*foot + 3.5*hot*core + .14*fringe*edge)
                hdr[row, col, c] += energy * filament * (7*core + (.75 if salt else 2.5)) * (1. if salt else 1.55)
            if energy*(hot + base + fringe + filament) > .003:
                z[row, col] = depth
