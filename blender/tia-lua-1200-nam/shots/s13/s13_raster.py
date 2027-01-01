"""Reproject the actual triangles instead of splatting depth samples across the crane move."""
import numba as nb
import numpy as np


@nb.njit(cache=True)
def draw(hdr, depth, v, tri, material, colours, p, lamp, energy, sky):
    h,w = depth.shape
    for k in range(len(tri)):
        i,j,l = tri[k]
        ax,ay,az = p[i]
        bx,by,bz = p[j]
        cx,cy,cz = p[l]
        if min(az,bz,cz)<.01 or max(ax,bx,cx)<0 or max(ay,by,cy)<0 or min(ax,bx,cx)>=w or min(ay,by,cy)>=h:
            continue
        det = (bx-ax)*(cy-ay)-(cx-ax)*(by-ay)
        if abs(det)<1e-6:
            continue
        ux,uy,uz = v[j,0]-v[i,0],v[j,1]-v[i,1],v[j,2]-v[i,2]
        vx,vy,vz = v[l,0]-v[i,0],v[l,1]-v[i,1],v[l,2]-v[i,2]
        nx,ny,nz = uy*vz-vy*uz,uz*vx-vz*ux,ux*vy-vx*uy
        norm = (1 if det<0 else -1)/max(1e-12,np.sqrt(nx*nx+ny*ny+nz*nz))
        nx,ny,nz = nx*norm,ny*norm,nz*norm
        dx,dy,dz = lamp[0]-v[i,0],lamp[1]-v[i,1],lamp[2]-v[i,2]
        r = max(.08,dx*dx+dy*dy+dz*dz)
        direct = max(0,nx*dx+ny*dy+nz*dz)/r**1.5
        m = material[k]
        # Cut the work lamp off the faces beneath the helmets.
        if m == 3 and v[i,2]>1.4:
            direct = 0.
        rim = max(0,ny+.2*nz)**4
        for y in range(max(0,int(min(ay,by,cy))),min(h,int(max(ay,by,cy))+1)):
            for x in range(max(0,int(min(ax,bx,cx))),min(w,int(max(ax,bx,cx))+1)):
                b = ((x+.5-ax)*(cy-ay)-(y+.5-ay)*(cx-ax))/det
                c = ((y+.5-ay)*(bx-ax)-(x+.5-ax)*(by-ay))/det
                if min(b,c,1-b-c)<-1e-7:
                    continue
                z = 1/((1-b-c)/az+b/bz+c/cz)
                if z>=depth[y,x]:
                    continue
                depth[y,x] = z
                for q in range(3):
                    hdr[y,x,q] = colours[m,q]*(direct*energy[q]/np.pi+sky[q]*(.63+.52*nz)+rim*(.52,.19,.085)[q])


def mesh(hdr,z,cam,verts,tri,mat,colours,lamp,sky):
    p = np.column_stack(cam.project(verts,z.shape[::-1]))
    draw(hdr,z,verts,tri,mat,colours,p,lamp.pos,lamp.rgb,sky)


def arrays(g):
    v,t,q,mt,mq,_ = g.arrays()
    return v,np.vstack([t,q[:,[0,1,2]],q[:,[0,2,3]]]).astype('i'),np.r_[mt,mq,mq].astype('i')
