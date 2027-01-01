"""Dive between two fans of stays and through four curtains."""
from dataclasses import replace

import numba as nb
import numpy as np

from film import Light, Segments, camera_at, shot
from kits import world
from kits.pyro import api as pyro
from shots.s20.s20_span import traced

S = shot("S20")
SHUTTER = 1 / 60


def prepare(size, quality):
    traced(camera_at(S, S["t0"]), size, [], S["look"])


@nb.njit(cache=True)
def visible(points, planes):
    """Include the upside-down view and the extra sky a tilted river facet can see."""
    keep = np.zeros(len(points), np.bool_)
    for i in range(len(points)):
        for view in planes:
            for p in view:
                if points[i, 0]*p[0] + points[i, 1]*p[1] + points[i, 2]*p[2] < p[3]:
                    break
            else:
                keep[i] = True
                break
    return keep


def frusta(cam, size):
    x, y = .55*np.array(size)/cam.focal(size[1])
    views = []
    for sign in (1, -1):
        # Ten percent margin for pan and four metres for nearby things swept by the shutter.
        normals = np.stack([x*cam.forward + cam.right, x*cam.forward - cam.right,
                            y*cam.forward - cam.up, (y if sign > 0 else 1.75*y)*cam.forward + cam.up])
        views.append(np.column_stack((normals * [1, 1, sign], normals @ cam.pos - 4)))
    return np.array(views)


def fire(t, cam, size):
    planes = frusta(cam, size)
    parts, lights = [], []
    for cue in S["pyro"]:
        if t < cue["t"]:
            continue
        if cue["kind"] != "comet":
            lights.extend(pyro.lights([cue], t))
        if cue["kind"] == "shell":
            distance = planes[:, :, :3] @ cue["pos"] - planes[:, :, 3]
            if np.all(np.any(distance < -(cue["radius"]*1.35 + 24)*np.linalg.norm(planes[:, :, :3], axis=-1), axis=1)):
                continue
        seg = pyro.segments([cue], t, SHUTTER)
        if not len(seg.r):
            continue
        if cue["kind"] == "comet":
            # Reuse the same thousands of burning grains instead of evaluating their launch path twice.
            total = seg.rgb.sum(0)
            if total.sum() > 0:
                centre = np.average(seg.a, axis=0, weights=seg.rgb.sum(1))
                spread = np.average(((seg.a-centre)**2).sum(1), weights=seg.rgb.sum(1))
                lights.append(Light(centre, total, np.sqrt(spread + .01)))
        keep = visible(seg.a, planes)
        parts.append(Segments(*(v[keep] for v in (seg.a, seg.b, seg.rgb, seg.r, seg.one))))
    return Segments.join(parts), lights


def frame(t, size, quality):
    cam = camera_at(S, t)
    move = tuple(replace(camera_at(S, t + dt, jolt=t), vfov=cam.vfov) for dt in (-SHUTTER/2, SHUTTER/2))
    sparks, lights = fire(t, cam, size)
    view = traced(cam, size, lights, S["look"])
    puffs = pyro.puffs(S["pyro"], t)
    puffs.density *= np.clip(np.linalg.norm(puffs.pos - cam.pos, axis=1) / np.maximum(puffs.r, .01) - .55, 0, 1)
    return world.finish(S, t, cam, view, sparks, lights, puffs, move=move)
