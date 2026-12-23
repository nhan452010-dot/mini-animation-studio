"""Work folder and the C++ parts, which compile themselves for the machine they run on."""

import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.environ.get("REALISTIC_WORK", os.path.expanduser("~/realistic-work"))  # caches and pictures; never inside the repository
SOURCES = {
    "fluid": [],
    "sky": [],
    "vol.so": ["-shared", "-fPIC", "-fvisibility=hidden"],
    "post.so": ["-shared", "-fPIC", "-fvisibility=hidden"],
}


def native(name):
    """Path of a compiled part ("fluid", "sky", "vol.so", "post.so"); compiled when it is missing or older than its source."""
    src = f"{HERE}/sim/{name.split('.')[0]}.cpp"
    out = f"{WORK}/bin/{name}"
    newest = max(os.path.getmtime(f) for f in (src, f"{HERE}/sim/vol.hpp", f"{HERE}/sim/common.hpp"))
    if not os.path.exists(out) or os.path.getmtime(out) < newest:
        os.makedirs(os.path.dirname(out), exist_ok=True)
        part = f"{out}.{os.getpid()}"
        subprocess.run(
            ["g++", "-O3", "-march=native", "-ffast-math", "-fopenmp", "-std=c++17", *SOURCES[name], "-o", part, src], check=True
        )
        os.replace(part, out)
    return out
