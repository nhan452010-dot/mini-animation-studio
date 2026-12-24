"""Materials of the delta: weathered wood, painted planks, tin, bamboo, tarps, produce, palm leaves. A Kit makes those that a scene
asks for, by name."""

import os
import bpy
import numpy as np
from .. import bl
from ..native import WORK
from . import paint


def c4(c, k=1.0):
    return tuple(float(x) * k for x in c[:3]) + (1.0,)


def wood(name, dark=(0.075, 0.048, 0.030), light=(0.27, 0.185, 0.115), grey=0.35, scale=1.0, rough=0.72, plank=0.0, wet=False):
    """Weathered timber; grain runs along the 'uvw' x axis. plank: board width in metres along uvw y (0 = none)."""

    def f(n):
        p = n.attr("uvw", out="Vector")
        s = n.sep(p)
        q = n.v("ADD", p, n.comb(0, 0, n.mul(n.info(), 37.0)))
        g = n.noise(n.v("MULTIPLY", q, (1.6 * scale, 42 * scale, 42 * scale)), 1.0, 5, 0.62, 0.4)
        b = n.noise(q, 1.7, 4, 0.6)
        fine = n.noise(n.v("MULTIPLY", q, (9.0, 240.0, 240.0)), 1.0, 2, 0.5)
        c = n.mix(n.mr(g, 0.28, 0.74), c4(dark), c4(light))
        gr = tuple(np.mean(light) * 0.95 * np.array([1.0, 0.97, 0.90]))
        c = n.mix(n.mul(n.mr(b, 0.35, 0.70), grey), c, n.mix(n.mr(g, 0.3, 0.7), c4(gr, 0.55), c4(gr, 1.25)))
        h = n.add(n.mul(g, 0.7), n.mul(fine, 0.3))
        if plank:
            k = n.m("DIVIDE", s[1], plank)
            fr = n.m("FRACT", k)
            e = n.m("MINIMUM", fr, n.sub(1.0, fr))
            wn = n.new("ShaderNodeTexWhiteNoise", noise_dimensions="1D")
            n.link(n.m("FLOOR", k), wn.inputs["W"])
            r = wn.outputs["Value"]
            c = n.mix(1.0, c, n.mix(r, (0.62, 0.62, 0.62, 1), (1.18, 1.14, 1.08, 1)), "MULTIPLY")
            seam = n.mr(e, 0.012, 0.05)
            c = n.mix(seam, (0.018, 0.013, 0.009, 1), c)
            h = n.add(h, n.mul(seam, 1.6))
        if wet:  # tarred and slimy at the waterline, mud above it, black runs from the seams
            z = n.sep(n.coord("Object"))[2]
            jag = n.noise(n.v("MULTIPLY", q, (3.0, 1.0, 1.0)), 1.6, 5, 0.7)
            st = n.noise(n.v("MULTIPLY", q, (7.0, 0.55, 7.0)), 1.0, 4, 0.62)
            c = n.mix(n.mul(n.mr(st, 0.54, 0.72), 0.62), c, (0.016, 0.014, 0.012, 1))
            c = n.mix(n.mul(n.mr(n.add(z, n.mul(n.sub(jag, 0.5), 0.9)), 0.62, 0.18), 0.55), c, (0.105, 0.080, 0.050, 1))
            w = n.mr(n.add(z, n.mul(n.sub(jag, 0.5), 0.30)), 0.15, 0.27)
            c = n.mix(w, n.mix(0.86, c, (0.010, 0.010, 0.009, 1)), c)
            ro = n.mixf(w, 0.30, rough)
        else:
            ro = rough
        n.out(n.principled(Base_Color=c, Roughness=ro, Specular_IOR_Level=0.35, Normal=n.bump(h, 0.55, 0.004)))

    return bl.material(name, f)


