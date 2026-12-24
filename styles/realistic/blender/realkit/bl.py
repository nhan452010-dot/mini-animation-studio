"""Blender (bpy) helpers: scene reset, numpy meshes, shader node shorthand, Cycles settings, EXR passes."""

import math, os, time, warnings
import numpy as np

warnings.filterwarnings("ignore", category=DeprecationWarning)
import bpy
from mathutils import Matrix


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    c = sc.cycles
    c.device = "CPU"
    c.use_denoising = False
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.02
    c.max_bounces = 4
    c.diffuse_bounces = 2
    c.glossy_bounces = 2
    c.transmission_bounces = 2
    c.transparent_max_bounces = 16
    c.volume_bounces = 0
    c.caustics_reflective = False
    c.caustics_refractive = False
    c.sample_clamp_indirect = 6.0
    c.sample_clamp_direct = 0.0
    c.use_light_tree = False
    sc.render.film_transparent = True
    sc.render.use_persistent_data = True
    sc.view_settings.view_transform = "Raw"
    sc.render.threads_mode = "AUTO"
    return sc


# ---------------------------------------------------------------- meshes
def mesh_from_arrays(name, V, T, Q, TM=None, QM=None, attrs=None, mats=(), smooth=True):
    me = bpy.data.meshes.new(name)
    V = np.asarray(V, np.float32)
    nt, nq = len(T), len(Q)
    me.vertices.add(len(V))
    me.vertices.foreach_set("co", V.ravel())
    loops = np.concatenate([np.asarray(T, np.int32).ravel(), np.asarray(Q, np.int32).ravel()])
    me.loops.add(len(loops))
    me.loops.foreach_set("vertex_index", loops)
    starts = np.concatenate([np.arange(nt) * 3, nt * 3 + np.arange(nq) * 4]).astype(np.int32)
    me.polygons.add(nt + nq)
    me.polygons.foreach_set("loop_start", starts)
    if TM is not None:
        me.polygons.foreach_set("material_index", np.concatenate([TM, QM]).astype(np.int32))
    if smooth is True:
        me.polygons.foreach_set("use_smooth", np.ones(nt + nq, bool))
    elif smooth is not False:
        me.polygons.foreach_set("use_smooth", np.asarray(smooth, bool))
    else:
        me.polygons.foreach_set("use_smooth", np.zeros(nt + nq, bool))
    for m in mats:
        me.materials.append(m)
    for k, a in (attrs or {}).items():
        a = np.asarray(a, np.float32)
        if a.ndim == 1:
            at = me.attributes.new(k, "FLOAT", "POINT")
            at.data.foreach_set("value", a)
        elif a.shape[1] == 2:
            at = me.attributes.new(k, "FLOAT2", "POINT")
            at.data.foreach_set("vector", a.ravel())
        else:
            at = me.attributes.new(k, "FLOAT_VECTOR", "POINT")
            at.data.foreach_set("vector", a.ravel())
    me.update(calc_edges=True)
    return me


def _speed(data, velocity):
    """Metres a second per point, read by Cycles for motion blur."""
    a = data.attributes.get("velocity")
    if velocity is None:
        if a is not None:
            data.attributes.remove(a)
        return
    a = a or data.attributes.new("velocity", "FLOAT_VECTOR", "POINT")
    a.data.foreach_set("vector", np.asarray(velocity, np.float32).ravel())


def move(me, V, velocity=None):
    """New places for the vertices of a mesh."""
    me.vertices.foreach_set("co", np.asarray(V, np.float32).ravel())
    _speed(me, velocity)
    me.update()


def move_curves(curves, X=None, velocity=None):
    """The same for the points of hair curves."""
    if X is not None:
        curves.position_data.foreach_set("vector", np.asarray(X, np.float32).ravel())
    _speed(curves, velocity)
    curves.update_tag()


