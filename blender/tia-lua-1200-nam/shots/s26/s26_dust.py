"""A stack of turbulent emitting and absorbing sheets at fixed depths in the cloud."""
import math

import numpy as np
from numba import njit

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
def march(w, h, origin, basis, age, source, glows, centre, salts, flare):
    out = np.zeros((h, w, 5), np.float32)
    front = 7.45*(1-math.exp(-max(0., age)/1.27))
    for i in range(h):
        for j in range(w):
            a, b = (j+.5-w*.5)/h, (.5*h-i-.5)/h
            dx = basis[0,0]+a*basis[1,0]+b*basis[2,0]
            dy = basis[0,1]+a*basis[1,1]+b*basis[2,1]
            dz = basis[0,2]+a*basis[1,2]+b*basis[2,2]
            tr = 1.
            for k in range(15):
                y = -7.75 + k*.88
                depth = (y-origin[1])/dy
                x, z = origin[0]+depth*dx, origin[2]+depth*dz
                drift = age*(.58 if k == 0 else .13 if k < 3 else .025)
                twist = field(x*.65+k*7-drift, z*.74+k*31, 4)
                u = x+.48*twist-drift
                v = z-.26*x+.28*twist
                fog = field(u*1.4+11*k, v*2.7-k*13, 6)
                dense = smooth(-.15, .72, fog+.32*twist)
                dust = smooth(.11, .67, fog+.46*twist)
                if k == 3:
                    out[i,j,4] = tr
                if dense < .001:
                    continue
                # Folded density sheets have a bright lip and a dark seam.
                lip = math.exp(-32*(fog-.26)**2)
                d = (x-centre[0])**2+(y-centre[1])**2+(z-centre[2])**2
                clear = smooth(.05, .49, abs(a)+abs(b))
                if k == 0:
                    tr *= 1-.94*dust*clear
                    continue
                strength = tr*dense*(.08+.92*lip)
                if k < 3:
                    strength *= smooth(.31, -.1, age)
                cold = .0025+.002*twist
                if source[3] > 0:
                    cold += source[3]*.019/(.16+(x-source[0])**2+(y-source[1])**2+(z-source[2])**2)
                r, g, blue = .49*cold, .71*cold, cold*1.4
                for l in range(len(glows)):
                    knot = glows[l]
                    if knot[4] <= 0:
                        continue
                    rr = ((x-knot[0])**2 + (y-knot[1])**2 + (z-knot[2])**2)/knot[3]**2
                    if rr < 3:
                        level = knot[4]*math.exp(-2.25*rr)*(5.2 if l == 2 else 2.75)
                        rim = level*smooth(.28, .87, rr+.16*twist)
                        r += (level-rim)*knot[5]+rim*knot[8]
                        g += (level-rim)*knot[6]+rim*knot[9]
                        blue += (level-rim)*knot[7]+rim*knot[10]
                if flare > 0:
                    lit = flare*3.6/(.12+d**1.35)
                    far = d/(d+1.6)                     # white at the star, the copper blue of the heart further out
                    r += lit*(1-.62*far)
                    g += lit*(1-.24*far)
                    blue += lit*(1+.42*far)
                if age > 0:
                    radius = math.sqrt(d)
                    shock = radius*(1+.28*twist+.13*fog)/(front+.01)
                    for l in range(3):
                        line = (shock-(.35+.32*l))/.096
                        if abs(line) < 3:
                            light = .72*math.exp(-line*line)*smooth(.075, .56, fog)*smooth(.035, .49, abs(twist))
                            r += salts[l,0]*light
                            g += salts[l,1]*light
                            blue += salts[l,2]*light
                    heart = .066/(.06+d*d)
                    r += heart
                    g += heart*.79
                    blue += heart*.58
                out[i,j,0] += strength*r
                out[i,j,1] += strength*g
                out[i,j,2] += strength*blue
                tr *= 1-(.94*clear if k < 3 else .78)*dust
            out[i,j,3] = tr
    return out
