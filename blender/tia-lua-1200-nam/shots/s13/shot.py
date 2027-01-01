"""Katakai at blue hour. Reproject the crew meshes to preserve fingers and helmet rims."""
import sys
from functools import lru_cache

import cv2
import numpy as np

from film import HERE, Frame, Light, camera_at, path_at, shot
from kits.pyro.palette import black_body
from kits.world import people
from shots.s13.s13_raster import arrays, mesh
from shots.s13.s13_site import CREW, WORK, site

S = shot("S13")
SKY = np.array(S["look"]["ambient"])
COLOUR = np.array([(.25,.27,.31),(.066,.056,.043),(.29,.21,.14),(.13,.08,.05),(.053,.066,.081),(.013,.013,.014),(.67,.65,.59),(.57,.31,.145)])


def lamps(t):
    return [Light(WORK,7.5*black_body(2940),.15)]


@lru_cache(1)
def models():
    # Use the same posed geometry as the Cycles set, before instancing.
    models = []
    for m in people.figures(["crew","crew2"]):
        v = np.empty((len(m.vertices),3),'f')
        m.vertices.foreach_get('co',v.ravel())
        t = np.empty((len(m.polygons),3),'i')
        mat = np.empty(len(t),'i')
        m.polygons.foreach_get('vertices',t.ravel())
        m.polygons.foreach_get('material_index',mat)
        models.append((v.astype(float),t,mat+3))
    return models,arrays(site())


def prepare(size,quality):
    if "realkit" not in sys.modules:
        sys.path.insert(0,str(HERE.parents[1]/"styles/realistic/blender"))
    models()


def dusk(cam,size):
    w,h = size
    horizon = cam.project([0,10000,0],size)[1]
    y = (horizon-np.arange(h,dtype='f'))/cam.focal(h)
    hdr = np.empty((h,w,3),'f')
    hdr[:] = (np.array(S["look"]["zenith"])+np.exp(-abs(y[:,None])*6)*np.array(S["look"]["horizon"]))[:,None]
    rng = np.random.default_rng(13)
    for i in range(3):
        a = np.linspace(-1,1,500)
        ridges = .105-.028*i+.035*np.sin(a*13+i*5)+.009*np.sin(a*49+i)+rng.normal(0,.002,len(a))
        x,z,_ = cam.project(np.c_[a*900,np.full(len(a),900),ridges*900],size)
        cv2.fillPoly(hdr,[np.rint(np.vstack([np.c_[x,z],[w*3,h*3],[-w*3,h*3]])).astype('i')],[(.112,.089,.107),(.053,.048,.072),(.023,.024,.04)][i])
    return hdr


def frame(t,size,quality):
    prepare(size,quality)
    from realkit import geo
    w,h = size
    cam = camera_at(S,t)
    body = path_at(S["body"],t)
    hdr = dusk(cam,size)
    z = np.full((h,w),np.inf,'f')
    paint = lambda v,tri,m: mesh(hdr,z,cam,v,tri,m,COLOUR,lamps(t)[0],SKY)
    crew,ground = models()
    paint(*ground)
    for x,y,yaw,k in CREW:
        v,tri,mat = crew[k]
        paint(v@geo.rot([0,0,1],np.radians(yaw)).T+[x,y,0],tri,mat)
    v,tri = geo.icosphere(5)[:2]
    paint(v*.60+body,tri.astype('i'),np.full(len(tri),7,'i'))
    return Frame(hdr,z)
