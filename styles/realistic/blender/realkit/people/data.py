"""Open data about the human shape, downloaded once into the work folder at fixed versions. Nothing of it is stored in this repository.

- ICT-FaceKit (MIT, USC Institute for Creative Technologies): a head from 3D scans with 100 identity shapes and 53 expressions.
- MPFB2 / MakeHuman (CC0): body shapes, skeleton, skin weights.
- MakeHuman system assets (CC0): skin photographs."""

import functools
import io
import json
import os
import shutil
import tarfile
import urllib.request
import zipfile
from pathlib import Path
import numpy as np
from ..native import WORK

ROOT = f"{WORK}/people"
ICT = "https://codeload.github.com/ICT-VGL/ICT-FaceKit/tar.gz/da5f95a607f5e6b37755b38d3385d7f2853732e5"
MPFB = "https://codeload.github.com/makehumancommunity/mpfb2/tar.gz/30c159e4632ce72a6c0c6ec9650987cf432608cc"
SKINS = "https://github.com/Makehuman-2/MH2_Asset_Repository_CCO/releases/download/CC0/legacy-mh_system_CC0.zip"


class _Remote(io.RawIOBase):
    """A file on a web server, read piece by piece: the skins are 5 % of a 400 MB archive."""

    def __init__(self, url):
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD")) as r:
            self.url, self.size = r.url, int(r.headers["Content-Length"])
        self.at = 0

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.at

    def seek(self, offset, whence=0):
        self.at = offset + (0, self.at, self.size)[whence]
        return self.at

    def readinto(self, buf):
        n = min(len(buf), self.size - self.at)
        if n <= 0:
            return 0
        ask = urllib.request.Request(self.url, headers={"Range": f"bytes={self.at}-{self.at + n - 1}"})
        with urllib.request.urlopen(ask) as r:
            got = r.read()
        buf[: len(got)] = got
        self.at += len(got)
        return len(got)


def _once(name, fill):
    """Folder ROOT/name, filled by fill(folder) the first time; an interrupted download leaves nothing behind."""
    path = f"{ROOT}/{name}"
    if not os.path.isdir(path):
        part = f"{path}.{os.getpid()}"
        os.makedirs(part)
        fill(part)
        try:
            os.replace(part, path)
        except OSError:
            if not os.path.isdir(path):
                raise
            shutil.rmtree(part)  # another process was faster
    return path


def _untar(url, inside, folder):
    """Extract the plain files below `inside` of a GitHub archive; links and odd paths are skipped."""
    print("downloading", url)
    with urllib.request.urlopen(url) as r, tarfile.open(fileobj=r, mode="r|gz") as t:
        for m in t:
            name = m.name.split("/", 1)[-1]
            if m.isfile() and name.startswith(inside) and ".." not in name:
                out = f"{folder}/{name[len(inside) :]}"
                os.makedirs(os.path.dirname(out), exist_ok=True)
                with open(out, "wb") as f:
                    shutil.copyfileobj(t.extractfile(m), f)


def makehuman():
    """Folder with the MakeHuman base mesh, shapes and skeletons."""
    return _once("makehuman", lambda d: _untar(MPFB, "src/mpfb/data/", d))


def _skins(folder):
    print("downloading skins from", SKINS)
    with zipfile.ZipFile(io.BufferedReader(_Remote(SKINS), 1 << 20)) as z:
        for n in z.namelist():
            part = n.split("/")
            if part[0] == "skins" and "_asian_" in n and n.endswith("diffuse2.png") or n.endswith("diffuse3.png") and "_asian_" in n:
                with open(f"{folder}/{part[1]}.png", "wb") as f:
                    f.write(z.read(n))


def skin_photo(age, sex):
    """Path of a skin photograph in the MakeHuman layout. age: young, middleage, old. sex: female, male."""
    return f"{_once('skins', _skins)}/{age}_asian_{sex}.png"


def _obj_vertices(path):
    with open(path) as f:
        return np.array([line.split()[1:4] for line in f if line.startswith("v ")], np.float32)


def _head(folder):
    raw = f"{folder}/raw"
    _untar(ICT, "FaceXModel/", raw)
    names = json.loads(Path(f"{raw}/vertex_indices.json").read_text())["expressions"]
    base = _obj_vertices(f"{raw}/generic_neutral_mesh.obj")
    metres = lambda V: np.stack([V[..., 0], -V[..., 2], V[..., 1]], -1) * 0.01
    uv, F, FT, part = [], [], [], []
    group = None
    with open(f"{raw}/generic_neutral_mesh.obj") as f:
        for line in f:
            s = line.split()
            if line.startswith("vt "):
                uv.append([float(s[1]), float(s[2])])
            elif line.startswith("usemtl"):
                group = s[1][2:]
            elif line.startswith("f "):
                c = [x.split("/") for x in s[1:]]
                c += [c[-1]] * (4 - len(c))  # a triangle repeats its last corner
                F.append([int(x[0]) - 1 for x in c])
                FT.append([int(x[1]) - 1 for x in c])
                part.append(group)
    np.savez(
        f"{folder}/head.npz",
        V=metres(base),
        identity=metres(np.stack([_obj_vertices(f"{raw}/identity{i:03d}.obj") - base for i in range(100)])),
        expression=metres(np.stack([_obj_vertices(f"{raw}/{n}.obj") - base for n in names])),
        names=names,
        F=np.array(F),
        FT=np.array(FT),
        uv=np.array(uv),
        part=part,
    )
    shutil.rmtree(raw)


@functools.lru_cache(None)
def head():
    """The scanned head: V (26719, 3) in metres facing -y, identity (100, n, 3), expression (53, n, 3), names, F, FT, uv, part."""
    return dict(np.load(f"{_once('head', _head)}/head.npz"))
