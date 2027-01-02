"""Workshop dimensions below are millimetres."""

import os
import sys
from functools import lru_cache

import numpy as np

from film import HERE, lens_at, sample, shot, spark_at
from kits.pyro.palette import black_body

S = shot("S01")
sys.path.insert(0, str(HERE.parents[1] / "styles/realistic/blender"))


def build():
    from realkit import bl, geo

    def solid(name, rgb, gloss=0.6, metal=0):
        return bl.material(name, lambda n: n.out(n.principled(Base_Color=(*rgb, 1), Roughness=gloss, Metallic=metal)))

    def add(mat, shape, smooth=True):
        g = geo.Geo()
        g.add(*shape)
        ob = bl.obj(mat.name, bl.mesh(mat.name, g, [mat], smooth=smooth))
        ob.scale = (0.001,) * 3
        return ob

    def pot(mat, x, y, profile):
        # Turn the outer wall up and the inner wall back down.
        a = np.arange(96) * np.pi / 48
        v = [[(x + r * np.cos(b), y + r * np.sin(b), z) for b in a] for r, z in profile]
        add(mat, (v, None, geo.grid_quads(len(v), len(a))))

    def box(mat, center, dims):
        add(mat, geo.box(*dims, center=center, bevel=0.6), False)

    def rough(name, rgb, stretch):
        def finish(n):
            p = n.v("MULTIPLY", n.coord(), stretch)
            f = n.noise(p, 1, 2, 0.62)
            albedo = n.mix(n.mr(f, 0.3, 0.72), tuple(np.array(rgb) * 0.23) + (1,), (*rgb, 1))
            n.out(n.bsdf("diffuse", albedo))

        return bl.material(name, finish)

    wood = rough("timber", (0.18, 0.071, 0.029), (0.021, 0.53, 0.48))
    brass = solid("bronze", (0.6, 0.31, 0.1), 0.32, 0.78)
    clay = solid("brazier", (0.18, 0.065, 0.03))
    stone = rough("stone", (0.23, 0.22, 0.21), (1.0, 1.0, 1.0))
    coal = bl.material("coal", lambda n: n.out(n.bsdf("diffuse", (0.037, 0.035, 0.034, 1))))
    box(wood, (0, 0, -20), (1300, 800, 40))

    box(solid("paper", (0.55, 0.41, 0.27)), (-254, 35, 8), (190, 140, 16))
    pot(clay, -420, 120, [(103, 0), (115, 94), (62, 185), (64, 192), (53, 192), (51, 160), (0, 160)])
    pot(brass, -530, 233, [(50, 0), (67, 112), (81, 187), (37, 229), (39, 251), (44, 254), (34, 254)])
    pot(stone, 290, 25, [(44, 0), (51, 8), (51, 16), (67, 69), (69, 79), (66, 82), (60, 82), (58, 79), (51, 40), (0, 38)])
    pot(coal, 290, 25, [(57, 39), (57, 59.65), (0, 59.65)])
    pot(brass, 140, 30, [(27, 0), (32, 6), (46, 16), (55, 37), (56, 41), (52, 41), (48, 26), (0, 26)])
    # Tinted transmission through the thin stream and glossy skin. Let the
    # passing light reach the bronze below the pool and return through it.
    def syrup(n, thin):
        body = n.principled(Base_Color=(0.76, 0.187, 0.008, 1), Roughness=0.17, IOR=1.49, Coat_Weight=0.52, Coat_Roughness=0.105)
        tint = (1, 0.65, 0.18, 1) if thin else (0.87, 0.37, 0.039, 1)
        glass = n.mixs(0.52 if thin else 0.33, body, n.bsdf("transp", tint))
        # The optical path shortens at the silhouette. A ray through the
        # edge loses very little light and leaves a soft coloured penumbra.
        if thin:
            path = n.new("ShaderNodeLightPath")
            chord = n.m("ABSOLUTE", n.v("DOT_PRODUCT", n.geo("Normal"), n.geo("Incoming")))
            shadow = n.bsdf("transp", n.mix(chord, (1, 1, 1, 1), (0.84, 0.67, 0.27, 1)))
            glass = n.mixs(path.outputs["Is Shadow Ray"], glass, shadow)
        n.out(glass)

    pool = bl.material("honey", lambda n: syrup(n, False))
    amber = bl.material("stream", lambda n: syrup(n, True))
    angle = np.arange(160) * np.pi / 80
    radius = np.linspace(51.8, 0, 89)[:, None]
    x, y = radius * np.cos(angle), radius * np.sin(angle)
    d = np.hypot(x - 6, y + 16)
    height = 35 + 4.2 * np.exp((radius - 52) / 1.85) + 5.5 * np.exp(-d / 5.8)
    height += 0.65 * np.cos(0.69*d) * np.exp(-d / 23)
    add(pool, (np.stack([x+140, y+30, height], 2), None, geo.grid_quads(len(radius), len(angle))))
    u = np.geomspace(1, 272, 92) - 1
    curve = np.stack([146 + 0.024*u + 0.9*np.sin(u/36), 14 + 0.017*u, 35 + u], 1)
    width = 2.18 + 1.6 * np.exp(-u/34) + 10.5 * np.exp(-u/3.8) + 0.18*np.sin(u/13)
    add(amber, geo.tube(curve, width, n=72))

    rng = np.random.default_rng(128)
    from scipy.spatial.transform import Rotation

    def scatter(name, mat, x, y, radius, height, count, needle=False):
        # Heap relief breaks the cone. A shallow, scattered skirt catches raking light.
        proto = []
        for j in range(6):
            g = geo.Geo()
            if needle:
                g.add(*geo.tube([[0, 0, -1], [0, 0, 0.65], [0, 0, 1]], [1, 1, 0.12], n=5))
            else:
                v, f = geo.icosphere(0)
                g.add(v * rng.uniform(0.63, 1.3, (len(v), 1)), f)
            proto.append(g)
        a = rng.uniform(0, 2 * np.pi, count)
        u = rng.random(count) ** 0.54
        dx, dy = np.cos(a) * u * radius, np.sin(a) * u * radius
        relief = np.sin(dx * 0.45) * np.cos(dy * 0.37) + 0.5 * np.cos(dx * 0.72 + dy * 0.24)
        if height:
            z = height * (1 - u**1.5) + 2 * relief + rng.normal(0, 1.3, count)
            z = np.maximum(z, 0.4)
            dx[z < 2] *= 1.25
            dy[z < 2] *= 1.25
        else:
            z = 59.94 + 0.24 * relief + rng.normal(0, 0.18, count)
        points = np.stack((dx + x, dy + y, z), 1)
        scales = rng.uniform(0.45, 1.55, (count, 3))
        if needle:
            scales *= [0.31, 0.31, 3.85]
        if not height:
            scales *= 0.48
        m = Rotation.random(count, random_state=rng).as_matrix() * scales[:, None, :]
        # Realise the instances in one mesh. A single BVH for tiny adjacent
        # crystals is cheaper than walking thousands of overlapping bounds.
        chosen = rng.integers(len(proto), size=count)
        bunch = geo.Geo()
        for i, g in enumerate(proto):
            take = chosen == i
            vertices = (g.V[0] @ m[take].transpose(0, 2, 1)) + points[take, None, :]
            offsets = (np.arange(take.sum()) * g.n)[:, None, None]
            bunch.add(vertices * 0.001, g.T[0] + offsets, g.Q[0] + offsets if g.Q else None)
        bl.obj(name, bl.mesh(name, bunch, [mat], smooth=False))

    yellow = (0.96, 0.76, 0.018, 1.0)
    sulphur = bl.material("sulphur", lambda n: n.out(n.mixs(0.23, n.principled(Base_Color=yellow, Roughness=0.32), n.bsdf("trans", yellow))))
    salt = solid("salt", (0.87, 0.97, 1.0), 0.31)
    pot(sulphur, -85, 19, [(50, 0), (30, 20), (10, 36), (0, 38)])
    pot(salt, 28, 17, [(46, 0), (25, 24), (10, 42), (0, 45)])
    scatter("sulphur", sulphur, -85, 19, 54, 44, 6500)
    scatter("frost", salt, 28, 17, 49, 53, 5600, True)

    # For the packed powder the ember is nearly overhead. Evaluate Lambert's
    # law on the traced facets, without a second ray into the tiny crevices.
    def powder(n):
        origin = n.new("ShaderNodeCombineXYZ")
        origin.name = "coal position"
        delta = n.v("SUBTRACT", origin.outputs[0], n.geo())
        d2 = n.v("DOT_PRODUCT", delta, delta)
        cosine = n.v("DOT_PRODUCT", n.v("NORMALIZE", delta), n.geo("Normal"))
        scale = n.new("ShaderNodeValue")
        scale.name = "coal radiance"
        e = n.m("DIVIDE", n.mul(n.sat(cosine), scale.outputs[0]), n.add(d2, 1.4e-6))
        n.out(n.bsdf("emit", (0.035, 0.019, 0.009, 1.0), e))

    powder_mat = bl.material("powder", powder)
    # The packed powder is one continuous crust, broken up by individual grains.
    n = 230
    x, y = np.meshgrid(np.linspace(-56, 56, n), np.linspace(-56, 56, n))
    height = rng.normal(59.82, 0.22, x.shape) + 0.09 * np.sin(x + y)
    v = np.stack((x + 290, y + 25, height), 2)
    v[:, :, :2] += rng.uniform(-0.16, 0.16, (n, n, 2))
    faces = geo.grid_quads(n, n, wrap_b=False)
    inside = (x * x + y * y).ravel()[faces[:, 0]] < 55**2
    add(powder_mat, (v, None, faces[inside]), False)
    scatter("dust", powder_mat, 290, 25, 55, 0, 3800)
    # Paper edges and broken ink strokes. No glyphs.
    ink = geo.Geo()
    for i in range(16):
        for j in range(20):
            for _ in range(rng.integers(2, 7)):
                x = -338 + 11 * i + rng.uniform(-3, 3)
                y = -17 + 5.6 * j + rng.uniform(-2, 2)
                ink.add(*geo.box(rng.uniform(0.25, 2), rng.uniform(0.25, 1.5), 0.15, (x, y, 16)))
    bl.obj("ink", bl.mesh("ink", ink, [coal], smooth=False)).scale = (0.001,) * 3
    box(wood, (-254, 35, 15), (2, 140, 3))
    for x in (-300, -208):
        for z in range(3, 16, 3):
            box(stone, (x, 35, z), (93, 141, 0.4))
    for z in [35, 39, 134, 138, 172, 188]:
        pot(brass, -420, 120, [(64 + max(0, 185 - z) * 0.6, z), (65 + max(0, 185 - z) * 0.6, z + 2)])
    # Fire below the clinker shines through irregular gaps. Raised faces
    # crust over first, leaving seams and the sheltered sides incandescent.
    # Cache the fissure field on the hearth once, instead of evaluating
    # multiple octaves of 3D noise for each ray through the wide lens.
    import bpy
    import cv2
    from scipy.spatial import cKDTree

    rng = np.random.default_rng(271)
    size = 768

    def grain(n):
        return cv2.resize(rng.standard_normal((n, n)).astype(np.float32), (size, size), interpolation=cv2.INTER_CUBIC)

    y, x = np.mgrid[:size, :size]
    uv = np.stack([x + 4*grain(54), y + 3*grain(62)], axis=2)
    distance = cKDTree(rng.uniform(0, size, (320, 2))).query(uv, k=2)[0]
    cracks = np.exp((distance[:, :, 0] - distance[:, :, 1]) / 3)
    ash = 0.5 + 0.11 * grain(87) + 0.09 * grain(245)
    warmth = 0.49 + 0.092 * grain(21) + 0.056 * grain(53) + 0.046 * grain(182)
    data = np.stack([ash, warmth, cracks, np.ones_like(ash)], axis=2).astype(np.float32)
    skin = bpy.data.images.new("clinker", width=size, height=size, float_buffer=True)
    skin.colorspace_settings.name = "Non-Color"
    skin.pixels.foreach_set(data.ravel())

    def surface(n):
        p = n.v("SCALE", n.v("ADD", n.geo(), (0.48, -0.06, 0)), scale=1/0.12)
        return n.sep(n.image(skin, p))

    def fire(n):
        h = surface(n)[1]
        n.out(n.bsdf("emit", n.ramp(h, [(0.37, (0.065, 0.002, 0.001)), (0.51, (1, 0.155, 0.006)), (0.65, (1, 0.73, 0.34))]), 6))

    def clinker(n):
        grey, rough, crack = surface(n)
        upper = n.sep(n.geo("Normal"))[2]
        heat = n.add(n.mul(rough, 0.82), n.mul(n.sub(1, upper), 0.28))
        heat = n.add(heat, n.mul(0.28, crack))
        ember = n.ramp(heat, [(0.3, (0.0009, 0.00045, 0.00025)), (0.48, (0.012, 0.0008, 0.0001)),
                              (0.61, (0.21, 0.009, 0.0004)), (0.75, (1, 0.13, 0.006)), (0.95, (1, 0.53, 0.1))])
        ash = n.mul(n.mr(grey, 0.45, 0.6), n.mr(heat, 0.57, 0.34))
        n.out(n.bsdf("emit", n.mix(ash, ember, (0.056, 0.046, 0.041, 1)), 2.3))

    pot(bl.material("fire", fire), -420, 120, [(52, 176), (52, 180), (0, 180)])
    lumps = geo.Geo()
    rng = np.random.default_rng(3145)
    packing = []
    v, f = geo.icosphere(1)
    for radius in [8, 6, 4.4, 3.2, 2, 1.15]:
        for _ in range(290):
            xy = rng.uniform(-51, 51, 2)
            if np.linalg.norm(xy) > 52 - radius * 0.68 or any(np.linalg.norm(xy - a) < 0.84 * (radius + b) for a, b in packing):
                continue
            packing.append((xy, radius))
            scale = rng.uniform(0.69, 1.37, (len(v), 1)) * [1, 1, rng.uniform(0.6, 1.05)]
            centre = [xy[0] - 420, xy[1] + 120, 180 + radius * rng.uniform(0.02, 0.45)]
            lumps.add(centre + radius * scale * v, f)
    add(bl.material("hearth coals", clinker), (np.vstack(lumps.V), np.vstack(lumps.T), None), False)
    shelf = bl.material("shelf", lambda n: n.out(n.bsdf("emit", (0.001, 0.0004, 0.0001, 1), 1)))
    for z in (85, 350, 620):
        box(shelf, (0, 1580, z), (2100, 301, 42))
    robe = bl.material("silk", lambda n: n.out(n.bsdf("emit", (0.00032, 0.00014, 0.00006, 1), 1)))
    for x, side in [(-562, 1), (-121, -1)]:
        pot(robe, x, 1170, [(200, -740), (141, -98), (176, 137), (159, 163), (68, 202), (62, 250)])
        pot(robe, x + side * 96, 1130, [(58, -97), (79, 43), (75, 116), (40, 162)])
        pot(robe, x + side * 39, 1170, [(48, 216), (70, 230), (87, 319), (73, 375), (54, 398), (23, 405), (35, 442), (0, 452)])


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
    scene.cycles.use_light_tree = False
    camera = bl.camera(np.eye(4), vfov=30, clip=(0.001, 6))
    camera.data.sensor_height = 0.02025 * 1000
    camera.data.dof.use_dof = True

    def lamp(name):
        return bl.obj(name, bpy.data.lights.new(name, "POINT"))

    return scene, camera, lamp("spark"), lamp("hearth")


