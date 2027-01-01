"""Lapped strips over a paper core. The load hangs from four braided eyes."""
from functools import lru_cache

import numpy as np

from shots.s13.s13_raster import arrays

PALETTE = np.array([(.72,.59,.41),(.12,.063,.027),(.23,.13,.055),(.36,.26,.15),(.49,.37,.235),(.16,.12,.085),
                    *[np.array([.52,.262,.103])*s for s in np.linspace(.72,1.24,13)]])


def cord(g,base,tip,r):
    from realkit import geo
    p = np.linspace(base,tip,360)
    tangent = geo.norm(np.subtract(tip,base))
    a = geo.norm(np.cross(tangent,[1,0,0]))
    b = np.cross(a,tangent)
    theta = np.linspace(0,np.linalg.norm(np.subtract(base,tip))*135,len(p))
    for j in range(3):
        u = theta+2*np.pi*j/3
        q = p+.48*r*(np.cos(u)[:,None]*a+np.sin(u)[:,None]*b)
        g.add(*geo.tube(q,r*.58,n=6),mat=11+j%2)
        for k in range(2):
            phi = 4*u+k*np.pi
            g.add(*geo.tube(q+.59*r*(np.cos(phi)[:,None]*a+np.sin(phi)[:,None]*b),.0008,n=3),mat=12)


def surface(lon,lat,r):
    return np.stack([r*np.cos(lat)*np.cos(lon),r*np.cos(lat)*np.sin(lon),r*np.sin(lat)],-1)


@lru_cache(1)
def load():
    from realkit import geo
    g = geo.Geo()
    rng = np.random.default_rng(420)
    # Stagger the ends. The last few millimetres lift and cast a dark lip.
    v,tri = geo.icosphere(5)[:2]
    g.add(v*.60,tri,mat=10)
    for row in range(7):
        bottom = -np.pi/2+row*np.pi/7
        n = round(63*np.cos(bottom+np.pi/14))
        for j in range(n):
            u,v = np.meshgrid(np.linspace(0,1,7),np.linspace(0,1,22))
            lon = (j+1.06*u+.5*(row%2)+.12*np.sin(2*v+row))*2*np.pi/n
            lat = bottom+(v*1.01+.006*np.sin(lon*4))*np.pi/7
            r = .6003+.0014*u+.0007*v+.0004*rng.random(u.shape)
            r[:,0] -= .001
            r[:,-1] += .0003
            mat = np.full((21,6),rng.integers(14,27))
            mat[:,0] = np.maximum(14,mat[:,0]-3)
            g.add(surface(lon,lat,r),None,geo.grid_quads(22,7,False),mat=mat.ravel())
    # Thin woven belly bands terminate in thicker round slings above the equator.
    for a in np.arange(4)*np.pi/2+.63:
        lon,lat = np.meshgrid(a+np.linspace(-.036,.036,5),np.linspace(-np.pi/2,.795,120))
        g.add(surface(lon,lat,.603),None,geo.grid_quads(120,5,False),mat=11)
        cord(g,surface(a,.795,.604),[0,0,1.55],.013)
    for lat in [-.37,.37]:
        lon,b = np.meshgrid(np.linspace(0,2*np.pi,220),lat+np.linspace(-.012,.012,4))
        g.add(surface(lon,b,.604),None,geo.grid_quads(4,220,False),mat=10)
    g.add(*geo.tube([[0,0,1.51],[0,0,1.57],[0,0,1.77],[0,0,1.82]],[.034,.083,.081,.04],n=16),mat=13)
    g.add(*geo.tube([[0,0,1.82],[0,0,12]],.016))
    for z in np.linspace(1.565,1.61,6):
        g.add(*geo.tube([[0,0,z],[0,0,z+.006]],.087),mat=12)
    # A slip of folded paper with broken ink, following the curve into the bore.
    lon,b = np.meshgrid(-1.47+np.linspace(-.153,.153,13),np.linspace(-.69,.028,64))
    g.add(surface(lon,b,.606+.001*np.sin(lon*37+b*4)),None,geo.grid_quads(64,13,False),mat=8)
    for i in range(50):
        x,y = rng.uniform(-1.518,-1.43),rng.uniform(-.6,-.035)
        points = surface(x+rng.normal(0,.014,3),y+rng.normal(0,.012,3),.6075)
        g.add(*geo.tube(points,.002,n=4),mat=9)
    return arrays(g)
