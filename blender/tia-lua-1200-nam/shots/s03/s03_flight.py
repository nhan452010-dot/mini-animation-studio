"""Moving opaque layer. Sample the same trajectories through the open shutter."""
from functools import lru_cache

import numba as nb
import numpy as np

from film import Puffs, Segments
from kits.world import people
from shots.s03.s03_workshop import pitch


@nb.njit(cache=True)
def triangles(x, y, d, faces, colour, hdr, z):
    h,w = z.shape
    for k, (i,j,l) in enumerate(faces):
        if min(d[i],d[j],d[l]) < .05:
            continue
        x0,x1 = max(0,int(np.ceil(min(x[i],x[j],x[l])))), min(w-1,int(max(x[i],x[j],x[l])))
        y0,y1 = max(0,int(np.ceil(min(y[i],y[j],y[l])))), min(h-1,int(max(y[i],y[j],y[l])))
        if x1 < x0 or y1 < y0:
            continue
        ax,ay,bx,by = x[j]-x[i],y[j]-y[i],x[l]-x[i],y[l]-y[i]
        det = ax*by-ay*bx
        if abs(det)<1.e-7:
            continue
        for v in range(y0,y1+1):
            for u in range(x0,x1+1):
                a = ((u-x[i])*by-(v-y[i])*bx)/det
                b = ((v-y[i])*ax-(u-x[i])*ay)/det
                if min(a,b,1-a-b)<0:
                    continue
                depth = 1./((1-a-b)/d[i]+a/d[j]+b/d[l])
                if depth < z[v,u]:
                    z[v,u] = depth
                    for c in range(3):
                        hdr[v,u,c] = colour[k%len(colour),c]


@lru_cache(maxsize=1)
def cast():
    recipes = [dict(people.RECIPES["runner"],at=i/16,arms=arm) for arm in ("up","shield") for i in range(8)]
    result = []
    for mesh in people.figures(recipes):
        v = np.empty(len(mesh.vertices)*3,np.float32)
        mesh.vertices.foreach_get("co",v)
        f = np.empty(len(mesh.polygons)*3,np.int32)
        mesh.polygons.foreach_get("vertices",f)
        result.append((v.reshape(-1,3),f.reshape(-1,3)))
    return result


def runner(age, side):
    # Enter the doorway from the lit room. Bend forward to recover from a missed step.
    dist = age*4.95
    x = side*(.225+.23*max(dist,0)) + .065*max(dist,0)
    return np.array([x,-2.22-dist,0.])


def people_at(t, s, cam, size, hdr, z):
    for index, side in enumerate((-1,1)):
        age = t - s["events"][2+index]["t"]+.05
        if not -.27 < age < 2.2:
            continue
        v,f = cast()[index*8 + int((age+1)*15)%8]
        lean = .19+.22*np.exp(-((age-.24)/.11)**2)
        a = side*.33+.09*np.sin(14*age)
        ca,sa = np.cos(a),np.sin(a)
        body = v @ np.array([[-ca,-sa,0],[sa,-ca,0],[lean*sa,-lean*ca,1-lean**2/2]])
        body[:,1] += lean*.46
        body[:,2] += .065*abs(np.sin(12*age))
        pos = runner(age, side)
        pos[0] += side*np.clip(-age-.15,0,.17)*5
        body = body*(1-.075*index)+pos
        triangles(*cam.project(body,size),f,np.array([[.0017,.0011,.0014]]),hdr,z)


def sleeve(t,s):
    age = t-s["events"][3]["t"]+.05
    lag = np.linspace(0,.52,16)
    p = np.array([runner(age-a,1) for a in lag])+[.27,-.16,1.39]
    p[:,2] += lag*.79
    return Puffs(p,.07+.31*lag,np.where((lag<age)&(age-lag<1.84),.55*(1-lag/.55),0),np.arange(len(p))+6.)


@lru_cache(maxsize=1)
def pieces():
    rng = np.random.default_rng(320)
    # 22 strips on each slope, seven courses. Lift starts over the left-hand hearth.
    x,y = np.meshgrid(np.linspace(-3.64,3.64,22),np.r_[-7:0,1:8]*.33)
    x,y = x.ravel(),y.ravel()
    tile = np.stack([x,y,pitch(x,y)+.09],1)
    timber = tile[rng.choice(len(tile),30,False)]+[0,0,.14]
    panels = [[x,-2.28,z] for x,z in [(-.33,1.27),(.33,1.27),(-1.94,1.53),(1.94,1.53)]]
    paper = np.column_stack([rng.choice([-1.93,1.93],260)+rng.uniform(-.67,.67,260),np.full(260,-2.32),rng.uniform(1,2.1,260)])
    pos = np.vstack([tile,timber,panels,paper])
    n = len(pos)
    scale = np.vstack([np.tile([.33,.39,.046],(308,1)),rng.uniform([.72,.09,.09],[1.83,.16,.17],(30,3)),
                       [[.6,.085,2.42]]*2,[[1.32,.066,1.02]]*2,rng.uniform([.04,.005,.04],[.175,.009,.19],(260,3))])
    vel = rng.uniform([-4,-3,2],[4,3,10],(n,3))
    vel[:338,:2] += pos[:338,:2]*[1.15,1.88]
    vel[338:] += [0,-9,-2.3]
    vel[338:342,0] = [-7,7,-8,8]
    spin = rng.normal(0,6,(n,3))
    # A low kick has less time to clear the eaves. Give those tiles more
    # outward velocity so they never hang in mid-air above the walls.
    for i in range(338):
        axis = int(abs(pos[i,1])/3 > abs(pos[i,0])/4)
        side = np.sign(pos[i,axis])
        edge = (4.45 if axis==0 else 3.38)+.5*scale[i,0]
        vel[i,axis] = side*max(side*vel[i,axis],(edge-abs(pos[i,axis]))*5.1/vel[i,2])
    return pos,scale,vel,spin,rng.uniform(.24,1,n)


