"""S05. Retreat over the fuse and dive through the last ring of paper."""
import numpy as np

from film import Camera,Light,camera_at,shot,spark_at
from kits import world
from kits.pyro import api as pyro
from shots.s05 import s05_lane

S = shot("S05")
CUE = S["pyro"][0]


def prepare(size,quality):
    s05_lane.traced(camera_at(S,S["t0"]),size,[])


def frame(t,size,quality):
    cam = camera_at(S,t)
    def lens(dt):
        c = camera_at(S,np.clip(t+dt,S["t0"],S["t1"]),jolt=t)
        return Camera(c.pos,c.right,c.up,c.forward,cam.vfov)

    head = spark_at(S,t)
    lights = [Light(head["pos"],np.array([3.,1.17,.31]),.26)]
    view = s05_lane.traced(cam,size,lights)
    fire = pyro.segments([CUE],t)
    fire.one = np.ones(len(fire.r),np.uint8)
    fire.rgb *= .052
    return world.finish(S,t,cam,view,fire,lights,move=(lens(-1/120),lens(1/120)))
