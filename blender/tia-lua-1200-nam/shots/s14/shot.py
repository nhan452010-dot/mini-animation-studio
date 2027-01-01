"""Lanterns at the water's edge."""
from functools import lru_cache

import numpy as np

from film import Frame, Light, camera_at, shot
from kits import world
from kits.pyro.palette import black_body
from shots.s14.s14_bank import build
from shots.s14.s14_washi import shade, town
import cv2

S = shot("S14")
LEFT,RIGHT = [np.array(S["spark"][k]["pos"]) for k in (2,4)]


def lamps(t):
    a = np.clip((t-S["events"][0]["t"])*4,0,1)*(1+.11*np.sin(t*20)+.065*np.sin(t*41))
    b = 1-.65*np.clip((t-S["events"][1]["t"])/(S["t1"]-S["events"][1]["t"]),0,1)
    return [Light(LEFT,.24*a*black_body(2000),.106),Light(RIGHT,.16*b*black_body(1700),.114)]


@lru_cache(1)
def bank(size,quality):
    return [world.plates("s14",build,camera_at(S,t),size,lamps(t),heart=(0,0,0),spp={"look":24,"draft":48,"final":128}[quality],shine=True)
            for t in np.linspace(S["t0"],S["t1"]-.05,3)]


def prepare(size,quality):
    bank(size,quality)


def frame(t,size,quality):
    cam = camera_at(S,t)
    a,b,c = bank(size,quality)
    v = world.slide(a,b,lamps(t),cam,S["look"],plates_c=c)

    w,h = size
    mask = cv2.GaussianBlur(v.sky,(0,0),h*.004)
    v.hdr[:] = cv2.GaussianBlur(v.hdr,(0,0),h*.001)+town(cam,size,t)*mask[...,None]
    slide = np.clip((t-S["spark"][3]["t"])/(S["spark"][4]["t"]-S["spark"][3]["t"]),0,1)
    for i,(light,blur) in enumerate(zip(lamps(t),[slide,1-slide])):
        flame = light.pos[2]+(.014*np.sin(t*24) if i==0 else -.049*(1-light.rgb[0]/.16)/.65)
        shade(cam,v.hdr,v.z,light.pos,light.rgb*6,flame,t,h*.006*blur)
    return Frame(v.hdr,v.z)
