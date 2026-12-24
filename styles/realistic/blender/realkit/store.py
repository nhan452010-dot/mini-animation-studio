"""Meshes on disk: building a house or a boat takes seconds, reading it back does not."""

import hashlib, os, pickle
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
