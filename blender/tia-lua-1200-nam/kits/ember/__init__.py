"""Fine clinker, loose ash and convection around the shared coal."""
import cv2
import numba as nb
import numpy as np

from . import api


@nb.njit(cache=True)
def _clinker(rgb, depths, eye, axes, focal, radius, cx, cy, span, t):
    # Sample pores in the rotating material frame, even as the camera backs away.
    angle = 4*np.pi*t/api.LOOP
    c, s = np.cos(angle), np.sin(angle)
    h, w = depths.shape
    for j in range(max(0, int(cy-span)), min(h, int(cy+span+1))):
        for i in range(max(0, int(cx-span)), min(w, int(cx+span+1))):
            d = depths[j, i] / radius
            if not np.isfinite(d):
                continue
            u, v = (i+.5-w/2)/focal, (h/2-j-.5)/focal
            p = eye + d*(axes[0]*u + axes[1]*v + axes[2])
            if abs(p @ p - 1) > .18:
                continue
            x, y, z = c*p[0]+s*p[1], c*p[1]-s*p[0], p[2]
            field = api._fbm(5*x, 5*y, 5*z, 81, 5)
            grit = api._fbm(85*x, 85*y, 85*z, 92, 3)
            soot = api._fbm(27*x, 36*y, 46*z, 3, 4)
            flicker = np.sin(2*np.pi*t + 9*field)
            heat = np.exp(5*(field-.47)+5*(grit-.5)+4*(soot-.5)+.36*flicker)
            ash = .18 * max(0., grit-.32)**2 * (1.35-soot)
            rgb[j,i,0] = rgb[j,i,0]*heat*1.8 + ash
            rgb[j,i,1] = rgb[j,i,1]*heat*(.49+.25*min(6.,heat)) + ash*.28
            rgb[j,i,2] = rgb[j,i,2]*heat*(.5+.46*min(6.,heat)) + ash*.12


def draw(hdr, z, cam, at, r, t, kelvin=1900., tint=(1., 1., 1.), power=1., light=(0., 0., 0.), sun=(0., 0., 1.)):
    t %= api.LOOP
    api.draw(hdr, z, cam, at, r, t, kelvin, tint, power, light, sun)
    h, w = z.shape
    cx, cy, d = cam.project(at, (w, h))
    if d <= 1.1*r or kelvin >= 3000 or power <= 0:
        return
    f = cam.focal(h)
    span = r*f/d
    axes = np.stack((cam.right, cam.up, cam.forward))
    _clinker(hdr, z, (cam.pos-at)/r, axes, f, r, cx, cy, span*1.14, t)
    if span < 12:
        return

    # The air carries a few tumbling, still incandescent fragments off the limb.
    rng = np.random.default_rng(432)
    for phase, a, spin, speed, size in rng.random((96, 5)):
        age = (t + phase*4) % 4
        if age >= 1:
            continue
        theta = a*2*np.pi
        x = cx + span*((1+age*speed)*np.cos(theta)+.15*age*np.sin(7*age+theta))
        y = cy - span*(np.sin(theta)+age*(.25+1.4*spin))
        b = 11*age+spin*15
        q = span*(.004+.026*size**4)
        corners = np.array([[-1,0], [-.5,-.52], [.6,-.25], [1,.3], [-.2,.15]])
        poly = [x,y]+q*corners @ [[np.cos(b),np.sin(b)],[-np.sin(b),np.cos(b)]]
        col = np.array(tint)*[1,.17+.24*(1-age),.03]*min(1., (span-12)/25)*power*(1-age)**3*(.3+36*speed**6)
        if 0 <= x < w and 0 <= y < h and z[int(y),int(x)] > d:
            cv2.fillConvexPoly(hdr, np.int32(poly*16), tuple(col), shift=4)
            cv2.fillConvexPoly(z, np.int32(poly*16), float(d-r*(.45+spin)), shift=4)
