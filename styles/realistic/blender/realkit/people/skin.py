"""Skin of a scanned head: colour and relief textures, painted from public domain photographs plus what a photograph cannot give:
the wanted tone, lips, cheeks, beard shadow, hair roots, pores, wrinkles. Positions on the skin are measured on the average head, so
one description fits every face."""

import functools
import hashlib
import json
import os
import cv2
import numpy as np
from PIL import Image
from numba import njit, prange
from scipy.spatial import cKDTree
from .. import geo
from ..geo import smooth
from . import data, face, register

SIZE = {"Face": 2048, "BackHead": 1024}
LINEAR = lambda c: np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
SRGB = lambda c: np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - 0.055)


@njit(parallel=True, fastmath=True, cache=True)
def _fbm(P, octaves, perm, grad):
    out = np.empty(len(P), np.float32)
    for n in prange(len(P)):
        total, amount, weight = 0.0, 1.0, 0.0
        x, y, z = P[n, 0], P[n, 1], P[n, 2]
        for _ in range(octaves):
            i, j, k = int(np.floor(x)), int(np.floor(y)), int(np.floor(z))
            fx, fy, fz = x - i, y - j, z - k
            u, v, w = [f * f * f * (f * (f * 6 - 15) + 10) for f in (fx, fy, fz)]
            s = 0.0
            for dx in (0, 1):
                for dy in (0, 1):
                    for dz in (0, 1):
                        g = grad[perm[perm[perm[(i + dx) & 255] + ((j + dy) & 255)] + ((k + dz) & 255)] & 255]
                        d = g[0] * (fx - dx) + g[1] * (fy - dy) + g[2] * (fz - dz)
                        s += d * (u if dx else 1 - u) * (v if dy else 1 - v) * (w if dz else 1 - w)
            total += amount * 1.6 * s
            weight += amount
            amount *= 0.5
            x, y, z = x * 2.03 + 17.3, y * 2.03 + 17.3, z * 2.03 + 17.3
        out[n] = total / weight
    return out


def fbm(P, octaves):
    """The noise of realkit.geo for millions of points."""
    return _fbm(np.asarray(P, np.float32), octaves, geo._P.astype(np.int64), geo._G.astype(np.float32))


def _fill(img, on, rounds=24):
    """Continue a texture outside its islands, so that no seam shows."""
    img, on = img.astype(np.float32).copy(), on.astype(np.float32)
    for _ in range(rounds):
        w = cv2.blur(on, (5, 5))
        c = cv2.blur(img * (on if img.ndim == 2 else on[..., None]), (5, 5))
        new = (on == 0) & (w > 0)
        img[new] = c[new] / (w[new] if img.ndim == 2 else w[new][:, None])
        on = np.maximum(on, new)
    return img


@functools.lru_cache(None)
def _texels(part):
    """(on, P): which texels are skin, and their place (n, 3) on the average head."""
    tri, w = register.raster(part, SIZE[part])
    on = (tri[..., 0] >= 0) & (tri.max(-1) < 11248)
    V = data.head()["V"]
    return on, (V[tri[on]] * w[on][..., None]).sum(1).astype(np.float32)


@functools.lru_cache(None)
def _photo_uv(part):
    uv = register.photo_coordinates(1024)[part]
    on = ~np.isnan(uv[..., 0])
    uv = _fill(np.nan_to_num(uv), on, 4)
    n = SIZE[part]
    return uv if n == 1024 else cv2.resize(uv, (n, n), interpolation=cv2.INTER_LINEAR)


def _photo(part, age, sex):
    uv = _photo_uv(part)
    im = np.asarray(Image.open(data.skin_photo(age, sex)).convert("RGB"), np.float32) / 255
    s = im.shape[0]
    return LINEAR(
        cv2.remap(im, uv[..., 0] * s - 0.5, (1 - uv[..., 1]) * s - 0.5, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).clip(0, 1)
    )


def _cheek(age, sex):
    """Mean colour of the cheek in a photograph: the place whose colour becomes the wanted tone."""
    return _photo("Face", age, sex)[int(0.40 * 2048) : int(0.46 * 2048), int(0.24 * 2048) : int(0.32 * 2048)].reshape(-1, 3).mean(0)


