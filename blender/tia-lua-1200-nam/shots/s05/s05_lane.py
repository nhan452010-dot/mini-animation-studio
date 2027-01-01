"""Trace each bay from the moving lens. The parallel walls and repeated gates
let us walk the ray in lane order without building an acceleration tree."""
import math
import numba as nb
import numpy as np

from kits import world


@nb.njit(cache=True,inline="always")
def hash2(x,y):
    k = (int(x)*374761393+int(y)*668265263)&0xffffffff
    k = ((k^(k>>13))*1274126177)&0xffffffff
    return ((k^(k>>16))&0xffff)/65535


@nb.njit(cache=True)
def noise(x,y):
    i,j = math.floor(x),math.floor(y)
    a,b = x-i,y-j
    a,b = a*a*(3-2*a),b*b*(3-2*b)
    return (1-b)*((1-a)*hash2(i,j)+a*hash2(i+1,j))+b*((1-a)*hash2(i,j+1)+a*hash2(i+1,j+1))-.5


@nb.njit(cache=True)
def stone(x,y):
    # Setts dip into chipped joints. Broad puddles break up on the stone grain.
    warp = noise(x*26,y*26)*.009
    u = (y+warp)/.355
    v = (x+warp)/.69+.5*(math.floor(u)%2)
    i,j = math.floor(u),math.floor(v)
    dye = hash2(i,j)
    a,b = u-i-.5,v-j-.5
    edge = min((.5-abs(a))*.355,(.5-abs(b))*.69)
    joint = min(1.,max(.075,edge*78))
    coarse = noise(4*x,4*y)
    fine = noise(127*x,127*y)
    value = (.028+.048*dye+.023*coarse+.02*fine)*joint
    wet = max(.03,min(.95,.43+1.3*coarse+warp*55+.3*fine))
    nx = .063*noise(x*52,y*52)+.058*fine
    ny = .047*noise(52*x+9,52*y)+.028*warp
    if edge < .016:
        if abs(b)*.69-.345 > abs(a)*.355-.1775:
            nx += b*(1-joint)
        else:
            ny += a*(1-joint)
    return value,nx,ny,wet*joint


@nb.njit(cache=True)
def surface(y,z,side):
    bay = math.floor(y/3)
    u = y-3*bay-1.5
    a = abs(u)
    seed = hash2(bay,side)
    knot = noise(y*4,z*.97)
    p = 46*y+knot*1.25
    grain = noise(p,z*2)+.54*noise(3*p,z*4)
    wood = (.65+.41*grain+.19*knot+.24*seed)*(.52 if y%.157<.006 else 1.)
    if z<.21:
        f = .042+.025*noise(y*32,z*32)
        return f,f*.86,f*.74,0.
    if a<.92 and z<2.53:
        # Paper doors. The wide rails carry a narrow double border.
        if .62<z<2.31 and a>.047 and a<.855:
            rim = min(z-.62,2.31-z,.855-a,a-.047)
            if rim>.038 and abs((a+.022)%.177-.0885)>.011 and abs((z-.12)%.261-.13)>.012:
                if rim>.087 or (.05 < rim < .067):
                    shade = .31+.5*seed+.23*noise(y*2,z*2)+.1*noise(98*y,98*z)
                    light = (.079+.41*math.exp(-((z-1.41)**2+u*u)*2.0))*shade
                    return .2,.1,.036,light
        if .11<z<.57 and a>.12 and a<.77:
            wood*=.61
        if abs(a-.095)<.03 and abs(z-1.2)<.047:
            return .37,.173,.041,0.
    elif z<2.56:
        wood*=.62
    if z>2.58 and z% .115 < .046:
        wood*=.28
    return .156*wood,.046*wood,.017*wood,0.


