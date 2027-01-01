"""The shared lens and film. Inputs are scene-linear RGB. Develop once after compositing."""
import cv2
import numba as nb
import numpy as np

from .lens import defocus
from .splat import draw as sparks

__all__ = ["bloom", "defocus", "develop", "sparks"]


def _blur(x, sigma, vertical=None):
    return cv2.GaussianBlur(x, (0, 0), sigma, sigmaY=vertical or sigma, borderType=cv2.BORDER_REFLECT)


def bloom(hdr: np.ndarray, strength: float) -> np.ndarray:
    """Redistribute a fraction of the exposure. Blur sizes are parts of the picture's height."""
    if not strength:
        return hdr
    h, w = hdr.shape[:2]
    # Keep a tight core at the working resolution. Use the same sensor grid in all three presets for the skirt.
    core = _blur(hdr, max(.5, h / 660))
    small = cv2.resize(hdr, (480, 270), interpolation=cv2.INTER_AREA) if h >= 270 and w * 9 == h * 16 else hdr
    sh, sw = small.shape[:2]
    size = (sw // 3, sh // 3) if sw % 3 == sh % 3 == 0 else (sw, sh)
    low = cv2.resize(small, size, interpolation=cv2.INTER_AREA)
    skirt = _blur(low, max(.5, size[1] / 48)) * .12 + _blur(low, max(.5, size[1] / 15)) * .05

    # A trace of horizontal scatter only above five stops. Subtract it from the same source.
    peak = np.maximum.reduce(cv2.split(small))
    hot = small * (.035 * np.clip((peak - 32) / 64, 0, 1))[..., None]
    glow = _blur(small * .22 - hot, max(.5, sh / 150)) + cv2.resize(skirt, (sw, sh))
    if hot.any():
        glow += _blur(hot, max(1., sh / 33), .55)
    return hdr * (1 - strength) + (core * .61 + cv2.resize(glow, (w, h))) * strength


# Shadow balance and toe. The highlights use the actual light, including the salts in pyro.palette.
_HOME = (1.16, .94, .76, .070)
_SALTS = (1., 1., 1., .085)
_CHAPTERS = (
    (4, _HOME),                              # soot and ember
    (7, (1.18, .93, .80, .082)),             # lacquer
    (10, (1.10, .98, .86, .080)),            # brown dusk
    (12, _SALTS),
    (18, (.58, .99, 1.55, .068)),            # blue dusk, soft contrast
    (21, (.65, .95, 1.42, .155)),            # glass and city lights
    (25, (.76, .94, 1.39, .090)),            # deep blue
    (26, _SALTS),
    (28, _HOME),
)


@nb.njit(cache=True)
def _print(x, light, grade, flash, grain, dither, hot):
    h, w = x.shape[:2]
    out = np.empty(x.shape, np.uint8)
    for y in range(h):
        for j in range(w):
            # A weak, smooth falloff towards the corners of the frame.
            r2 = ((2*y + 1 - h)**2 + (2*j + 1 - w)**2) / (h*h + w*w)
            peak = max(light[y, j, 0], light[y, j, 1], light[y, j, 2])
            m = peak * (1 - .135 * r2)
            # Bring down the toe without changing hue. Let the shoulder flatten gradually.
            a = m * (.14 + .86 * m / (m + grade[3]) + .20 / (1 + (m / .006)**2))
            value = 1 - np.exp(-1.22 * a / (1 + .26 * a))
            tint = 1 / (1 + (m / .065)**2)
            # Only the source can bleach. Scattered light keeps its colour.
            source = max(x[y, j, 0], x[y, j, 1], x[y, j, 2])
            white = min(1., max(0., np.log2(max(1., source / hot)) / 5)) ** 1.6
            for c in range(3):
                channel = light[y, j, c] / max(peak, 1e-12)
                channel *= 1 + tint * (grade[c] - 1)
                v = value * (channel + white * (1 - channel))
                v += (1 - v) * flash
                v = 12.92 * v if v <= .0031308 else 1.055 * v ** (1 / 2.4) - .055
                # One fine grain pattern across the dyes. Dither before quantising, never lift zero.
                noise = grain[y, j] * min(1., 3 * v, 3 * (1 - v))
                out[y, j, c] = min(255., max(0., 255 * v + noise + dither[y, j]))
    return out


def develop(hdr: np.ndarray, shot: dict, t: float) -> np.ndarray:
    """Expose, scatter, grade and print a deterministic 8-bit sRGB frame at film second t."""
    if any(a <= t < b for a, b in shot.get("black", [])):
        return np.zeros(hdr.shape, np.uint8)
    look = shot.get("look", {})
    x = np.clip(hdr, 0, 400).astype(np.float32)
    np.nan_to_num(x, copy=False)
    x *= float(look.get("exposure", 1.))
    light = bloom(x, float(look.get("bloom", .16)))
    # Sparks default to a 0.75 pixel radius at the draft sampling rate. On a finer
    # sensor, approach the same angular spread above grey, easing off at the shoulder.
    # Keeping some direct light preserves the sharp centre of a moving point.
    height = x.shape[0]
    if height > 540:
        fraction = .6 * (1 - .999 * float(look.get("crisp", 0.)))                 # 1: every pixel of the finer sensor counts, for fires of thousands of thin sparks
        sigma = .75 * np.sqrt(((height / 540)**2 - 1) / fraction)
        peak = np.maximum.reduce(cv2.split(light))
        bright = light * (fraction * (1 - .18 / np.maximum(.18, peak)) / (1 + peak / 24))[..., None]
        light = light - bright + _blur(bright, sigma)
    name = shot.get("id", "")
    n = int(name[1:]) if name[1:].isdigit() else 0
    grade = next((g for end, g in _CHAPTERS if 0 < n <= end), _SALTS)
    flash = 0.
    for w in shot.get("white", []):
        u = max(0., 1 - abs(t - w["t"]) / w["seconds"])
        flash += (1 - flash) * w.get("amount", 1.) * u * u * (3 - 2 * u)
    rng = np.random.default_rng(round(t * 1e6) % (1 << 64))
    # Stochastic rounding contributes 1/6 code squared on average.
    grain = rng.standard_normal(x.shape[:2], dtype=np.float32) * float(np.sqrt((255 * .006)**2 - 1/6))
    return _print(x, light, grade, flash, grain, rng.random(x.shape[:2], dtype=np.float32), float(look.get("whiteAt", 12.)))
