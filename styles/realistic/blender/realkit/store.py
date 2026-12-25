"""Meshes and pictures on disk: building a house or a boat takes seconds, reading it back does not. Several processes may work in the same
folder, so a file appears under its name only when it is complete."""

import hashlib, os, pickle
import numpy as np
from .native import WORK

START = {}  # module -> time of its last change when it was first asked for: this process keeps the code it started with


def _age(module):
    return START.setdefault(module.__name__, os.path.getmtime(module.__file__))


def geometry(key, make, modules):
    """Arrays of the Geo that make() returns. key: everything the shape depends on; modules: the code that builds it."""
    p = f"{WORK}/geometry/{hashlib.md5(f'{key}|{max(map(_age, modules))}'.encode()).hexdigest()[:16]}.pkl"
    if os.path.exists(p):
        with open(p, "rb") as f:
            return pickle.load(f)
    a = make().arrays()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    t = f"{p}.{os.getpid()}"
    with open(t, "wb") as f:
        pickle.dump(a, f, 4)
    os.replace(t, p)
    return a


def savez(path, **arrays):
    """numpy.savez, seen by other processes only when it is complete."""
    part = f"{path}.{os.getpid()}.npz"
    np.savez(part, **arrays)
    os.replace(part, path)


def picture(path, im):
    """A PIL image as PNG, seen by other processes only when it is complete."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    im.save(f"{path}.{os.getpid()}", "PNG")
    os.replace(f"{path}.{os.getpid()}", path)