def painted(name, col, under=(0.17, 0.115, 0.07), wear=0.5, plank=0.16, rough=0.45, wet=True, band=None, fade=0.35, bow=None):
    """Oil paint on planks, chipped and faded, darker and slimy at the waterline. band: list of (metres below gunwale lo, hi, colour). bow: (metres from the stern, slant, colour, edge colour)."""

    def f(n):
        p = n.attr("uvw", out="Vector")
        s = n.sep(p)
        q = n.v("ADD", p, n.comb(0, 0, n.mul(n.info(), 37.0)))
        g = n.noise(n.v("MULTIPLY", q, (2.2, 34.0, 34.0)), 1.0, 5, 0.62, 0.4)
        b = n.noise(q, 2.1, 5, 0.62)
        chips = n.noise(n.v("MULTIPLY", q, (5.0, 16.0, 16.0)), 1.0, 7, 0.74, 0.3)
        streak = n.noise(n.v("MULTIPLY", q, (9.0, 0.8, 9.0)), 1.0, 4, 0.6)
        c = c4(col)
        for lo, hi, cc in band or ():
            t = n.mul(n.m("GREATER_THAN", s[1], lo), n.m("LESS_THAN", s[1], hi))
            c = n.mix(t, c, c4(cc))
        if bow:
            e = n.sub(n.sub(s[0], bow[0]), n.mul(s[1], bow[1]))
            c = n.mix(n.m("GREATER_THAN", e, -0.09), c, c4(bow[3]))
            c = n.mix(n.m("GREATER_THAN", e, 0.0), c, c4(bow[2]))
        c = n.mix(n.mul(n.mr(b, 0.3, 0.75), fade), c, n.mix(0.5, c, (0.55, 0.52, 0.46, 1)))
        c = n.mix(n.mul(n.mr(streak, 0.52, 0.75), 0.38), c, (0.07, 0.055, 0.04, 1))
        w = n.mix(n.mr(g, 0.3, 0.7), c4(under, 0.5), c4(under, 1.3))
        ch = n.mr(chips, 0.70 - 0.28 * wear, 0.74 - 0.28 * wear)
        c = n.mix(ch, c, w)
        h = n.add(n.mul(g, 0.35), n.mul(n.sub(1.0, ch), 0.45))
        k = n.m("DIVIDE", s[1], plank)
        fr = n.m("FRACT", k)
        e = n.m("MINIMUM", fr, n.sub(1.0, fr))
        seam = n.mr(e, 0.008, 0.045)
        c = n.mix(seam, n.mix(0.75, c, (0.02, 0.016, 0.012, 1)), c)
        h = n.add(h, n.mul(seam, 1.4))
        ro = n.mixf(ch, rough, 0.8)
        if wet:
            z = n.sep(n.coord("Object"))[2]
            w2 = n.mr(n.add(z, n.mul(n.sub(chips, 0.5), 0.22)), 0.06, 0.34)
            c = n.mix(w2, n.mix(0.80, c, (0.030, 0.030, 0.017, 1)), c)
            ro = n.mixf(n.mr(z, 0.03, 0.14), 0.22, ro)
        n.out(n.principled(Base_Color=c, Roughness=ro, Specular_IOR_Level=0.42, Normal=n.bump(h, 0.5, 0.004)))

    return bl.material(name, f)


def tin(name, col=(0.42, 0.43, 0.43), rust=0.5, paint=0.0):
    """Corrugated sheet: zinc, dull paint, rust streaks along the slope (uvw y)."""

    def f(n):
        p = n.v("ADD", n.attr("uvw", out="Vector"), n.comb(0, 0, n.mul(n.info(), 19.0)))
        s = n.noise(n.v("MULTIPLY", p, (7.0, 0.9, 7.0)), 1.0, 5, 0.65)
        b = n.noise(p, 1.3, 5, 0.65)
        sp = n.noise(p, 23.0, 3, 0.6)
        r = n.mr(n.add(n.mul(s, 0.6), n.mul(b, 0.4)), 0.62 - 0.22 * rust, 0.74 - 0.20 * rust)
        rc = n.mix(n.mr(sp, 0.3, 0.7), (0.075, 0.030, 0.014, 1), (0.26, 0.115, 0.045, 1))
        c = n.mix(n.mr(b, 0.3, 0.7), c4(col, 0.72), c4(col, 1.12))
        c = n.mix(r, c, rc)
        n.out(
            n.principled(
                Base_Color=c, Metallic=n.mixf(r, 0.75 * (1 - paint), 0.0), Roughness=n.mixf(r, 0.42, 0.85), Normal=n.bump(sp, 0.15, 0.002)
            )
        )

    return bl.material(name, f)


