"""Integrate the moving sphere over the open shutter. Rays are in lip space."""
from functools import lru_cache

import cv2
import numba as nb
import numpy as np


LAPS = 72                     # moments of one open shutter: fewer leave rings on the rim at 1080p


@lru_cache(1)
def pulp():
    rng = np.random.default_rng(420)
    texture = np.ones((1024,1024),'f')
    for n in (18,76,300,1024):
        texture += cv2.resize(rng.normal(0,.104,(n,n)).astype('f'),texture.shape)
    return texture


@nb.njit(cache=True, parallel=True)
def rise(hdr, depth, forward, right, up, f, height, age, texture):
    h,w = depth.shape
    for j in nb.prange(h):
        for i in range(w):
            u,v = (i+.5-w/2)/f, (h/2-j-.5)/f
            x = forward[0]+u*right[0]+v*up[0]
            y = forward[1]+u*right[1]+v*up[1]
            z = forward[2]+u*right[2]+v*up[2]
            a = 1+u*u+v*v
            hit, light = 0,0.
            for k in range(LAPS):
                t = age + ((k+.5)/LAPS-.5)/60
                d = height + 1.30 - 16.3*t
                b = d*z
                disc = b*b-a*(d*d-.36)
                if d <= .6:
                    hit += 1
                    continue
                if disc <= 0:
                    continue
                s = (-b-np.sqrt(disc))/a
                if s >= depth[j,i] or s <= 0:
                    continue
                hit += 1
                nx,ny,nz = s*x/.6,s*y/.6,(s*z+d)/.6
                longitude = np.arctan2(ny,nx)+3*t
                # Match the seven laps of kraft on the descending shell.
                # The lifting slings are gone. Keep seams fixed to the paper
                # through all shutter samples, including at the pole.
                lat = np.arcsin(min(1.,max(-1.,nz)))*7/np.pi+3.5
                row = min(6,int(lat))
                count = round(63*np.sin((row+.5)*np.pi/7))
                strip = (longitude/(2*np.pi)*count-.5*(row%2)-.12*np.sin(2*(lat-row)+row))%count
                paper = 1+.215*np.sin(int(strip)*74.3+row*27.8)
                paper *= 1-.22*np.exp(-31*(strip%1))-.15*np.exp(-80*(lat-row))
                # Overlap the cut ends under a final sheet at the crown.
                # Sample the pulp in rotating Cartesian coordinates so its
                # grain remains continuous across the pole.
                c,sn = np.cos(3*t),np.sin(3*t)
                grain = texture[int(512+510*(nx*c-ny*sn)),int(512+510*(nx*sn+ny*c))]
                cover = min(1.,max(0.,(nz-.925+.008*grain)*18))
                paper = (paper*(1-cover)+cover)*grain
                if abs(nz-.362)<.011:
                    paper *= .48
                grazing = max(.0,1-np.sqrt(disc)/.6)
                light += paper*(.05+.23*max(0.,nx-ny)+4*grazing**3)*np.exp(-10*max(t-.14,0))
            if hit:
                for c in range(3):
                    hdr[j,i,c] = hdr[j,i,c]*(1-hit/LAPS)+light/LAPS*(1.,.32,.066)[c]
                depth[j,i] = min(depth[j,i],max(.01,height+.7-16.3*age))
