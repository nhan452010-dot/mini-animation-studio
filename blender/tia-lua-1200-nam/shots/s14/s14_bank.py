"""The low bank and the things left in the grass. Lanterns are a separate layer."""
import numpy as np

from kits.world import people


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
    # Small boots, open cuffs, rolled welt and bows.
    v,tri = geo.icosphere(3)[:2]
    for x,a in [(-.864,.31),(-.783,-.18)]:
        boot = geo.Geo()
        boot.add(v*[.032,.060,.028]+[0,-.013,.032],tri)
        boot.add(*geo.tube([[0,.01,z] for z in [.027,.049,.073,.082,.082,.068,.048]], [.029,.028,.032,.031,.023,.023,.02],n=32,cap=False))
        for z in np.linspace(.055,.082,6):
            t = np.linspace(0,2*np.pi,60)
            boot.add(*geo.tube(np.c_[.031*np.cos(t),.01+.031*np.sin(t),t*0+z],.0025,n=6))
        t = np.linspace(0,2*np.pi,56)
        boot.add(*geo.tube(np.c_[.024*np.sin(t),-.023-.005*np.cos(t),.052+.008*np.sin(2*t)],.0025,n=6),mat=1)
        g.merge(boot,geo.xform(geo.rot([0,0,1],a),(x,-.101,0)),mat_offset=3)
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
    # Turn the carrier towards the water in profile. The blanket rests
    # across both palms and extends past the torso in silhouette.
    g.add(v*[.145,.209,.105]+[-.90,4.36,1.12],tri,mat=4)
    g.add(v*[.098,.108,.096]+[-.86,4.49,1.18],tri,mat=4)
    bl.obj('bench',bl.mesh('rest',g,mats))
    family = ["watch",dict(who="lan",arms="carry",look=(0,1,1)),dict(who="ong-tu",pose="sit",lean=.14,look=(1,6,1))]
    for mesh,pos,yaw in zip(people.figures(family),[(-1.6,4.2,0),(-1.19,4.2,0),(1.53,5.42,0)],[-35,-61,0]):
        bl.obj('family',mesh,geo.xform(geo.rot([0,0,1],np.radians(yaw)),pos))
