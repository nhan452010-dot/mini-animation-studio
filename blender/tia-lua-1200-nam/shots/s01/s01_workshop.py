"""Workshop dimensions below are millimetres."""
import os
import sys
from functools import lru_cache

import numpy as np

from film import HERE, lens_at, shot, spark_at
from kits.pyro.palette import black_body

S = shot("S01")
sys.path.insert(0, str(HERE.parents[1] / "styles/realistic/blender"))


def build():
    from realkit import bl, geo

    def solid(name, rgb, gloss=.6, metal=0):
        return bl.material(name, lambda n: n.out(n.principled(Base_Color=(*rgb,1), Roughness=gloss, Metallic=metal)))

    def add(mat, shape, smooth=True):
        g = geo.Geo()
        g.add(*shape)
        ob = bl.obj(mat.name, bl.mesh(mat.name, g, [mat], smooth=smooth))
        ob.scale = (.001,)*3
        return ob

    def pot(mat, x, y, profile):
        # Turn the outer wall up and the inner wall back down.
        a = np.arange(96)*np.pi/48
        v = [[(x+r*np.cos(b), y+r*np.sin(b), z) for b in a] for r,z in profile]
        add(mat, (v, None, geo.grid_quads(len(v),len(a))))

    def box(mat, center, dims):
        add(mat, geo.box(*dims, center=center, bevel=.6), False)

    def rough(name, rgb, stretch):
        def finish(n):
            p = n.v("MULTIPLY",n.coord(),stretch)
            f = n.noise(p,1,4,.62,.4)
            albedo = n.mix(n.mr(f,.3,.72),tuple(np.array(rgb)*.23)+(1,),(*rgb,1))
            n.out(n.principled(Base_Color=albedo, Roughness=.68, Normal=n.bump(f,.48,.00042)))
        return bl.material(name,finish)
    wood = rough("timber",(.18,.071,.029),(.021,.53,.48))
    brass = solid("bronze", (.6,.31,.1),.32,.78)
    clay = solid("brazier", (.18,.065,.03))
    stone = rough("stone", (.23,.22,.21), (1.,1.,1.))
    coal = solid("coal", (.035,.033,.032))
    box(wood, (0,0,-20), (1300,800,40))
    box(bl.material("reflected fire", lambda n: n.out(n.bsdf("emit",(1,.28,.09,1),.018))), (0,1800,450), (3000,20,2000))
    box(solid("paper", (.55,.41,.27)), (-254,35,8), (190,140,16))
    pot(clay,-420,120,[(103,0),(115,94),(62,185),(64,192),(53,192),(51,160),(0,160)])
    pot(brass,-530,233,[(50,0),(67,112),(81,187),(37,229),(39,251),(44,254),(34,254)])
    pot(stone,290,25,[(44,0),(51,8),(51,16),(67,69),(69,79),(66,82),(60,82),(58,79),(51,40),(0,38)])
    pot(coal,290,25,[(57,39),(57,60),(0,60)])
    pot(brass,140,30,[(27,0),(32,6),(46,16),(55,37),(56,41),(52,41),(48,26),(0,26)])
    honey = solid("honey", (.78,.24,.009),.15,.35)
    pot(honey,140,30,[(52,30),(52,38),(50,36),(47,35),(40,35),(30,35.25),(25,36),(20,35),(15,35),(10,36),(0,38)])
    pot(honey,149,28,[(16,35),(9,37),(5,40),(3,49),(2.8,56),(3.4,70),(2.55,81),(2,116),(2.3,128),(2,154),(3,306)])
    rng = np.random.default_rng(128)
    from scipy.spatial.transform import Rotation

    def scatter(name, mat, x, y, radius, height, count, needle=False):
        # Heap relief breaks the cone. A shallow, scattered skirt catches raking light.
        proto = []
        for j in range(6):
            g = geo.Geo()
            if needle:
                g.add(*geo.tube([[0,0,-1],[0,0,.65],[0,0,1]], [1,1,.12], n=5))
            else:
                v, f = geo.icosphere(0)
                g.add(v*rng.uniform(.63,1.3,(len(v),1)), f)
            proto.append(bl.mesh(name+str(j),g,[mat],smooth=False))
        a = rng.uniform(0,2*np.pi,count)
        u = rng.random(count)**.54
        dx,dy = np.cos(a)*u*radius, np.sin(a)*u*radius
        relief = np.sin(dx*.45)*np.cos(dy*.37)+.5*np.cos(dx*.72+dy*.24)
        if height:
            z = height*(1-u**1.5) + 2*relief + rng.normal(0,1.3,count)
            z = np.maximum(z,.4)
            dx[z<2] *= 1.25
            dy[z<2] *= 1.25
        else:
            z = 59.5 + .35*relief + rng.normal(0,.18,count)
        points = np.stack((dx+x,dy+y,z),1)
        scales = rng.uniform(.45,1.55,(count,3))
        if needle:
            scales *= [.37,.38,3.1]
        if not height:
            scales *= .48
        m = Rotation.random(count, random_state=rng).as_matrix()*scales[:,None,:]
        bl.instancer(name,proto,points*.001,rng.integers(6,size=count),M=m*.001)

    yellow = (.96,.76,.018,1.)
    sulphur = bl.material("sulphur", lambda n: n.out(n.mixs(.23,n.principled(Base_Color=yellow,Roughness=.32),n.bsdf("trans",yellow))))
    salt = solid("salt", (.76,.84,1.), .22)
    pot(sulphur,-85,19,[(50,0),(30,20),(10,36),(0,38)])
    pot(salt,28,17,[(46,0),(25,24),(10,42),(0,45)])
    scatter("sulphur",sulphur,-85,19,54,44,6500)
    scatter("frost",salt,28,17,49,53,5600,True)
    scatter("dust",coal,290,25,55,0,9400)
    # Paper edges and broken ink strokes. No glyphs.
    ink = geo.Geo()
    for i in range(16):
        for j in range(20):
            for _ in range(rng.integers(2,7)):
                x = -338+11*i+rng.uniform(-3,3)
                y = -17+5.6*j+rng.uniform(-2,2)
                ink.add(*geo.box(rng.uniform(.25,2),rng.uniform(.25,1.5),.15,(x,y,16)))
    bl.obj("ink",bl.mesh("ink",ink,[coal],smooth=False)).scale = (.001,)*3
    box(wood,(-254,35,15),(2,140,3))
    for x in (-300,-208):
        for z in range(3,16,3):
            box(stone,(x,35,z),(93,141,.4))
    for z in [35,39,134,138,172,188]:
        pot(brass,-420,120,[(64+max(0,185-z)*.6,z),(65+max(0,185-z)*.6,z+2)])
    pot(bl.material("fire", lambda n: n.out(n.bsdf("emit",(1,.24,.035,1),3))),-420,120,[(52,176),(52,180),(0,180)])
    for z in (85,350,620):
        box(wood, (0,1580,z), (2100,301,42))
    for x, side in [(-635,1),(-53,-1)]:
        pot(coal,x,1170,[(251,-650),(169,175),(222,390),(192,441),(73,492),(68,546)])
        pot(coal,x+side*43,1170,[(56,500),(90,585),(92,663),(62,705),(22,717),(31,750),(0,760)])


