"""Projected handmade paper. The horizontal canes press into the shade.
The moving wick lights the cylinder from inside, grazing the two wood collars."""
from functools import lru_cache

import cv2
import numpy as np


@lru_cache(1)
def fibres():
    rng = np.random.default_rng(1414)
    n = rng.normal(0,.06,(768,1536)).astype(np.float32)
    for scale in [3,9,36,96]:
        m = rng.normal(0,.048,(768//scale,1536//scale)).astype(np.float32)
        n += cv2.resize(m,(1536,768),interpolation=cv2.INTER_CUBIC)
    for _ in range(6800):
        x,y = rng.integers([1536,768])
        cv2.line(n,(x,y),(x+int(rng.normal()*8),y+int(rng.normal()*6)),rng.uniform(-.42,.18),1)
    return n


def shade(cam, hdr, depth, pos, power, flame, t, blur, calm):
    h,w = depth.shape
    px,py,d = cam.project(pos, (w,h))
    scale = cam.focal(h)/d
    area = np.s_[max(0,int(py-.32*scale)):max(0,int(py+.215*scale)),max(0,int(px-.21*scale)):max(0,int(px+.21*scale))]
    dst = hdr[area]
    if not dst.size:
        return
    y,x = np.indices(dst.shape[:2],np.float32)
    u = (x+area[1].start-px+.5)/scale
    z = pos[2]+(py-y-area[0].start-.5)/scale
    # Intersect the near side first. Re-evaluate height at the paper, not at the wick.
    phi = np.arctan2(cam.pos[0]-pos[0],pos[1]-cam.pos[1])
    for _ in range(2):
        end = np.maximum(0,np.abs(z-.195)-.102)/.07
        rib = (z+.0006*np.sin(36*u))*np.pi/.0103
        radius = .135-.038*end**1.68-.0013*np.cos(rib)**8
        front = np.sqrt(np.maximum(0,radius**2-u*u))
        z = pos[2]+(py-y-area[0].start-.5)/scale
        z += (cam.pos[2]-z)*front/d
    theta = np.arcsin(np.clip(u/np.maximum(radius,.03),-1,1))
    lon = phi+theta
    # The collar has its own cylindrical front, independent of the
    # narrowing paper. Project both edges using that same radius.
    lip = np.sqrt(np.maximum(0,.104**2-u*u))
    height = pos[2]+(py-y-area[0].start-.5)/scale
    collar_z = height+(cam.pos[2]-height)*lip/d
    collar = (collar_z<.027)|(collar_z>.362)
    z = np.where(collar,collar_z,z)
    front = np.where(collar,lip,front)
    outer = np.where(collar,.104,radius)
    # Isolated splats at the tips of reprojected grass break into dots.
    # Resolve visibility before compositing the luminous paper.
    clear = (depth[area]>d-front-.002).astype("f")
    clear = cv2.medianBlur(clear,3)
    coverage = cv2.GaussianBlur(clear,(0,0),max(.65,h*.0016))
    visible = (abs(u)<outer)&(z>.006)&(z<.383)
    tex = cv2.remap(fibres(),((lon+np.pi)*240).astype('f'),(z*1930).astype('f'),cv2.INTER_LINEAR,borderMode=cv2.BORDER_WRAP)
    cane = np.exp(-12*np.sin(rib)**2)
    frame = np.exp(-65*np.sin(lon*5+.8)**2)
    paper = (1+tex)*(.98-.38*cane-.30*frame+.04*np.sin(rib*2))
    paper *= (.42+.58*np.maximum(0,np.cos(theta))**.8)
    r2 = (z-flame)**2+u*u*.33
    light = .012+.007/(r2+.007)
    swing = .00065 if calm else .004
    dx = u-swing*np.sin(7*t+z*90)*min(1.,power[0])
    wick = .006+.003*np.tanh((flame-z)*80)
    flame_shape = np.exp(-(dx/wick)**2-((z-flame)/.018)**2)
    light += 92*flame_shape+.88*np.exp(-(dx/.047)**2-((z-flame)/.063)**2)
    diffuse = np.array([.031,.029,.033])+light[...,None]*power
    colour = paper[...,None]*diffuse
    edge = np.minimum(abs(z-.027),abs(z-.362))
    wood = .004+.22*np.exp(-edge*680)+.022*np.maximum(0,np.cos(u*32+1.7))**16
    colour[collar] = (wood[...,None]*(power+.06))[collar]
    alpha = coverage*visible
    layer = np.dstack([colour*alpha[...,None],alpha]).astype('f')
    if blur>.35:
        layer = cv2.GaussianBlur(layer,(0,0),blur)
    dst[:] = dst*(1-layer[...,3:])+layer[...,:3]
    visible &= clear>.5
    depth[area][visible] = (d-front)[visible]


def town(cam, size, t):
    w,h = size
    rng = np.random.default_rng(310)
    y = cam.project([0,400,0],size)[1]
    row = (np.arange(h,dtype=np.float32)-y)/h
    sky = np.exp(-abs(row+.09)*4)[:,None]*np.array([.029,.049,.093],np.float32)
    sky[row>-.01] *= .28
    out = np.broadcast_to(sky[:,None,:],(h,w,3)).copy()
    n = 370
    x = rng.uniform(-15,15,n)
    p = np.c_[x,rng.uniform(14,29,n),rng.uniform(.38,1.45,n)+np.sin(x*1.26)*.24+rng.exponential(.29,n)]
    px,py,_ = cam.project(p,size)
    # Draw every random property before culling. A light leaving the frame
    # must not change the brightness of any of its neighbours.
    radius = rng.uniform(.003,.014,n)*h
    colours = rng.choice([[1,.41,.114],[1,.72,.31],[.42,.72,1]],size=n,p=[.58,.26,.16])
    colours *= .075+rng.exponential(.35,(n,1))
    for i,r in enumerate(radius):
        if px[i]<-r or px[i]>w+r:
            continue
        light = colours[i]
        cx,cy = round(px[i]),round(py[i])
        cv2.circle(out,(cx,cy),round(r),light.tolist(),-1)
        for j in range(6):
            yy = int(y+(y-cy)*(.4+.16*j))
            dx = round(r*np.sin(j*5+i+2*t))
            cv2.line(out,(cx+dx-round(r),yy),(cx+dx+round(r),yy),(.26*light).tolist(),max(1,round(r*.34)))
    # Nearer, very slow lights in the reeds.
    a = np.arange(32)
    phase = a*1.73+t
    pos = np.c_[rng.uniform(-2,2,32)+.04*np.sin(phase),rng.uniform(.7,2.6,32),rng.uniform(.13,.63,32)+.035*np.sin(phase*1.7)]
    xx,yy,_ = cam.project(pos,size)
    for x,y,q in zip(xx,yy,phase):
        bright = (.5+.5*np.sin(3*q))**5
        if bright>.045:
            cv2.circle(out,(round(x),round(y)),round(.004*h),(.95*bright,.61*bright,.14*bright),-1)
    return cv2.GaussianBlur(out,(0,0),h*.0032)
