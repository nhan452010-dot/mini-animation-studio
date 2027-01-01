"""Local fluid elements, depth-cut by the eaves and walls."""
from functools import lru_cache
import os
import sys

import numpy as np

from film import HERE
from kits.world.api import WORK


@lru_cache(maxsize=3)
def element(name):
    os.environ.setdefault("REALISTIC_WORK", str(WORK / "realkit"))
    path = str(HERE.parents[1] / "styles" / "realistic" / "blender")
    if path not in sys.path:
        sys.path.insert(0,path)
    from realkit import effects
    return effects.element(name)


def blaze(cam, view, s, t):
    window = element("window-fire")
    from realkit.volumes import Stage
    stage = Stage()
    a = t-s["t0"]
    b = t-s["pyro"][1]["t"]
    for i, (x,z,k) in enumerate([(-1.94,1.25,.92),(1.94,1.25,.84),(0,.48,1.24)]):
        m = np.diag([k,.76,k,1])
        m[:3,3] = [x,-1.86,z]
        stage.add(window, 30*a+32*i, m, dens=.55, emis=.78, fade=min(1,.12+2*a))
    if b>0:
        m = np.diag([-.78,.79,.97,1])
        m[:3,3] = [-.08,0,1.24]
        stage.add(element("roof-fire"), 30*b+14, m, dens=.7, emis=.92, fade=min(1,b*4))
    if b>.46:
        m = np.diag([-.087,.083,.078,1])
        m[0,2] = -.033
        m[:3,3] = [-.5,1,4.1]
        stage.add(element("smoke-column"), 30*b+25,m,dens=4.5,fade=min(1,(b-.46)*1.35))
    h,w = view.z.shape
    optics = (cam.pos,[cam.right,cam.up,cam.forward],cam.focal(h),w/2,h/2)
    key = s["look"]["key"]
    fg = stage.render(optics,w,h,scale=.8,sun_dir=key["dir"],sun_rgb=key["rgb"],sky_rgb=s["look"]["ambient"],zmax=view.z)
    view.hdr = view.hdr*(1-fg[:,:,3:])+fg[:,:,:3]
    view.sky = view.sky*(1-fg[:,:,3])


def mountains(cam, view, s, t):
    """Cloud streaks and successive granite ridges in angular coordinates."""
    import cv2
    from kits.world.sky import directions
    h,w = view.z.shape
    d = directions(cam,(w,h))
    x = np.arctan2(d[:,:,0],d[:,:,1]).astype(np.float32)
    y = np.arcsin(d[:,:,2]).astype(np.float32)
    rng = np.random.default_rng(303)
    noise = rng.standard_normal((384,640),dtype=np.float32)
    vapour = np.zeros_like(x)
    for k in [1,2,4,8,16,32]:
        vapour += cv2.remap(noise,(x-.006*(t-s["t0"]))*(k*6), (y-.12*x)*k*28,cv2.INTER_CUBIC,borderMode=cv2.BORDER_WRAP)/k**.66
    cloud = np.clip(.29+vapour*.23,0,.83)*view.sky
    view.hdr += cloud[:,:,None]*np.array([.009,.014,.027],np.float32)
    view.sky -= cloud
    for layer in range(3):
        ridge = .265-.078*layer+.079*np.sin(8*x+layer*5)+.031*np.cos(21*x-layer)
        for octave in range(6):
            ridge += .018*np.sin(46*2**octave*x+rng.uniform(0,6.28))/1.7**octave
        mask = y < ridge
        rgb = np.array([.007,.012,.022],np.float32)*.46**layer
        view.hdr[mask] = (view.hdr[mask] + view.sky[mask,None]*rgb)
        view.sky[mask] = 0
