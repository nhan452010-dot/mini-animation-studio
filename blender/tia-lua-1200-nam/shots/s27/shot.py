"""Back from the stars to a single wire, suspended from above."""
import numpy as np

from film import Frame, Light, camera_at, lens_at, shot, spark_at
from kits import ember
from kits.look import api as look
from s27_fire import smoke, spray
from s27_people import GRIP
from s27_plates import courtyard, prepare as prepare

S = shot("s27")


def wire(hdr, z, cam, k, live):
    h, w = z.shape
    a, b = np.array(cam.project(k["pos"], (w, h))), np.array(cam.project(GRIP, (w, h)))
    y = np.arange(max(int(b[1]), 0), min(h, int(a[1])+1))
    u = (a[1]-y-.5)/(a[1]-b[1])
    x = a[0]+u*(b[0]-a[0])
    depth = 1/((1-u)/a[2]+u/b[2])
    radius = cam.focal(h)*(.00054+.0006*np.exp(-6*u))/depth
    j = np.arange(-int(radius.max())-2, int(radius.max())+3)
    cols = x.astype(int)[:, None]+j
    dx = cols+.5-x[:, None]
    alpha = np.clip(radius[:, None]+.5-abs(dx), 0, 1)
    glint = np.exp(-12*(dx/radius[:, None]+.52)**2)
    # An unresolved highlight covers only a fraction of a pixel.
    glint = .19 + (glint-.19)*np.clip(radius[:, None]-1, 0, 1)
    light = (.020 + .18*glint) * (.26+live) + (2+9*live)*np.exp(-u[:, None]*45)
    pixels = y[:, None], cols
    hdr[pixels] = hdr[pixels]*(1-alpha[..., None]) + (alpha*light)[..., None] * [1., .46, .15]
    z[pixels] = np.where(alpha>.45, depth[:, None], z[pixels])


def frame(t, size, quality):
    cam, k = camera_at(S, t), spark_at(S, t)
    w, h = size
    end = S["pyro"][0]["t1"]
    live = np.clip((end-t)/.55, 0, 1)
    fire = Light(k["pos"], np.array([1, .54, .21]) * (.012 + .24 * live * (1+.1*np.sin(t*31))), .022)
    hdr, z = courtyard(cam, size, quality, fire)
    # Keep the far windows subdued while the lens is in the spray.
    hdr *= .126 + .874*np.clip((-cam.pos[1]-.64)/1.29, 0, 1)**1.5
    smoke(hdr, z, cam, fire, t)
    hdr = look.defocus(hdr, z, cam, lens_at(S, t))
    wire(hdr, z, cam, k, live)
    ember.draw(hdr, z, cam, k["pos"], k["r"], t, k["kelvin"], power=k["power"] * (1 + live * 46))
    spray(hdr, z, cam, t, lens_at(S, t))
    return Frame(hdr, z)
