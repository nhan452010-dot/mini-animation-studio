"""Katakai, lip z=0. Bore radius .63 m, outside .86, grade -.30. Sixteen bolts
on .71 m, ten bags on 1.13 m. Fuse centreline .80 m, shell radius .60 m."""
from functools import lru_cache

import cv2
import numpy as np

from shots.s15.s15_pit import build
from film import Camera, Frame, Light, Segments, camera_at, shot, spark_at
from kits import world
from kits.look.api import sparks
from kits.pyro import api as pyro
from kits.pyro.palette import black_body
from kits.pyro import grains
from shots.s15.s15_launch import pulp, rise

S = shot("S15")
FUSE, BLAST = S["pyro"]
R = np.linalg.norm(S["spark"][0]["pos"][:2])
GOLD = black_body(2450)


@lru_cache(1)
def plates(size, quality):
    lights = [Light(np.array([R*np.cos(a), R*np.sin(a), .16]), np.ones(3), .16) for a in np.arange(12)*np.pi/6]
    lights += [Light(np.array([0.,0.,z]), np.ones(3), .45) for z in (-.5, 1.1)]
    return world.plates("mouth", build, camera_at(S, S["t0"]), size, lights, heart=(0,0,0), shine=True, spp={"look":24,"draft":48,"final":128}[quality])


def prepare(size, quality):
    plates(size, quality)


def point(t):
    p = spark_at(S, t)["pos"]
    if t <= S["spark"][-3]["t"]:
        p[:2] *= R / np.linalg.norm(p[:2])
    return p


def charge(cam, age):
    # Shed hot cinders from the fastest fragments, before they pass the lens.
    rng = np.random.default_rng(BLAST["seed"])
    n = BLAST["count"]//10
    v = rng.normal(size=(n,3))
    v[:,2] = rng.uniform(.5,3,n)
    v *= BLAST["speed"]*rng.uniform(.45,1,(n,1))/np.linalg.norm(v,axis=1)[:,None]
    dust = grains.shed(np.array(BLAST["pos"]), v, BLAST["drag"], np.zeros_like(v), np.full(n,5.), .45,
                       np.full(n,BLAST["life"]), np.full(n,.005), GOLD, GOLD, np.ones(n), age, .14, 1/60, cam.pos,
                       BLAST["seed"], near=24, most=320, scatter=.48, grain=.0011, metal=.33)
    heads = pyro.segments([BLAST],BLAST["t"]+age)
    # The kit includes a sphere of flash illumination. It belongs in the
    # gas, never in the stream of flying fragments.
    m = heads.r<BLAST["radius"]*.5
    a,b = heads.a[m],heads.b[m]
    fraction = rng.uniform(.12,.74,(len(a),1))
    tips = Segments(a,a+(b-a)*fraction,heads.rgb[m]*.037,heads.r[m]*.029)
    return Segments.join([dust,tips])


def burn(t, pos):
    # A fresh white core surrounded by the half-burned fibres of the cord.
    rng = np.random.default_rng(FUSE["seed"])
    u = rng.uniform(0,.12,280)**2/.12
    birth = np.maximum(S["t0"], t-u)
    trail = np.array([point(b) for b in birth])
    kick = rng.normal(size=trail.shape)*[.35,.35,.5]
    kick[:,2] = abs(kick[:,2])
    trail += kick*(u[:,None]+.008)
    e = rng.uniform(.00005,.002,len(u))*np.exp(-u*46)
    embers = Segments(trail,trail-kick*np.minimum(u[:,None],1/100),e[:,None]*black_body(1500+2200*np.exp(-45*u)),.0015*np.ones(len(e)))
    coal = Segments(pos[None],pos[None],np.array([[.0038,.0027,.00145]]),np.array([.004]))
    return Segments.join([embers, coal, pyro.segments([FUSE],t)])