def flat(name, col, rough=0.55, spec=0.4, var=0.18, trans=0.0, scale=7.0, bump=0.0, metal=0.0, rnd=0.0, col2=None):
    """General purpose dull material with colour variation; rnd: variation between instances and pieces ('rnd' attribute)."""

    def f(n):
        p = n.v("ADD", n.coord("Object"), n.comb(0, 0, n.mul(n.info(), 23.0)))
        b = n.noise(p, scale, 4, 0.6)
        c = n.mix(n.mr(b, 0.25, 0.75), c4(col, 1 - var), c4(col, 1 + var))
        if rnd or col2:
            r = n.m("FRACT", n.add(n.attr("rnd"), n.info()))
            c = n.mix(n.mul(r, 1.0 if col2 else rnd), c, c4(col2) if col2 else c4(col, 0.45))
        s = n.principled(
            Base_Color=c,
            Roughness=rough,
            Specular_IOR_Level=spec,
            Metallic=metal,
            Normal=n.bump(n.noise(p, scale * 9, 3), bump, 0.003) if bump else None,
        )
        n.out(n.mixs(trans, s, n.bsdf("trans", c)) if trans else s)

    return bl.material(name, f)


def bamboo(name, col=(0.27, 0.225, 0.125)):
    def f(n):
        p = n.attr("uvw", out="Vector")
        q = n.v("ADD", p, n.comb(n.mul(n.info(), 11.0), 0, 0))
        g = n.noise(n.v("MULTIPLY", q, (1.5, 60.0, 60.0)), 1.0, 4, 0.6)
        b = n.noise(q, 3.0, 4)
        nd = n.attr("node")
        c = n.mix(n.mr(b, 0.3, 0.7), c4(col, 0.7), c4(col, 1.2))
        c = n.mix(n.mr(g, 0.4, 0.8, 0, 0.5), c, (0.16, 0.12, 0.06, 1))
        c = n.mix(n.mul(nd, 0.75), c, (0.10, 0.075, 0.04, 1))
        n.out(n.principled(Base_Color=c, Roughness=0.42, Specular_IOR_Level=0.4, Normal=n.bump(g, 0.2, 0.002)))

    return bl.material(name, f)


def decal(name, img, rough=0.5, wear=0.45):
    """Painted sign or eye: image with alpha on a thin patch, chipped."""

    def f(n):
        uv = n.attr("uv2", out="Vector")
        im = n.new("ShaderNodeTexImage", image=img, interpolation="Cubic", extension="CLIP")
        n.link(uv, im.inputs[0])
        q = n.v("ADD", n.coord("Object"), n.comb(0, 0, n.mul(n.info(), 7.0)))
        ch = n.noise(q, 16.0, 7, 0.74)
        a = n.mul(im.outputs["Alpha"], n.mr(ch, 0.74 - 0.2 * wear, 0.70 - 0.2 * wear))
        c = n.mix(n.mul(n.mr(n.noise(q, 5.0, 5), 0.35, 0.75), 0.30), im.outputs["Color"], (0.30, 0.26, 0.20, 1))
        n.out(n.mixs(a, n.bsdf("transp", (1, 1, 1, 1)), n.principled(Base_Color=c, Roughness=rough)))

    return bl.material(name, f)


