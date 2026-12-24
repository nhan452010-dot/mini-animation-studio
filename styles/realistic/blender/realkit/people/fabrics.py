"""Cloth as materials: weave, creases, seams, buttons, pockets and prints.

    fabric("cotton", (.42, .08, .13), pattern=("floral", dict(petals=((.70, .55, .50), (.62, .20, .28)), leaf=(.10, .15, .08))))

Prints lie in metres on front and back and round each limb (attributes "limb" and "around" of clothes.py), so they hang straight on
trunk, sleeves and legs and meet at the seams. Flat pieces such as scarves bring their own places in the attribute "print"."""

import math
from .. import bl

KINDS = {  # roughness, sheen, light that shines through; folds a metre, their detail, how much the weave stands out; threads a metre
    "cotton": (0.88, 0.08, 0.10, 22.0, 3, 0.10, 900.0),
    "jersey": (0.92, 0.12, 0.05, 16.0, 2, 0.10, 520.0),
    "silk": (0.50, 0.12, 0.06, 13.0, 1.5, 0.03, 1100.0),
    "denim": (0.90, 0.05, 0.00, 20.0, 3, 0.14, 640.0),
}
SLEEVE, LEG = 0.06, 0.095  # radii that turn an angle into metres of cloth


def _col(c):
    return (*c, 1.0)


# ---------------------------------------------------------------- prints: functions (nodes, place on the cloth, colour, ...) -> colour
def floral(n, p, C, petals=((0.70, 0.55, 0.50), (0.62, 0.20, 0.28)), leaf=(0.10, 0.15, 0.08), size=1.0, heart=(0.55, 0.38, 0.06)):
    """Scattered five-petalled flowers in two colours with leaves behind them."""
    for k, (colour, scale, radius) in enumerate(((leaf, 44.0, 0.30), (petals[0], 30.0, 0.34), (petals[1], 41.0, 0.30))):
        q = n.v("SCALE", n.v("ADD", p, (k * 3.7, k * 1.3, 0)), scale=scale / size)
        v = n.new("ShaderNodeTexVoronoi", feature="F1", voronoi_dimensions="2D")
        n.link(q, v.inputs["Vector"])
        n.link(1.0, v.inputs["Scale"])
        d = n.sep(n.v("SUBTRACT", q, v.outputs["Position"]))
        turned = n.mul(n.sep(v.outputs["Color"])[0], 6.283)
        petal = n.m("ABSOLUTE", n.m("SINE", n.add(n.mul(n.m("ARCTAN2", d[1], d[0]), 2.5), turned)))
        r = v.outputs["Distance"]
        C = n.mix(n.mul(n.mr(n.sub(n.add(radius * 0.72, n.mul(petal, radius * 0.42)), r), 0.0, 0.03), 0.92), C, _col(colour))
        if k:
            C = n.mix(n.mr(r, 0.07, 0.05), C, _col(heart))
    return C


def dots(n, p, C, colour=(0.62, 0.60, 0.55), size=0.007, pitch=0.026):
    """Round dots in a diamond grid."""
    s = n.sep(p)
    a, b = n.m("DIVIDE", n.add(s[0], s[1]), pitch), n.m("DIVIDE", n.sub(s[0], s[1]), pitch)
    away = lambda x: n.sub(n.m("FRACT", x), 0.5)
    r = n.mul(n.m("SQRT", n.add(n.pow(away(a), 2.0), n.pow(away(b), 2.0))), pitch / math.sqrt(2))
    return n.mix(n.mr(r, size * 0.55, size * 0.45), C, _col(colour))


def _stripe(n, x, pitch, share):
    """1 on the stripes."""
    d = n.m("ABSOLUTE", n.sub(n.m("FRACT", n.m("DIVIDE", x, pitch)), 0.5))
    return n.mr(d, 0.5 * share + 0.01, 0.5 * share - 0.01)


def stripes(n, p, C, colour=(0.62, 0.60, 0.55), pitch=0.022, share=0.35, across=False):
    return n.mix(_stripe(n, n.sep(p)[1 if across else 0], pitch, share), C, _col(colour))


