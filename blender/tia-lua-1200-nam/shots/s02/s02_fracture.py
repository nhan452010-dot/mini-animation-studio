"""A crust broken along radial Voronoi planes, in units of the coal radius."""

import numba as nb
import numpy as np
from scipy.spatial import ConvexHull
from scipy.spatial.transform import Rotation

from film import Segments
from kits.ember import api
from kits.pyro.palette import black_body


@nb.njit(cache=True)
def chip(rgb, depth, eye, axes, planes, box, focal, scale, skin, hot, turn, heat):
    h, w = depth.shape
    c, s = np.cos(turn), np.sin(turn)
    for v in range(box[1], box[3]):
        for u in range(box[0], box[2]):
            a, b = (u + 0.5 - w / 2) / focal, (h / 2 - v - 0.5) / focal
            dx = axes[2, 0] + a * axes[0, 0] + b * axes[1, 0]
            dy = axes[2, 1] + a * axes[0, 1] + b * axes[1, 1]
            dz = axes[2, 2] + a * axes[0, 2] + b * axes[1, 2]
            # Intersect the sphere, then clip that interval against each fracture.
            m = 1 + a*a + b*b
            dot = eye[0]*dx + eye[1]*dy + eye[2]*dz
            disc = dot*dot - m * (eye @ eye - 1)
            if disc <= 0:
                continue
            shell = lo = (-dot - np.sqrt(disc)) / m
            hi = min((-dot + np.sqrt(disc)) / m, depth[v, u] / scale)
            rim = 1.
            for nx, ny, nz, offset in planes:
                slope = nx*dx + ny*dy + nz*dz
                at = nx*eye[0] + ny*eye[1] + nz*eye[2] - offset
                rim = min(rim, at + shell*slope)
                if slope > 0:
                    lo = max(lo, -at / slope)
                elif slope < 0:
                    hi = min(hi, -at / slope)
                elif at < 0:
                    hi = -1
                if lo >= hi:
                    break
            if lo >= hi:
                continue
            x, y, z = eye[0]+lo*dx, eye[1]+lo*dy, eye[2]+lo*dz
            x, y = c*x+s*y, c*y-s*x
            # Grit stays in the spinning chip. Only fresh lips and pores burn white.
            grain = api._fbm(29*x, 38*y, 31*z, 75, 4)
            soot = api._fbm(8*x, 9*y, 7*z, 34, 3)
            noise = 6*(grain-0.5) + 5*(soot-0.5)
            if lo == shell:
                _, crack, ash = api._look(skin, x, y, z)
                fire = 0.004 + 1.75 * crack**4 * (1 - 0.5*ash)
                fire += heat * 18 * np.exp(-rim * 122)
            else:
                fire = heat * (0.047 + 36 * np.exp(-29 * (lo-shell)))
            intensity = fire * np.exp(noise)
            tint = hot[int(255 * intensity / (intensity + 11))]
            for k in range(3):
                rgb[v, u, k] = intensity * tint[k]
            depth[v, u] = lo * scale


def break_up(rgb, z, cam, k, t):
    rng = np.random.default_rng(736)
    seeds = rng.normal(size=(48, 3))
    seeds /= np.linalg.norm(seeds, axis=1)[:, None]
    triangles = ConvexHull(seeds).simplices
    h, w = z.shape
    f = cam.focal(h)
    axes = np.stack((cam.right, cam.up, cam.forward))
    hot = black_body(np.linspace(1040, 4800, 256))
    for i, p in enumerate(seeds):
        start, life, speed = rng.uniform([11.76, 0.14, 6], [11.815, 0.235, 15])
        spin = rng.normal(size=3)
        age = max(0, t - start)
        if age >= life:
            continue
        # Each chip turns around its own centre as it lifts and burns away.
        scale = k["r"] * (1 - (age / life)**2)
        rot = Rotation.from_rotvec(spin * age * 10).as_matrix()
        centre = k["pos"] + k["r"] * (p * (0.82 + speed * age) + [0, 0, age * (8 - 31*age)])
        origin = centre - rot @ (0.82 * p) * scale
        x, y, d = cam.project(origin, (w, h))
        reach = scale * f / (d - scale) * 1.2 + 1
        box = (max(0, int(x-reach)), max(0, int(y-reach)), min(w, int(x+reach)), min(h, int(y+reach)))
        around = np.unique(triangles[(triangles == i).any(1)])
        normals = p - seeds[around[around != i]]
        normals /= np.linalg.norm(normals, axis=1)[:, None]
        planes = np.vstack((np.column_stack((normals, np.zeros(len(normals)))), [*p, 0.56]))
        eye = (cam.pos - origin) @ rot / scale
        chip(rgb, z, eye, axes @ rot, planes, box, f, scale, api.skin(), hot, 4*np.pi*(t+20)/api.LOOP, min(1., (age+0.003)*30))


def cinders(t, at):
    rng = np.random.default_rng(932)
    age = t - rng.uniform(11.79, 11.90, 230)
    speed = rng.normal([0, -0.003, 0.022], [0.021, 0.018, 0.014], (len(age), 3))
    life = rng.uniform(0.06, 0.19, len(age))
    use = (age > 0) & (age < life)
    u = age[use] / life[use]
    power = rng.uniform(0.2, 1, len(age))[use] * 2e-8 * (1-u)**2
    origin = at + rng.normal(0, 0.00018, speed.shape)[use]

    def where(a):
        return origin + a * (speed[use] - a * [0, 0, 0.082])
    a = age[use, None]
    return Segments(where(a), where(np.maximum(a-0.009, 0)), black_body(4900-3500*u)*power[:, None], np.full(len(a), 3e-6), np.ones(len(a), np.uint8))
