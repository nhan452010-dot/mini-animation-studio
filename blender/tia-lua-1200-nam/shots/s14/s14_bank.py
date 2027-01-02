"""The low bank and the things left in the grass. Lanterns are a separate layer."""
import numpy as np

from kits.world import people


def bootie(loose):
    from realkit import geo
    boot = geo.Geo()
    # Rows from the sole up over the toe to the heel opening, then back down inside.
    profile = np.array([
        [3,27,53,-21],[6,32,61,-23],[12,34,64,-24],[19,35,64,-24],
        [25,34,62,-22],[31,33,57,-18],[36,31,47,-9],[40,29,35,2],
        [45,28,30,7],[52,28,29,8],[57,33,34,8],[62,34,35,8],
        [68,34,35,8],[74,33,34,8],[78,30,31,8],[77,23,24,8],[70,22,23,8],[41,21,22,8]])
    def surface(row,a,lift=0):
        z,w,d,y = (np.interp(row,np.arange(len(p)),p) for p in profile.T)
        return .001*np.stack([(w+lift)*np.cos(a),y+(d+lift)*np.sin(a),z+.9*np.sin(3*a+row*.31)],-1)
    a,row = np.meshgrid(np.linspace(0,2*np.pi,96,endpoint=False),np.arange(len(profile)))
    boot.add(surface(row,a),None,geo.grid_quads(*row.shape),mat=np.repeat((np.arange(17)>=9).astype(int),96))
    # Continuous courses of V stitches, with a raised rib every other column at the fold.
    t = np.linspace(0,2*np.pi,401)
    for j in range(1,15):
        phase = (44 if j>=9 else 48)*t
        r = j+.39*np.cos(phase)
        lift = 1.1+.42*np.sin(phase*2)+(.72*np.cos(phase/2) if j>=9 else 0)
        boot.add(*geo.tube(surface(r,t,lift),.00155,n=5),mat=int(j>=9 or j==1))
    knot = np.array([0,-.024,.048])
    boot.add(*geo.tube(surface(8.5,t,1.6),.002,n=6),mat=1)
    for s in (-1,1):
        if loose and s<0:
            u = np.linspace(0,1,90)
            points = knot+np.c_[-.092*u,-.064*u+.012*np.sin(u*8),-.044*geo.smooth(.21,.78,u)]
        else:
            u = np.linspace(0,np.pi,48)
            points = knot+np.c_[s*.027*np.sin(u),-.014*np.sin(u)**2,.009*np.sin(2*u)]
        boot.add(*geo.tube(points,.0022,n=7),mat=1)
    return boot


def build(scene):
    from realkit import bl, geo, trees
    rng = np.random.default_rng(53)
    g = geo.Geo()
    g.add(*geo.box(9,7,.05,(0,1,-.026)))
    tufts = [trees.grass_tuft(i,n=25,h=.085,r=.05) for i in range(9)]
    for i in range(1050):
        x,y = rng.uniform([-1.6,-.76],[1.6,1.45])
        d = min(np.hypot(x+.55,y),np.hypot(x-.7,y-.1),np.hypot(x-.4,y+.06),np.hypot(x+.82,y+.1))
        if d < .154:
            continue
        h = rng.uniform(.5,1.6)
        if y < 0 and (abs(x+.8)<.18 or abs(x-.4)<.2):
            h *= .28
        g.merge(tufts[i%9],geo.xform(t=(x,y,0), s=[1,1,h]),mat_offset=rng.choice([1,1,2]))
    # Stagger them in depth, toes turned out for a readable profile.
    for x,y,a,loose in [(-.878,-.097,-.95,True),(-.785,-.145,-.57,False)]:
        g.merge(bootie(loose),geo.xform(geo.rot([0,0,1],a),(x,y,0)),mat_offset=3)
    v,tri = geo.icosphere(3)[:2]
    # Soft hat. A broken brim and faded indigo ribbon.
    t = np.linspace(0,2*np.pi,160)
    for r in np.linspace(.15,.076,29):
        z = .023+(r-.076)*(.12*np.sin(3*t)+.19*np.cos(2*t))
        g.add(*geo.tube(np.c_[.39+r*np.cos(t),-.064+r*np.sin(t),z],.0019,n=6),mat=5)
    for z in np.linspace(.022,.106,36):
        r = .083-(z-.022)*.1-max(0,z-.089)**2*150
        g.add(*geo.tube(np.c_[.39+r*np.cos(t),-.064+r*np.sin(t),z+.003*np.sin(2*t)],.0019,n=6),mat=5)
    g.add(*geo.tube([[.39,-.064,z] for z in [.024,.05,.094,.105]], [.086,.084,.071,.04],n=64),mat=6)
    mats = [bl.material(str(i),lambda n: n.out(n.principled(Base_Color=(*col,1),Roughness=.78,Normal=n.bump(n.noise(n.coord(),410,3),.6,.001))))
            for i,col in enumerate([(.028,.028,.014),(.092,.15,.04),(.27,.22,.075),(.84,.47,.32),(.85,.77,.5),(.54,.34,.16),(.038,.03,.029)])]
    bl.obj('meadow',bl.mesh('bank',g,mats))
    g = geo.Geo()
    for z in [.38,.62,.74]:
        g.add(*geo.box(1.54,.42 if z<.5 else .06,.085,(1.88,5.46,z)))
    for x in [1.22,2.54]:
        g.add(*geo.box(.059,.07,.82,(x,5.5,.41)))
    # The child's head rises clear of the wrap. Its silhouette is all that survives the defocus.
    head = np.array([-.722,4.41,1.237])
    g.add(v*[.082,.076,.087]+head,tri,mat=4)
    axis = geo.norm(np.array([.87,.25,.49]))
    across = geo.norm(np.cross([0,0,1],axis))
    above = np.cross(axis,across)
    a,u = np.meshgrid(np.linspace(0,2*np.pi,64,endpoint=False),np.linspace(0,1,60))
    # Tucked feet and overlapping diagonal folds, narrowing to the neck.
    r = np.interp(u,[0,.08,.21,.42,.78,.89,.96,1],[.01,.055,.081,.095,.091,.102,.067,.046])
    r += .014*np.cos(4*np.pi*u+1.3*np.sin(a))**8
    wrap = head+(.37*u-.425)[...,None]*axis+r[...,None]*(np.cos(a)[...,None]*across+np.sin(a)[...,None]*above)
    g.add(wrap,None,geo.grid_quads(*u.shape),mat=4)
    # Continue the near sleeve around the underside to the palm cupping the nape.
    cradle = [[-1.10,4.065,1.02],[-1.023,4.09,.966],[-.93,4.146,.96],[-.834,4.212,1.002],
              [-.754,4.309,1.08],[-.709,4.36,1.146],[-.689,4.407,1.185]]
    g.add(*geo.tube(cradle,[.049,.054,.046,.042,.032,.04,.022],n=20),mat=4)
    bl.obj('bench',bl.mesh('rest',g,mats))
    family = ["watch",dict(who="lan",arms="carry",look=(0,1,1)),dict(who="ong-tu",pose="sit",lean=.14,look=(1,6,1))]
    for mesh,pos,yaw in zip(people.figures(family),[(-1.6,4.2,0),(-1.19,4.2,0),(1.53,5.42,0)],[-35,-61,0]):
        bl.obj('family',mesh,geo.xform(geo.rot([0,0,1],np.radians(yaw)),pos))
