"""Slow motion above the mortar. All distances in the combustion model are millimetres."""
import cv2
import numpy as np
from s02_bed import K, MM, S, SCALE, camera, grains, lamps, plates

from film import Frame, Segments, camera_at, lens_at, spark_at
from kits import ember, world
from kits.look import api as look
from kits.pyro import api as pyro
from kits.pyro.palette import black_body


def prepare(size, quality):
    plates(size,quality)


def front(t):
    f = S["front"]
    return 1000*f["radius"]*max(0,(t-f["t"])/f["seconds"])**1.5


def distance(x,y):
    return np.hypot(x,y-K["pos"][1]*1000)+.34*np.sin(4*x+y)*np.cos(3*y)+.13*np.cos(9*x-7*y)


def bed(t,size,quality,radius):
    sources = lamps()
    for i,lamp in enumerate(sources):
        lamp.rgb = black_body(2100 if not i else 2450)*MM**2*(6 if not i else 22*min(1,radius/4))
    a,b = plates(size,quality)
    view = world.slide(a,b,sources,camera(t),S["look"])
    z = view.z/SCALE
    rgb = view.hdr
    # Close rare disocclusions between the two fields of view.
    gaps = ~np.isfinite(z)
    if gaps.any():
        rgb[gaps] = cv2.dilate(rgb,np.ones((5,5),np.uint8))[gaps]
        z[gaps] = cv2.erode(z,np.ones((5,5),np.uint8))[gaps]
    return rgb,z


def burn(rgb,z,cam,R):
    h,w = z.shape
    v,u = np.indices(z.shape,dtype=np.float32)
    f = cam.focal(h)
    x = (u+.5-w/2)/f*z*1000
    y = (cam.pos[1]+z*(cam.forward[1]+cam.up[1]*(h/2-v-.5)/f))*1000
    behind = R-distance(x,y)
    hot = np.exp(-np.maximum(behind,0)/2-np.maximum(-behind,0)*6)
    fire = (np.minimum(1,rgb[:,:,0]*8)**.6+.04)*hot*min(1,R*2)
    rgb *= (.32+.68*np.exp(-np.maximum(behind,0)))[...,None]
    rgb[:,:,0] += fire*13
    rgb[:,:,1] += fire**1.4*6
    rgb[:,:,2] += fire**2*1.4


def jets(t,R):
    points,r,kind = grains()
    rng = np.random.default_rng(178)
    delay = distance(*points[:,:2].T)-rng.uniform(0,.5,len(points))
    active = (delay<R)&(delay>R-1.7)&(kind>0)&(points[:,2]>-.17)
    cues = []
    for i in np.flatnonzero(active):
        p = points[i]+[0,0,r[i]*.65]
        heat = np.sin(np.pi*(R-delay[i])/1.7)
        cues.append(dict(kind="flame", pos=p*.001, width=r[i]*.001, height=(.0008+.003*r[i])*heat,
                         t=S["front"]["t"], t1=S["t1"], whole=True, life=.18, rate=85,
                         power=heat**2*9e-7, colour="blue" if kind[i]==1 else "violet", seed=int(i)+21))
    return pyro.segments(cues,t)


def frame(t,size,quality):
    cam,R = camera_at(S,t),front(t)
    rgb,z = bed(t,size,quality,R)
    burn(rgb,z,cam,R)
    k = spark_at(S,min(t,S["spark"][-1]["t"]))
    remnant = np.exp(-max(0,R-1)*.7)
    ember.draw(rgb,z,cam,k["pos"],k["r"],t,k["kelvin"],k["tint"],k["power"]*remnant)
    lens = (cam.view(K["pos"])[2]+.00038, lens_at(S,t)[1]*.36)
    rgb = look.defocus(rgb,z,cam,lens)
    if R>0:
        seg = Segments.join([jets(t,R),pyro.segments(S["pyro"],t)])
        look.sparks(rgb,z,cam,seg,lens=lens)
    return Frame(rgb.clip(0),z)
