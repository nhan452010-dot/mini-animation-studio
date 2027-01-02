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


@nb.njit(cache=True)
def integrate(a, b, rgb, r, one, keep, pitch, eye):
    """Sum unresolved grains in subpixel volumes before the two sweeps.

    Keep both shutter endpoints and energy, so a dense patch follows its own velocity.
    Never combine the heads, or grains close enough to resolve individually.
    """
    table = np.full(2*len(a)+1, -1, np.int32)
    keys = np.empty(len(a), np.int64)
    n = 0
    for i in range(len(a)):
        if not keep[i]:
            continue
        # A shell can surround the lens. Only its far side is unresolved.
        d2 = (a[i, 0]-eye[0])**2 + (a[i, 1]-eye[1])**2 + (a[i, 2]-eye[2])**2
        if pitch > 0 and one[i] and r[i] < .04 and d2 > 30**2:
            level = int(np.sqrt(d2)/30)
            cell = pitch*level
            x = int(np.floor(a[i, 0]/cell))
            y = int(np.floor(a[i, 1]/cell))
            z = int(np.floor(a[i, 2]/cell))
            key = ((x*1048576 + y)*1048576 + z)*128 + level
            slot = ((x*73856093) ^ (y*19349663) ^ (z*83492791)) % len(table)
            j = table[slot]
            if j >= 0 and keys[j] == key:
                e = rgb[i,0] + rgb[i,1] + rgb[i,2]
                f = e/(e + rgb[j,0] + rgb[j,1] + rgb[j,2] + 1e-25)
                for c in range(3):
                    a[j,c] += f*(a[i,c]-a[j,c])
                    b[j,c] += f*(b[i,c]-b[j,c])
                    rgb[j,c] += rgb[i,c]
                continue
            keys[n] = key
            table[slot] = n
        for c in range(3):
            a[n,c], b[n,c], rgb[n,c] = a[i,c], b[i,c], rgb[i,c]
        r[n], one[n] = r[i], one[i]
        n += 1
    return n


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
    parts, lights, curtains = [], [], []
    # Smoke hangs between the banks of outlets. Reveal the far volley again
    # through the last sheet of sparks as the camera leaves the bridge.
    gap = np.clip((abs(cam.pos[1]+4)-9)/13, 0., 1.)
    transmission = gap*gap*(3-2*gap)
    for cue in S["pyro"]:
        if t < cue["t"] or (not transmission and cue["kind"] != "fountain"):
            continue
        if cue["kind"] == "fountain":
            curtains.extend(pyro.lights([cue], t))
        elif cue["kind"] != "comet":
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
        if cue["kind"] == "fountain":
            # A row of jets, not a continuous slit. Their streams mix as they fall.
            x, _, z = seg.a.T
            jet = np.cos(2.7*x + cue["seed"]) * np.clip(z/float(cue["pos"][2]), 0, 1)
            seg.rgb[:] *= (.48 + .38*jet)[:, None]
            seg.r[:] *= .64
            # Cool the lower half of the fall into copper.
            cold = np.clip(1 - z/cue["pos"][2], 0, 1)
            seg.rgb[:, 1] *= 1 - .45*cold
            seg.rgb[:, 2] *= 1 - .75*cold
        else:
            seg.rgb[:] *= transmission
        keep = visible(seg.a, planes)
        arrays = seg.a, seg.b, seg.rgb, seg.r, seg.one
        pitch = .78*30/cam.focal(size[1]) if cue["kind"] == "shell" else 0.
        n = integrate(*arrays, keep, pitch, cam.pos)
        if n:
            parts.append(Segments(*(v[:n].copy() for v in arrays)))
    return Segments.join(parts), curtains + [Light(li.pos, li.rgb*transmission, li.size) for li in lights], len(curtains), transmission


def frame(t, size, quality):
    cam = camera_at(S, t)
    move = tuple(replace(camera_at(S, t + dt, jolt=t), vfov=cam.vfov) for dt in (-SHUTTER/2, SHUTTER/2))
    sparks, lights, ncurtains, transmission = fire(t, cam, size)
    if t > 77.58:
        # Let the embers and their reflected light die together before the cut.
        dim = np.clip((77.88-t)/.30, 0., 1.)**2
        sparks.rgb[:] *= dim
        lights = [Light(li.pos, li.rgb*dim, li.size) for li in lights]
    view = traced(cam, size, lights, S["look"], ncurtains)
    if transmission < 1:
        view.hdr[view.z > 100] *= .12 + .88*transmission
    puffs = pyro.puffs(S["pyro"], t)
    puffs.density *= np.clip(np.linalg.norm(puffs.pos - cam.pos, axis=1) / np.maximum(puffs.r, .01) - .55, 0, 1)
    return world.finish(S, t, cam, view, sparks, lights, puffs, move=move)
