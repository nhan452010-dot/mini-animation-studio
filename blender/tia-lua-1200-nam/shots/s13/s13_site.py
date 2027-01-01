"""World coordinates in metres. The lip stands 30 cm above the ground."""
import numpy as np

from kits.world import people

BORE, RIM, LIP = .63, .86, .30
WORK = np.array([-2.5,-1.9,2.5])
CREW = [(-1.31,-.34,-65,1),(1.31,-.28,74,1),(-1.56,1.45,-10,0),(2.3,-1.6,25,0)]


def site():
    from realkit import geo
    g = geo.Geo()
    a = np.arange(192)*np.pi/96
    profile = [(BORE,-5),(BORE,.29),(.64,LIP),(.85,LIP),(RIM,.29),(RIM,0),(1.5,0),(75,0)]
    for i,((r,h),(s,z)) in enumerate(zip(profile,profile[1:])):
        v = np.vstack([np.column_stack([q*np.cos(a),q*np.sin(a),np.full_like(a,w)]) for q,w in [(r,h),(s,z)]])
        g.add(v,None,geo.grid_quads(2,len(a)),mat=0 if i<5 else 1)
    for i in range(16):
        x,y = .71*np.cos(i*np.pi/8),.71*np.sin(i*np.pi/8)
        g.add(*geo.tube([[x,y,LIP],[x,y,LIP+.04]],.031,n=6))
    v,tri = geo.icosphere(3)[:2]
    rng = np.random.default_rng(92)
    for i in range(10):
        sack = np.sign(v)*abs(v)**.62*[.21,.327,.13]+[1.13,0,.136]
        g.add(sack@geo.rot([0,0,1],i*np.pi/5+rng.uniform(-.02,.02)).T,tri,mat=2)
    g.add(*geo.tube([WORK-[0,0,2.5],WORK+[0,0,.24]],.024))
    return g


def build(scene):
    from realkit import bl, geo
    mats = [bl.material(str(i),lambda n: n.out(n.principled(Base_Color=(*col,1),Metallic=.66 if not i else 0,Roughness=.57)))
            for i,col in enumerate([(.22,.24,.28),(.048,.04,.032),(.21,.16,.10)])]
    bl.obj('ground',bl.mesh('ground',site(),mats,smooth=False))
    models = people.figures(["crew","crew2"])
    for x,y,yaw,k in CREW:
        bl.obj('guide',models[k],geo.xform(geo.rot([0,0,1],np.radians(yaw)),(x,y,0)))
