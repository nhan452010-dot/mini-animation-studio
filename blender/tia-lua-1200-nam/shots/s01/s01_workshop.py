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

    wood = solid("timber", (.14,.055,.025))
    brass = solid("bronze", (.6,.31,.1),.32,.78)
    clay = solid("brazier", (.18,.065,.03))
    stone = solid("stone", (.18,.17,.15))
    coal = solid("coal", (.035,.033,.032))
    box(wood, (0,0,-20), (1300,800,40))
    box(wood, (0,1800,450), (3000,20,2000))
    box(solid("paper", (.55,.41,.27)), (-254,35,8), (190,140,16))
    pot(clay,-420,120,[(103,0),(115,94),(62,185),(64,192),(53,192),(51,160),(0,160)])
    pot(brass,-530,233,[(50,0),(67,112),(81,187),(37,229),(39,251),(44,254),(34,254)])
    pot(stone,290,25,[(44,0),(51,8),(51,16),(67,69),(69,79),(66,82),(60,82),(58,79),(51,40),(0,38)])
    pot(coal,290,25,[(57,39),(57,60),(0,60)])
    pot(brass,140,30,[(27,0),(32,6),(46,16),(55,37),(56,41),(52,41),(48,26),(0,26)])
    honey = solid("honey", (.48,.12,.005),.18)
    pot(honey,140,30,[(52,30),(52,38),(50,36),(47,35),(0,35)])
    pot(honey,149,28,[(12,35),(5,39),(3,52),(2,306)])
    pot(solid("sulphur", (.83,.65,.028)),-85,31,[(53,0),(12,42),(0,45)])
    pot(solid("salt", (.8,.83,.9)),28,28,[(48,0),(10,51),(0,53)])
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
    rgb = oidn.denoise(pic["Combined"][...,:3].copy(),pic["Denoising Albedo"],pic["Denoising Normal"])
    return rgb.clip(0), pic["Depth"]
