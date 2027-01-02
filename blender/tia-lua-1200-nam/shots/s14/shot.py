"""Lanterns at the water's edge."""
from functools import lru_cache

import numpy as np

from film import Frame, Light, camera_at, shot, path_at
from kits import world
from kits.pyro.palette import black_body
from shots.s14.s14_bank import build
from shots.s14.s14_washi import shade, town
from shots.s14.s14_hand import taper
import cv2

S = shot("S14")
LEFT,RIGHT = [np.array(S["spark"][k]["pos"]) for k in (2,4)]


def lamps(t):
    a = np.clip((t-S["events"][0]["t"])*4,0,1)*(1+.11*np.sin(t*20)+.065*np.sin(t*41))
    b = 1-.65*np.clip((t-S["events"][1]["t"])/(S["t1"]-S["events"][1]["t"]),0,1)
    return [Light(LEFT,.24*a*black_body(2000),.106),Light(RIGHT,.16*b*black_body(1700),.114)]


@lru_cache(1)
def bank(size,quality):
    # The last view tilts too far up to see the grass during the slide.
    # Sample the middle of the low flame hold for the third plate.
    times = [S["t0"],(S["t0"]+S["t1"]-.05)/2,(S["events"][1]["t"]+S["t1"])/2]
    return [world.plates("s14",build,camera_at(S,t),size,lamps(t),heart=(0,0,0),spp={"look":24,"draft":48,"final":128}[quality],shine=True)
            for t in times]


def prepare(size,quality):
    bank(size,quality)


def frame(t,size,quality):
    cam = camera_at(S,t)
    a,b,c = bank(size,quality)
    v = world.slide(a,b,lamps(t),cam,S["look"],plates_c=c)
    # At the exact first camera relit returns the cached depth array by reference.
    depth = v.z.copy()

    w,h = size
    # Separate the bench in parallax so its free seat is visible past the paper.
    y,x = np.ogrid[:h,:w]
    behind = ((v.z>3)&(v.z<9)).astype("f")
    axis = cam.project([.42,5,0],size)[0]
    bench = cv2.warpAffine(behind*(x>axis).astype('f'),np.float32([[1,0,w*.127],[0,1,0]]),size)
    silhouette = cv2.GaussianBlur(bench+behind*(x<=axis),(0,0),h*.006)
    bank_edge = cam.project([0,2.,0],size)[1]/h
    sky = np.clip((bank_edge-y/h)*180,0,1)*(v.z>3)
    mask = cv2.GaussianBlur(sky.astype('f'),(0,0),h*.003)
    bg = town(cam,size,t)
    bg *= 1-.978*np.minimum(silhouette,1)[...,None]
    ground = v.hdr*(v.z<3)[...,None]
    # Ground newly exposed behind individual blades has no depth samples.
    # Borrow diffuse light from the banks of each gap without covering grass.
    holes = (v.z>100)&(y/h>bank_edge)
    if holes.any():
        k = 2*round(h*.022)+1
        weights = cv2.blur((v.z<3).astype('f'),(k,k))
        ground[holes] = cv2.blur(ground,(k,k))[holes]/np.maximum(weights[holes,None],.25)
    ground *= 2.4
    ground = cv2.GaussianBlur(ground,(0,0),h*.001)
    v.hdr[:] = ground+bg*mask[...,None]
    slide = np.clip((t-S["spark"][3]["t"])/(S["spark"][4]["t"]-S["spark"][3]["t"]),0,1)
    light_time = S["spark"][2]["t"]
    if t < light_time+.46:
        tip = path_at(S["spark"][:3],t)+np.array([-.32,-.22,.65])*np.clip((t-light_time)/.46,0,1)**1.4
        taper(v.hdr,cam,tip,black_body(2150))
    for i,(light,blur) in enumerate(zip(lamps(t),[slide,1-slide])):
        flame = light.pos[2]+(.014*np.sin(t*24) if i==0 else -.049*(1-light.rgb[0]/.16)/.65)
        shade(cam,v.hdr,depth,light.pos,light.rgb*6,flame,t,h*.007*blur,calm=i==1)
    return Frame(np.maximum(v.hdr,0),depth)
