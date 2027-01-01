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


@nb.njit(cache=True,parallel=True)
def earth(hdr,depth,origin,forward,right,up,f,noise,crew,lamp):
    h,w = depth.shape
    for j in nb.prange(h):
        for i in range(w):
            u,v = (i+.5-w/2)/f,(h/2-j-.5)/f
            dz = forward[2]+u*right[2]+v*up[2]
            if dz >= -.005:
                continue
            d = -origin[2]/dz
            x = origin[0]+d*(forward[0]+right[0]*u+up[0]*v)
            y = origin[1]+d*(forward[1]+right[1]*u+up[1]*v)
            r = np.sqrt(x*x+y*y)
            if r<.85:
                continue
            depth[j,i] = d
            soil = .46*noise[int(y*175)%1024,int(x*175)%1024]+.54*noise[int(y*290+x*37)%1024,int(x*290-y*37)%1024]
            shadow = .08+.92*min(1.,max(0.,(r-1.21)*3.3))
            for k in range(len(crew)):
                distance = (x-crew[k,0])**2+(y-crew[k,1])**2
                shadow *= 1-.92*np.exp(-13*distance)
            warm = (2.5/((x-lamp[0])**2+(y-lamp[1])**2+lamp[2]**2))**1.5
            fog = 1-np.exp(-max(0.,r-10)*.045)
            for c in range(3):
                lit = (.009,.012,.018)[c]+warm*(.21,.095,.039)[c]
                hdr[j,i,c] = shadow*soil*lit*(1-fog)+fog*(.024,.022,.033)[c]


@nb.njit(cache=True)
def fibres(hdr,depth,origin,forward,right,up,f,noise,centre,lamp,angle):
    """Use world space texels so the coarse kraft fibres follow the lift."""
    h,w = depth.shape
    for j in range(h):
        for i in range(w):
            d = depth[j,i]
            if not np.isfinite(d):
                continue
            u,v = (i+.5-w/2)/f,(h/2-j-.5)/f
            x = origin[0]+d*(forward[0]+u*right[0]+v*up[0])
            y = origin[1]+d*(forward[1]+u*right[1]+v*up[1])
            z = origin[2]+d*(forward[2]+u*right[2]+v*up[2])
            r2 = x*x+y*y
            if r2<.38:
                # Lip blocks the work lamp when the shell sinks into the bore.
                if z<.33:
                    for c in range(3):
                        hdr[j,i,c] *= .042+.958*np.exp((z-.33)*8)
                z -= centre[2]
                r = np.sqrt(r2+z*z)
                if not .591<r<.614:
                    continue
                a = np.arctan2(y,x)-angle
                tex = noise[int(810*z)%1024,int(715*a)%1024]
                dust = noise[int(1500*z)%1024,int(1200*a)%1024]
                # Small islands of glossy rice paste catch the lamp.
                lx,ly,lz = lamp[0]-x,lamp[1]-y,lamp[2]-centre[2]-z
                length = np.sqrt(lx*lx+ly*ly+lz*lz)
                vl = np.sqrt(1+u*u+v*v)
                hx = lx/length-(forward[0]+u*right[0]+v*up[0])/vl
                hy = ly/length-(forward[1]+u*right[1]+v*up[1])/vl
                hz = lz/length-(forward[2]+u*right[2]+v*up[2])/vl
                half = (x*hx+y*hy+z*hz)/(r*np.sqrt(hx*hx+hy*hy+hz*hz))
                gleam = .18*max(0.,half)**25*max(0.,tex-.83)*dust
                for c in range(3):
                    hdr[j,i,c] = hdr[j,i,c]*(.54+.26*tex+.20*dust)+gleam*(1.,.61,.32)[c]
            elif r2<2.1 and .03<z<.345:
                # Scuffed annulus and burlap, with a thin highlight at the bore.
                radius = np.sqrt(r2)
                surface = noise[int(691*x+213*z)%1024,int(691*y-146*z)%1024]
                for c in range(3):
                    hdr[j,i,c] *= (.36+.64*surface)
                    if .63<radius<.643 and .28<z<.31:
                        hdr[j,i,c] += (.11,.108,.12)[c]*surface
