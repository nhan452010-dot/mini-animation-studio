"""Two views of the same powder, each with three light groups."""
from dataclasses import replace
from functools import lru_cache

import numpy as np
from scipy.spatial.transform import Rotation

from film import Light, camera_at, shot, spark_at
from kits import world

S = shot("S02")
K = spark_at(S, S["t0"])
# Scale the entire optical bench to keep the smallest grains above Cycles' ray offset.
SCALE = 100
MM = SCALE*.001


@lru_cache(1)
def grains():
    rng = np.random.default_rng(834)
    n = 2300
    xy = rng.uniform([-13,-9],[13,14],(n,2))
    r = rng.uniform(.15,.65,n)
    kind = rng.choice(3,n,p=[.7,.13,.17])
    x,y = xy.T
    z = .15*np.sin(x*2+y)*np.cos(3*y)+.23*r-.12
    z += .36*np.sin(2*x)*np.exp(-.6*y*y)
    z -= .48*np.exp(-.7*(x*x+y*y))
    return np.column_stack((xy,z)),r,kind


def build(scene):
    from realkit import bl,geo
    scene.cycles.max_bounces = 1
    rng = np.random.default_rng(374)

    def rock(n):
        dirt = n.noise(n.geo(),115,4,.6)
        shade = n.mix(n.mr(dirt,.28,.68),(.012,.009,.007,1),(.12,.115,.11,1))
        n.out(n.principled(Base_Color=shade, Roughness=.67, Normal=n.bump(dirt,.58,.002)))

    mats = [bl.material("char",rock),
            bl.material("sulphur",lambda n:n.out(n.principled(Base_Color=(.85,.64,.027,1), Roughness=.32))),
            bl.material("nitre",lambda n:n.out(n.principled(Base_Color=(.75,.81,.87,1), Roughness=.18, IOR=1.58)))]
    base = geo.Geo()
    base.add(*geo.box(4,4,.1,center=(0,0,-.092)))
    bl.obj("bed",bl.mesh("bed",base,mats,smooth=False))
    p,r,kind = grains()
    for k,mat in enumerate(mats):
        proto = []
        for j in range(8):
            g = geo.Geo()
            if k==2:
                g.add(*geo.tube([[0,0,-1],[0,0,.72],[0,0,1]],[.23,.23,.06],n=5))
            else:
                v,f = geo.icosphere(1 if k==0 else 0)
                g.add(v*rng.uniform(.68,1.24,(len(v),1)),f)
            proto.append(bl.mesh(mat.name+str(j),g,[mat],smooth=False))
        take = kind==k
        n = take.sum()
        rot = Rotation.random(n,random_state=rng).as_matrix()
        scales = r[take,None]*rng.uniform(.7,1.18,(n,3))*[1,.72,1.52][k]
        bl.instancer(mat.name,proto,p[take]*MM,rng.integers(8,size=n),M=rot*scales[:,None,:]*MM)


def camera(t):
    cam = camera_at(S,t)
    return replace(cam,pos=cam.pos*SCALE)


def lamps():
    return [Light(K["pos"]*SCALE+np.array(offset)*MM,np.ones(3),r*MM)
            for offset,r in [((0,0,.45),.68),((-4,1,.45),1.8),((4,1,.45),1.8)]]


@lru_cache(1)
def plates(size,quality):
    return tuple(world.plates("s02",build,camera(t),size,lamps(),heart=(0,0,0),
                              spp={"look":24,"draft":48,"final":128}[quality],shine=True)
                 for t in (S["t0"],S["t1"]))