@lru_cache(1)
def stage():
    import bpy
    from realkit import bl
    scene = bl.reset()
    scene.cycles.max_bounces = 0
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 4
    build()
    camera = bl.camera(np.eye(4), vfov=30, clip=(.001,6))
    camera.data.sensor_height = .02025*1000
    camera.data.dof.use_dof = True
    def lamp(name):
        return bl.obj(name,bpy.data.lights.new(name,"POINT"))
    return scene,camera,lamp("spark"),lamp("hearth")


def trace(t, cam, size, quality):
    from realkit import bl, oidn
    scene,camera,spark,fire = stage()
    camera.matrix_world = bl.Matrix(np.column_stack((cam.right,cam.up,-cam.forward,cam.pos)).tolist()).to_4x4()
    camera.location = cam.pos
    focus, stop = lens_at(S,t)
    camera.data.lens = cam.focal(1080)*camera.data.sensor_height/1080
    camera.data.dof.focus_distance = focus
    camera.data.dof.aperture_fstop = camera.data.lens/(1000*stop)
    k = spark_at(S,t)
    spark.location = k["pos"]
    spark.data.energy = 2.6*np.pi*40*np.pi*k["r"]**2*S["look"]["sparkLight"]
    spark.data.color = black_body(k["kelvin"])**.53
    spark.data.shadow_soft_size = k["r"]
    cue = S["pyro"][0]
    fire.location = np.array(cue["pos"])+[0,0,.035]
    fire.data.energy = 6*np.pi*cue["power"]
    fire.data.color = (1,.19,.035)
    fire.data.shadow_soft_size = cue["width"]*.45
    bl.setup_render(*size, {"look":4,"draft":8,"final":24}[quality])
    scene.render.image_settings.exr_codec = "NONE"
    path = HERE/"out"/f"workshop-{os.getpid()}.exr"
    bl.render_exr(str(path))
    pic = bl.read_exr(str(path))
    path.unlink()
    rgb = oidn.denoise(pic["Combined"][...,:3].copy(),pic["Denoising Albedo"],pic["Denoising Normal"],prefilter=False)
    return rgb.clip(0), pic["Depth"]
