"""Katakai at blue hour. Trace the lift against the painted valley."""

from functools import lru_cache

import cv2
import numpy as np

from film import Frame, Light, camera_at, path_at, shot
from kits.pyro.palette import black_body
from kits.world import people
from kits import world
from shots.s13.s13_raster import arrays
from shots.s13.s13_site import CREW, WORK, site, crane, yard
from shots.s13.s13_kraft import PALETTE, load

S = shot("S13")
COLOUR = np.array([(.25,.27,.31),(.066,.056,.043),(.29,.21,.14),(.13,.08,.05),(.053,.066,.081),(.013,.013,.014),(.67,.65,.59),(.57,.31,.145)])
COLOUR = np.vstack([COLOUR,PALETTE])


STEEL, SACK, HELMET, CLOTH = (.75, .42, 16, .001), (0, .90, 25, .003), (0, .35, 5, .0002), (0, .75, 14, .002)


def surface(n, rgb, metal, rough, scale, bump):
    p = n.coord()
    rgb = np.array(rgb)
    colour = n.mix(n.mr(n.noise(p, scale, 6, .65), .3, .7), (*(rgb * .62), 1), (*np.minimum(rgb * 1.25, 1), 1))
    return n.out(n.principled(Base_Color=colour, Metallic=metal, Roughness=rough, Normal=n.bump(n.noise(p, scale * 9, 4), .6, bump)))


def build(scene):
    from realkit import bl, geo
    crew, ground, rig = models()
    kind = {0: STEEL, 2: SACK, 6: HELMET}
    mats = [bl.material(f"c{i}", lambda n, c=c, k=kind.get(i, CLOTH): surface(n, c, *k)) for i, c in enumerate(COLOUR)]
    dirt = [bl.material(f"dirt{i}", lambda n, c=c: surface(n, c, 0, .85, 2.2, .02))
            for i,c in enumerate([(.13,.10,.075),(.08,.067,.056),(.22,.19,.16)])]
    bl.obj("yard",bl.mesh("yard",yard(),dirt))

    def put(name, v, tri, mat, smooth):
        g = geo.Geo()
        g.add(np.asarray(v, float), np.asarray(tri), mat=np.asarray(mat))
        return bl.obj(name, bl.mesh(name, g, mats, smooth=smooth)).data

    put("site", *ground, False)
    put("crane", *rig, False)
    men = [put(f"man{i}",*crew[k],True) for i,(*_,k) in enumerate(CREW)]
    v,tri,mat = load()
    shell = put("shell",v,tri,mat,False)

    def move(mesh,points):
        mesh.vertices.foreach_set("co",np.ascontiguousarray(points,np.float32).ravel())
        mesh.update()

    def update(t):
        body = path_at(S["body"],t)
        targets = iter(men)
        guides(body,t,lambda xyz,*_: move(next(targets),xyz),crew)
        move(shell,v@geo.rot([0,0,1],.083*np.sin(2*t)).T+body)

    return update


@lru_cache(1)
def models():
    # Use the same posed geometry as the Cycles set, before instancing.
    models = []
    for m in people.figures(["crew","crew2"]):
        v = np.empty((len(m.vertices),3),'f')
        m.vertices.foreach_get('co',v.ravel())
        t = np.empty((len(m.polygons),3),'i')
        mat = np.empty(len(t),'i')
        m.polygons.foreach_get('vertices',t.ravel())
        m.polygons.foreach_get('material_index',mat)
        models.append((v.astype(float),t,mat+3))
    return models,arrays(site()),arrays(crane())


def prepare(size,quality):
    models()


