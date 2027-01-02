"""The two loaders work in local metres facing -Y, with the bore at the origin."""
import numpy as np

from film import path_at, shot

S = shot("S13")


def ease(u):
    x = np.clip(u,0,1)
    return x*x*(3-2*x)


def brace(m,second,scale):
    from realkit.people.rig import LEG
    t = m.t+S["t0"]
    z = np.array([path_at(S["body"],q)[2] for q in t])
    beat = m.t-second*8/30
    up = ease((beat-.37)/.96)
    release = ease((beat-2.16)/.46)
    press = up*(1-release)
    step = ease((beat-2.59)/.41)
    settle = ease((beat-2.36)/.86)
    radius = 1.56-.32*press+.24*settle
    m.root[:,1] = radius/scale
    m.root[:,2] -= (.117+.01*second)*press+.045*np.sin(np.pi*step)
    for hand,x in (("l",1),("r",-1)):
        leg = LEG[hand]
        front = x == (1 if second else -1)
        ankle = m.P[:,m.sk.index[leg[2]]].copy()
        ankle[:,1] = (1.63 if front else 1.705)/scale
        ankle[:,2] = m.sk[leg[2]][2]
        if front:
            ankle[:,1] += .29*step
            ankle[:,2] += .065*np.sin(np.pi*step)
        keep = m.bone(leg[3]).copy()
        m.ik(leg,ankle,pole=[x*1.45,-1,0])
        m.R[:,m.sk.index[leg[3]]] = keep
    m.lean(press,pitch=.145 if second else .126,twist=.045 if second else -.026)
    from realkit.people.rig import turn, Z
    for side,sign in (("l",1),("r",-1)):
        m.rot("clavicle_"+side,turn(Z,-sign*.32*press))
    m.look(np.c_[0*z,0*z,np.maximum(z,.12)/scale],body=0,eyes=.18)
    for hand,x in (("l",1),("r",-1)):
        # A tangent palm, slightly below the equator on the way in.
        offset = np.clip(1.42-z,-.28,.16)+x*(.067 if second else -.038)
        across = x*(.175 if second else .146)
        normal = np.c_[across+0*z,np.sqrt(.661**2-across**2-offset**2),offset]
        contact = normal+np.c_[0*z,0*z,z]
        rest = np.c_[.305*x+0*z,radius-.19,1.00+0*z]
        point = rest+(contact-rest)*press[:,None]
        point[:,2] += .24*np.sin(press*np.pi)
        palm = -normal
        fingers = np.c_[x*.23+0*z,-offset/normal[:,1],1+0*z]
        m.reach(hand,point/scale-[0,0,.013],palm=palm,fingers=fingers,pole=[x*.65,.1,-1],shape="open",a=1.28+second*8/30,b=2.25+second*8/30,ease=.43)
    return m


def loader(second,yaw,mats):
    from realkit import bl,geo
    from realkit.people import cast
    from realkit.people.person import Person
    from kits.world import people

    scale = 1.075 if second else 1.10
    outfit = list(cast.CAST["tam"]["clothes"])
    outfit[0] = ("shirt",dict(outfit[0][1],sleeve=.97,hem=-.09,collar=.035))
    p = Person("tam",detail=0,seconds=S["t1"]-S["t0"],fps=30,wind=(0,0,0),clothes=outfit)
    m = p.stand(width=.17,drop=.035,weight=0)
    p.act(brace(m,second,scale))
    base = bl.obj("stance",None,geo.xform(geo.rot([0,0,1],np.radians(yaw+180)),s=[scale]*3))
    p.figure.head.root.parent = base
    for o in p.objects:
        if o.parent is None:
            o.parent = base
        if o.type != "MESH":
            o.hide_render = True
            continue
        o.data.materials.clear()
        o.data.materials.append(mats[3 if o==p.figure.body else 4 if o in [g.o for g in p.garments] else 5])
    (v,tri), = people._hat("helmet")
    v = (v+[0,.018,-.025])*[1,-1,1]
    hat = bl.obj("hard hat",bl.mesh_from_arrays("helmet",v,tri[:,::-1],np.empty((0,4),int),mats=[mats[6]]))
    hat.parent = base

    def pose(t):
        p.show(t-S["t0"])
        k,h = p.frames[p.now],p.sk.index["head"]
        bl.move(hat.data,v@p.motion.R[k,h].T+p.P[k,h])

    return pose
