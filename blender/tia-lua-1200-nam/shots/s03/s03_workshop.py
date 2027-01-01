"""The same eaves, front wall and mountain in both exposures."""
import numpy as np


def whole(scene):
    workshop(False)


def broken(scene):
    workshop(True)


def pitch(x, y):
    return 3.03 + 1.72 * (1 - abs(y) / 2.85) ** 1.55 + .38 * (abs(x) / 4) ** 5


def workshop(opened):
    from realkit import bl, geo
    g = geo.Geo()
    colours = [(.085, .041, .02), (.16, .075, .036), (.048, .044, .04), (.1, .087, .069), (.029, .045, .026)]
    def paint(n, i, rgb):
        grain = n.noise(n.v("MULTIPLY", n.geo(), (1,1,.09) if i < 2 else (1,1,1)), scale=13 if i != 3 else 6, detail=5)
        colour = n.mix(n.mr(grain, .28,.72), (*(.25*np.array(rgb)),1), (*(1.5*np.array(rgb)),1))
        n.out(n.principled(Base_Color=colour, Roughness=n.mr(grain,.28,.76,.39,.89), Normal=n.bump(grain,.58,.04 if i==3 else .009)))
    mats = [bl.material(str(i),lambda n: paint(n,i,rgb)) for i,rgb in enumerate(colours)]

    def box(pos, scale, m=0):
        g.add(*geo.box(*scale, pos, bevel=.009), mat=m)

    def pole(a, b, r, m=0):
        g.add(*geo.tube([a, b], r), mat=m)

    box((0, 2, -.18), (52, 27, .34), 3)
    box((0, 2.1, 1.5), (6.4, .15, 3), 1)
    box((0, -2, 2.81), (6.95, .25, .38))
    for s in (-1, 1):
        box((s*3.16, 0, 1.5), (.13, 4, 3))
        for x in (.91, 2.95):
            box((s*x, -2, 1.5), (.61, .15, 3), 1)
        for z in (.48, 2.59):
            box((s*1.93, -2, z), (1.5, .17, .98), 1)
        for x in (.77, 3.12):
            pole((s*x, -2.23, 0), (s*x, -2.23, 3.12), .12)
        for x in np.linspace(-4, 4, 25):
            y = np.linspace(0, 2.85, 9)
            if not opened or abs(x) > 3.65 or abs(x) < .1:
                for a, b in zip(y, y[1:]):
                    pole((x, s*a, pitch(x, a)), (x, s*b, pitch(x, b)), .075)
            for j, (a, b) in enumerate(zip(y, y[1:])):
                if opened and j < 7:
                    continue
                v = [(u, s*w, pitch(u, w)+.062) for u, w in ((x-.168, a), (x+.168, a), (x+.168, b), (x-.168, b))]
                g.add(v, quads=[[0,1,2,3]], mat=2)
                pole(v[0], v[3], .052, 2)
        box((0, s*2.56, 3), (8.05, .16, .18))
    # Earth cut into a path by feet. Pebbles, split firewood and long grass pick up the flash.
    rng = np.random.default_rng(314)
    v, f = geo.icosphere(1)
    for i in range(1900):
        x,y = rng.uniform(-9,9),rng.uniform(-10,3)
        r = rng.uniform(.018,.11) * (rng.uniform(1,4) if abs(x)>4 else .52)
        g.add(v*r*rng.uniform(.7,1.25,(len(v),1))*[1.4,1,.72]+[x,y,-.023], f,mat=rng.choice([2,3]))
    p = rng.uniform([-9,-10,-.03],[9,4,-.01],(1600,3))
    p = np.repeat(p[abs(p[:,0])>3.85],19,axis=0)
    p += rng.normal(0,[.08,.08,0],p.shape)
    e = p+rng.normal(0,[.095,.1,.061],p.shape)+[0,0,.21]
    v = np.stack([p-[.009,0,0],p+[.009,0,0],e],1).reshape(-1,3)
    g.add(v,np.arange(len(v)).reshape(-1,3),mat=4)
    for s in [-1,1]:
        for x,y,h in [(5.9,-1,7.6),(8,4,11),(11,9,12),(6.9,-5.8,9),(10,1,8),(6,9,7),(14,10,12)]:
            pine(g,geo,rng,s*x,y+rng.uniform(-.75,.75),h*rng.uniform(.88,1.08))
        for x in np.linspace(.97,2.99,13):
            for z in [.48,2.46]:
                box((s*x,-2.11,z),(.16,.09,.98),rng.integers(0,2))
        for z in [.22,.92,2.1,2.68]:
            box((1.99*s,-2.19,z),(2.42,.12,.115))
        for x in [.85,1.18,2.68,3.12]:
            box((s*x,-2.18,1.47),(.092,.12,2.9))
            for j in range(3):
                box((s*x,-2.25-j*.1,2.69+j*.13),(.28+j*.19,.32,.108))
        for x in np.linspace(1.24,2.63,9):
            box((s*x,-2.08,1.51),(.026,.045,1.22))
        for z in [1.04,1.17,1.9,2.03]:
            box((s*1.93,-2.1,z),(1.47,.06,.023))
        for i in range(32):
            x = s*(3.44+i%6*.16)
            z = .11+i//6*.147
            pole((x,-2+rng.uniform(-.24,.22),z),(x,-.6,z),.08,1)
        for x in np.linspace(-3.8,3.8,35):
            pole((x,s*2.15,2.86),(x,s*2.95,3.02+.34*(abs(x)/4)**5),.06)
    bl.obj("workshop", bl.mesh("wood", g, mats, smooth=False))


def pine(g, geo, rng, x, y, h):
    # Branches grow in broken whorls. Clusters droop at the tips, catching light from below.
    root = np.array([x, y, 0])
    bend = rng.normal(0, .27, 3)
    u = np.linspace(0,1,14)[:,None]
    spine = root + u*[0,0,h] + u*u*bend + rng.normal(0,.033,(len(u),3))
    g.add(*geo.tube(spine, .023+.21*(1-u[:,0])**1.4, 10))
    for j in range(2,14):
        n = rng.integers(4,8)
        angle = np.arange(n)*6.28/n + rng.uniform(0, 3)
        d = np.stack((np.cos(angle), np.sin(angle), rng.uniform(-.32,.24,n)),1)
        d *= (h*.29*(1-j/15)**.63*rng.uniform(.55,1.15,n))[:,None]
        branch = spine[j]+d[:,None]*np.linspace(0,1,5)[None,:,None]
        branch[:,:,2] += [0,-.06,-.09,-.06,.05]
        v,q = geo.multi_tubes(branch, np.tile([.043,.028,.019,.012,.005],(n,1)))
        g.add(v,quads=q)
        p = np.repeat(d,22,axis=0)
        buds = spine[j]+p*rng.uniform(.31,1,(len(p),1))
        tips = buds+.15*p + rng.normal(0,[.24,.24,.11],p.shape)
        a = rng.uniform(0,1,(len(p),11,1))
        b = buds[:,None]*(1-a)+tips[:,None]*a
        e = b + rng.normal(0,[.09,.10,.11],b.shape)-[0,0,.07]
        side = rng.normal(0,.033,b.shape)
        v = np.stack([b-side, b+side, e],2).reshape(-1,3)
        g.add(v, np.arange(len(v)).reshape(-1,3), mat=4)
