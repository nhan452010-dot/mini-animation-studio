"""The distiller's bench. Dimensions on the lathe are millimetres."""
import numpy as np


def turn(name, at, profile, material, flutes=0):
    from realkit import bl, geo
    r, z = np.array(profile).T
    sides = 512 if flutes else 128
    a = np.arange(sides)*2*np.pi/sides
    radius = r[:, None] + (.18*np.cos(flutes*a) if flutes else 0)
    xyz = np.stack([radius*np.cos(a), radius*np.sin(a), np.broadcast_to(z[:, None], (len(z), sides))], -1)
    g = geo.Geo()
    g.add((xyz.reshape(-1, 3) + at)/1000, quads=geo.grid_quads(len(z), sides))
    bl.obj(name, bl.mesh(name, g, [material]))


def brass(n):
    stain = n.noise(n.geo(), 205, 5, .66)
    # Circumferential scratches from the lathe, broken up by pitting.
    p = n.v("MULTIPLY", n.geo(), (55, 55, 3200))
    nick = n.noise(p, 1, 3)
    rough = n.add(n.mr(stain, .32, .66, .34, .16), n.mul(nick, .09))
    gold = n.mix(n.mr(stain, .35, .57), (.21, .096, .035, 1), (.79, .50, .21, 1))
    normal = n.bump(n.add(stain, n.mul(.26, nick)), .46, .00018)
    n.out(n.principled(Base_Color=gold, Metallic=.73, Roughness=rough, Normal=normal))


def glass(n):
    # The meniscus and the blown, slightly uneven wall catch different parts of the lamp.
    normal = n.bump(n.noise(n.geo(), 86, 2), .36, .0012)
    fresnel = n.new("ShaderNodeFresnel")
    n.link(normal, fresnel.inputs["Normal"])
    gloss = n.bsdf("glossy", (.96, .99, 1, 1), .105, normal)
    body = n.mixs(.63, n.bsdf("trans", (.39, .39, .37, 1)), n.bsdf("transp", (.87, .89, .88, 1)))
    n.out(n.mixs(n.add(.068, fresnel.outputs[0]), body, gloss))


def wood(n):
    grain = n.noise(n.v("MULTIPLY", n.geo(), (3, 89, 12)), 2., 4., .6, .5)
    dye = n.mix(n.mr(grain, .33, .69), (.024, .011, .005, 1), (.15, .082, .042, 1))
    n.out(n.principled(Base_Color=dye, Roughness=.46, Normal=n.bump(grain, .5, .001)))


def burner():
    from realkit import bl, geo
    metal = bl.material("worn brass", brass)
    coal = bl.material("char", lambda n: n.out(n.bsdf("diffuse", (.055, .03, .014, 1))))
    turn("reservoir", (0, 0, 0), [(54, -52), (58, -47), (58, -43), (57, -39), (55, -36), (51, -33),
          (43, -29), (35, -26), (28, -23), (22, -19), (19, -16), (18, -14), (17, -14), (16, -13), (14, -10), (14, -6)], metal)
    for radius, z, thick in [(18, -14, 1.4), (15, -10.5, .6), (16, -8, 1.1), (17, -5, .8), (17, .5, .85), (6, 5, .62)]:
        arc = np.linspace(-2, 2, 17)
        turn("bead", (0, 0, z), np.column_stack([radius + thick*np.cos(arc), thick*np.sin(arc)]), metal)
    turn("knurled grip", (0, 0, 0), [(16, -5), (17, -4), (17, -.5), (16, 0)], metal, 104)
    turn("cap", (0, 0, 0), [(17, 0), (17, 1), (16, 2), (14, 2.6), (12, 2.8), (11.6, 2.6), (11, 3),
          (7, 3.5), (6, 4), (6, 5), (5.4, 6), (4, 6.1)], metal)
    turn("wick", (0, 0, 0), [(4, 5), (4, 12), (3, 13), (.01, 14)], coal)
    g = geo.Geo()
    rng = np.random.default_rng(1830)
    for i in range(110):
        z = np.linspace(5, rng.uniform(12, 15), 16)
        a = i*2.4 + z*.19*(-1)**i
        r = rng.uniform(2.9, 4.1) + .13*np.sin(3*z+i)
        points = np.stack([r*np.cos(a), r*np.sin(a), z], -1)
        g.add(*geo.tube(points*.001, np.linspace(.00032, .000055, len(z)), n=5))
    bl.obj("cotton", bl.mesh("cotton", g, [coal]))


def build(scene):
    from realkit import bl, geo
    burner()
    oak = bl.material("walnut", wood)
    bottle = bl.material("blown glass", glass)
    cork = bl.material("cork", lambda n: n.out(n.bsdf("diffuse", (.27, .13, .05, 1))))
    liquor = bl.material("solution", lambda n: n.out(n.principled(Base_Color=(.084, .062, .048, 1), Roughness=.14, Metallic=.34)))
    g = geo.Geo()
    g.add(*geo.box(1.5, 1, .03, (0, .3, -.067)))
    g.add(*geo.box(1.5, .02, 1, (0, .65, 0)))
    for side in (-1, 1):
        g.add(*geo.box(.47, .18, .014, (.373*side, .405, .074), bevel=.002))
    bl.obj("bench", bl.mesh("bench", g, [oak], smooth=False))
    # Stagger the two rows so the light passes between them. Leave the label corner in shadow.
    vessels = [(-219, 182, 149, 41, .47), (-134, 177, 112, 32, .27), (-165, 294, 192, 28, .32),
               (138, 156, 134, 32, .59), (233, 222, 182, 46, .23), (195, 306, 117, 30, .36),
               (-165, -118, 106, 46, .28), (165, -94, 124, 49, .32)]
    vessels += [(side*x, 420, h, r, .54) for side in (-1, 1) for x, h, r in [(183, 89, 29), (264, 143, 38), (340, 95, 30)]]
    for i, (x, y, h, r, neck) in enumerate(vessels):
        z = 81 if y > 350 else -52
        shoulder = .4 if neck < .4 else .61
        profile = [(.01, 0), (.84, 0), (.94, .01), (.99, .038), (1, .09), (1, shoulder-.1), (.98, shoulder-.035),
                   (.91, shoulder), (.76, shoulder+.04), (neck+.05, shoulder+.086), (neck, shoulder+.12),
                   (neck, .89), (neck+.06, .9), (neck+.09, .92), (neck+.09, .96), (neck+.04, .975), (neck-.066, .978), (neck-.07, .94)]
        turn("flask", (x, y, z), np.array(profile)*[r, h], bottle)
        turn("stopper", (x, y, z), np.array([(.78, .89), (.97, 1.048), (.88, 1.06), (.001, 1.06)])*[r*neck, h], cork)
        level = h*(.14 + .067*(i % 4))
        turn("meniscus", (x, y, z), [(r*.85, 4), (r*.92, level-2), (r*.91, level), (r*.75, level-1), (.01, level-1)], liquor)