def launch(cam,p,v):
    v = v.copy()
    for i,side,seconds in [(35,-1,1.32),(311,1,1.58)]:
        target = cam.pos+[side*.53,.92,.16]
        v[i] = (target-p[i])/seconds+[0,0,4.905*seconds]
    return v


def debris(t,s,cam,size,hdr,z):
    bang,roof = s["pyro"][:2]
    p,scale,v,spin,shade = pieces()
    when = roof["t"]+np.linalg.norm(p[:338,:2]-roof["pos"][:2],axis=1)*.039
    age = np.maximum(0,t-np.r_[when,np.full(len(p)-338,bang["t"]+.03)])
    v = launch(cam,p,v)
    # Paper brakes in the air. Heavy debris ricochets once on the court.
    a = age[:,None]
    flight = p+v*a-a*a*[0,0,4.905]
    flight[342:] = p[342:]+(v[342:]-[1,0,-1.9])*(1-np.exp(-2.6*a[342:]))/2.6+a[342:]*[1,0,-1.9]
    impact = (v[:,2]+np.sqrt(v[:,2]**2+19.62*p[:,2]))/9.81
    hit = np.maximum(age-impact,0)
    flight[:342,:2] -= v[:342,:2]*hit[:342,None]*.88
    flight[:342,2] = np.maximum(flight[:342,2],.062+np.maximum(0,2.4*hit[:342]-4.905*hit[:342]**2))
    from scipy.spatial.transform import Rotation
    ang = spin*np.minimum(a,impact[:,None]+.38)
    ang[:308,0] -= np.sign(p[:308,1])*.34
    settle = np.clip(hit[:342]/.42,0,1)
    ang[:342,:2] *= 1-settle[:,None]
    ang[338:342,0] += settle[338:342]*np.pi/2
    matrix = Rotation.from_rotvec(ang).as_matrix()
    # Test the lowest corner, including the long end of a rotating beam.
    low = .5*(np.abs(matrix[:,2,:])*scale).sum(1)
    inside = (abs(flight[:338,0]) < 4.2)&(abs(flight[:338,1]) < 3.15)
    flight[:338,2] = np.maximum(flight[:338,2],inside*(3.12+low[:338]))
    flight[:342,2] = np.maximum(flight[:342,2]-.06*settle,low[:342]+.002)
    cube = np.array([[i,j,k] for k in (-.5,.5) for j in (-.5,.5) for i in (-.5,.5)])
    corners = (cube*scale[:,None]) @ matrix.transpose(0,2,1) + flight[:,None]
    q = np.array([[0,1,3,2],[4,6,7,5],[0,4,5,1],[2,3,7,6],[0,2,6,4],[1,5,7,3]])
    face = q[:,[[0,1,2],[0,2,3]]].reshape(-1,3)
    f = face[None]+8*np.arange(len(p))[:,None,None]
    delta = np.array([-.45,-.9,4.3])-flight
    lambert = np.einsum("ij,ijk->ik",delta,matrix)
    dot = np.column_stack([-lambert[:,2],lambert[:,2],-lambert[:,1],lambert[:,1],-lambert[:,0],lambert[:,0]])
    d2 = 1+(delta*delta).sum(1)
    lit = np.maximum(0,dot)/np.sqrt(d2[:,None])*shade[:,None]*2.3/d2[:,None]
    lit[308:342] *= 2
    lit[338:342] += 25*np.exp(-age[338:342,None]*52)
    lit[342:] += .6*shade[342:,None]*np.exp(-a[342:]*2.35)
    rgb = lit[:,:,None]*[1,.28,.041]+[.002,.002,.003]
    start = 0 if t>=roof["t"] else 338
    triangles(*cam.project(corners.reshape(-1,3),size),f[start:].reshape(-1,3),rgb[start:].reshape(-1,3).repeat(2,0),hdr,z)
    return flight,age


def trails(t,s,cam):
    if t<s["pyro"][1]["t"]:
        return None
    p,scale,v,spin,shade = pieces()
    v = launch(cam,p,v)
    # Chips shed glowing fragments as the frame comes apart.
    idx = np.repeat(np.r_[0:308:6,35,308:338],39)
    rng = np.random.default_rng(323)
    lag = rng.uniform(0,.18,len(idx))
    roof = s["pyro"][1]
    age = t-roof["t"]-np.linalg.norm(p[idx,:2]-roof["pos"][:2],axis=1)*.039
    star = lambda a: p[idx]+v[idx]*a[:,None]-a[:,None]**2*[0,0,4.905]
    pos = star(age-lag)+rng.normal(0,.64,(len(idx),3))*lag[:,None]
    on = (age>lag)&(pos[:,2]>.05)
    energy = .009*rng.random(len(idx))**2*(1-lag/.18)**2*np.exp(-age)
    rgb = energy[:,None]*np.column_stack([np.ones(len(idx)),.53-lag*2,.12-lag*.65])
    return Segments(pos[on],pos[on]-v[idx[on]]*.003,rgb[on],np.full(on.sum(),.003),np.ones(on.sum(),np.uint8))
