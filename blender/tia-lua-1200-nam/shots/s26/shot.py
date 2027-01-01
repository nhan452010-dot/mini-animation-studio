"""The same three elements, now light years wide."""
import cv2
import numpy as np
from s26_dust import march, smooth

from film import Frame, Segments, camera_at, lens_at, shot, spark_at
from kits.look.api import sparks
from kits.pyro import api as pyro
from kits.pyro.palette import colour

S = shot("S26")
SALTS = np.array([colour(c) for c in ("blue", "green", "red")])


def words(t, age):
    levels = []
    for g in S["glows"]:
        dt = t-g["t"]
        strength = smooth(-.12, .085, dt)*np.exp(-max(dt-.21, 0)*.74)*smooth(.36, -.02, age)
        levels.append([*g["pos"], g["r"], strength, *colour(g["colour"]), *colour(g["rim"])])
    return np.array(levels)


def threads(age, heart):
    rng = np.random.default_rng(260)
    n, m = 260, 180
    direction = rng.normal(size=(n, 3))
    direction /= np.linalg.norm(direction, axis=1)[:, None]
    phase = rng.uniform(0, 6.28, (n, 1, 1))
    u = np.linspace(.014, 1., m+1)[None, :, None]
    reach = 7.45*(1-np.exp(-age/1.27))*rng.uniform(.62, 1.19, (n, 1, 1))
    sway = .045*np.sin(14*u+phase+age)+.016*np.sin(35*u-phase)+.006*np.sin(92*u+phase)
    tangent = np.cross(direction, [0, 1, 0])[:, None]
    curve = direction[:, None]+sway*tangent+.07*u*np.sin(phase)*np.roll(tangent, 1, axis=2)
    p = heart + reach*u*curve
    v = u[:, 1:, :]*reach/(7.45*(1-np.exp(-age/1.27)))
    tint = np.exp(-((v-[.28, .62, .96])/.19)**2)@SALTS
    beat = (.56+.44*np.sin(31*v+phase+age*3))**2
    light = tint*beat*rng.lognormal(-.5, 1.04, (n, m, 1))*.00016*smooth(0., .38, age)
    return Segments(p[:, 1:].reshape(-1, 3), p[:, :-1].reshape(-1, 3), light.reshape(-1, 3), np.full(n*m, .004))


def frame(t, size, quality):
    w, h = size
    cam = camera_at(S, t)
    sp = spark_at(S, t)
    age = t-S["ignite"]["t"]
    handoff = smooth(S["t1"]-.4, S["t1"], t)
    heart = np.array(S["ignite"]["pos"])*(1-handoff) + (cam.pos+cam.forward*(-cam.pos[1]/cam.forward[1]))*handoff
    source = np.zeros(4) if sp is None else np.r_[sp["pos"], sp["power"]/S["spark"][0]["power"]]
    basis = np.array([cam.forward*cam.focal(h)/h, cam.right, cam.up])
    cloud = march(w//2, h//2, cam.pos, basis, age, source, words(t, age), heart, SALTS)
    hdr = np.zeros((h, w, 3), np.float32)
    z = np.full((h, w), np.inf, np.float32)
    rng = np.random.default_rng(263)
    p = rng.uniform([-64, 90, -41], [64, 90, 41], (18000, 3))
    light = rng.pareto(.83, (len(p), 1)).clip(0, 500)*.000056
    sparks(hdr, z, cam, Segments(p, p, light*[.72, .84, 1], np.full(len(p), .043)))
    hdr *= cv2.resize(cloud[..., 3], size)[..., None]
    if age > 0:
        sparks(hdr, z, cam, threads(age, heart))
        sparks(hdr, z, cam, Segments(heart[None], heart[None], np.array([[1., .77, .6]])*.33, np.array([.064])))
    hdr *= cv2.resize(cloud[..., 4], size)[..., None]
    hdr += cv2.resize(cloud[..., :3], size)
    if sp:
        pos = sp["pos"][None]
        sparks(hdr, z, cam, Segments(pos, pos, sp["tint"][None]*sp["power"]*.14*sp["r"]**2, np.array([sp["r"]])))
    if handoff > 0:
        # Continue into the first shower of iron sparks at the same centre and angle.
        home = shot("S27")
        camera = camera_at(home, home["t0"])
        hdr *= 1-.96*handoff
        sparks(hdr, z, camera, pyro.segments(home["pyro"], t), gain=handoff, lens=lens_at(home, home["t0"]))
    return Frame(hdr, z)
