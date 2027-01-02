"""Trace the hall directly with Blender's Embree library, without writing a multi-layer EXR per exposure."""
import ctypes as ct
import hashlib
import importlib.util
import os
import subprocess
from functools import lru_cache
from pathlib import Path

import numpy as np

from kits import world
from kits.world.api import WORK

# Rosewood, gold, lacquer, black silk, silk screen, slate, lantern paper, dancer, guard, stoneware, firecracker.
COLOR = np.array([[.095, .033, .018], [.75, .48, .16], [.35, .028, .014], [.0015, .001, .001],
                  [.33, .21, .13], [.026, .021, .02], [1.8, .14, .014], [.13, .013, .008], [.037, .042, .055],
                  [.72, .65, .52], [.68, .093, .009], [.59, .24, .081], [.015, .012, .01], [.044, .039, .034]], np.float32)


@lru_cache(1)
def kernel():
    source = Path(__file__).with_name("palace.cpp")
    lib = Path(importlib.util.find_spec("bpy").origin).parent / "lib"
    folder = WORK / "s06"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / (hashlib.sha256(source.read_bytes()).hexdigest()[:16] + ".so")
    if not target.exists():
        tmp = target.with_suffix(f".{os.getpid()}.tmp")
        subprocess.run(["g++", "-O3", "-march=native", "-ffast-math", "-fopenmp", "-shared", "-fPIC", "-std=c++17", str(source),
                        f"-Wl,-rpath,{lib}", str(lib / "libembree4.so.4"), "-o", str(tmp)], check=True)
        tmp.replace(target)
    trace = ct.CDLL(str(target)).trace
    trace.argtypes = [ct.c_int] * 6 + [ct.c_void_p] * 10
    trace.restype = None
    return trace


def render(g, size, cam, samples, lamps, screen=None):
    w, h = size
    v, t, q, tm, qm, _ = g.arrays()
    tri = np.concatenate((t, q[:, [0, 1, 2]], q[:, [0, 2, 3]])).astype(np.int32)
    mat = np.concatenate((tm, qm, qm)).astype(np.int32)
    # Embree may read the fourth float at the last vertex.
    vertices = np.vstack((v, np.zeros((1, 3)))).astype(np.float32)
    camera = np.array([cam.pos, cam.forward, cam.right / cam.focal(h), -cam.up / cam.focal(h)], np.float32)
    lights = np.array([[p.pos, p.rgb] for p in lamps], np.float32)
    hdr = np.empty((h, w, 3), np.float32)
    z, wet = (np.empty((h, w), np.float32) for _ in range(2))
    assert lights.shape == (4 if screen else 9, 2, 3) and len(mat) == len(tri) and 0 <= mat.min() <= mat.max() < len(COLOR)
    wings = np.empty_like(z) if screen else np.empty(0, np.float32)
    if screen:
        camera = np.vstack((camera, np.array([[0, screen, 0]], np.float32)))
    else:
        camera = np.vstack((camera, np.array([[lamps[0].size, 0, 0]], np.float32)))
    buffers = [vertices, tri, mat, COLOR, lights, camera, hdr, z, wet, wings]
    kernel()(w, h, samples, len(v), len(tri), len(lamps), *(a.ctypes.data for a in buffers))
    if screen:
        return hdr, z, wet, wings
    return world.View(hdr, z, np.zeros_like(z), np.zeros_like(z)), wet
