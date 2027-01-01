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


def shade(cam, hdr, depth, pos, power, flame, t, blur):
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
    collar = (z<.027)|(z>.362)
    outer = np.where(collar,.104,radius)
    visible = (abs(u)<outer)&(z>.006)&(z<.383)&(depth[area]>d-front-.002)
    tex = cv2.remap(fibres(),((lon+np.pi)*240).astype('f'),(z*1930).astype('f'),cv2.INTER_LINEAR,borderMode=cv2.BORDER_WRAP)
    cane = np.exp(-23*np.sin(rib)**2)
    frame = np.exp(-65*np.sin(lon*5+.8)**2)
    paper = (1+tex)*(.98-.23*cane-.18*frame+.04*np.sin(rib*2))
    paper *= (.42+.58*np.maximum(0,np.cos(theta))**.8)
    r2 = (z-flame)**2+u*u*.33
    light = .035+.012/(r2+.009)
    dx = u-.004*np.sin(7*t+z*90)
    flame_shape = np.exp(-(dx/.009)**2-((z-flame)/.022)**2)
    light += 4.5*flame_shape+1.3*np.exp(-(dx/.047)**2-((z-flame)/.063)**2)
    diffuse = np.array([.031,.029,.033])+light[...,None]*power
    colour = paper[...,None]*diffuse
    edge = np.minimum(abs(z-.027),abs(z-.362))
    wood = .003+.22*np.exp(-edge*680)+.045*np.maximum(0,np.cos(theta*3))**16
    colour[collar] = (wood[...,None]*(power+.06))[collar]
    layer = np.dstack([colour*visible[...,None],visible]).astype('f')
    if blur>.35:
        layer = cv2.GaussianBlur(layer,(0,0),blur)
    dst[:] = dst*(1-layer[...,3:])+layer[...,:3]
    depth[area][visible] = (d-front)[visible]


def town(cam, size, t):
    w,h = size
    rng = np.random.default_rng(310)
    y = cam.project([0,400,0],size)[1]
    row = (np.arange(h,dtype=np.float32)-y)/h
    sky = np.exp(-abs(row+.09)*4)[:,None]*np.array([.034,.058,.109],np.float32)
    sky[row>-.01] *= .28
    out = np.broadcast_to(sky[:,None,:],(h,w,3)).copy()
    n = 370
    x = rng.uniform(-15,15,n)
    p = np.c_[x,rng.uniform(14,29,n),rng.uniform(.38,1.45,n)+np.sin(x*1.26)*.24+rng.exponential(.29,n)]
    px,py,_ = cam.project(p,size)
    for i in range(n):
        r = rng.uniform(.0035,.013)*h
        if px[i]<-r or px[i]>w+r:
            continue
        light = rng.choice([[1,.41,.114],[1,.72,.31],[.42,.72,1]],p=[.58,.26,.16])*rng.exponential(.43)
        cx,cy = round(px[i]),round(py[i])
        cv2.circle(out,(cx,cy),round(r),light.tolist(),-1)
        for j in range(6):
            yy = int(y+(y-cy)*(.4+.16*j))
            dx = round(r*np.sin(j*5+i+2*t))
            cv2.line(out,(cx+dx-round(r),yy),(cx+dx+round(r),yy),(.26*light).tolist(),max(1,round(r*.34)))
    return cv2.GaussianBlur(out,(0,0),h*.0025)
