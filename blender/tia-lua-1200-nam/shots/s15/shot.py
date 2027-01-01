"""Katakai, lip z=0. Bore radius .63 m, outside .86, grade -.30. Sixteen bolts
on .71 m, ten bags on 1.13 m. Fuse centreline .80 m, shell radius .60 m."""
from functools import lru_cache

import cv2
import numpy as np

from shots.s15.s15_pit import build
from film import Frame, Light, Segments, camera_at, shot, spark_at
from kits import world
from kits.look.api import sparks
from kits.pyro import api as pyro
from kits.pyro.palette import black_body
from kits.pyro import grains
from shots.s15.s15_launch import rise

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
    v[:,2] = rng.uniform(.05,1,n)
    v *= BLAST["speed"]*rng.uniform(.45,1,(n,1))/np.linalg.norm(v,axis=1)[:,None]
    return grains.shed(np.array(BLAST["pos"]), v, BLAST["drag"], np.zeros_like(v), np.full(n,5.), .45,
                       np.full(n,BLAST["life"]), np.full(n,.005), GOLD, GOLD, np.ones(n), age, .14, 1/60, cam.pos,
                       BLAST["seed"], near=24, most=320, scatter=.48, grain=.0011, metal=.33)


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
    coal = Segments(pos[None],pos[None],np.array([[.18,.128,.064]]),np.array([.011]))
    return Segments.join([embers, coal, pyro.segments([FUSE],t)])


def frame(t, size, quality):
    w,h = size
    age = t - BLAST["t"]
    cam = camera_at(S, t)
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
        lights = [Light(l.pos,GOLD*28*np.exp(-7*age),l.size) for l in p.lamps[-2:]]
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
        hdr *= min(1.,(end-t)*15)
    else:
        gas = np.exp(-age*10)*np.maximum(0.,1-(((xp-w/2)**2+(y-h/2)**2)/(h*.48)**2))**2
        hdr += gas[...,None]*np.array([32.,12.,4.])
        if age >= 1/6-1e-6 and t < S["black"][1][0]:
            rise(hdr,z,cam.forward,cam.right,cam.up,cam.focal(h),cam.pos[2],age-1/6)
    fire.one = np.full(len(fire.a),2,np.uint8)
    keep = cam.view(fire.a)[:,2] > .4
    sparks(hdr,z,cam,Segments(*(v[keep] for v in (fire.a,fire.b,fire.rgb,fire.r,fire.one))))
    return Frame(hdr,z)
