"""Integrate the moving sphere over the open shutter. Rays are in lip space."""
import numba as nb
import numpy as np


@nb.njit(cache=True, parallel=True)
def rise(hdr, depth, forward, right, up, f, height, age):
    h,w = depth.shape
    for j in nb.prange(h):
        for i in range(w):
            u,v = (i+.5-w/2)/f, (h/2-j-.5)/f
            x = forward[0]+u*right[0]+v*up[0]
            y = forward[1]+u*right[1]+v*up[1]
            z = forward[2]+u*right[2]+v*up[2]
            a = 1+u*u+v*v
            hit, light = 0,0.
            for k in range(16):
                t = age + ((k+.5)/16-.5)/60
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
                # through all sixteen shutter samples, including at the pole.
                lat = np.arcsin(min(1.,max(-1.,nz)))*7/np.pi+3.5
                row = min(6,int(lat))
                count = round(63*np.sin((row+.5)*np.pi/7))
                strip = (longitude/(2*np.pi)*count-.5*(row%2)-.12*np.sin(2*(lat-row)+row))%count
                paper = 1+.215*np.sin(int(strip)*74.3+row*27.8)
                paper *= 1-.22*np.exp(-31*(strip%1))-.15*np.exp(-80*(lat-row))
                paper *= 1+.045*np.sin(nx*413+ny*57)*np.cos(ny*269+nz*73)
                if abs(nz-.362)<.011:
                    paper *= .48
                grazing = max(.0,1-np.sqrt(disc)/.6)
                light += paper*(.05+.23*max(0.,nx-ny)+4*grazing**3)*np.exp(-10*max(t-.14,0))
            if hit:
                for c in range(3):
                    hdr[j,i,c] = hdr[j,i,c]*(1-hit/16)+light/16*(1.,.32,.066)[c]
                depth[j,i] = min(depth[j,i],max(.01,height+.7-16.3*age))