def plaid(n, p, C, colour=(0.05, 0.06, 0.09), line=(0.62, 0.58, 0.50), pitch=0.055):
    """Work shirt: broad bands that darken where they cross, with a thin light line between them."""
    s = n.sep(p)
    for x in (s[0], s[1]):
        C = n.mix(n.mul(_stripe(n, x, pitch, 0.46), 0.52), C, _col(colour))
    for x in (s[0], s[1]):
        C = n.mix(n.mul(_stripe(n, n.add(x, pitch / 2), pitch, 0.07), 0.55), C, _col(line))
    return C


def check(n, p, C, colour=(0.022, 0.022, 0.025), pitch=0.022):
    """Khan ran: a small woven check, half tone where only one thread is dyed."""
    s = n.sep(p)
    return n.mix(n.mul(n.add(_stripe(n, s[0], pitch, 0.5), _stripe(n, s[1], pitch, 0.5)), 0.5), C, _col(colour))


PATTERNS = {"floral": floral, "dots": dots, "stripes": stripes, "plaid": plaid, "check": check}


def _place(n, flat):
    """Where a point lies on the cloth, in metres."""
    if flat:
        return n.attr("print", out="Vector")
    q, around = n.sep(n.attr("limb", out="Vector")), n.attr("around")
    # trunk: front and back are sheets that meet at the side seams
    side = n.mr(n.m("ABSOLUTE", q[0]), 0.10, 0.15)
    trunk = n.add(q[0], n.mul(n.mul(n.m("SIGN", q[0]), side), n.sub(0.10, n.m("ABSOLUTE", q[1]))))
    radius = n.mixf(n.m("GREATER_THAN", around, 0.075), SLEEVE, LEG)
    limb = n.mul(n.m("ARCTAN2", q[0], n.sub(0.0, q[1])), radius)
    return n.comb(n.mixf(n.m("GREATER_THAN", around, 0.03), trunk, limb), q[2])


# ---------------------------------------------------------------- the cloth itself
def fabric(kind, colour, trim=None, buttons=False, pockets=False, pattern=None, flat=False, seed=0):
    """kind: of KINDS. buttons: a placket with buttons in front, trim: their colour. pockets: the two patch pockets of an ao ba ba.
    pattern: name of PATTERNS, or (name, options). flat: the piece has the attribute "print"."""
    rough, sheen, thin, fold, fine, grain, thread = KINDS[kind]
    dark = lambda k: _col(k * c for c in colour)

    def build(n):
        p = n.v("ADD", n.attr("rest", out="Vector"), (seed * 1.7, seed * 0.9, 0))
        weave = n.noise(n.v("MULTIPLY", p, (thread, thread, thread * 0.9)), 1.0, 1, 0.5)
        crease = n.noise(n.v("MULTIPLY", p, (fold, fold, 0.42 * fold)), 1.0, fine, 0.5, 0.5)
        col = n.mix(n.mr(n.noise(p, 6.0, 3, 0.6), 0.3, 0.7, 0, 0.16), _col(colour), dark(0.72))
        if pattern:
            name, options = (pattern, {}) if isinstance(pattern, str) else pattern
            col = PATTERNS[name](n, _place(n, flat), col, **options)
        shade = lambda c, share, k: n.mix(share, c, (k, k, k, 1), "MULTIPLY")
        col = shade(col, n.mr(weave, 0.35, 0.65, 0.0, 0.20), 0.6)
        height = n.add(n.mul(weave, grain), n.mul(crease, 0.9))
        edge = n.attr("edge")
        dash = n.mr(n.m("ABSOLUTE", n.sub(edge, 0.014)), 0.0016, 0.0005)  # the seam that holds the hem
        col = shade(col, n.mul(dash, 0.35), 0.4)
        height = n.sub(height, n.mul(dash, 0.18))
        s = n.sep(p)
        rib = n.m("SINE", n.mul(n.m("ARCTAN2", s[1], s[0]), 210.0))
        height = n.add(height, n.mul(n.mul(rib, n.attr("ribbed")), 0.16))
        if buttons or pockets:
            f = n.sep(n.attr("front", out="Vector"))  # metres from the middle and above the hem
        if pockets:
            x = n.sub(n.m("ABSOLUTE", n.sub(n.m("ABSOLUTE", f[0]), 0.098)), 0.052)
            z = n.sub(n.m("ABSOLUTE", n.sub(f[1], 0.105)), 0.062)
            d = n.m("ABSOLUTE", n.m("MAXIMUM", x, z))
            col = n.mix(n.mul(n.mr(d, 0.0024, 0.0008), 0.55), col, dark(0.25))
            height = n.add(height, n.mul(n.mr(d, 0.004, 0.0), 0.15))
        if buttons:
            seam = n.mr(n.m("ABSOLUTE", n.sub(f[0], 0.013)), 0.0022, 0.0008)
            z = n.sub(n.m("FRACT", n.m("DIVIDE", f[1], 0.085)), 0.5)
            r = n.m("SQRT", n.add(n.pow(f[0], 2.0), n.pow(n.mul(z, 0.085), 2.0)))
            col = n.mix(n.mul(seam, 0.6), col, dark(0.25))
            col = n.mix(n.mr(r, 0.0062, 0.0052), col, _col(trim or (0.62, 0.58, 0.50)))
            height = n.add(height, n.mul(n.mr(r, 0.008, 0.003), 0.25))
        cloth = n.principled(
            Base_Color=col, Roughness=rough, Specular_IOR_Level=0.28, Sheen_Weight=sheen, Sheen_Roughness=0.4,
            Normal=n.bump(height, 0.5, 0.006),
        )  # fmt: skip
        n.out(n.mixs(thin, cloth, n.bsdf("trans", col)) if thin else cloth)

    return bl.material(kind, build)


