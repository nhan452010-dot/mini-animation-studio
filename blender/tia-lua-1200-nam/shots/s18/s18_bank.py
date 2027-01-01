"""A child held over the crowd at the lip of a grassy bank."""
import numpy as np

from kits.world import people


TOPS = np.array([[-4.6, -291, 3.01], [4.25, -291.6, 3.14], [-8, -285, 3.13], [9.1, -284, 3.2], [.28, -279, 3.2]])


def angles(t):
    swing = .495*np.exp(-(t-70.5)/.8)*np.cos(5.2*(t-70.4)) + .05*np.sin(1.7*t+np.arange(len(TOPS)))
    return np.arctan2(-np.sin(swing), np.cos(swing)), -.35*swing


def lamps(t):
    from film import Light
    a, b = angles(t)
    p = TOPS - .55*np.stack([np.sin(b)*np.cos(a), -np.sin(a), np.cos(a)*np.cos(b)], 1)
    return [Light(place, np.array([.045, .012, .002]), .18) for place in p]


def reeds(bl, geo, mat):
    rng = np.random.default_rng(91)
    n = 3000
    x = rng.uniform(-4.4, 4.4, n)
    y = rng.uniform(-295.6, -290, n)
    h = rng.uniform(.56, 1.49, n)*(.59 + .41*np.minimum(abs(x)/2.4, 1))
    lean = rng.normal(0, 1, n)
    along = np.linspace(0, 1, 5)[None]
    widths = (.004 + rng.random(n)*.009)[:, None] * (1-along**2)
    half = widths[:, :, None]*np.stack([np.cos(x), np.sin(x), .06*lean], 1)[:, None]
    def shape(t):
        hit = .55*np.exp(-(t-70.5)/.8)
        angle = 1.25*hit*np.cos(3.2*(t-70.3)) + .10*np.sin(1.3*t+x)
        tip = np.stack([.25*lean, -np.sin(angle), np.cos(angle)*(1-.25*hit)], 1)
        base = np.stack([x, y, .47+0*x], 1)
        curve = (h[:, None]*along)[:, :, None]
        path = base[:, None] + curve*(np.array([0, 0, 1]) + (tip[:, None]-[0, 0, 1])*along[:, :, None])
        return geo.multi_ribbons(path, half)

    g = geo.Geo()
    v, q = shape(70.5)
    g.add(v, quads=q)
    obj = bl.obj("reeds", bl.mesh("reeds", g, [mat]))
    return lambda t: reshape(obj.data, shape(t)[0])


def reshape(mesh, xyz):
    mesh.vertices.foreach_set("co", np.ascontiguousarray(xyz, np.float32).ravel())
    mesh.update()


def lanterns(bl, geo):
    def matt(rgb):
        return bl.material("bank", lambda n: n.out(n.bsdf("diffuse", (*rgb, 1))))

    wood = matt((.036, .017, .009))
    silk = bl.material("silk", lambda n: n.out(n.bsdf("emit", (1, .23, .025, 1), 2.4)))
    g = geo.Geo()
    for x, y, z in TOPS:
        g.add(*geo.tube([(x+.29, y, 0), (x+.29, y, z+.1)], .035))
        g.add(*geo.tube([(x-.09, y, z), (x+.39, y, z)], .025))
    bl.obj("bamboo", bl.mesh("posts", g, [wood]))
    g = geo.Geo()
    g.add(*geo.tube([(0, 0, 0), (0, 0, -.4)], .008))
    a = np.linspace(-1.15, 1.15, 39)
    r = .188*np.cos(a)**.65*(1+.026*np.cos(np.arange(len(a))*np.pi))
    g.add(*geo.tube([(0, 0, -.55+.23*np.sin(u)) for u in a], r, 32), mat=1)
    for j in range(3, 38, 4):
        z = -.55+.23*np.sin(a[j])
        g.add(*geo.tube([(0, 0, z-.004), (0, 0, z+.004)], r[j]*1.055, 32))
    for z in (-.78, -.35):
        g.add(*geo.tube([(0, 0, z), (0, 0, z+.03)], .115, 24))
    g.add(*geo.tube([(0, 0, -.78), (0, 0, -.89), (0, 0, -1)], [.008, .018, .027]), mat=1)
    mesh = bl.mesh("ribbed lantern", g, [wood, silk])
    pendulums = [bl.obj("lantern", mesh, lightgroup="own") for _ in TOPS]
    for ob, top in zip(pendulums, TOPS):
        ob.location = top
    wave = reeds(bl, geo, matt((.05, .09, .018)))

    def update(t):
        wave(t)
        for ob, (a, b) in zip(pendulums, zip(*angles(t))):
            ob.rotation_euler = (a, b, 0)
    return update


def lift(mesh):
    """Rotate the high sleeves about the shoulders, blending into the torso at the seams."""
    xyz = np.empty((len(mesh.vertices), 3), np.float32)
    mesh.vertices.foreach_get("co", xyz.ravel())
    x, y, z = xyz.T
    w = np.clip((abs(x)-.115)/.077, 0, 1)*np.clip((z-1.29)/.2, 0, 1)
    def update(t):
        rise = np.clip((t-70.88)/.57, 0, 1)
        theta = w*(1-rise*rise*(3-2*rise))*1.42
        dy, dz = y-.04, z-1.42
        moved = np.stack([x, .04+dy*np.cos(theta)+dz*np.sin(theta), 1.42+dz*np.cos(theta)-dy*np.sin(theta)], 1)
        reshape(mesh, moved)
    return update


def build(scene):
    from realkit import bl, geo

    rock = lanterns(bl, geo)

    cast = people.figures(["watch", "watch2", "point", "cheer", "wide", "child", dict(who="mai", size=.68, pose="sit", arms="wide")])
    rng = np.random.default_rng(118)
    x = np.r_[np.linspace(-13, 13, 33), np.linspace(-16, 16, 36)]
    y = np.repeat([-286., -282.], [33, 36]) + rng.uniform(-.6, .6, len(x))
    p = np.stack([x, y, .18 + .14 * np.sin(.85*x)], 1)
    people.crowd("along the bank", cast[:6], p[np.abs(x) > 1.7], yaw=-x[np.abs(x) > 1.7]*2, seed=50)

    raise_arms = lift(cast[3])
    group = []
    for i, x, y, z, yaw in [(1, -3, -293, .45, -16), (2, -2, -293, .44, -24), (0, -1.05, -292.05, .48, -5),
                            (6, -1.05, -292.05, 1.57, -5), (3, 1.03, -292.45, .46, 12), (5, 2.1, -293, .67, 20), (4, 3, -292.9, .4, 15)]:
        ob = bl.obj("watcher", cast[i])
        ob.location = (x, y, z)
        ob.rotation_euler.z = np.radians(yaw)
        group.append(ob)

    def update(t):
        hit = .55 * np.exp(-(t-70.5)/.8)
        rock(t)
        raise_arms(t)
        for ob in group:
            ob.scale.z = 1 - .15*hit
        group[3].location.z = 1.57 - .15*hit

    return update