def produce(kind):
    """[skin, leaf, stem] materials of one kind of produce."""
    G = dict(leaf=((0.055, 0.125, 0.028), (0.13, 0.20, 0.05)), stem=((0.13, 0.15, 0.055), (0.22, 0.19, 0.09)))
    skin = dict(
        pineapple=((0.47, 0.225, 0.040), (0.22, 0.165, 0.040)),
        pumpkin=((0.40, 0.165, 0.035), (0.23, 0.16, 0.05)),
        watermelon=((0.030, 0.085, 0.022), (0.11, 0.20, 0.055)),
        cabbage=((0.30, 0.42, 0.17), (0.55, 0.62, 0.38)),
        potato=((0.23, 0.062, 0.060), (0.34, 0.13, 0.085)),
        cassava=((0.15, 0.080, 0.045), (0.26, 0.16, 0.10)),
        tomato=((0.46, 0.040, 0.016), (0.50, 0.13, 0.025)),
        onion=((0.28, 0.070, 0.085), (0.42, 0.17, 0.13)),
        coconut=((0.12, 0.21, 0.045), (0.22, 0.28, 0.07)),
        orange=((0.42, 0.24, 0.03), (0.25, 0.28, 0.04)),
        jicama=((0.42, 0.33, 0.20), (0.52, 0.43, 0.28)),
        mango=((0.20, 0.27, 0.05), (0.48, 0.33, 0.05)),
        carrot=((0.55, 0.17, 0.020), (0.50, 0.20, 0.03)),
        pomelo=((0.26, 0.33, 0.06), (0.38, 0.38, 0.10)),
        greens=((0.07, 0.17, 0.03), (0.12, 0.24, 0.05)),
        dragonfruit=((0.45, 0.035, 0.085), (0.50, 0.08, 0.11)),
        garlic=((0.55, 0.47, 0.38), (0.62, 0.55, 0.47)),
        banana=((0.14, 0.24, 0.035), (0.42, 0.36, 0.05)),
    )[kind]

    def fs(n):
        r = n.m("FRACT", n.add(n.attr("rnd"), n.info()))
        p = n.v("ADD", n.coord("Object"), n.comb(0, 0, n.mul(n.info(), 13.0)))
        b = n.noise(p, 14.0, 4, 0.6)
        c = n.mix(n.sat(n.add(n.mul(r, 0.8), n.mul(n.sub(b, 0.5), 0.9))), c4(skin[0]), c4(skin[1]))
        t = n.attr("tip")
        ro, tr = 0.42, 0.0
        if kind == "watermelon":
            s = n.sep(n.attr("uvw", out="Vector"))
            w = n.noise(n.v("MULTIPLY", n.attr("uvw", out="Vector"), (3.0, 7.0, 1.0)), 1.0, 4, 0.6)
            k = n.m("SINE", n.add(n.mul(s[0], 11.0), n.mul(w, 5.0)))
            c = n.mix(n.mr(k, -0.15, 0.35), c4((0.020, 0.060, 0.018)), c4((0.10, 0.185, 0.055)))
            ro = 0.3
        elif kind == "pineapple":
            c = n.mix(n.mr(t, 0.05, 0.5), (0.045, 0.034, 0.014, 1), c)
            ro = 0.6
        elif kind == "cabbage":
            c = n.mix(n.mr(t, 0.2, 1.0), c4(skin[1]), c4(skin[0]))
            ro = 0.5
            tr = 0.12
        elif kind == "pumpkin":
            c = n.mix(n.mr(n.noise(p, 40.0, 3), 0.5, 0.8, 0, 0.6), c, (0.50, 0.33, 0.16, 1))
            ro = 0.5
        elif kind in ("potato", "cassava"):
            c = n.mix(n.mr(n.noise(p, 30.0, 5, 0.7), 0.42, 0.75, 0, 0.75), c, (0.22, 0.15, 0.095, 1))
            ro = 0.8
        elif kind == "onion":
            ro = 0.3
        elif kind == "dragonfruit":
            k = n.noise(p, 26.0, 2)
            c = n.mix(n.mr(k, 0.60, 0.66), c, (0.20, 0.28, 0.07, 1))
        s = n.principled(Base_Color=c, Roughness=ro, Specular_IOR_Level=0.4, Normal=n.bump(n.noise(p, 90.0, 3, 0.6), 0.18, 0.002))
        n.out(n.mixs(tr, s, n.bsdf("trans", c)) if tr else s)

    def fl(col):
        def f(n):
            r = n.m("FRACT", n.add(n.attr("rnd"), n.info()))
            c = n.mix(r, c4(col[0]), c4(col[1]))
            c = n.mix(n.mr(n.attr("tip"), 0.75, 1.0, 0, 0.7), c, (0.20, 0.15, 0.06, 1))
            n.out(
                n.mixs(
                    0.28,
                    n.principled(Base_Color=c, Roughness=0.45, Specular_IOR_Level=0.4),
                    n.bsdf("trans", n.mix(0.4, c, (0.20, 0.30, 0.04, 1))),
                )
            )

        return f

    if kind == "pineapple":
        G["leaf"] = ((0.085, 0.135, 0.060), (0.17, 0.19, 0.085))
    if kind in ("onion", "garlic"):
        G["stem"] = ((0.33, 0.25, 0.14), (0.45, 0.36, 0.22))
    return [bl.material(f"{kind}_{i}", f) for i, f in enumerate((fs, fl(G["leaf"]), fl(G["stem"])))]


