"""Katakai, lip z=0. Bore radius .63 m, outside .86, grade -.30. Sixteen bolts
on .71 m, ten bags on 1.13 m. Fuse centreline .80 m, shell radius .60 m."""
from functools import lru_cache

import cv2
import numpy as np

from film import Frame, Light, camera_at, shot, spark_at
from kits import world
from kits.look.api import sparks
from kits.pyro import api as pyro
from kits.pyro.palette import black_body

S = shot("S15")
FUSE, BLAST = S["pyro"]
R = np.linalg.norm(S["spark"][0]["pos"][:2])
GOLD = black_body(2450)


def build(scene):
    from realkit import bl, geo
    g = geo.Geo()
    a = np.arange(256) * np.pi / 128
    profile = [(.63, -5), (.63, -.006), (.636, 0), (.855, 0), (.86, -.006), (.86, -.3), (4, -.3)]
    for k, ((r, h), (s, z)) in enumerate(zip(profile, profile[1:])):
        v = np.vstack([np.column_stack((q*np.cos(a), q*np.sin(a), np.full_like(a, w))) for q, w in [(r,h),(s,z)]])
        g.add(v, None, geo.grid_quads(2, len(a)), mat=int(k == 5))
    for i in range(16):
        x, y = .71*np.cos(i*np.pi/8), .71*np.sin(i*np.pi/8)
        g.add(*geo.tube([[x,y,0],[x,y,.04]], [.031,.031], n=6))
    v, tri = geo.icosphere(3)[:2]
    for i in range(10):
        g.add((v*[.21,.34,.135]+[1.13,0,-.17]) @ geo.rot([0,0,1], i*np.pi/5).T, tri, mat=1)
    mats = [bl.material(name, lambda n: n.out(n.principled(Base_Color=(*rgb,1), Metallic=m, Roughness=.47)))
            for name,rgb,m in [('steel',(.25,.28,.32),.67),('sack',(.32,.23,.14),0.)]]
    bl.obj('pit', bl.mesh('pit', g, mats, smooth=False))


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


def frame(t, size, quality):
    w,h = size
    age = t - BLAST["t"]
    cam = camera_at(S, t)
    if S["spark"][-1]["t"] <= t < BLAST["t"]:
        return Frame(np.zeros((h,w,3),np.float32), np.full((h,w),cam.pos[2],np.float32))
    p = plates(size, quality)
    if age < 0:
        x = point(t)
        lights = [Light(x+[0,0,.13], GOLD*.24,.16)]
    else:
        lights = [Light(l.pos,GOLD*20*np.exp(-6*age),l.size) for l in p.lamps[-2:]]
    view = world.relit(p, lights, p.cam, S["look"])
    zoom = p.cam.pos[2]/cam.pos[2]
    m = cv2.getRotationMatrix2D((w/2,h/2), 0, zoom)
    hdr = cv2.warpAffine(view.hdr, m, size)
    z = cv2.warpAffine(view.z, m, size) / zoom
    fire = pyro.segments(S["pyro"], t)
    fire.one = np.full(len(fire.a), 2, np.uint8)
    sparks(hdr,z,cam,fire)
    return Frame(hdr,z)