def frame(t, size, quality):
    w,h = size
    age = t - BLAST["t"]
    cam = camera_at(S, t)
    # A jolt through the vertical crosses the camera's world-up pole.
    # Transport the image axes across it to keep roll continuous.
    if abs(cam.right[1])>.9:
        sign = np.sign(cam.right[1])
        cam = Camera(cam.pos,-sign*cam.up,sign*cam.right,cam.forward,cam.vfov)
    end = S["spark"][-1]["t"]
    if any(a <= t < b for a,b in S["black"]):
        return Frame(np.zeros((h,w,3),np.float32),np.full((h,w),cam.pos[2],np.float32))
    p = plates(size, quality)
    if age < 0:
        x = point(t)
        dying = np.clip((end-t)/(end-FUSE["t1"]),0,1)
        lights = [Light(x+[0,0,.13], GOLD*.48*dying,.16)]
        fire = burn(t,x)
        fire.rgb *= dying**3
    else:
        lights = [Light(l.pos,GOLD*k*np.exp(-9*age),l.size) for l,k in zip(p.lamps[-2:],(16.,3.2))]
        fire = charge(cam,age)
        fire.r = np.minimum(fire.r,.0016)
        fire.rgb *= .35
    view = world.relit(p, lights, p.cam, S["look"])
    # Reproject the plane of the steel. The tiny dolly changes the scale.
    corners = np.array([[-1,-1,0],[1,-1,0],[1,1,0],[-1,1,0]])
    proj = lambda c: np.array(c.project(corners,size)[:2],np.float32).T.copy()
    m = cv2.getPerspectiveTransform(proj(p.cam),proj(cam))
    hdr = cv2.warpPerspective(view.hdr,m,size,borderMode=cv2.BORDER_REPLICATE)
    z = cv2.warpPerspective(np.minimum(view.z,9),m,size,borderMode=cv2.BORDER_REPLICATE) + np.float32(cam.pos[2]-p.cam.pos[2])
    y,xp = np.ogrid[:h,:w]
    if age < 0:
        # The light travels with the match, including between the twelve fixed samples.
        sx,sy,_ = cam.project(x,size)
        d = ((xp-sx)**2+(y-sy)**2)*(cam.pos[2]/cam.focal(h))**2
        hdr *= (.85+3.4*np.exp(-d/.009))[...,None]
        hdr[z>cam.pos[2]+.38] *= .12
        if t>S["spark"][-3]["t"]:
            radius = .14*dying
            hdr += np.exp(-d/(radius**2+1e-6))[...,None]*GOLD*.42*dying
        hdr *= min(1.,(end-t)*15)
    else:
        sx,sy,_ = cam.project([0,0,0],size)
        u,v = (xp-sx)/h,(y-sy)/h
        r = np.hypot(u,v)
        # The bore stays a hole behind the fire, not a lit plate.
        hdr[(z>cam.pos[2]+.02)&(r*cam.pos[2]/cam.focal(1)<.66)] *= np.float32([.30,.13,.05])
        eddy = cv2.remap(smoke(),np.broadcast_to(210+u*410/(age+.37),r.shape).astype('f'),
                         np.broadcast_to(170+v*410/(age+.37)-age*160,r.shape).astype('f'),cv2.INTER_LINEAR,borderMode=cv2.BORDER_WRAP)
        # A jet out of the bore: white at the root, torn tongues outside, thin enough to see steel and sacks through it.
        bearing = np.arctan2(v,u)
        tongue = np.clip(.5+.30*np.sin(bearing*7+1.3)+.24*np.sin(bearing*17-age*21)+.20*np.sin(bearing*31+3),0,1)
        torn = np.maximum(0.,eddy*1.5-.72)**2.2
        edge = .17+1.55*age*(.45+.55*tongue)
        gas = np.exp(-age*16)*np.exp(-(r/(.16+.5*age))**2)*(.35+1.5*torn)
        gas += .30*np.exp(-age*8)*np.exp(-np.maximum(0.,r-edge)/.035)*torn*(.25+.75*tongue)
        heat = np.clip(gas*1.7,0,1)[...,None]
        hdr += gas[...,None]*(np.array([26.,8.2,1.7])*(1-heat)+np.array([30.,19.,10.])*heat)
        if age >= 1/6-1e-6 and t < S["black"][1][0]:
            rise(hdr,z,cam.forward,cam.right,cam.up,cam.focal(h),cam.pos[2],age-1/6,pulp())
    # A needle tapers to zero at both ends. The stationary coal would
    # disappear if the renderer applied that envelope to a point.
    fire.one = np.where(np.any(fire.a!=fire.b,axis=1),2,0).astype(np.uint8)
    keep = cam.view(fire.a)[:,2] > .4
    sparks(hdr,z,cam,Segments(*(v[keep] for v in (fire.a,fire.b,fire.rgb,fire.r,fire.one))))
    if t>=S["black"][1][1]:
        hdr += np.float32(8.)
    return Frame(hdr,z)


@lru_cache(1)
def smoke():
    rng = np.random.default_rng(BLAST["seed"])
    a = np.ones((512,512),'f')
    for n in (5,11,21,43,95,192):
        # Interpolate across the tile boundary too. Resizing each octave
        # with clamped edges cut a visible rectangle into the flash.
        field = rng.normal(0,.27/n**.16,(n,n)).astype('f')
        uv = np.arange(len(a),dtype='f')*n/len(a)
        a += cv2.remap(field,*np.meshgrid(uv,uv),cv2.INTER_CUBIC,borderMode=cv2.BORDER_WRAP)
    return np.maximum(.03,a)