def leaf(name, cols, dry=(0.24, 0.17, 0.075), rough=0.42, trans=0.30, sway=0.0):
    """Palm and water plant leaves: colour by 'rnd', yellowing tips. sway: height in metres at which they move fully in the wind."""

    def f(n):
        r = n.attr("rnd")
        c = n.mix(n.m("FRACT", n.add(n.mul(r, 0.7), n.mul(n.info(), 0.3))), c4(cols[0]), c4(cols[1]))
        c = n.mix(n.mr(r, 0.70, 0.98), c, c4(dry))
        c = n.mix(n.mr(n.attr("tip"), 0.70, 1.1, 0, 0.6), c, c4(dry))
        n.out(
            n.mixs(
                trans,
                n.principled(Base_Color=c, Roughness=rough, Specular_IOR_Level=0.45),
                n.bsdf("trans", n.mix(0.35, c, (0.30, 0.38, 0.05, 1))),
            ),
            aovs=dict(sway=n.mr(n.sep(n.coord("Object"))[2], 0.0, sway, 0.15, 1.0)) if sway else None,
        )

    return bl.material(name, f)


def glass(name):
    def f(n):
        n.out(
            n.mixs(
                n.mr(n.new("ShaderNodeFresnel").outputs[0], 0.0, 1.0, 0.06, 0.8),
                n.bsdf("transp", (0.93, 0.96, 0.94, 1)),
                n.principled(Base_Color=(0.8, 0.85, 0.85, 1), Roughness=0.05),
            )
        )

    return bl.material(name, f)


def twotone(name, a, b, trans=0.35):
    """Parasol cloth in alternating panels."""

    def f(n):
        c = n.mix(n.m("GREATER_THAN", n.attr("rnd"), 0.5), c4(a), c4(b))
        c = n.mix(n.mul(n.mr(n.noise(n.coord("Object"), 3.0, 5), 0.35, 0.8), 0.4), c, (0.32, 0.27, 0.20, 1))
        n.out(n.mixs(trans, n.principled(Base_Color=c, Roughness=0.75, Specular_IOR_Level=0.25), n.bsdf("trans", c)))

    return bl.material(name, f)


def concrete(name, col=(0.33, 0.32, 0.29)):
    def f(n):
        p = n.coord("Object")
        b = n.noise(p, 0.5, 6, 0.65)
        s = n.noise(n.v("MULTIPLY", p, (3.0, 3.0, 0.25)), 1.0, 4, 0.6)
        c = n.mix(n.mr(b, 0.3, 0.7), c4(col, 0.72), c4(col, 1.12))
        c = n.mix(n.mr(s, 0.5, 0.8, 0, 0.55), c, (0.10, 0.095, 0.080, 1))
        n.out(n.principled(Base_Color=c, Roughness=0.88, Normal=n.bump(b, 0.3, 0.02)))

    return bl.material(name, f)


