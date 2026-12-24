"""Bodies from the MakeHuman shapes (CC0): one mesh for everybody, a skeleton that is fitted to each body, skin weights.
Metres, z up, facing -y, the person's left is +x. Vertices are always numbered as in the MakeHuman base mesh."""

import functools
import gzip
import json
from pathlib import Path
import numpy as np
import scipy.sparse as sp
from ..geo import norm
from . import data

SKIN = 13380  # the first vertices are the visible body; after them come eyes, teeth and the helper suit used for clothes
GROUPS = ("body", "helper-tights", "helper-hair", "helper-l-eye", "helper-r-eye")
FINGERS = ("thumb", "index", "middle", "ring", "pinky")
ASIAN = (("asian", 1.0),)


def _axes(P):
    """MakeHuman decimetres, y up, facing +z -> metres, z up, facing -y."""
    return np.stack([P[..., 0], -P[..., 2], P[..., 1]], -1) * 0.1


@functools.lru_cache(None)
def base():
    """Base mesh: V, faces and texture faces per group F / FT, uv, joint marker cubes, bones (names, parent, rig), weights W (n, bones)."""
    folder = data.makehuman()
    V, uv, F, FT = [], [], {}, {}
    group = None
    with open(f"{folder}/3dobjs/base.obj") as f:
        for line in f:
            s = line.split()
            if not s:
                continue
            if s[0] == "v":
                V.append([float(x) for x in s[1:4]])
            elif s[0] == "vt":
                uv.append([float(x) for x in s[1:3]])
            elif s[0] == "g":
                group = s[1]
            elif s[0] == "f":
                q = [x.split("/") for x in s[1:]]
                F.setdefault(group, []).append([int(x[0]) - 1 for x in q])
                FT.setdefault(group, []).append([int(x[1]) - 1 for x in q])
    V = _axes(np.array(V))
    rig = json.loads(Path(f"{folder}/rigs/standard/rig.game_engine.json").read_text())
    weights = json.loads(Path(f"{folder}/rigs/standard/weights.game_engine.json").read_text())["weights"]
    names, todo = [], [b for b in rig if b != "Root"]
    while todo:  # parents before children
        b = next(b for b in todo if rig[b]["parent"] in names or rig[b]["parent"] == "Root")
        names.append(b)
        todo.remove(b)
    W = np.zeros((len(V), len(names)))
    for i, b in enumerate(names):
        k, w = np.array(weights[b]).T
        W[k.astype(int), i] = w
    return dict(
        V=V,
        F={k: np.array(F[k]) for k in GROUPS},
        FT={k: np.array(FT[k]) for k in GROUPS},
        uv=np.array(uv),
        cubes={k: np.unique(np.array(v)) for k, v in F.items() if k.startswith("joint")},
        names=names,
        parent=np.array([names.index(rig[b]["parent"]) if rig[b]["parent"] in names else -1 for b in names]),
        rig=rig,
        W=W / np.maximum(W.sum(1, keepdims=True), 1e-9),
    )


def bone(name):
    return base()["names"].index(name)


@functools.lru_cache(512)
def target(name):
    """A MakeHuman shape as (vertex numbers, offsets in metres)."""
    with gzip.open(f"{data.makehuman()}/targets/{name}.target.gz", "rt") as f:
        a = np.array([line.split() for line in f if line.strip() and line[0] != "#"], float).reshape(-1, 4)
    return a[:, 0].astype(int), _axes(a[:, 1:])


def _between(x, names, knots):
    """Blend weights of the two shapes around x."""
    w = [float(np.interp(x, knots, np.eye(len(knots))[i])) for i in range(len(knots))]
    return [(n, k) for n, k in zip(names, w) if k > 1e-3]


def shape(sex=1.0, age=0.5, muscle=0.5, weight=0.5, race=ASIAN, proportions=0.6, stature=None, details=()):
    """Vertices of a whole person. sex: 0 woman, 1 man. age: 0 baby, 0.19 child, 0.5 young adult, 1 old. weight, muscle: 0 to 1.
    stature: height in metres. details: (MakeHuman target, amount); "*-" stands for both sides."""
    V = base()["V"].copy()

    def morph(name, amount):
        if abs(amount) > 1e-4:
            i, d = target(name)
            V[i] += amount * d

    for g, wg in _between(sex, ("female", "male"), (0, 1)):
        for a, wa in _between(age, ("baby", "child", "young", "old"), (0, 0.1875, 0.5, 1)):
            for r, wr in race:
                morph(f"macrodetails/{r}-{g}-{a}", wg * wa * wr)
            for m, wm in _between(muscle, ("minmuscle", "averagemuscle", "maxmuscle"), (0, 0.5, 1)):
                for k, wk in _between(weight, ("minweight", "averageweight", "maxweight"), (0, 0.5, 1)):
                    w = wg * wa * wm * wk
                    morph(f"macrodetails/universal-{g}-{a}-{m}-{k}", w)
                    if a != "baby":
                        ideal = "idealproportions" if proportions > 0.5 else "uncommonproportions"
                        morph(f"macrodetails/proportions/{g}-{a}-{m}-{k}-{ideal}", w * abs(proportions - 0.5) * 2)
    for name, amount in details:
        for n in (name.replace("*-", "l-"), name.replace("*-", "r-")) if "*-" in name else (name,):
            morph(n, amount)
    floor, top = V[:SKIN, 2].min(), V[:SKIN, 2].max()
    if stature:
        V *= stature / (top - floor)
    V[:, 2] -= V[:SKIN, 2].min()
    return V


