"""A right hand and a lit spill in a common frame, with its burning end at the origin."""
import numpy as np

from film import Camera, Light
from kits import world


def build(scene):
    from realkit import bl, geo
    from realkit.people import body, cast, rig
    sk = rig.Skeleton(body.shape(**cast.CAST["tam"]["build"]))
    rotations = np.tile(np.eye(3),(sk.n,1,1))
    for name,r in rig.hand_rotations(sk,"r","pinch").items():
        rotations[sk.index[name]] = r
    joints = sk.fk(sk.H[0],rotations)
    wrist = sk["hand_r"]
    basis = sk.palm["r"]
    faces = body.base()["F"]["body"]
    # Keep a few centimetres of forearm inside the woven cuff.
    ids,f = body.compact(faces[(np.linalg.norm(sk.V[faces]-wrist,axis=2)<.225).all(1)])
    points = rig.Skin(sk.V[ids],sk.weights[ids]).at(*sk.transforms(joints,rotations))
    local = (points-wrist)@basis
    f = f[(local[f,1]>-.068).all(1)]
    # Leave air between the knuckles and the child behind the wick.
    grip = np.array([.013,-.024,.291])
    turn = geo.rot([0,1,0],-.32)@np.array([[.8,.36,-.48],[.6,-.48,.64],[0,-.8,-.6]])
    origin = grip-turn@[.021,.092,.069]
    g = geo.Geo()
    g.add(local@turn.T+origin,None,f)
    axis = geo.norm(np.array([-.36,.08,1.]))
    a,u = np.meshgrid(np.linspace(0,2*np.pi,64,endpoint=False),np.linspace(0,1,52))
    r = .042+.026*u+.004*np.cos(9*a+6*u)+.004*np.sin(42*u+3*a)
    r[:5] = .043+.001*np.cos(26*a[:5])
    cloth = origin+(.018+.34*u[...,None])*axis+r[...,None]*np.stack([np.cos(a),np.sin(a),.36*np.cos(a)-.08*np.sin(a)],-1)
    g.add(cloth,None,geo.grid_quads(*a.shape),mat=1)
    g.add(*geo.tube([[0,0,0],grip*1.16],.004,n=16),mat=2)
    mats = [bl.material(name,lambda n,c=c: n.out(n.principled(Base_Color=(*c,1),Roughness=.62,Normal=n.bump(n.noise(n.coord(),620,3),.5,.0003))))
            for name,c in [("skin",(.58,.255,.145)),("indigo",(.044,.052,.08)),("cedar",(.48,.26,.105))]]
    bl.obj("pinch",bl.mesh("taper",g,mats))


def taper(hdr,cam,tip,light):
    h,w = hdr.shape[:2]
    x,y,d = cam.project(tip,(w,h))
    f = cam.focal(h)/d
    if y < -f*.07:
        return
    local = Camera(cam.pos-tip,cam.right,cam.up,cam.forward,cam.vfov)
    flame = Light(np.array([0.,-.019,.014]),.265*light,.023)
    view = world.traced("s14-taper",build,local,(w,h),[flame],dict(ambient=[.034,.035,.057]),spp=24)
    hdr[:] = hdr*view.sky[...,None]+view.hdr
    v,u = np.ogrid[:h,:w]
    z = (y-v)/f
    glow = np.exp(-((u-x)/f-.002*np.sin(z*130))**2/.000045-((z-.013)/.016)**2)
    hdr += glow[...,None]*light*60
