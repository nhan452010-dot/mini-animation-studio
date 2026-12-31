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
            f = n.noise(p,1,2,.62)
            albedo = n.mix(n.mr(f,.3,.72),tuple(np.array(rgb)*.23)+(1,),(*rgb,1))
            n.out(n.bsdf("diffuse",albedo))
        return bl.material(name,finish)
    wood = rough("timber",(.18,.071,.029),(.021,.53,.48))
    brass = solid("bronze", (.6,.31,.1),.32,.78)
    clay = solid("brazier", (.18,.065,.03))
    stone = rough("stone", (.23,.22,.21), (1.,1.,1.))
    coal = bl.material("coal",lambda n:n.out(n.bsdf("diffuse",(.037,.035,.034,1))))
    box(wood, (0,0,-20), (1300,800,40))
    box(bl.material("reflected fire", lambda n: n.out(n.bsdf("emit",(1,.28,.09,1),.018))), (0,1800,450), (3000,20,2000))
    box(solid("paper", (.55,.41,.27)), (-254,35,8), (190,140,16))
    pot(clay,-420,120,[(103,0),(115,94),(62,185),(64,192),(53,192),(51,160),(0,160)])
    pot(brass,-530,233,[(50,0),(67,112),(81,187),(37,229),(39,251),(44,254),(34,254)])
    pot(stone,290,25,[(44,0),(51,8),(51,16),(67,69),(69,79),(66,82),(60,82),(58,79),(51,40),(0,38)])
    pot(coal,290,25,[(57,39),(57,59.65),(0,59.65)])
    pot(brass,140,30,[(27,0),(32,6),(46,16),(55,37),(56,41),(52,41),(48,26),(0,26)])
    honey = solid("honey", (.96,.28,.008),.235,.5)
    pot(honey,140,30,[(52,30),(52,39),(51,38),(49,36),(46,35),(38,35),(36,36),(33,37),(29,35),(23,35),(19,37),(15,35),(10,37),(0,38)])
    pot(honey,146,14,[(16,35),(9,37),(5,40),(4,49),(3.2,56),(3.6,70),(2.95,81),(2,116),(2.3,128),(2,154),(3,306)])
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
            proto.append(g)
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
            z = 59.94 + .24*relief + rng.normal(0,.18,count)
        points = np.stack((dx+x,dy+y,z),1)
        scales = rng.uniform(.45,1.55,(count,3))
        if needle:
            scales *= [.31,.31,3.85]
        if not height:
            scales *= .48
        m = Rotation.random(count, random_state=rng).as_matrix()*scales[:,None,:]
        # Realise the instances in one mesh. A single BVH for tiny adjacent
        # crystals is cheaper than walking thousands of overlapping bounds.
        chosen = rng.integers(len(proto),size=count)
        bunch = geo.Geo()
        for i,g in enumerate(proto):
            take = chosen==i
            vertices = (g.V[0] @ m[take].transpose(0,2,1))+points[take,None,:]
            offsets = (np.arange(take.sum())*g.n)[:,None,None]
            bunch.add(vertices*.001,g.T[0]+offsets,g.Q[0]+offsets if g.Q else None)
        bl.obj(name,bl.mesh(name,bunch,[mat],smooth=False))

    yellow = (.96,.76,.018,1.)
    sulphur = bl.material("sulphur", lambda n: n.out(n.mixs(.23,n.principled(Base_Color=yellow,Roughness=.32),n.bsdf("trans",yellow))))
    salt = solid("salt", (.87,.97,1.), .31)
    pot(sulphur,-85,19,[(50,0),(30,20),(10,36),(0,38)])
    pot(salt,28,17,[(46,0),(25,24),(10,42),(0,45)])
    scatter("sulphur",sulphur,-85,19,54,44,6500)
    scatter("frost",salt,28,17,49,53,5600,True)
    scatter("dust",coal,290,25,55,0,17400)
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
    shelf = solid("shelf",(.09,.035,.012))
    for z in (85,350,620):
        box(shelf, (0,1580,z), (2100,301,42))
    robe = bl.material("silk", lambda n:n.out(n.bsdf("diffuse",(.015,.012,.012,1))))
    for x, side in [(-562,1),(-121,-1)]:
        pot(robe,x,1170,[(200,-740),(141,-98),(176,137),(159,163),(68,202),(62,250)])
        pot(robe,x+side*96,1130,[(58,-97),(79,43),(75,116),(40,162)])
        pot(robe,x+side*39,1170,[(48,216),(70,230),(87,319),(73,375),(54,398),(23,405),(35,442),(0,452)])


@lru_cache(1)
def stage():
    import bpy
    from realkit import bl
    scene = bl.reset()
    scene.cycles.max_bounces = 0
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 4
    build()
    # Point sources represent the radiance from the coals and the passing spark.
    # Do not sample the glowing hearth liner or the spill on the back wall again.
    for mat in bpy.data.materials:
        mat.cycles.emission_sampling = "NONE"
    scene.cycles.use_light_tree = True
    camera = bl.camera(np.eye(4), vfov=30, clip=(.001,6))
    camera.data.sensor_height = .02025*1000
    camera.data.dof.use_dof = True
    def lamp(name):
        return bl.obj(name,bpy.data.lights.new(name,"POINT"))
    return scene,camera,lamp("spark"),lamp("hearth")


def trace(t, cam, size, quality):
    from realkit import bl, oidn
    scene,camera,spark,fire = stage()
    camera.matrix_world = bl.Matrix(np.column_stack((cam.right,cam.up,-cam.forward)).tolist()).to_4x4()
    camera.location = cam.pos
    focus, stop = lens_at(S,t)
    camera.data.lens = cam.focal(1080)*camera.data.sensor_height/1080
    camera.data.dof.focus_distance = focus
    camera.data.dof.aperture_fstop = camera.data.lens/(1000*stop)
    k = spark_at(S,t)
    spark.location = k["pos"]
    spark.data.energy = 3.6*np.pi*40*np.pi*k["r"]**2*S["look"]["sparkLight"]
    spark.data.color = black_body(k["kelvin"])**.43
    spark.data.shadow_soft_size = k["r"]
    # The eye opens as the lamp recedes from the bench.
    spark.data.energy *= np.interp(k["pos"][2],[.06,.09,.15,.32],[.19,1,2.5,1])
    cue = S["pyro"][0]
    fire.location = np.array(cue["pos"])+[0,0,.035]
    fire.data.energy = 5*np.pi*cue["power"]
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