# ---------------------------------------------------------------- the materials by name
CREAM, TURQUOISE, BLUE = (0.52, 0.46, 0.33), (0.06, 0.36, 0.36), (0.035, 0.17, 0.42)
PLANK = dict(wet=False, plank=9.0)  # painted wood without seams and without a waterline
HULL = dict(plank=0.17, wet=True)
TABLE = {
    # boats
    "inner": lambda n: wood(n, (0.060, 0.042, 0.028), (0.21, 0.15, 0.10), 0.5),
    "deck": lambda n: wood(n, (0.085, 0.058, 0.038), (0.30, 0.22, 0.145), 0.55),
    "trim": lambda n: wood(n, (0.045, 0.028, 0.018), (0.17, 0.10, 0.06), 0.25),
    "hull-grey": lambda n: wood(n, (0.075, 0.070, 0.062), (0.27, 0.255, 0.228), 0.8, **HULL),
    "hull-dark": lambda n: wood(n, (0.040, 0.031, 0.025), (0.135, 0.108, 0.085), 0.45, **HULL),
    "hull-pale": lambda n: wood(n, (0.090, 0.086, 0.078), (0.31, 0.298, 0.27), 0.9, **HULL),
    "hull-teal": lambda n: painted(n, (0.030, 0.20, 0.26), wear=0.7, plank=0.17, under=(0.21, 0.18, 0.14), band=[(0, 0.26, CREAM)]),
    "small-grey": lambda n: wood(n, (0.055, 0.048, 0.040), (0.20, 0.175, 0.15), 0.75, **HULL),
    "small-dark": lambda n: wood(n, (0.046, 0.038, 0.031), (0.165, 0.137, 0.11), 0.6, **HULL),
    "small-teal": lambda n: painted(n, (0.045, 0.24, 0.27), wear=0.6, plank=0.17),
    "small-green": lambda n: painted(n, (0.045, 0.20, 0.11), wear=0.5, plank=0.2, band=[(0, 0.10, (0.36, 0.040, 0.022))]),
    "small-blue": lambda n: painted(n, (0.10, 0.22, 0.40), wear=0.3, plank=9.0),
    "cabin-grey": lambda n: wood(n, (0.058, 0.051, 0.043), (0.205, 0.185, 0.16), 0.85),
    "cabin-dark": lambda n: wood(n, (0.045, 0.036, 0.029), (0.155, 0.125, 0.098), 0.6),
    "turquoise": lambda n: painted(n, TURQUOISE, wear=0.35, **PLANK),
    "blue": lambda n: painted(n, BLUE, wear=0.4, **PLANK),
    "bow-red": lambda n: painted(n, (0.40, 0.022, 0.014), under=(0.17, 0.12, 0.08), wear=0.22, fade=0.15, **PLANK),
    "cream": lambda n: flat(n, (0.60, 0.54, 0.38), 0.6),
    "frame": lambda n: painted(n, CREAM, wear=0.7, **PLANK),
    "white": lambda n: painted(n, (0.58, 0.57, 0.52), **PLANK),
    "oar": lambda n: wood(n, (0.12, 0.08, 0.05), (0.36, 0.26, 0.17), 0.4),
    "bamboo": bamboo,
    "basket": lambda n: bamboo(n, (0.40, 0.30, 0.15)),
    "tyre": lambda n: flat(n, (0.017, 0.017, 0.018), 0.78, bump=0.3),
    "rope": lambda n: flat(n, (0.30, 0.24, 0.14), 0.92, bump=0.5),
    "wet-rope": lambda n: flat(n, (0.085, 0.070, 0.045), 0.75, bump=0.5),
    "nylon": lambda n: flat(n, (0.05, 0.22, 0.30), 0.6),
    "metal": lambda n: flat(n, (0.33, 0.32, 0.31), 0.42, metal=0.8),
    "dark": lambda n: flat(n, (0.020, 0.018, 0.017), 0.8),
    "red-paint": lambda n: flat(n, (0.42, 0.03, 0.018), 0.35),
    "straw": lambda n: flat(n, (0.34, 0.25, 0.13), 0.9, col2=(0.20, 0.13, 0.06)),
    "tarp-blue-white": lambda n: twotone(n, (0.045, 0.16, 0.42), (0.62, 0.62, 0.58)),
    "tarp-brown-white": lambda n: twotone(n, (0.34, 0.12, 0.035), (0.50, 0.47, 0.40)),
    "tarp-green": lambda n: flat(n, (0.03, 0.17, 0.085), 0.55, trans=0.25),
    "tarp-blue": lambda n: flat(n, (0.030, 0.115, 0.34), 0.5, trans=0.2),
    "tarp-grey": lambda n: flat(n, (0.21, 0.205, 0.19), 0.7, trans=0.2),
    # sheets, walls, cloth
    "tin": lambda n: tin(n, rust=0.45),
    "tin-old": lambda n: tin(n, (0.30, 0.34, 0.33), 0.75),
    "tin-blue": lambda n: tin(n, (0.10, 0.20, 0.30), 0.4, 0.8),
    "tin-teal": lambda n: tin(n, (0.12, 0.24, 0.27), 0.55, 0.8),
    "tin-rust": lambda n: tin(n, (0.36, 0.34, 0.32), 1.05),
    "tin-zinc": lambda n: tin(n, (0.44, 0.45, 0.46), 0.25),
    "boards": lambda n: wood(n, (0.07, 0.05, 0.035), (0.24, 0.18, 0.125), 0.85),
    "boards-teal": lambda n: painted(n, (0.10, 0.27, 0.30), wear=0.8, **PLANK),
    "boards-green": lambda n: painted(n, (0.20, 0.33, 0.20), wear=0.8, **PLANK),
    "stilts": lambda n: wood(n, (0.060, 0.048, 0.036), (0.22, 0.185, 0.145), 0.8),
    "cement": concrete,
    "plaster-ochre": lambda n: concrete(n, (0.30, 0.265, 0.195)),
    "plaster-white": lambda n: concrete(n, (0.31, 0.305, 0.285)),
    "plaster-green": lambda n: concrete(n, (0.185, 0.27, 0.25)),
    "plaster-brown": lambda n: concrete(n, (0.27, 0.205, 0.15)),
    "window": lambda n: flat(n, (0.018, 0.024, 0.028), 0.12),
    "wash-red": lambda n: flat(n, (0.42, 0.10, 0.16), 0.9, trans=0.3, col2=(0.10, 0.22, 0.38)),
    "wash-white": lambda n: flat(n, (0.55, 0.54, 0.50), 0.9, trans=0.3, col2=(0.50, 0.36, 0.12)),
    "wash-blue": lambda n: flat(n, (0.06, 0.10, 0.20), 0.9, trans=0.25, col2=(0.16, 0.30, 0.20)),
    # things
    "alu": lambda n: flat(n, (0.62, 0.62, 0.60), 0.30, metal=0.95),
    "clay": lambda n: flat(n, (0.36, 0.15, 0.075), 0.85),
    "bowl": lambda n: flat(n, (0.68, 0.68, 0.64), 0.22),
    "red": lambda n: flat(n, (0.50, 0.045, 0.025), 0.42),
    "plastic-blue": lambda n: flat(n, (0.03, 0.16, 0.42), 0.42),
    "green": lambda n: flat(n, (0.05, 0.33, 0.15), 0.42),
    "glass": glass,
    "woods": lambda n: wood(n, (0.05, 0.038, 0.028), (0.19, 0.145, 0.105), 0.75),
    "parasol": lambda n: twotone(n, (0.52, 0.04, 0.03), (0.62, 0.60, 0.54)),
    "parasol-blue": lambda n: twotone(n, (0.03, 0.17, 0.42), (0.60, 0.55, 0.16)),
    "foam": lambda n: flat(n, (0.70, 0.70, 0.66), 0.8),
    "soup": lambda n: flat(n, (0.30, 0.13, 0.035), 0.12),
    # plants
    "coconut-leaf": lambda n: leaf(n, ((0.055, 0.105, 0.022), (0.115, 0.165, 0.035)), sway=9.0),
    "nipa-leaf": lambda n: leaf(n, ((0.045, 0.110, 0.030), (0.095, 0.170, 0.045)), sway=4.0),
    "bank-leaf": lambda n: leaf(n, ((0.040, 0.085, 0.018), (0.085, 0.135, 0.030)), sway=9.0),
    "bark": lambda n: wood(n, (0.05, 0.04, 0.03), (0.16, 0.13, 0.10), 0.6),
    "trunk": lambda n: wood(n, (0.09, 0.078, 0.062), (0.27, 0.24, 0.20), 0.9),
    "nut": lambda n: flat(n, (0.13, 0.20, 0.04), 0.5, col2=(0.30, 0.20, 0.06)),
    "hyacinth-leaf": lambda n: leaf(n, ((0.050, 0.135, 0.020), (0.105, 0.215, 0.035)), rough=0.28),
    "hyacinth-stalk": lambda n: flat(n, (0.17, 0.26, 0.06), 0.45),
    "hyacinth-flower": lambda n: flat(n, (0.40, 0.26, 0.58), 0.6, trans=0.4),
    "bougainvillea-leaf": lambda n: leaf(n, ((0.030, 0.095, 0.018), (0.070, 0.160, 0.030)), rough=0.45),
    "bougainvillea": lambda n: flat(n, (0.62, 0.035, 0.24), 0.6, trans=0.4),
    "bougainvillea-orange": lambda n: flat(n, (0.66, 0.13, 0.035), 0.6, trans=0.4),
    "twig": lambda n: wood(n, (0.06, 0.045, 0.03), (0.17, 0.13, 0.08), 0.3),
}

