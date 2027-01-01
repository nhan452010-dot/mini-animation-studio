"""World coordinates in metres. The lip stands 30 cm above the ground."""
import numpy as np


BORE, RIM, LIP = .63, .86, .30
WORK = np.array([-2.5,-1.9,2.5])
CREW = [(-1.43,-.39,-74,1),(1.43,-.39,74,1),(-3.15,1.65,-10,0),(2.3,-1.6,25,0)]


def site():
    from realkit import geo
    g = geo.Geo()
    a = np.arange(192)*np.pi/96
    profile = [(BORE,-5),(BORE,.291),(.635,.299),(.64,LIP),(.647,LIP),(.649,.298),(.652,LIP),
               (.752,LIP),(.754,.298),(.756,LIP),(.839,LIP),(.841,.299),(.843,LIP),(.854,LIP),(RIM,.29),(RIM,0)]
    for (r,h),(s,z) in zip(profile,profile[1:]):
        v = np.vstack([np.column_stack([q*np.cos(a),q*np.sin(a),np.full_like(a,w)]) for q,w in [(r,h),(s,z)]])
        g.add(v,None,geo.grid_quads(2,len(a)),mat=0)
    for i in range(16):
        x,y = .71*np.cos(i*np.pi/8),.71*np.sin(i*np.pi/8)
        for n,r,z0,z1 in [(32,.046,0,.006),(6,.035,.006,.034),(32,.018,.034,.041)]:
            g.add(*geo.tube([[x,y,LIP+z] for z in (z0,z1-.002,z1)], [r,r,r-.002], n=n))
    v,tri = geo.icosphere(5)[:2]
    rng = np.random.default_rng(92)
    rng.uniform(size=48)  # S15 draws three twists per bolt before shaping the sacks.
    for i in range(10):
        x,y,z = v.T
        phase = rng.uniform(0,6)
        fold = .035*np.sin(x*23+y*16+phase+z*3)*np.exp(-abs(z)*3)
        q = np.sign(v)*abs(v)**.57
        q[:,2] *= 1+fold+.04*np.sin(y*13+phase)
        q[:,:2] *= (1+fold+.06*np.exp(-abs(z)*9))[:,None]
        turn = i*np.pi/5+rng.uniform(-.015,.015)
        sack = q*[.21,.327,.136]+[rng.uniform(1.1,1.14),0,.138]
        g.add(sack@geo.rot([0,0,1],turn).T,tri,mat=2)
    g.add(*geo.tube([WORK-[0,0,2.5],WORK+[0,0,.24]],.024))
    return g


def crane():
    from realkit import geo
    g = geo.Geo()
    point = np.array([0,0,9.])
    heel = np.array([7.,4.,1.])
    normal = np.array([.23,0,.20])
    for side in [1,-1]:
        g.add(*geo.tube([heel+normal*side,point+normal*side],.055))
    q = np.linspace(0,1,25)
    g.add(*geo.tube(heel+(point-heel)*q[:,None]+normal*np.where(np.arange(len(q))[:,None]%2,-1,1),.023))
    g.add(*geo.tube([heel+[.4,0,1.5],point+normal],.014))
    g.add(*geo.tube([heel+[.4,0,1.5],point+normal*2],.008))
    g.add(*geo.box(.46,.12,.33,WORK))
    for offset in [-.42,.42]:
        g.add(*geo.tube([WORK-[0,0,1.6],WORK+[offset,.2,-2.5]],.013))
    return g
