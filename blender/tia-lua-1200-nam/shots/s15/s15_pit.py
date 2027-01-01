"""Only the stationary set goes into the lighting cache."""
import numpy as np


def finish(n, dark, light, metal, rough):
    p = n.coord()
    pits = n.noise(p, 170, 3)
    stain = n.mr(n.noise(p, 13, 6, .68), .29, .69)
    col = n.mix(stain, (*dark, 1), (*light, 1))
    return n.out(n.principled(Base_Color=col, Metallic=metal, Roughness=n.mr(pits,.2,.8,rough-.14,rough+.2), Normal=n.bump(pits,.62,.0016)))


def build(scene):
    from realkit import bl, geo
    rng = np.random.default_rng(92)
    g = geo.Geo()
    a = np.arange(512) * np.pi / 256
    profile = [(.63,-5),(.63,-.009),(.631,-.004),(.635,-.001),(.64,0),(.647,0),(.649,-.002),(.652,0),
               (.752,0),(.754,-.002),(.756,0),(.839,0),(.841,-.001),(.843,0),(.854,0),(.859,-.003),(.86,-.01),(.86,-.30),(4,-.30)]
    for k, ((r,h),(s,z)) in enumerate(zip(profile, profile[1:])):
        v = np.vstack([np.column_stack((q*np.cos(a),q*np.sin(a),np.full_like(a,w))) for q,w in [(r,h),(s,z)]])
        g.add(v, None, geo.grid_quads(2,len(a)), mat=2 if k == len(profile)-2 else 0)
    for i in range(16):
        x,y = .71*np.cos(i*np.pi/8), .71*np.sin(i*np.pi/8)
        for n,r,z0,z1 in [(32,.046,0,.006),(6,.035,.006,.034),(32,.018,.034,.041)]:
            g.add(*geo.tube([[x,y,z] for z in (z0,z1-.002,z1)], [r,r,r-.002], n=n, twist=np.full(3,rng.uniform())))
    bl.obj('pit', bl.mesh('pit', g, materials(bl), smooth=False))
    g = geo.Geo()
    # Sacking pulled tight along the sewn edge. Wrinkles decay into the belly.
    v,tri = geo.icosphere(5)[:2]
    for i in range(10):
        x,y,z = v.T
        phase = rng.uniform(0,6)
        # Filled sacking: a soft cushion with a flat hem at both short ends. Creases run in from the hem and never cut the outline.
        q = np.sign(v)*abs(v)**.57
        end = np.clip((abs(y)-.55)/.45,0,1)
        crease = np.sin(x*31+phase)*np.sin(x*13+2*phase)*end*(.35+.65*abs(z))
        q[:,2] *= 1+.05*np.sin(y*5+phase)*np.cos(x*4+phase)+.10*crease-.34*end**2
        q[:,0] *= 1-.07*end**2+.025*np.sin(y*6+phase)
        turn = i*np.pi/5+rng.uniform(-.015,.015)
        rot = geo.rot([0,0,1],turn)
        bag = (q*[.21,.327,.136]+[rng.uniform(1.1,1.14),0,-.162]) @ rot.T
        g.add(bag,tri,mat=1)
    bl.obj('bags',bl.mesh('bags',g,materials(bl)))
    g = geo.Geo()
    a = np.linspace(0,2*np.pi,2305)
    for j in range(3):
        phase = 128*a+j*2*np.pi/3
        r = .8+.005*np.cos(phase)
        g.add(*geo.tube(np.c_[r*np.cos(a),r*np.sin(a),.012+.005*np.sin(phase)],.0065,n=7),mat=1)
    bl.obj('fuse',bl.mesh('fuse',g,materials(bl)))


def materials(bl):
    return [bl.material(name, lambda n: finish(n,*args)) for name,*args in [
        ('steel',(.045,.047,.051),(.34,.37,.4),.78,.38), ('flax',(.09,.053,.024),(.46,.35,.23),0,.72), ('soil',(.02,.014,.009),(.18,.12,.074),0,.75)]]
