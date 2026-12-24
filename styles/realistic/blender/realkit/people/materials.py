"""Cycles materials of people: skin with light scattering below the surface, wet eyes, hair, teeth."""

import bpy
from .. import bl


def _image(path, colour):
    im = bpy.data.images.load(path, check_existing=True)
    im.colorspace_settings.name = "sRGB" if colour else "Non-Color"
    return im


def skin(name, colour, relief, uv="uv", scatter=0.0016, rough=0.52, wet=0.0, fade=False):
    """Skin from painted textures (see skin.textures). wet: 0 dry, 1 sweating. fade: clear where the attribute "fade" is 0."""

    def build(n):
        at = n.new("ShaderNodeUVMap", uv_map=uv).outputs[0]
        col = n.image(_image(colour, True), at, interp="Cubic")
        r = n.sep(n.image(_image(relief, False), at, interp="Cubic"))
        shine = n.sat(n.add(r[1], wet))
        height = n.mul(n.sub(r[0], 0.5), 0.001)
        bump = n.bump(height, 1.0, 1.0)
        surface = n.principled(
            Base_Color=col,
            Roughness=n.mixf(shine, rough, 0.40),
            Subsurface_Weight=1.0,
            Subsurface_Radius=(1.0, 0.36, 0.20),
            Subsurface_Scale=scatter,
            Subsurface_Anisotropy=0.7,
            Specular_IOR_Level=0.42,
            Coat_Weight=n.mul(shine, 0.08),
            Coat_Roughness=0.24,
            Normal=bump,
        )
        if fade:  # the edge casts no shadow, or it would darken the skin that shows through it
            seen = n.new("ShaderNodeLightPath").outputs["Is Camera Ray"]
            k = n.attr("fade")
            k = n.mixf(seen, n.m("GREATER_THAN", k, 0.995), k)
            surface = n.mixs(k, n.bsdf("transp", (1, 1, 1)), surface)
        n.out(surface)

    return bl.material(name, build)


def eye(name, iris=(0.10, 0.045, 0.018)):
    """Two materials: the white of the eye with a clear cornea in front, and the iris behind it. Attribute "ang": degrees from the gaze."""

    def white(n):
        ang, p = n.attr("ang"), n.attr("rest", out="Vector")
        out = n.mr(ang, 24, 75)
        veins = n.mr(n.m("ABSOLUTE", n.sub(n.noise(p, 210, 4, 0.6, 1.2), 0.5)), 0.0, 0.035, 1, 0)
        col = n.mix(n.mul(veins, n.mul(out, 0.55)), n.mix(out, (0.70, 0.66, 0.62), (0.60, 0.47, 0.41)), (0.50, 0.13, 0.09))
        ball = n.principled(
            Base_Color=col, Roughness=0.35, Subsurface_Weight=0.3, Subsurface_Radius=(1, 0.5, 0.4), Subsurface_Scale=0.002,
            Coat_Weight=1.0, Coat_Roughness=0.07, Coat_IOR=1.38,
        )  # fmt: skip
        f = n.new("ShaderNodeFresnel")
        f.inputs["IOR"].default_value = 1.38
        clear = n.mixs(f.outputs[0], n.bsdf("transp", (1, 1, 1)), n.bsdf("glossy", (1, 1, 1), 0.07))
        n.out(n.mixs(n.mr(ang, 20.5, 24.0, smooth=True), clear, ball))

    def behind(n):
        ang, turn = n.attr("ang"), n.attr("turn")
        fibre = n.noise(n.comb(n.mul(turn, 14.0), n.mul(ang, 0.06), 0), 1.0, 3, 0.6)
        ring = n.mr(ang, 7.5, 12.5, 1, 0, smooth=True)
        col = n.mix(ring, iris, tuple(min(1, 2.6 * c) for c in iris))
        col = n.mix(n.mr(fibre, 0.35, 0.7), n.mix(0.45, col, (0, 0, 0)), col)
        col = n.mix(n.mr(ang, 16.5, 21.5, smooth=True), col, (0.012, 0.009, 0.008))
        col = n.mix(n.mr(ang, 6.6, 7.4, 1, 0, smooth=True), col, (0.002, 0.002, 0.002))
        n.out(n.principled(Base_Color=col, Roughness=0.5, Specular_IOR_Level=0.2))

    return bl.material(name + "_white", white), bl.material(name + "_iris", behind)


def tear(name):
    def build(n):
        f = n.new("ShaderNodeFresnel")
        f.inputs["IOR"].default_value = 1.33
        n.out(n.mixs(f.outputs[0], n.bsdf("transp", (1, 1, 1)), n.bsdf("glossy", (1, 1, 1), 0.04)))

    return bl.material(name, build)


def flesh(name, colour, rough=0.25, scatter=0.002, grain=0.0):
    """Gums, tongue, the inside of the mouth, teeth."""

    def build(n):
        p = n.attr("rest", out="Vector")
        h = n.mul(n.noise(p, 900, 2), 0.0004 * grain)
        n.out(
            n.principled(
                Base_Color=colour, Roughness=rough, Subsurface_Weight=0.6, Subsurface_Radius=(1, 0.4, 0.25), Subsurface_Scale=scatter,
                Coat_Weight=0.7, Coat_Roughness=0.08, Normal=n.bump(h, 1.0, 1.0),
            )
        )  # fmt: skip

    return bl.material(name, build)


def hair(name, colour=(0.012, 0.009, 0.008), rough=0.30, grey=0.0):
    """Strands. colour: the reflected colour of one lock; grey: share of white strands."""

    def build(n):
        own = n.attr("own")
        c = n.mix(n.mr(own, 0, 1), tuple(0.7 * x for x in colour), tuple(1.5 * x for x in colour))
        if grey:
            c = n.mix(n.m("LESS_THAN", n.m("FRACT", n.mul(own, 13.7)), grey), c, (0.55, 0.53, 0.50))
        h = n.new("ShaderNodeBsdfHairPrincipled", parametrization="COLOR")
        n.link(c, h.inputs["Color"])
        n.link(rough, h.inputs["Roughness"])
        n.link(0.35, h.inputs["Radial Roughness"])
        n.link(0.15, h.inputs["Random Roughness"])
        n.link(own, h.inputs["Random"])
        n.out(h.outputs[0])

    return bl.material(name, build)