def workshop_ember(t):
    # Keep the same luminous radius for the lens and the lamp across the lip.
    k = spark_at(S, t)
    k["r"] *= sample([1.8, 2.1, 2.3, 2.45, 2.58, 3.35], [1, 1.15, 1.44, 1.66, 1.68, 1], t)
    return k


def trace(t, cam, size, quality):
    from realkit import bl, oidn

    scene, camera, spark, fire = stage()
    camera.matrix_world = bl.Matrix(np.column_stack((cam.right, cam.up, -cam.forward)).tolist()).to_4x4()
    camera.location = cam.pos
    focus, stop = lens_at(S, t)
    # Let the aperture scatter the hot coals behind the falling ember.
    stop *= sample([0.85, 1.35, 2.6, 3.7], [1, 0.3, 0.3, 1], t)
    camera.data.lens = cam.focal(1080) * camera.data.sensor_height / 1080
    camera.data.dof.focus_distance = focus
    camera.data.dof.aperture_fstop = camera.data.lens / (1000 * stop)
    k = workshop_ember(t)
    spark.location = k["pos"]
    spark.data.energy = 3.6 * np.pi * 40 * np.pi * k["r"] ** 2 * S["look"]["sparkLight"]
    spark.data.color = black_body(k["kelvin"]) ** 0.43
    spark.data.shadow_soft_size = k["r"]
    # The eye opens as the lamp recedes from the bench.
    spark.data.energy *= np.interp(k["pos"][2], [0.06, 0.09, 0.15, 0.32], [0.19, 1, 2.5, 1])
    import bpy

    nodes = bpy.data.materials["powder"].node_tree.nodes
    for i, value in enumerate(k["pos"]):
        nodes["coal position"].inputs[i].default_value = value
    nodes["coal radiance"].outputs[0].default_value = spark.data.energy / (4 * np.pi**2)
    cue = S["pyro"][0]
    fire.location = np.array(cue["pos"]) + [0, 0, 0.035]
    fire.data.energy = 5 * np.pi * cue["power"] * np.clip(1 - (t - cue["t1"]), 0, 1)
    fire.data.color = (1, 0.19, 0.035)
    fire.data.shadow_soft_size = cue["width"] * 0.45
    bl.setup_render(*size, {"look": 4, "draft": 8, "final": 24}[quality])
    scene.render.image_settings.exr_codec = "NONE"
    path = HERE / "out" / f"workshop-{os.getpid()}.exr"
    bl.render_exr(str(path))
    pic = bl.read_exr(str(path))
    path.unlink()
    # Far wall has only the reflected furnace light. Coverage through the
    # aperture is already in alpha, so empty rays need no wall intersections.
    rgba = pic["Combined"]
    lit = rgba[..., :3] + (1 - rgba[..., 3:]) * np.array([0.019, 0.005, 0.0017], np.float32)
    rgb = oidn.denoise(lit, pic["Denoising Albedo"], pic["Denoising Normal"], prefilter=False)
    # Deepen the toe in the backlit hearth before adding the air and sharp ember.
    contrast = sample([1, 1.4, 2.7, 3.45], [0, 1, 1, 0], t)
    if contrast:
        red = np.maximum(rgb[..., 0], 0)
        gain = (0.12 + 1.65 * red**2 / (red**2 + 0.68**2))
        rgb *= 1 + contrast * (gain[..., None] * np.array([1, 0.83, 0.62], np.float32) - 1)
    return rgb.clip(0), pic["Depth"]
