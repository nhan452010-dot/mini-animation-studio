"""Katakai at blue hour. Reproject the crew meshes to preserve fingers and helmet rims."""

from functools import lru_cache

import cv2
import numpy as np

from film import Frame, Light, camera_at, path_at, shot
from kits.pyro.palette import black_body
from kits.world import people
from shots.s13.s13_raster import arrays, mesh, earth
from shots.s13.s13_site import CREW, WORK, site, crane
from shots.s13.s13_kraft import PALETTE, load

S = shot("S13")
SKY = np.array(S["look"]["ambient"])
COLOUR = np.array([(.25,.27,.31),(.066,.056,.043),(.29,.21,.14),(.13,.08,.05),(.053,.066,.081),(.013,.013,.014),(.67,.65,.59),(.57,.31,.145)])
COLOUR = np.vstack([COLOUR,PALETTE])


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
    return models,arrays(site()),arrays(crane())


def prepare(size,quality):
    models()


def dusk(cam,size):
    w,h = size
    horizon = cam.project([0,10000,0],size)[1]
    y = (horizon-np.arange(h,dtype='f'))/cam.focal(h)
    hdr = np.empty((h,w,3),'f')
    hdr[:] = (np.array(S["look"]["zenith"])+np.exp(-abs(y[:,None])*10)*np.array(S["look"]["horizon"])*[1.9,1.4,.85])[:,None]
    rng = np.random.default_rng(13)
    for i in range(3):
        a = np.linspace(-1,1,500)
        ridges = .082-.026*i+.027*np.sin(a*13+i*5)+.009*np.sin(a*49+i)+rng.normal(0,.002,len(a))
        x,z,_ = cam.project(np.c_[a*900,np.full(len(a),900),ridges*900],size)
        cv2.fillPoly(hdr,[np.rint(np.vstack([np.c_[x,z],[w*3,h*3],[-w*3,h*3]])).astype('i')],[(.112,.089,.107),(.053,.048,.072),(.023,.024,.04)][i])
    n = 1500
    p = rng.uniform([-170,70,.8],[95,320,9],(n,3))
    p[:,2] += 2*np.sin(p[:,0]*.18)
    x,z,_ = cam.project(p,size)
    for i in np.where((x>0)&(x<w)&(z>0)&(z<h))[0]:
        col = (rng.uniform(.05,1.)**3*4*black_body(1800+2500*rng.random())).tolist()
        cv2.circle(hdr,(round(x[i]),round(z[i])),int(h*rng.uniform(.0001,.0016)),col,-1)
    return cv2.GaussianBlur(hdr,(0,0),h*.0015)


@lru_cache(1)
def texture():
    rng = np.random.default_rng(113)
    n = np.ones((1024,1024),'f')
    for r in [16,64,256,1024]:
        n += cv2.resize(rng.normal(0,.16,(r,r)).astype('f'),n.shape)
    return np.maximum(.15,n)


def guides(body,t,paint,crew):
    from realkit import geo
    for x,y,yaw,k in CREW:
        v,tri,mat = crew[k]
        if k:
            # Bend the elbows up first. Meet the paper with the palms and
            # withdraw just before the load passes the collar.
            v = v.copy()
            lift = np.clip((t-S["t0"]-.38)*2.6,0,1)*np.clip((body[2]-.75)*3,0,1)
            dz = np.clip(body[2]-1.2,-.22,.66)
            arm = np.clip((v[:,1]-.11)/.3,0,1)*np.clip((v[:,2]-.9)*12,0,1)
            shoulder = np.clip((abs(v[:,0])-.16)*10,0,1)*np.clip((v[:,2]-.96)*9,0,1)*np.clip((1.42-v[:,2])*5,0,1)
            arm = np.maximum(arm,.5*shoulder)
            v[:,2] += arm*lift*dz
            v[:,1] += arm*lift*(.20-.49*max(0,dz-.26))
        paint(v@geo.rot([0,0,1],np.radians(yaw)).T+[x,y,0],tri,mat)


def frame(t,size,quality):
    prepare(size,quality)
    from realkit import geo
    w,h = size
    cam = camera_at(S,t)
    body = path_at(S["body"],t)
    w,h = 2*w,2*h
    hdr = dusk(cam,(w,h))
    z = np.full((h,w),np.inf,'f')
    earth(hdr,z,cam.pos,cam.forward,cam.right,cam.up,cam.focal(h),texture(),np.array(CREW),WORK)
    paint = lambda v,tri,m: mesh(hdr,z,cam,v,tri,m,COLOUR,lamps(t)[0],SKY)
    crew,ground,rig = models()
    paint(*ground)
    paint(*rig)
    guides(body,t,paint,crew)
    v,tri,mat = load()
    yaw = .083*np.sin(2*t)
    paint(v@geo.rot([0,0,1],yaw).T+body,tri,mat)
    x,y,d = cam.project(WORK,(w,h))
    if d>.1:
        r = cam.focal(h)/d
        for q in [-.13,0,.13]:
            cv2.ellipse(hdr,(round(x+q*r),round(y)),(round(.054*r),round(.128*r)),0,0,360,(22.,12.,4.),-1)
    hdr *= np.clip((body[2]+.75)*3,0,1)
    return Frame(cv2.resize(hdr,size,interpolation=cv2.INTER_AREA),z[::2,::2].copy())