def mesh(name, g, mats=(), smooth=True):
    V, T, Q, TM, QM, A = g.arrays()
    return mesh_from_arrays(name, V, T, Q, TM, QM, A, mats, smooth)


def obj(name, data, M=None, col=None, lightgroup=None):
    o = bpy.data.objects.new(name, data)
    (col or bpy.context.scene.collection).objects.link(o)
    if M is not None:
        o.matrix_world = Matrix(np.asarray(M, float).tolist())
    if lightgroup:
        o.lightgroup = lightgroup
    return o


def collection(name, parent=None, exclude_render=False):
    c = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(c)
    return c


def instancer(name, protos, pts, idx, R=None, S=None, attrs=None, M=None, col=None):
    """Instance prototype objects on points through geometry nodes.
    protos: list of mesh datablocks; pts (n,3); idx (n,) prototype index; M: (n,3,3) or (n,4,4) linear parts (shear allowed)."""
    n = len(pts)
    holder = bpy.data.collections.new(name + "_protos")
    for i, p in enumerate(protos):
        o = bpy.data.objects.new(f"{name}_{i:03d}", p)
        holder.objects.link(o)
    me = bpy.data.meshes.new(name + "_pts")
    me.vertices.add(n)
    me.vertices.foreach_set("co", np.asarray(pts, np.float32).ravel())
    a = me.attributes.new("pidx", "INT", "POINT")
    a.data.foreach_set("value", np.asarray(idx, np.int32))
    if M is not None:
        M = np.asarray(M, np.float32)
        if M.shape[1] == 3:
            M4 = np.zeros((n, 4, 4), np.float32)
            M4[:, :3, :3] = M
            M4[:, 3, 3] = 1
        else:
            M4 = M
        a = me.attributes.new("xf", "FLOAT4X4", "POINT")
        a.data.foreach_set("value", M4.transpose(0, 2, 1).ravel())
    for k, v in (attrs or {}).items():
        v = np.asarray(v, np.float32)
        a = me.attributes.new(k, "FLOAT", "POINT")
        a.data.foreach_set("value", v)
    ob = obj(name, me, col=col)
    ng = bpy.data.node_groups.new(name + "_gn", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N = ng.nodes
    Lk = ng.links
    gi = N.new("NodeGroupInput")
    go = N.new("NodeGroupOutput")
    ci = N.new("GeometryNodeCollectionInfo")
    ci.inputs["Collection"].default_value = holder
    ci.inputs["Separate Children"].default_value = True
    ci.inputs["Reset Children"].default_value = True
    m2p = N.new("GeometryNodeMeshToPoints")
    Lk.new(gi.outputs[0], m2p.inputs[0])
    iop = N.new("GeometryNodeInstanceOnPoints")
    Lk.new(m2p.outputs[0], iop.inputs["Points"])
    Lk.new(ci.outputs[0], iop.inputs["Instance"])
    iop.inputs["Pick Instance"].default_value = True
    ia = N.new("GeometryNodeInputNamedAttribute")
    ia.data_type = "INT"
    ia.inputs[0].default_value = "pidx"
    Lk.new(ia.outputs[0], iop.inputs["Instance Index"])
    last = iop.outputs[0]
    if M is not None:
        # matrices: linear part applied around the instance origin
        ma = N.new("GeometryNodeInputNamedAttribute")
        ma.data_type = "FLOAT4X4"
        ma.inputs[0].default_value = "xf"
        it = (
            N.new("GeometryNodeInputInstanceTransform")
            if hasattr(bpy.types, "GeometryNodeInputInstanceTransform")
            else N.new("GeometryNodeInstanceTransform")
        )
        mm = N.new("FunctionNodeMatrixMultiply")
        Lk.new(it.outputs[0], mm.inputs[0])
        Lk.new(ma.outputs[0], mm.inputs[1])
        st = N.new("GeometryNodeSetInstanceTransform")
        Lk.new(last, st.inputs[0])
        Lk.new(mm.outputs[0], st.inputs["Transform"])
        last = st.outputs[0]
    Lk.new(last, go.inputs[0])
    md = ob.modifiers.new("gn", "NODES")
    md.node_group = ng
    return ob


# ---------------------------------------------------------------- shader nodes shorthand
class NT:
    """Tiny wrapper so that materials read like formulas."""

    def __init__(self, tree):
        self.t = tree
        self.x = 0

    def new(self, typ, **props):
        n = self.t.nodes.new(typ)
        n.location = (self.x, 0)
        self.x += 40
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def link(self, a, b):
        if isinstance(a, bpy.types.NodeSocket):
            self.t.links.new(a, b)
        elif a is not None:
            if hasattr(b, "default_value"):
                dv = b.default_value
                try:
                    n = len(dv)
                    if np.ndim(a) == 0:
                        a = (a,) * n if n == 3 else (a, a, a, 1)
                    a = tuple(a)
                    if len(a) < n:
                        a = a + (1,) * (n - len(a))
                    b.default_value = a[:n]
                except TypeError:
                    b.default_value = a if np.ndim(a) == 0 else sum(a[:3]) / 3

    def m(self, op, a=None, b=None, c=None, clamp=False):
        n = self.new("ShaderNodeMath", operation=op, use_clamp=clamp)
        for s, v in zip(n.inputs, (a, b, c)):
            self.link(v, s)
        return n.outputs[0]

    def add(self, a, b):
        return self.m("ADD", a, b)

    def sub(self, a, b):
        return self.m("SUBTRACT", a, b)

    def mul(self, a, b):
        return self.m("MULTIPLY", a, b)

    def pow(self, a, b):
        return self.m("POWER", a, b)

    def sat(self, a):
        return self.m("ADD", a, 0.0, clamp=True)

    def v(self, op, a=None, b=None, c=None, scale=None):
        n = self.new("ShaderNodeVectorMath", operation=op)
        for s, val in zip(n.inputs, (a, b, c)):
            self.link(val, s)
        if scale is not None:
            self.link(scale, n.inputs["Scale"])
        return n.outputs["Value"] if op in ("DOT_PRODUCT", "LENGTH", "DISTANCE") else n.outputs["Vector"]

    def mr(self, x, a, b, c=0.0, d=1.0, smooth=False, clamp=True):
        n = self.new("ShaderNodeMapRange", clamp=clamp, interpolation_type="SMOOTHSTEP" if smooth else "LINEAR")
        for i, val in enumerate((x, a, b, c, d)):
            self.link(val, n.inputs[i])
        return n.outputs[0]

    def mix(self, f, a, b, mode="MIX"):
        n = self.new("ShaderNodeMix", data_type="RGBA", blend_type=mode, clamp_factor=True)
        self.link(f, n.inputs[0])
        self.link(a, n.inputs[6])
        self.link(b, n.inputs[7])
        return n.outputs[2]

    def mixf(self, f, a, b):
        n = self.new("ShaderNodeMix", data_type="FLOAT")
        self.link(f, n.inputs[0])
        self.link(a, n.inputs[2])
        self.link(b, n.inputs[3])
        return n.outputs[0]

    def noise(self, vec=None, scale=5.0, detail=3.0, rough=0.5, dist=0.0, w=None, color=False, ntype="FBM", norm=True):
        n = self.new("ShaderNodeTexNoise", noise_dimensions="4D" if w is not None else "3D", noise_type=ntype, normalize=norm)
        if vec is not None:
            self.link(vec, n.inputs["Vector"])
        if w is not None:
            self.link(w, n.inputs["W"])
        self.link(scale, n.inputs["Scale"])
        self.link(detail, n.inputs["Detail"])
        self.link(rough, n.inputs["Roughness"])
        self.link(dist, n.inputs["Distortion"])
        return n.outputs["Color" if color else 0]

    def voro(self, vec=None, scale=5.0, feature="F1", rand=1.0, out="Distance", metric="EUCLIDEAN", smooth=None):
        n = self.new("ShaderNodeTexVoronoi", feature=feature)
        if feature not in ("DISTANCE_TO_EDGE", "N_SPHERE_RADIUS"):
            n.distance = metric
        if vec is not None:
            self.link(vec, n.inputs["Vector"])
        self.link(scale, n.inputs["Scale"])
        self.link(rand, n.inputs["Randomness"])
        if smooth is not None and "Smoothness" in n.inputs:
            self.link(smooth, n.inputs["Smoothness"])
        return n.outputs[out]

    def ramp(self, f, stops, interp="LINEAR"):
        n = self.new("ShaderNodeValToRGB")
        cr = n.color_ramp
        cr.interpolation = interp
        while len(cr.elements) < len(stops):
            cr.elements.new(0.5)
        for e, (p, c) in zip(cr.elements, stops):
            e.position = p
            e.color = tuple(c) + ((1,) if len(c) == 3 else ()) if np.ndim(c) else (c, c, c, 1)
        self.link(f, n.inputs[0])
        return n.outputs[0]

    def attr(self, name, kind="GEOMETRY", out="Fac"):
        n = self.new("ShaderNodeAttribute", attribute_type=kind, attribute_name=name)
        return n.outputs[out]

    def coord(self, out="Object"):
        return self.new("ShaderNodeTexCoord").outputs[out]

    def geo(self, out="Position"):
        return self.new("ShaderNodeNewGeometry").outputs[out]

    def sep(self, v):
        n = self.new("ShaderNodeSeparateXYZ")
        self.link(v, n.inputs[0])
        return n.outputs

    def comb(self, x=0.0, y=0.0, z=0.0):
        n = self.new("ShaderNodeCombineXYZ")
        for s, val in zip(n.inputs, (x, y, z)):
            self.link(val, s)
        return n.outputs[0]

    def bump(self, h, strength=0.5, dist=0.01, normal=None):
        n = self.new("ShaderNodeBump")
        self.link(h, n.inputs["Height"])
        self.link(strength, n.inputs["Strength"])
        self.link(dist, n.inputs["Distance"])
        if normal is not None:
            self.link(normal, n.inputs["Normal"])
        return n.outputs[0]

    def info(self, out="Random"):
        return self.new("ShaderNodeObjectInfo").outputs[out]

    def image(self, img, vec=None, out="Color", interp="Linear", ext="REPEAT"):
        n = self.new("ShaderNodeTexImage", image=img, interpolation=interp, extension=ext)
        if vec is not None:
            self.link(vec, n.inputs[0])
        return n.outputs[out]

    def principled(self, **kw):
        n = self.new("ShaderNodeBsdfPrincipled")
        for k, val in kw.items():
            self.link(val, n.inputs[k.replace("_", " ")])
        return n.outputs[0]

    def bsdf(self, kind, color=None, rough=None, normal=None):
        n = self.new(
            {
                "diffuse": "ShaderNodeBsdfDiffuse",
                "trans": "ShaderNodeBsdfTranslucent",
                "transp": "ShaderNodeBsdfTransparent",
                "emit": "ShaderNodeEmission",
                "glossy": "ShaderNodeBsdfAnisotropic",
            }[kind]
        )
        self.link(color, n.inputs[0])
        if rough is not None:
            self.link(rough, n.inputs["Roughness"] if kind != "emit" else n.inputs["Strength"])
        if normal is not None:
            self.link(normal, n.inputs["Normal"])
        return n.outputs[0]

    def mixs(self, f, a, b):
        n = self.new("ShaderNodeMixShader")
        self.link(f, n.inputs[0])
        self.link(a, n.inputs[1])
        self.link(b, n.inputs[2])
        return n.outputs[0]

    def adds(self, a, b):
        n = self.new("ShaderNodeAddShader")
        self.link(a, n.inputs[0])
        self.link(b, n.inputs[1])
        return n.outputs[0]

    def out(self, surf=None, disp=None, vol=None, aovs=None):
        n = self.new("ShaderNodeOutputMaterial")
        if surf is not None:
            self.link(surf, n.inputs["Surface"])
        if disp is not None:
            self.link(disp, n.inputs["Displacement"])
        if vol is not None:
            self.link(vol, n.inputs["Volume"])
        for k, val in (aovs or {}).items():
            a = self.new("ShaderNodeOutputAOV", aov_name=k)
            self.link(val, a.inputs["Value"])


def material(name, fn, **kw):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    fn(NT(m.node_tree), **kw)
    return m


# ---------------------------------------------------------------- lights / camera / render
def look(pos, target, roll=0.0):
    p = np.asarray(pos, float)
    d = np.asarray(target, float) - p
    d /= np.linalg.norm(d)
    r = np.cross(d, [0, 0, 1.0])
    r /= np.linalg.norm(r)
    u = np.cross(r, d)
    c, s = math.cos(roll), math.sin(roll)
    r, u = c * r + s * u, -s * r + c * u
    M = np.eye(4)
    M[:3, 0] = r
    M[:3, 1] = u
    M[:3, 2] = -d
    M[:3, 3] = p
    return M


def camera(M, vfov=None, lens=None, ortho=None, clip=(0.02, 20000), name="cam"):
    cam = bpy.data.cameras.new(name)
    o = obj(name, cam, M)
    cam.sensor_fit = "VERTICAL"
    cam.sensor_height = 36.0
    if ortho:
        cam.type = "ORTHO"
        cam.ortho_scale = ortho
    elif vfov:
        cam.lens = 18.0 / math.tan(math.radians(vfov) / 2)
    elif lens:
        cam.lens = lens
    cam.clip_start, cam.clip_end = clip
    bpy.context.scene.camera = o
    return o


def sun(direction_to_sun, color, strength, angle_deg=0.7, group=None, name="sun"):
    L = bpy.data.lights.new(name, "SUN")
    L.color = color
    L.energy = strength
    L.angle = math.radians(angle_deg)
    d = -np.asarray(direction_to_sun, float)
    d /= np.linalg.norm(d)
    o = obj(name, L, look((0, 0, 0), d) if abs(d[2]) < 0.999 else None, lightgroup=group)
    return o


def world_env(image=None, strength=1.0, color=(0.3, 0.45, 0.7), group=None, rotz=0.0, camera_visible=False):
    sc = bpy.context.scene
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes.clear()
    n = NT(w.node_tree)
    bg = n.new("ShaderNodeBackground")
    o = n.new("ShaderNodeOutputWorld")
    if image is not None:
        im = bpy.data.images.load(image) if isinstance(image, str) else image
        im.colorspace_settings.name = "Linear Rec.709"
        e = n.new("ShaderNodeTexEnvironment", image=im)
        tc = n.new("ShaderNodeTexCoord")
        mp = n.new("ShaderNodeMapping")
        mp.inputs["Rotation"].default_value = (0, 0, rotz)
        w.node_tree.links.new(tc.outputs["Generated"], mp.inputs[0])
        w.node_tree.links.new(mp.outputs[0], e.inputs[0])
        w.node_tree.links.new(e.outputs[0], bg.inputs[0])
    else:
        bg.inputs[0].default_value = (*color, 1)
    bg.inputs[1].default_value = strength
    w.node_tree.links.new(bg.outputs[0], o.inputs[0])
    if group:
        w.lightgroup = group
    w.cycles_visibility.camera = camera_visible
    return w


def setup_render(w, h, spp, passes=("z", "albedo", "normal"), groups=(), aovs=(), min_spp=0, threshold=0.02):
    sc = bpy.context.scene
    r = sc.render
    vl = sc.view_layers[0]
    r.resolution_x, r.resolution_y, r.resolution_percentage = int(w), int(h), 100
    c = sc.cycles
    c.samples = spp
    c.adaptive_threshold = threshold
    c.adaptive_min_samples = min_spp
    r.image_settings.media_type = "MULTI_LAYER_IMAGE"
    r.image_settings.file_format = "OPEN_EXR_MULTILAYER"
    r.image_settings.color_depth = "32"
    r.image_settings.exr_codec = "ZIP"
    vl.use_pass_z = "z" in passes
    vl.use_pass_mist = "mist" in passes
    vl.use_pass_position = "position" in passes
    vl.use_pass_vector = "vector" in passes
    vl.use_pass_object_index = "index" in passes
    vl.cycles.denoising_store_passes = "albedo" in passes
    have = {g.name for g in vl.lightgroups}
    for g in groups:
        if g not in have:
            vl.lightgroups.add(name=g)
    for a in aovs:
        x = vl.aovs.add()
        x.name = a
        x.type = "VALUE"
    return sc


def render_exr(path, frame=None):
    sc = bpy.context.scene
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if frame is not None:
        sc.frame_set(frame)
    sc.render.filepath = path
    sc.render.use_file_extension = False
    t = time.time()
    bpy.ops.render.render(write_still=True)
    return time.time() - t


def read_exr(path):
    """Read a multilayer EXR into {'Combined': (h,w,4), 'Depth': (h,w), 'Combined_sun': ...}."""
    import OpenEXR

    out = {}
    with OpenEXR.File(path, separate_channels=True) as f:
        for part in f.parts:
            chans = part.channels
            groups = {}
            for k, ch in chans.items():
                base, _, c = k.rpartition(".")
                base = base.split(".", 1)[1] if "." in base else base
                groups.setdefault(base or "Combined", {})[c] = ch.pixels
            for g, cs in groups.items():
                ks = set(cs)
                order = [c for c in "RGBA" if c in ks] or [c for c in "XYZW" if c in ks] or sorted(ks)
                a = np.stack([np.asarray(cs[c], np.float32) for c in order], -1)
                out[g] = a[..., 0] if a.shape[-1] == 1 else a
    return out


def denoised_groups(E, groups, alpha=False):
    """OIDN each light group with shared, prefiltered auxiliary passes. Returns {group: (h,w,3)} and alpha. alpha: denoise that too,
    which hair in front of the sky needs."""
    from . import oidn

    alb, nor = oidn.prefilter_aux(E["Denoising Albedo"], E["Denoising Normal"])
    out = {g: oidn.denoise_clean(E[f"Combined_{g}"], alb, nor) for g in groups}
    A = E["Combined"][..., 3]
    if alpha:
        import cv2

        near = np.ones((3, 3), np.uint8)
        solid, empty = cv2.erode(A, near) > 0.999, cv2.dilate(A, near) < 0.001  # nothing to clean there, and OIDN may leave a dot pattern
        A = oidn.denoise_clean(np.repeat(A[..., None], 3, -1), alb, nor)[..., 0]
        A = np.where(solid, 1, np.where(empty, 0, A)).astype(np.float32)
    return out, A


# ---------------------------------------------------------------- quick look
def tonemap(x, exposure=1.0):
    """Filmic curve (Hable-like ACES fit) to display sRGB, for previews."""
    x = np.maximum(np.asarray(x, np.float32) * exposure, 0)
    a, b, c, d, e = 2.51, 0.03, 2.43, 0.59, 0.14
    y = np.clip((x * (a * x + b)) / (x * (c * x + d) + e), 0, 1)
    return np.where(y <= 0.0031308, 12.92 * y, 1.055 * np.power(y, 1 / 2.4) - 0.055)


def save_png(path, x, scale=1.0):
    from PIL import Image

    im = Image.fromarray((np.clip(x, 0, 1) * 255 + 0.5).astype(np.uint8))
    if scale != 1:
        im = im.resize((int(im.width * scale), int(im.height * scale)), Image.LANCZOS)
    im.save(path)
