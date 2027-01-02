"""A dandelion of light: stems from one heart in all directions, and at the end of each a small parachute that opens last."""

import numpy as np

from shots.s23.s23_silk import expose

DYES = {"blue": [0.34, 0.74, 1.41], "gold": [1.4, 0.79, 0.28], "rose": [1.29, 0.40, 0.54], "pearl": [0.80, 0.84, 1.16]}
# The parachutes lean towards a neighbour in the palette, so that no flower has only one colour.
TIPS = {"blue": [0.80, 0.84, 1.45], "gold": [1.35, 1.02, 0.66], "rose": [1.38, 0.72, 0.62], "pearl": [1.30, 0.86, 0.78]}
STEMS, HAIRS = (210, 360), 13


def soft(u):
    u = np.clip(u, 0, 1)
    return u * u * (3 - 2 * u)


def sphere(n, rng):
    """Even over all directions, then shaken: a seed head is regular, but never a grid."""
    k = np.arange(n) + 0.5
    z = 1 - 2 * k / n
    a = k * 2.39996
    d = np.stack([np.sqrt(1 - z * z) * np.cos(a), np.sqrt(1 - z * z) * np.sin(a), z], 1) + rng.normal(size=(n, 3)) * 1.15 / np.sqrt(n)
    return d / np.linalg.norm(d, axis=1)[:, None]


def grow(flower, seed, t, pulse=1.0, pull=0):
    """Two sets of curves, stems and hairs: points, light at the points, light at the free end."""
    age = t - flower["t"]
    near = flower["colour"] == "pearl"
    rng = np.random.default_rng(812 + seed)
    n = flower.get("stems") or int(rng.integers(*STEMS))
    d = sphere(n, rng)
    if near:
        d = d[(d[:, 2] > -0.6) | (d[:, 1] > 0.12)]          # none of its stems crosses the two people
        n = len(d)
    side = np.cross(d, rng.normal(size=(n, 3)))
    side /= np.linalg.norm(side, axis=1)[:, None]
    up = np.cross(d, side)
    phase = rng.uniform(0, 6.28, (n, 1))
    delay = 0.26 * rng.random((n, 1)) ** 2
    reach = rng.uniform(0.84, 1.06, (n, 1)) * np.where(rng.random((n, 1)) < 0.08, rng.uniform(0.3, 0.7, (n, 1)), 1)
    long = reach * (1 - np.exp(-np.maximum(0, age - delay) * rng.uniform(1.5, 2.3, (n, 1)))) * (0.97 + 0.03 * pulse)
    r = flower["r"]

    u = np.linspace(0, 1, 65 if near else 21)[None, :]
    bow = 0.085 * u**2 * np.sin(phase) + 0.016 * np.sin(7 * u + phase + 0.9 * age) + 0.005 * u**3 * np.sin(23 * u + phase - 5 * age)
    bend = 0.085 * u**2 * np.cos(phase) + 0.012 * np.sin(9 * u - phase + 0.7 * age)
    blade = u[..., None] * d[:, None] + bow[..., None] * side[:, None] + bend[..., None] * up[:, None]
    lean = (r * long * u**2.2)[..., None] * (np.asarray(pull) * 0.62 + [0.03 * np.sin(age * 1.3 + seed), 0, -0.05])
    stem = np.array(flower["pos"]) + (r * long)[..., None] * blade + lean

    dye, tip = np.array(DYES[flower["colour"]]), np.array(TIPS[flower["colour"]])
    if near:
        # All the colours of the sky meet in the last one: every stem takes the dye of one of the others.
        pick = rng.choice(3, n, p=[0.5, 0.26, 0.24])
        dye = (np.array([DYES["blue"], DYES["rose"], DYES["gold"]])[pick] * 0.72 + dye * 0.28)[:, None]
        tip = (np.array([TIPS["blue"], TIPS["rose"], TIPS["gold"]])[pick])[:, None]
    far = np.exp(-np.linalg.norm(flower["pos"]) / 95)
    power = pulse * soft((age - delay) * 5) * rng.uniform(0.25, 1.5, (n, 1)) ** 1.5 * far
    # A crest of light runs up the stem, and the root stays dim so that the heart keeps its threads.
    crest = 0.35 + 0.9 * np.exp(-(((u - 1.25 * np.mod(age * 0.55 + phase / 6.28, 1)) / 0.17) ** 2))
    vein = (0.75 + 0.25 * np.sin(31 * u + phase)) * (np.minimum(1, 0.16 + 1.5 * u) * crest + 0.9 * np.exp(-u / 0.07))
    glow = (power * vein)[..., None] * (dye + (tip - dye) * u[..., None] ** 2)
    knots = (power * 7 * soft((age - delay - 0.25) * 3)).ravel()
    sets = [(stem, glow * (0.52 if near else 0.66), knots * (0.8 if near else 0.5))]

    # The parachutes: a ring of fine hairs around the end of each stem, bent back a little, trembling.
    opened = soft((age - delay - 0.30) / 0.75)
    if opened.max() > 0:
        end, axis = stem[:, -1], stem[:, -1] - stem[:, -4]
        axis /= np.linalg.norm(axis, axis=1)[:, None] + 1e-9
        a = (np.arange(HAIRS)[None, :] + rng.uniform(-0.3, 0.3, (n, HAIRS))) * 6.2832 / HAIRS + phase
        wide = (0.25 + 0.72 * opened) * rng.uniform(0.75, 1.2, (n, HAIRS)) + 0.05 * np.sin(age * 7 + a * 3)
        size = r * 0.135 * opened * long * rng.uniform(0.7, 1.25, (n, HAIRS))
        v = np.linspace(0, 1, 15 if near else 5)[None, None, :, None]
        ring = np.cos(a)[..., None] * side[:, None] + np.sin(a)[..., None] * up[:, None]
        open_, fold = np.sin(wide)[..., None, None], np.cos(wide)[..., None, None]
        hair = end[:, None, None] + size[..., None, None] * (v * fold * axis[:, None, None] + (v * open_ + 0.22 * v**2) * ring[:, :, None])
        shine = (power * opened)[:, :, None] * (0.22 + 0.78 * v[..., 0] ** 3)
        shine = np.broadcast_to(shine, hair.shape[:3]).reshape(n * HAIRS, -1, 1) * (np.repeat(tip, HAIRS, axis=0) if near else tip) * (0.20 if near else 0.25)
        dots = np.repeat(knots * 0.16, HAIRS) * rng.uniform(0, 2, n * HAIRS)
        sets.append((hair.reshape(n * HAIRS, -1, 3), shine, dots))
    return sets


def show(hdr, z, eye, bloom):
    for p, energy, tips in bloom:
        expose(hdr, z, *eye.project(p, z.shape[::-1]), energy, tips)
