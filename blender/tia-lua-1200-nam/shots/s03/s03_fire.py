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
        m = np.diag([-.76,.79,.79,1])
        m[:3,3] = [.08,0,1.51]
        stage.add(element("roof-fire"), 30*b+18, m, dens=1.52, emis=.76, fade=min(1,b*4))
    if b>.46:
        m = np.diag([-.087,.083,.078,1])
        m[0,2] = -.061
        m[:3,3] = [-.75,-.75,4.23]
        stage.add(element("smoke-column"), 30*b+42,m,dens=8,fade=min(1,(b-.46)*1.35))
    h,w = view.z.shape
    optics = (cam.pos,[cam.right,cam.up,cam.forward],cam.focal(h),w/2,h/2)
    key = s["look"]["key"]
    fg = stage.render(optics,w,h,scale=.8,sun_dir=key["dir"],sun_rgb=key["rgb"],sky_rgb=s["look"]["ambient"],zmax=view.z)
    # Fine eddies ride up through the larger features of the simulated flame.
    # Anchor noise to viewing direction so it follows the camera shake.
    import cv2
    from kits.world.sky import directions
    d = directions(cam,(w,h))
    u = (d[:,:,0]*14).astype(np.float32)
    v = ((d[:,:,2]-a*.17)*9).astype(np.float32)
    noise = np.random.default_rng(318).standard_normal((256,256),dtype=np.float32)
    field = np.zeros_like(u)
    for k in (1,2,4,8,16,32):
        field += cv2.remap(noise,k*(u+.36*v),k*v,cv2.INTER_CUBIC,borderMode=cv2.BORDER_WRAP)/k**.53
    heat = np.clip(fg[:,:,1]*.62,.01,1.4)
    pulse = np.exp(.49*field)*heat**.72
    fg[:,:,:3] *= (.21+.79*pulse[:,:,None])*np.array([1,.79,.61],np.float32)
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