@nb.njit(cache=True)
def ray(ox,oy,oz,dx,dy,dz,lights):
    side = 1 if dx>0 else -1
    t = (side*2.12-ox)/dx if abs(dx)>1.e-8 else 1000.
    kind = 1
    if dz<0 and -oz/dz<t:
        t,kind = -oz/dz,0
    if dz>0 and (4.33-oz)/dz<t:
        t,kind = (4.33-oz)/dz,2
    if dy>0 and (21.-oy)/dy<t:
        t,kind = (21.-oy)/dy,2
    # Deep reveals at the doors, eaves and granite footings.
    if abs(dx)>1e-6:
        for i in range(4):
            d = (side*(1.79+.087*i)-ox)/dx
            if not 0<d<t:
                continue
            y,z = oy+dy*d,oz+dz*d
            u = abs(y%3-1.5)
            if (i==0 and (z<.105 or u>1.37 or z>3.14)) or (i==1 and (z<.17 or 2.73<z<2.94 or u>1.32)) or (i==2 and u>.94) or (i==3 and (u>.872 or z>2.37)):
                t,kind = d,3
    # Each cross lane plane holds a beam, a sagging split cloth and two ribbed lanterns.
    if abs(dy)>1e-7:
        step = 1 if dy>0 else -1
        first = math.floor((oy-.07)/3)
        for i in range(13):
            k = first+(i+1 if step==1 else -i)
            d = (3*k+.07-oy)/dy
            if d>t+.58:
                break
            x,z = ox+dx*d,oz+dz*d
            a = abs(x)
            if 0<d<t and a<1.92:
                if 3.02<z<3.32 or (a>1.28 and 2.93-.28*(a-1.28)<z<3.1):
                    t,kind = d,2
                elif 2.61+.105*x*x+.024*math.cos(24*x+k)+.035*math.cos(11*x)<z<3.03 and a<1.74:
                    t,kind = d,4
                elif abs(a-1.46)<.014 and 1.84<z<3:
                    t,kind = d,2
            if a<.33 or a>3.1 or z<.52 or z>4.5:
                continue
            # Intersect an ellipsoid. Bands and tassel follow the same centre.
            lx,ly,lz = math.copysign(1.46,x),k*3-.17,2.37+.12*hash2(k,int(math.copysign(1,x)))
            ax,ay,az = ox-lx,oy-ly,(oz-lz)*.76
            aa = dx*dx+dy*dy+dz*dz*.5776
            bb = ax*dx+ay*dy+az*dz*.76
            det = bb*bb-aa*(ax*ax+ay*ay+az*az-.039)
            if det>0:
                near = (-bb-math.sqrt(det))/aa
                if 0<near<t:
                    t,kind = near,5
                    belt = (oz+t*dz-lz)/.26
                    rim = math.sqrt(det/aa)/.198
    x,y,z = ox+dx*t,oy+dy*t,oz+dz*t
    emit,nx,ny,nz,wet = 0.,0.,0.,0.,0.
    if kind==0:
        r,nx,ny,wet = stone(x,y)
        g,b,nz = r*.94,r*.88,1.
    elif kind==1:
        r,g,b,emit = surface(y,z,side)
        nx = -side
    elif kind==5:
        light = (.135+1.83*rim**2)*(1-.8*belt*belt)
        if abs(belt)>.86:
            light=.011
        elif (belt*14)%1<.127:
            light*=.49
        return light,light*(.05+.214*rim**3),light*.012,t
    elif kind==4:
        fold = .57+.17*math.cos(30*x)+.22*math.sin(15*x+3*z)
        r,g,b,ny = .32*fold,.009*fold,.003*fold,-1.
    else:
        knot = .6+.33*noise((x+y)*42,z*3)+.12*noise(y*12,z*70)
        r,g,b = .183*knot,.028*knot,.007*knot
        if kind==3:
            nx=-side
        else:
            ny,nz=-.8,-.6
    R,G,B = r*.012+emit,g*.011+emit*.36,b*.016+emit*.115
    inv = 1./math.sqrt(dx*dx+dy*dy+dz*dz)
    for j in range(len(lights)):
        u,v,w = lights[j,0]-x,lights[j,1]-y,lights[j,2]-z
        d2 = u*u+v*v+w*w+.038
        h = 1./math.sqrt(d2)
        c = max(.025,(nx*u+ny*v+nz*w)*h)
        diffuse = .318*c/d2
        spec = 0.
        if kind==0:
            # Angular lobe around the reflected ray, broadened by rain and chips.
            ux,uy,uz = u*h-dx*inv,v*h-dy*inv,w*h-dz*inv
            nh = (nx*ux+ny*uy+uz)/math.sqrt((1+nx*nx+ny*ny)*(ux*ux+uy*uy+uz*uz)+1e-12)
            rough = .0017+.029*(1-wet)**3
            fresnel = .035+.55*(1-min(1.,abs(dz*inv)))**5
            spec = wet*fresnel*rough*.22/(d2*(1-nh*nh+rough)**2)
        R += (r*diffuse+spec)*lights[j,3]
        G += (g*diffuse+spec)*lights[j,4]
        B += (b*diffuse+spec)*lights[j,5]
    return R,G,B,t


@nb.njit(cache=True, parallel=True)
def render(w,h,eye,basis,f,lights):
    hdr = np.empty((h,w,3),np.float32)
    depth = np.empty((h,w),np.float32)
    for y in nb.prange(h):
        for x in range(w):
            a,b = (x+.5-w*.5)/f,(h*.5-y-.5)/f
            dx = basis[2,0]+basis[0,0]*a+basis[1,0]*b
            dy = basis[2,1]+basis[0,1]*a+basis[1,1]*b
            dz = basis[2,2]+basis[0,2]*a+basis[1,2]*b
            hdr[y,x,0],hdr[y,x,1],hdr[y,x,2],depth[y,x] = ray(eye[0],eye[1],eye[2],dx,dy,dz,lights)
    return hdr,depth


def traced(cam,size,fire):
    gate = round(cam.pos[1]/3)
    lights = [[*li.pos,*li.rgb] for li in fire]+[[s*1.46,3*i-.17,2.43,.79,.154,.025] for i in range(gate-1,gate+4) for s in (-1,1)]
    hdr,z = render(*size,cam.pos,np.array([cam.right,cam.up,cam.forward]),cam.focal(size[1]),np.array(lights))
    return world.View(hdr,z,np.zeros_like(z),np.zeros_like(z))