def rubber(colour):
    return bl.material("rubber", lambda n: n.out(n.principled(Base_Color=_col(colour), Roughness=0.6, Specular_IOR_Level=0.4)))


def palm_leaf(seed=0):
    """Dried palm leaves sewn on rings: the non la. The attribute "print" holds angle, way from the tip to the rim, and 1 inside."""

    def build(n):
        s = n.sep(n.attr("print", out="Vector"))
        a = n.mul(s[0], 46 / 6.2832)
        inside = n.m("GREATER_THAN", s[2], 0.5)
        tone = n.new("ShaderNodeTexWhiteNoise", noise_dimensions="1D")
        n.link(n.add(n.m("FLOOR", a), n.add(n.mul(inside, 71.0), seed * 31.0)), tone.inputs["W"])
        between = n.m("FRACT", a)
        grain = n.noise(n.comb(n.mul(s[0], 60.0), n.mul(s[1], 3.0), seed), 1.0, 4, 0.6)
        ring = n.mr(n.m("ABSOLUTE", n.m("SINE", n.mul(s[1], 16 * math.pi))), 0.0, 0.22)
        c = n.mix(tone.outputs["Value"], (0.50, 0.41, 0.25, 1), (0.66, 0.57, 0.38, 1))
        c = n.mix(n.mr(grain, 0.35, 0.7, 0, 0.45), c, (0.42, 0.32, 0.17, 1))
        c = n.mix(n.mr(n.m("MINIMUM", between, n.sub(1.0, between)), 0.10, 0.0, 0, 0.45), c, (0.30, 0.22, 0.11, 1))
        c = n.mix(n.mr(ring, 0.0, 1.0, 0.45, 0), c, (0.30, 0.22, 0.10, 1))
        c = n.mix(n.mul(inside, 0.35), c, (0.35, 0.24, 0.11, 1))
        leaf = n.principled(
            Base_Color=c, Roughness=0.48, Specular_IOR_Level=0.45, Coat_Weight=0.15, Coat_Roughness=0.25,
            Normal=n.bump(n.add(n.mul(ring, -0.5), n.mul(grain, 0.4)), 0.5, 0.002),
        )  # fmt: skip
        n.out(n.mixs(0.30, leaf, n.bsdf("trans", n.mix(0.5, c, (0.75, 0.55, 0.25, 1)))))

    return bl.material("palm leaf", build)
