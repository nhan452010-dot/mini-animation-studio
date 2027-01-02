"""Hot filings that fan out from the jet and shed smaller grains."""
import numpy as np

from film import Segments, path_at
from kits.pyro import grains
from kits.pyro.flight import fly


def filings(c, t, eye, shutter):
    spin = c.get("spin", 0)
    hz = 72 if spin else 24
    k, tail = c["drag"], .084 if spin else .19
    start = max(0, int((t - c["t"] - 1.2 * c["life"] - tail) * hz))
    stop = int((min(t, c["t1"]) - c["t"]) * hz)
    out = []
    for j in range(start, stop + 1):
        seed = c["seed"] * 10000 + j
        rng = np.random.default_rng(seed)
        born = c["t"] + (j + rng.random()) / hz
        age = t - born
        if age < 0 or born >= c["t1"]:
            continue
        n = 3 if spin else 9
        if spin:
            theta = 2 * np.pi * spin * born
            axis = np.array([np.cos(theta), np.sin(theta), .22])
            origin = path_at(c["path"], born)
        else:
            axis, origin = np.array(c["dir"]), np.array(c["pos"])
        v = axis + rng.normal(0, np.radians(c["cone"]) * .69, (n, 3))
        v *= c["speed"] * rng.uniform(.62, 1.22, (n, 1)) / np.linalg.norm(v, axis=1)[:, None]
        life = rng.uniform(.48, 1.2, n) * c["life"]
        fuel = c["power"] * rng.uniform(.16, 1.06, n)
        wind = np.zeros_like(v)
        head, vel = fly(origin, v, k, age, wind)
        hot = fuel * np.clip(1 - age / life, 0, 1) ** 1.4
        color = np.column_stack((hot, hot * .65, hot * .31))
        trail = grains.shed(origin, v, k, wind, np.full(n, 9.81 / k), 1 / k, life, fuel, (1, .33, .04), (1, .09, .005),
                            np.full(n, .62), age, tail, shutter, eye, seed, near=14, most=135, scatter=.34, grain=.00064 if spin else .0014, metal=.14, short=1.45)
        out.extend([Segments(head, head - vel * min(age, shutter), color, rng.uniform(.55, 1, n) * c["size"]), trail])
    group = Segments.join(out)
    for p in (group.a, group.b):
        p[:, 2] = np.maximum(p[:, 2], c["floor"] + .003)
    group.one = np.full(len(group.r), 2, np.uint8)
    return group


def break_charge(c, t, eye, shutter):
    """Keep the kit's ignition flash. Direct most of the loose metal past the armrests."""
    from kits.pyro import api as pyro
    age = t-c["t"]
    if not 0 <= age < c["life"]:
        return None
    n, seed, k = c["count"], c["seed"], c.get("drag", 1.4)
    rng = np.random.default_rng(seed)
    origin = np.array(c["pos"], float)
    wind = np.broadcast_to(c["wind"], (n, 3)).copy()
    v = rng.normal(size=(n, 3))
    v /= np.linalg.norm(v, axis=1)[:, None]
    v += c["push"]
    v[:, 0] += np.sign(v[:, 0])*rng.uniform(0, .93, n)
    v *= (c["speed"]*rng.uniform(.23, 1.17, n)/np.linalg.norm(v, axis=1))[:, None]
    life = c["life"]*rng.uniform(.27, 1., n)
    mass = rng.random(n)
    fuel = c["power"]*(.0006+.024*mass**4+.49*mass**32)
    fuel *= .09+.91*np.clip(np.abs(v[:, 0])/4, 0, 1)**2
    head, vel = fly(origin, v, k, age, wind)
    heat = fuel*np.clip(1-age/life, 0, 1)**1.6
    heat *= .8+.2*np.sin(42*age+np.arange(n))
    radius = c["size"]*(.23+1.13*mass**3)*rng.uniform(.64, 1.36, n)
    stars = Segments(head, head-vel*min(age, shutter), heat[:, None]*[1, .56, .19], radius)
    dust = grains.shed(origin, v, k, wind, np.full(n, 9.81/k), 1/k, life, fuel, (1, .32, .04), (1, .08, .002),
                       np.full(n, .48), age, .086, shutter, eye, seed, near=8, most=78, scatter=.43, grain=.00082, metal=.08, short=1.6)
    parts = [stars, dust]
    if age < c["flash"]:
        flash = pyro.segments([c], t, shutter)
        keep = flash.r == c["radius"]
        parts.append(Segments(flash.a[keep], flash.b[keep], flash.rgb[keep], flash.r[keep]))
    return Segments.join(parts)


def rising_spark(shot, t, cam, view):
    """A white point on the match path, with grains falling behind at the turn."""
    from film import spark_at
    key = spark_at(shot, t)
    p, power = key["pos"], key["power"]
    h, w = view.z.shape
    x, y, depth = cam.project(p, (w, h))
    # Only scatter light where the hot particle can be seen.
    if 0 <= x < w and 0 <= y < h and depth < view.z[int(y), int(x)]:
        scale = cam.focal(h)/depth
        radius = int(.19*scale)+1
        i = slice(max(0, int(y)-radius), min(h, int(y)+radius+1))
        j = slice(max(0, int(x)-radius), min(w, int(x)+radius+1))
        d2 = ((np.arange(h)[i, None]+.5-y)**2+(np.arange(w)[None, j]+.5-x)**2)/scale**2
        halo = .97*np.exp(-d2/.018**2)+.105*np.exp(-d2/.066**2)
        view.hdr[i, j] += halo[..., None]*[1, .36, .048]*power

    # Fixed birth times let each ember cool independently of render order.
    ids = np.arange(int(t*690)-83, int(t*690)+1)
    age = t-ids/690
    u = age/.122
    seed = ids*137.509+np.sin(ids*17.3)*31
    q = np.stack([path_at(shot["spark"], moment) for moment in ids/690])
    q[:, 0] += (.006+.034*u)*np.sin(seed)
    q[:, 2] += .024*u*np.cos(7*seed)-4.905*age**2
    heat = .00039*power*np.maximum(0, 1-u)**2*(.046+.954*np.cos(13*seed)**8)
    rgb = np.column_stack((heat, heat*(.6-.52*u), heat*.15))
    tail = Segments(q, q-[0, 0, .006], rgb, .00092+.00054*np.cos(seed), np.full(len(q), 2, np.uint8))
    core = Segments(p[None], p[None], np.array([[.009, .008, .006]])*power, np.array([.004]))
    return Segments.join([tail, core])
