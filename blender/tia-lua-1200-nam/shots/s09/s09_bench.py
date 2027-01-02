"""The margins of a printmaker's table. Rays intersect the candle, rolled prints and dividers."""
import numba as nb
import numpy as np


@nb.njit(cache=True)
def furniture(hdr, z, x, y, pos, t):
    for i in range(z.shape[0]):
        for j in range(z.shape[1]):
            a, b = x[i, j], y[i, j]
            if abs(a) < .305 and (b < .01 or b > .09):
                continue
            dx, dy = (pos[0] - a) / pos[2], (pos[1] - b) / pos[2]
            # Boards sawn lengthwise, a narrow groove under the deckle.
            v = a + .004 * np.sin(22 * a + 6 * b) + .001 * np.sin(88 * a - 19 * b)
            grain = .75 + .19 * np.sin(514 * v + 2 * np.sin(73 * v)) + .07 * np.sin(2115 * v)
            if abs(a) >= .31 or .01 < b < .09:
                seam = min(abs(a) - .31 if abs(a) > .31 else 1, min(b - .01, .09 - b) if .01 < b < .09 else 1)
                hdr[i, j] *= grain * min(1, .27 + 75 * seam) * (.35 if v % .145 < .0018 else 1)
            if abs(a) < .3:
                continue
            # Rolled sheets. Solve for the nearer, higher point on each cylinder.
            for cx, cy, slope, radius in ((.408, .63, .16, .039), (.49, .68, .16, .032), (-.427, -.54, -.11, .052), (-.405, .63, -.15, .041)):
                q = a - cx - slope * (b - cy)
                if abs(q) > .16 or abs(b - cy) > .41:
                    continue
                k = dx - slope * dy
                r = (radius - k * q) / (1 + k * k)
                d = r * r - q * q / (1 + k * k)
                if d < 0:
                    continue
                lift = r + np.sqrt(d)
                along = b + dy * lift - cy
                if abs(along) > .304:
                    continue
                n = (q + k * lift) / radius
                light = .003 + .022 * max(0., .56 - .83 * n * np.sign(a) + .31 * (lift / radius - 1))
                light *= (.48 + .5 * np.cos(6 * along) + .055 * np.sin(1708 * along + 11 * n))**2 + .16
                if .272 < abs(along) < .279 or abs(along) < .012 or -.67 < n < -.64:
                    light *= .18
                if abs(along) < .011:
                    light *= .7 + .3 * np.cos(along * 4500)
                for c in range(3):
                    hdr[i, j, c] = light * (.75, .41, .18)[c]
                z[i, j] *= 1 - lift / pos[2]
            if a < -.309 and -.29 < b < .26:
                u, v = a + .394, b - .14
                r = np.hypot(u, v)
                shine = 0.
                for side in (-1, 1):
                    w = (.006 + .006 * np.cos(20 * v)**2) * min(1., 12 * (.364 + v))
                    off = u + v * (.25 * side + .07)
                    if -.364 < v < 0 and abs(off) < w:
                        shine = .055 + .22 * (off / w + 1) + .87 * np.exp(-((off / w - .7) * 7)**2)
                if abs(r - .12) < .003 and v < 0 and abs(u) < .055:
                    shine = .13 + .7 * np.exp(-((r - .122) * 2200)**2)
                if r < .022:
                    shine = .22 + 4 * u + .11 * np.sin(1120 * r) + .8 * np.exp(-((r - .015) * 930)**2)
                if shine > 0:
                    for c in range(3):
                        hdr[i, j, c] = shine * (.18, .094, .022)[c]
            if a > .31 and -.15 < b < .47:
                u, v = a - .425, b - .085
                r = np.hypot(u, v)
                if r < .086:
                    shine = .06 + .032 * np.sin(560 * r) + .65 * np.exp(-((r - .079) * 490)**2) + .75 * np.exp(-((r - .037) * 430)**2)
                    for c in range(3):
                        hdr[i, j, c] = shine * (.42, .17, .035)[c]
                m = dx * dx + dy * dy
                centre = -(dx * u + dy * v) / m
                gap = centre * centre + (.024**2 - r * r) / m
                if gap > 0:
                    lift = min(.139, centre + np.sqrt(gap))
                    if 0 < lift and lift > centre - np.sqrt(gap):
                        wax = .15 + 1.4 * (lift / .139)**7 + .056 * np.sin((u + dx * lift) * 136)
                        for c in range(3):
                            hdr[i, j, c] = wax * (1., .56, .19)[c]
                        z[i, j] *= 1 - lift / pos[2]
                h = -v / dy
                if .139 < h < .193:
                    p = (h - .139) / .054
                    radius = .012 * np.sin(np.pi * p)**.62 * (1 - p * .82)
                    q = (u + dx * h - .004 * p * np.sin(16 * t)) / radius
                    light = 52 * np.exp(-q*q) * (1 - p)
                    for c in range(3):
                        hdr[i, j, c] += light * (1., .47, .087)[c]


@nb.njit(cache=True)
def tongues(hdr, x, y, pos, t, age, cx, cy, radius, height):
    """Look through folds of hot gas rising from the far and left edges of the hole."""
    if age <= 0:
        return
    grow = min(age / .24, 1)
    for i in range(x.shape[0]):
        for j in range(x.shape[1]):
            a, b = x[i, j] - cx, y[i, j] - cy
            if abs(a) > radius + .06 or b < -.018 or b > radius + .24:
                continue
            for k in range(3):
                # Back-project the flame onto the curved, tearing paper edge.
                lateral = a + .011 * np.sin(92 * a + 4 * k) + .005 * np.sin(294 * a)
                base = np.sqrt(max(.00001, radius**2 - lateral**2)) * (.77 + .054 * k)
                base += .004 * np.sin(149 * a + 7 * k) + .002 * np.cos(430 * a + k)
                h = (b - base) * pos[2] / (cy + base - pos[1])
                v = h / (height * grow)
                if not 0 < v < 1.2:
                    continue
                u = a - h * (x[i, j] - pos[0]) / pos[2]
                phase = t * (10 + k) + k * 2 - v * 6
                u += .011 * v * np.sin(phase + 56 * u) + .004 * np.sin(2 * phase - v * 5 - 104 * u)
                u += .0016 * np.sin(327 * u + 3 * phase) + .0013 * v * np.cos(608 * u - 13 * v)
                l = (u + .41 * radius) / (.72 * radius + .005)
                if abs(l) >= 1:
                    continue
                flicker = .58 + .26 * np.cos(144 * u + phase) + .18 * np.sin(325 * u + 1.8 * phase)
                body = (1 - l*l) * flicker - v
                if body < -.12:
                    continue
                emit = min(1., max(0., 9 * (body + .12))) * min(1., 15 * v) * grow * min(1., 9 * (1 - abs(l)))
                # Luminous sheet around cooler, transparent gas.
                light = emit * (.08 + 1.4 * np.exp(-abs(body) * 24) + 1.9 * np.exp(-v * 10))
                light *= .69 + .33 * np.sin(267 * u + phase) + .2 * np.sin(538 * u - phase)
                hdr[i, j, 0] += light
                hdr[i, j, 1] += light * (.355 - .23 * v)
                hdr[i, j, 2] += light * .037 * (1 - min(1., v))