def dusk(cam,size):
    w,h = size
    horizon = cam.project([0,10000,0],size)[1]
    y = (horizon-np.arange(h,dtype='f'))/cam.focal(h)
    hdr = np.empty((h,w,3),'f')
    hdr[:] = (np.array(S["look"]["zenith"])+np.exp(-abs(y[:,None])*10)*np.array(S["look"]["horizon"])*[2.2,1.32,.68])[:,None]
    # A few lines of cirrus stretch along the last strip of copper.
    u = np.arange(w,dtype='f')/cam.focal(h)+cam.forward[0]
    cloud = cv2.remap(texture(), np.broadcast_to(u*433,(h,w)).astype('f'),
                      (y[:,None]*2410+np.sin(u*4)*30).astype('f'),cv2.INTER_LINEAR,borderMode=cv2.BORDER_WRAP)
    hdr *= (1+.34*(cloud-1)*np.exp(-abs(y[:,None]-.13)*8))[...,None]
    rng = np.random.default_rng(13)
    for i in range(4):
        a = np.linspace(-1,1,4000)
        # Old, wooded mountains: long slopes, 1/f relief, a fine nap of trees. No saw teeth.
        relief = sum(np.sin(a*f*(1+.13*i)+rng.uniform(0,6.3))*.030*(7./f)**1.55 for f in (7,12,19,31,53,88,141,230,380))
        nap = np.interp(a,np.linspace(-1,1,1500),rng.normal(0,.00035,1500))
        ridges = .098-.021*i+relief*(1-.12*i)+nap
        x,z,_ = cam.project(np.c_[a*900,np.full(len(a),900),ridges*900],size)
        cv2.fillPoly(hdr,[np.rint(np.vstack([np.c_[x,z],[w*3,h*3],[-w*3,h*3]])*16).astype('i')],[(.150,.098,.108),(.082,.062,.086),(.042,.037,.060),(.018,.018,.032)][i],cv2.LINE_AA,4)
    # The town lies on the valley floor: a thin chain, dense in two places, with its own glow on the haze.
    n = 1500
    px = np.r_[rng.normal(-95,38,n//2),rng.normal(70,30,n//3),rng.uniform(-260,260,n-n//2-n//3)]
    p = np.c_[px,rng.uniform(420,620,n),1.+rng.exponential(2.4,n)]
    x,z,_ = cam.project(p,size)
    yy = (np.arange(h)-horizon)/h
    hdr += (np.exp(-abs(yy+.006)/.013)[:,None]*(.35+.65*np.exp(-((np.arange(w)/w-.34)/.2)**2)))[...,None]*[.050,.026,.010]
    brightness = (rng.uniform(.05,1.,n)**4*9*black_body(1900+2300*rng.random(n)).T).T
    glow = np.zeros_like(hdr)
    for i in np.where((x>0)&(x<w-1)&(z>0)&(z<h-1))[0]:
        glow[int(z[i]),int(x[i])] += brightness[i]*(h/1080)**2*6
    hdr += cv2.GaussianBlur(glow,(0,0),h*.0009)+.25*cv2.GaussianBlur(glow,(0,0),h*.004)
    return cv2.GaussianBlur(hdr,(0,0),h*.0015)


@lru_cache(1)
def texture():
    rng = np.random.default_rng(113)
    n = np.ones((1024,1024),'f')
    for r in [16,64,256,1024]:
        n += cv2.resize(rng.normal(0,.16,(r,r)).astype('f'),n.shape)
    return np.maximum(.15,n)


def guides(body,t,paint,crew):
    from realkit import geo
    for x,y,yaw,k in CREW:
        v,tri,mat = crew[k]
        v = v.copy()
        # The stock pose looks up. Follow the descending load around the neck,
        # easing into the coat so the helmet stays rigid with the skull.
        pitch = np.clip(np.arctan2(body[2]-1.55,np.hypot(x,y))-.39,-.98,.2)
        neck = np.clip((v[:,2]-1.39)/.10,0,1)
        angle = pitch*neck*neck*(3-2*neck)
        y0,z0 = v[:,1]-.03,v[:,2]-1.46
        v[:,1] = .03+np.cos(angle)*y0-np.sin(angle)*z0
        v[:,2] = 1.46+np.sin(angle)*y0+np.cos(angle)*z0
        if k:
            # Bend the elbows up first. Meet the paper with the palms and
            # withdraw just before the load passes the collar.
            lift = np.clip((t-S["t0"]-.38)*2.6,0,1)*np.clip((body[2]-.75)*3,0,1)
            dz = np.clip(body[2]-1.22,-.22,.65)
            # Rotate about the shoulder rather than stretching out the forearm.
            arm = np.maximum(np.clip((abs(v[:,0])-.144)*13,0,1),np.clip((v[:,1]-.145)*10,0,1))
            arm *= np.clip((v[:,2]-.95)*12,0,1)*np.clip((1.46-v[:,2])*10,0,1)
            # The far guide releases first. Bring the palms back down as
            # the load clears the hands instead of holding an empty cradle.
            drop = np.clip((.96-body[2]+.055*np.sign(x))/.55,0,1)
            angle = (lift*(.36+1.42*dz)-.64*drop*drop*(3-2*drop))*arm
            y0,z0 = v[:,1].copy(),v[:,2]-1.34
            v[:,1] = np.cos(angle)*y0-np.sin(angle)*z0+.148*arm*lift
            v[:,2] = np.sin(angle)*y0+np.cos(angle)*z0+1.34
            # Brace outside the sacks. Keep the forward boot planted while
            # the knees and hips take the shift in weight.
            back = .115+.095*(v[:,0]*np.sign(x)>0)
            v[:,1] -= back*np.clip((.79-v[:,2])/.55,0,1)
            v[:,1] += .083*lift*np.exp(-((v[:,2]-.51)/.15)**2)
            lean = np.clip((v[:,2]-.65)/.63,0,1)
            v[:,1] += lean*(.058+.264*lift)
            # Keep both hands just outside the wrapped paper.
            reach = np.sqrt(x*x+y*y)-np.sqrt(np.maximum(0.,.614**2-(v[:,2]-body[2])**2-v[:,0]**2))
            v[:,1] = np.minimum(v[:,1],reach)
        paint(v@geo.rot([0,0,1],np.radians(yaw)).T+[x,y,0],tri,mat)


def frame(t,size,quality):
    cam = camera_at(S, t)
    lamp = np.array(WORK, float)
    light = dict(S["look"], key={"dir": [.35, .9, .16], "rgb": (1.1 * np.array([1, .42, .18])).tolist()})
    light["ambient"] = (1.6 * np.array(light["ambient"])).tolist()
    # The work lamp in the picture, and a second one behind us to the left, as SHOT.md says.
    lights = [Light(lamp + [0, -.35, 0], 8 * black_body(2940), .15), Light(np.array([-6., -6.5, 3.4]), 170 * black_body(3200), .35)]
    view = world.traced("s13", build, cam, size, lights, light, t, spp=24)
    near = view.sky[..., None] < .5
    fog = near * (1 - np.exp(-.018 * np.maximum(0, np.where(np.isfinite(view.z), view.z, 0) - 9)))[..., None]
    hdr = (view.hdr + dusk(cam, size) * view.sky[..., None]) * (1 - fog) + fog * [.075, .05, .06]
    hdr = np.ascontiguousarray(hdr, np.float32)
    x, y, d = cam.project(lamp, size)
    if d > .1:
        r = cam.focal(size[1]) / d
        for row in range(-2, 3):
            for col in range(-3, 4):
                cv2.circle(hdr, (round(x + col * .053 * r), round(y + row * .054 * r)), round(.023 * r), (48., 31., 12.), -1)
    hdr *= np.clip((path_at(S["body"],t)[2]+.75)*3,0,1)
    return Frame(hdr,view.z)