def _relative(im, centre):
    """A photograph as factors on the skin tone, and its small dark spots (dents)."""
    grey = im.mean(-1)
    rel = np.clip(im / centre, 0.05, 2.2)
    light = rel.mean(-1, keepdims=True)
    rel = light * (rel / light) ** 0.45  # keep the light and dark of the photograph, less of its make-up colours
    return rel, cv2.GaussianBlur(grey, (0, 0), 1.0) - cv2.GaussianBlur(grey, (0, 0), 7.0)


# ---------------------------------------------------------------- regions on the average head
def _uv_of(landmarks):
    H = data.head()
    F, FT = H["F"][H["part"] == "Face"], H["FT"][H["part"] == "Face"]
    first = {}
    for v, t in zip(F.ravel()[::-1], FT.ravel()[::-1]):
        first[v] = t
    return H["uv"][[first[v] for v in face.LM[list(landmarks)]]]


def _polygon(points, soft, size=2048):
    """Soft mask of a closed outline through texture points."""
    n = len(points)
    P = geo.catmull(np.concatenate([points[-1:], points, points[:2]]), 40 * (n + 2) + 1)[40 : 40 * (n + 1)]
    m = np.zeros((size, size), np.uint8)
    cv2.fillPoly(m, [np.round(P * size * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
    return cv2.GaussianBlur(m, (0, 0), soft * size).astype(np.float32) / 255


@functools.lru_cache(None)
def lips():
    """Mask of the lips in the Face texture."""
    return _polygon(_uv_of(range(48, 60)), 0.0022)


def hairline(P, high=0.0):
    """How far (metres) skin points P lie inside the hair: positive on the scalp, negative on the face, around the ears and on the neck."""
    c = np.array([0, 0.005, 0.0])
    a = np.degrees(np.arctan2(np.abs(P[:, 0]), -(P[:, 1] - c[1])))
    line = np.interp(
        a,
        [0, 18, 34, 46, 56, 64, 72, 80, 88, 104, 118, 135, 180],
        [0.090, 0.0915, 0.092, 0.084, 0.064, 0.042, 0.020, 0.016, 0.045, 0.040, -0.010, -0.038, -0.052],
    )
    return P[:, 2] - line - high * smooth(70, 30, a)


@functools.lru_cache(None)
def _pores():
    """Relief of pores and the fine criss-cross of the skin for the Face texture, about -1 to 1."""
    n = SIZE["Face"]
    rng = np.random.default_rng(11)
    cell = 7.0  # texels between two pores: 0.8 mm on the cheek
    g = np.stack(np.meshgrid(np.arange(0, n, cell), np.arange(0, n, cell)), -1).reshape(-1, 2) + rng.uniform(
        0, cell, (int(np.ceil(n / cell)) ** 2, 2)
    )
    deep = rng.uniform(0.3, 1.0, len(g)) ** 2
    y, x = np.mgrid[0:n, 0:n]
    d, i = cKDTree(g).query(np.stack([x, y], -1).reshape(-1, 2), 2, workers=-1)
    pits = -np.exp(-((d[:, 0] / 1.5) ** 2)) * deep[i[:, 0]]
    lines = -np.exp(-(((d[:, 1] - d[:, 0]) / 1.2) ** 2)) * 0.35
    return (pits + lines).reshape(n, n).astype(np.float32)


def _folds(P, age):
    """Depth of the wrinkles of an adult: forehead, frown, crow's feet, under the eyes, mouth folds. age: 0 smooth, 1 old."""
    h = np.zeros(len(P))
    x, z = np.abs(P[:, 0]), P[:, 2]
    warp = 0.0016 * fbm(P * 55, 2)
    front = smooth(-0.05, -0.08, P[:, 1])
    for k, zz in enumerate((0.066, 0.075, 0.085)):  # forehead
        q = z - zz - warp - 0.004 * np.cos(x * 60 + k)
        h -= np.exp(-((q / 0.0008) ** 2)) * smooth(0.050, 0.025, x) * front * 0.9
    for s in (0.0050, 0.0085):  # frown lines between the brows
        h -= np.exp(-(((x - s - warp) / 0.0007) ** 2)) * smooth(0.044, 0.050, z) * smooth(0.066, 0.056, z) * front * 0.5
    corner = np.array([0.049, 0.033])
    dx, dz = x - corner[0], z - corner[1]
    r, a = np.hypot(dx, dz), np.degrees(np.arctan2(dz, dx))
    for t in (-38, -20, -4, 13, 28):  # crow's feet
        h -= np.exp(-(((a - t - 500 * warp) / 3.0) ** 2)) * smooth(0.002, 0.007, r) * smooth(0.024, 0.012, r) * (dx > 0) * 0.8
    under = np.hypot((x - 0.031) / 1.55, z - 0.037)
    for q in (0.0165, 0.0200):  # bags
        h -= np.exp(-(((under - q - warp) / 0.0008) ** 2)) * smooth(0.030, 0.022, z) * front * 0.6
    fold = np.interp(z, [-0.040, -0.028, -0.012, 0.0, 0.008], [0.0370, 0.0345, 0.0275, 0.0215, 0.0185])  # from the nose to the mouth corner
    h -= np.exp(-(((x - fold - warp) / 0.0016) ** 2)) * smooth(-0.044, -0.034, z) * smooth(0.010, 0.002, z) * front * 1.5
    return h * age


def paint(
    part,
    tone,
    age=0.3,
    sex=0.0,
    red=1.0,
    lip=(0.80, 0.56, 0.60),
    beard=0.0,
    hair=(0.012, 0.009, 0.008),
    hair_high=0.0,
    seed=0,
    freckles=0.0,
):
    """(colour (n, n, 3) linear, relief (n, n) in millimetres, shine (n, n)) of one part of the head."""
    on, P = _texels(part)
    n = SIZE[part]
    man = "male" if sex > 0.5 else "female"
    stage = float(np.clip(age, 0, 1)) * 2
    ages = ("young", "middleage", "old")
    i = min(int(stage), 1)
    im = _photo(part, ages[i], man) * (1 - (stage - i)) + _photo(part, ages[i + 1], man) * (stage - i)
    tone = np.array(tone, float)
    rel, dip = _relative(im, _cheek(ages[i], man))
    col = np.ones((n, n, 3)) * tone
    x, z = np.abs(P[:, 0]), P[:, 2]
    c = tone * rel[on] ** (1.0 + 0.5 * float(tone.mean() < 0.25))
    hair_in = hairline(P, hair_high)
    scalp = smooth(-0.003, 0.012, hair_in + 0.005 * fbm(P * 70 + seed, 2))
    c = c * (1 - scalp[:, None]) + tone * (0.75 + 0.25 * rel[on]) * scalp[:, None]  # the photographs show a shaved head
    blob = lambda at, size: np.exp(-(((np.stack([x, P[:, 1], z], 1) - at) / size) ** 2).sum(1))
    warm = blob([0.043, -0.085, -0.002], [0.020, 0.03, 0.016]) * 0.5 + blob([0, -0.125, 0.002], [0.015, 0.02, 0.011]) * 0.12
    warm = np.clip(warm * red * (1 + 0.5 * fbm(P * 60 + seed, 3)), 0, 1)[:, None]
    c = c * (1 + warm * (np.array([1.10, 0.78, 0.74]) - 1))
    shade = (
        blob([0.030, -0.095, 0.020], [0.015, 0.03, 0.006]) * (0.25 + 0.5 * age) + blob([0.031, -0.092, 0.044], [0.017, 0.03, 0.007]) * 0.25
    )
    c = c * (1 + np.clip(shade, 0, 1)[:, None] * (np.array([0.78, 0.68, 0.70]) - 1))
    mottled = 0.07 * fbm(P * 45 + seed, 3) + 0.09 * fbm(P * 210 + seed, 2) + 0.05 * fbm(P * 640 + seed, 2)
    c = c * (1 + mottled * smooth(-0.150, -0.115, z))[:, None]  # none where the neck meets the skin of the body
    if freckles:
        spots = smooth(0.42, 0.62, fbm(P * 330 + seed, 2)) * smooth(0.030, 0.0, np.abs(z - 0.005)) * smooth(-0.04, -0.07, P[:, 1])
        c = c * (1 - (spots * freckles)[:, None] * np.array([0.35, 0.45, 0.5]))
    if beard:
        jaw = smooth(-0.010, -0.018, z + 0.35 * np.clip(x - 0.032, 0, 1)) * smooth(-0.135, -0.105, z) * smooth(0.012, -0.012, P[:, 1])
        jaw = np.maximum(
            jaw, smooth(0.031, 0.024, x) * smooth(-0.029, -0.024, z) * smooth(-0.008, -0.013, z) * smooth(-0.08, -0.09, P[:, 1])
        )
        c = c * (1 + (jaw * beard)[:, None] * (np.array([0.62, 0.66, 0.72]) - 1))
    c = c * (1 - 0.85 * scalp[:, None]) + np.array(hair) * 1.5 * 0.85 * scalp[:, None]
    relief = np.zeros((n, n))
    shine = np.zeros((n, n))
    r = np.zeros(len(P))
    r += np.clip(dip[on] * 2.0, -0.10, 0.05) * (1 - scalp)
    r += _folds(P, float(np.clip(1.6 * age - 0.15, 0, 1.3))) * 0.28
    r += 0.02 * fbm(P * 420, 2)
    s = (
        blob([0, -0.125, 0.015], [0.012, 0.03, 0.020])
        + 0.8 * blob([0, -0.10, 0.080], [0.035, 0.03, 0.016])
        + 0.4 * blob([0.040, -0.09, 0.012], [0.015, 0.03, 0.010])
    )
    if part == "Face":
        m = lips()[on]
        inner = np.clip(m, 0, 1)[:, None]
        y, u = np.nonzero(on)
        crease = fbm(np.stack([u * 0.16, y * 0.018, 0 * u], 1) + seed, 3)
        lipc = tone * np.array(lip) * (1 + 0.16 * crease + 0.10 * fbm(P * 160 + seed, 2))[:, None]
        c = c * (1 - inner) + lipc * inner
        r = r * (1 - m) + m * crease * 0.07 + _pores()[on] * 0.13 * (1 - m) * (0.6 + 0.6 * blob([0.015, -0.11, 0.0], [0.035, 0.05, 0.03]))
        s = s * (1 - m) + 0.9 * m
    col[on], relief[on], shine[on] = c, r, s
    return _fill(col, on).clip(0.001, 1), _fill(relief, on), _fill(shine, on).clip(0, 1)


def paint_body(tone, age=0.3, sex=0.0, **_):
    """The same as paint() for the skin below the neck, on the texture layout of the MakeHuman body."""
    man = "male" if sex > 0.5 else "female"
    stage = float(np.clip(age, 0, 1)) * 2
    ages = ("young", "middleage", "old")
    i = min(int(stage), 1)
    load = lambda a: LINEAR(np.asarray(Image.open(data.skin_photo(a, man)).convert("RGB"), np.float32) / 255)
    im = load(ages[i]) * (1 - (stage - i)) + load(ages[i + 1]) * (stage - i)
    rel, dip = _relative(im, _cheek(ages[i], man))
    tone = np.array(tone, float)
    c = (tone * rel ** (1.0 + 0.5 * float(tone.mean() < 0.25))).clip(0.001, 1)
    return c[::-1], np.clip(dip * 2.0, -0.10, 0.05)[::-1], np.zeros(c.shape[:2])


def textures(small=False, **look):
    """Files with the painted textures: {"Face": (colour.png, relief.png), "BackHead": ..., "Body": ...}. Relief in red (0.5 = level,
    1 = +0.5 mm), shine in green. small: copies of a quarter of the size for people far away."""
    key = hashlib.sha1((json.dumps(look, sort_keys=True, default=float) + str(os.path.getmtime(__file__))).encode()).hexdigest()[:12]
    folder = f"{data.ROOT}/painted/{key}"
    os.makedirs(folder, exist_ok=True)
    out = {}
    for part in (*SIZE, "Body"):
        colour, relief = f"{folder}/{part}-colour.png", f"{folder}/{part}-relief.png"
        if not os.path.exists(relief):
            c, r, s = paint_body(**look) if part == "Body" else paint(part, **look)
            bgr = (SRGB(c)[::-1, :, ::-1] * 65535 + 0.5).astype(np.uint16)
            cv2.imwrite(colour, bgr)
            rel = np.stack([0 * r, s, (r + 0.5).clip(0, 1)], -1)[::-1]
            cv2.imwrite(relief, (rel * 65535 + 0.5).astype(np.uint16))
        out[part] = (colour, relief)
        if small:
            out[part] = tuple(f"{q[:-4]}-small.png" for q in out[part])
            for q, whole in zip(out[part], (colour, relief)):
                if not os.path.exists(q):
                    im = cv2.imread(whole)
                    cv2.imwrite(q, cv2.resize(im, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA))
    return out