def joint(V, name):
    """Position of a joint marker, for example "l-elbow", "r-finger-2-1", "neck"."""
    return V[base()["cubes"][f"joint-{name}"]].mean(0)


def joints(V):
    """Start and end point of every bone in the body V."""
    b = base()

    def at(e):
        return V[b["cubes"][e["cube_name"]] if e["strategy"] == "CUBE" else e["vertex_indices"]].mean(0)

    return np.array([at(b["rig"][n]["head"]) for n in b["names"]]), np.array([at(b["rig"][n]["tail"]) for n in b["names"]])


def mask(name):
    """A MakeHuman region mask (lips, ears, eyelids, face, fingernails, inside-mouth) sampled at the skin vertices, 0 to 1."""
    from PIL import Image

    im = np.asarray(Image.open(f"{data.makehuman()}/textures/mpfb_{name}.jpg").convert("L"), float) / 255
    b = base()
    uv = np.zeros((SKIN, 2))
    uv[b["F"]["body"].ravel()] = b["uv"][b["FT"]["body"].ravel()]
    h, w = im.shape
    return im[np.clip(((1 - uv[:, 1]) * h).astype(int), 0, h - 1), np.clip((uv[:, 0] * w).astype(int), 0, w - 1)]


# ---------------------------------------------------------------- mesh tools
def compact(F):
    """Renumber faces to the vertices they use: (vertex numbers, faces)."""
    ids, inv = np.unique(F, return_inverse=True)
    return ids, inv.reshape(np.shape(F))


def normals(V, F):
    """Area weighted vertex normals of a quad mesh; quads may repeat their last corner."""
    F = np.asarray(F)
    n = np.cross(V[F[:, 2]] - V[F[:, 0]], V[F[:, 3]] - V[F[:, 1]])
    return norm(np.stack([np.bincount(F.ravel(), np.repeat(n[:, k], 4), minlength=len(V)) for k in range(3)], 1))


def edges(F):
    """Unique edges (m, 2) of a quad mesh."""
    e = np.sort(np.stack([F, np.roll(F, -1, 1)], -1).reshape(-1, 2), 1)
    return np.unique(e[e[:, 0] != e[:, 1]], axis=0)


def subdivide(F, n):
    """Catmull-Clark step for a quad mesh of n vertices: sparse matrix (new x old) and new quads. Boundaries stay sharp curves."""
    F = np.asarray(F)
    nf = len(F)
    E = np.sort(np.stack([F, np.roll(F, -1, 1)], -1).reshape(-1, 2), 1)
    U, inv, cnt = np.unique(E, axis=0, return_inverse=True, return_counts=True)
    inv = inv.reshape(-1)
    ne = len(U)
    fi = np.repeat(np.arange(nf), 4)
    Fp = sp.csr_matrix((np.full(nf * 4, 0.25), (fi, F.ravel())), (nf, n))
    Em = sp.csr_matrix((np.full(ne * 2, 0.5), (np.repeat(np.arange(ne), 2), U.ravel())), (ne, n))
    EF = sp.csr_matrix((np.ones(nf * 4), (inv, fi)), (ne, nf))
    inner = (cnt == 2).astype(float)
    Ep = sp.diags(1 - inner * 0.5) @ Em + sp.diags(inner * 0.25) @ EF @ Fp
    val = np.bincount(U.ravel(), minlength=n).astype(float)
    bd = np.zeros(n, bool)
    be = U[cnt != 2]
    bd[be.ravel()] = True
    used = val > 0
    v = np.where(used, val, 1)
    VF = sp.csr_matrix((np.ones(nf * 4), (F.ravel(), fi)), (n, nf))
    VE = sp.csr_matrix((np.ones(ne * 2), (U.ravel(), np.repeat(np.arange(ne), 2))), (n, ne))
    I = sp.identity(n, format="csr")
    Vi = sp.diags(1 / v**2) @ VF @ Fp + sp.diags(2 / v**2) @ VE @ Em + sp.diags((v - 3) / v)
    nb = np.maximum(np.bincount(be.ravel(), minlength=n), 1)
    Vb = (
        I * 0.5
        + sp.diags(0.5 / nb)
        @ sp.csr_matrix((np.ones(len(be) * 2), (be.ravel(), np.repeat(np.arange(len(be)), 2))), (n, len(be)))
        @ Em[np.flatnonzero(cnt != 2)]
        if len(be)
        else I
    )
    m = (bd | ~used).astype(float)
    Vp = sp.diags(1 - m) @ Vi + sp.diags(m) @ Vb
    S = sp.vstack([Vp, Ep, Fp]).tocsr().astype(np.float32)
    e = inv.reshape(nf, 4) + n
    f = np.arange(nf) + n + ne
    Q = np.stack([np.stack([F[:, k], e[:, k], f, e[:, k - 1]], 1) for k in range(4)], 1).reshape(-1, 4)
    return S, Q


def averaging(F, n):
    """Sparse matrix that replaces every vertex by the mean of its neighbours."""
    e = edges(F)
    A = sp.csr_matrix((np.ones(len(e) * 2), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (n, n))
    return sp.diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A


def strongest(W, k=4):
    """The k largest weights per vertex: (numbers, values that sum to 1)."""
    i = np.argsort(-W, 1)[:, :k]
    w = np.take_along_axis(W, i, 1)
    return i, w / np.maximum(w.sum(1, keepdims=True), 1e-9)