# finishes of trading boats: hull, cabin, window frames, shutters, roof, two awnings
FINISHES = {
    "grey": ("hull-grey", "cabin-grey", "turquoise", "turquoise", "tin", "tarp-blue-white", "tarp-green"),
    "pale": ("hull-pale", "cabin-grey", "turquoise", "turquoise", "tin-old", "tarp-grey", "tarp-blue"),
    "dark": ("hull-dark", "cabin-dark", "frame", "turquoise", "tin", "tarp-blue", "tarp-grey"),
    "blue": ("hull-grey", "blue", "frame", "blue", "tin-blue", "tarp-brown-white", "tarp-blue"),
    "teal": ("hull-teal", "turquoise", "cream", "turquoise", "tin-old", "tarp-green", "tarp-blue-white"),
}
SMALL = ("grey", "teal", "dark", "green", "blue")  # finishes of sampans and canoes


class Kit:
    """Materials of one scene, made when they are first asked for."""

    def __init__(self):
        self.made = {}

    def __getitem__(self, name):
        if name not in self.made:
            self.made[name] = TABLE[name](name)
        return self.made[name]

    def list(self, names):
        return [self[n] for n in names]

    def painting(self, name, draw, wear=0.3):
        """Decal from a picture that draw(path) makes, kept in the work folder."""
        if name not in self.made:
            path = f"{WORK}/paintings/{name}.png"
            os.makedirs(os.path.dirname(path), exist_ok=True)
            part = f"{path}.{os.getpid()}.png"
            draw(part)
            os.replace(part, path)
            self.made[name] = decal(name, bpy.data.images.load(path), wear=wear)
        return self.made[name]

    def boat(self, finish, number="CT - 07392", eye=0):
        """Materials of a trading boat in the order of timber.SLOTS."""
        hull, cabin, frame, shutter, roof, tarp, shade = self.list(FINISHES[finish])
        painted_eye = self.painting(f"eye-{eye % 3}", lambda p: paint.eye(p, eye % 3), 0.25)
        emblem = self.painting("anchor", paint.anchor)
        plate = self.painting("number " + number, lambda p: paint.lettering(p, number), 0.45)
        rest = self.list(("dark", "bamboo", "tyre", "rope", "metal"))
        return [
            hull, *self.list(("inner", "deck", "trim")), cabin, roof, *rest, frame, painted_eye, plate,
            *self.list(("nylon", "bow-red", "cream")), shutter, tarp, shade, emblem, self["straw"],
        ]  # fmt: skip

    def small(self, finish):
        """The same for sampans and canoes, which have no house and no paintings."""
        names = "inner deck trim boards-teal tin dark bamboo tyre rope metal frame dark dark nylon red-paint white boards-teal".split()
        return self.list([f"small-{finish}", *names])

    def produce(self, kind):
        """[skin, leaf, stem] of a kind of goods."""
        if kind not in self.made:
            self.made[kind] = produce(kind)
        return self.made[kind]
