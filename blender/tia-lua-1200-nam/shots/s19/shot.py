"""A firing plan on glass, lit only by its display and the city outside."""
from functools import lru_cache

import cv2
import numba as nb
import numpy as np

from film import Frame, camera_at, shot
from kits.pyro.palette import colour

S = shot("S19")
COLS, ROWS = 48, 25
LEFT, RIGHT = -.142, .142
TOP, BOTTOM = .008, -.071
PALETTE = np.array([colour(c) for c in ("blue", "teal", "green", "gold", "red", "violet")], np.float32)

# Each figure is the outline of one illuminated seven-segment display.
DIGITS = ("bc", "abged", "abgcd")
BARS = np.array([
    [0., .035, .025, .0036], [.026, .019, .0041, .014],
    [.026, -.019, .0041, .014], [0., -.035, .025, .0036],
    [-.026, -.019, .0041, .014], [-.026, .019, .0041, .014], [0., 0., .024, .0036],
])


def firing(t):
    """Cues fall on hundredths of a second. Several tubes can share one instant."""
    y, x = np.mgrid[:ROWS, :COLS]
    sweep = 1.03 * x / (COLS - 1) + .31 * y / (ROWS - 1)
    rhythm = .043 * np.sin(y * .46 + x * .112) + .053 * np.sin(y * .24 - x * .37)
    when = np.rint((sweep + rhythm) * 100) / 100
    age = t - np.maximum(0, when)
    attack = np.exp(-np.maximum(age, 0) / .060)
    fired = np.where(age >= 0, .17 + 1.36 * attack, .0).astype(np.float32)
    family = (y // 4 + (x + y // 2) // 14) % len(PALETTE)
    rgb = PALETTE[family] * fired[..., None] + [.0062, .012, .018]
    return rgb.astype(np.float32), fired


@lru_cache(1)
def city():
    """A soft night skyline with a few large bokeh discs behind the desk."""
    w, h = 1200, 620
    rng = np.random.default_rng(1192)
    img = np.empty((h, w, 3), np.float32)
    yy, xx = np.ogrid[:h, :w]
    glow = np.exp(-((xx - 575) / 525) ** 2 - ((yy - 285) / 208) ** 2)
    img[:] = [.0011, .0016, .0026]
    img += glow[..., None] * [.0025, .0040, .0088]
    buildings = np.zeros_like(img)
    for k in range(48):
        x = int(k * 25 + rng.uniform(-15, 4))
        top = int(rng.uniform(99, 322))
        width = int(rng.uniform(12, 35))
        cv2.rectangle(img, (x, top), (x + width, 470), (.001, .0018, .0036), -1)
        for y in range(top + 6, 450, 12):
            for j in range(x + 3, x + width - 2, 8):
                if rng.random() < .39:
                    tint = (.27, .62, 1.) if rng.random() < .56 else (1., .39, .12)
                    rgb = tuple(rng.uniform(.02, .18) * np.array(tint))
                    cv2.rectangle(buildings, (j, y), (j + 2, y + 3), rgb, -1)
    for x, y, r, rgb in [(126, 212, 13, (.24, .085, .025)), (211, 291, 8, (.084, .19, .38)),
                         (1058, 170, 12, (.042, .18, .32)), (1097, 251, 7, (.32, .13, .035)),
                         (42, 351, 11, (.10, .28, .38)), (958, 229, 5, (.21, .038, .016))]:
        cv2.circle(buildings, (x, y), r, rgb, -1)
    return cv2.GaussianBlur(img + buildings, (0, 0), 8.4)


@nb.njit(cache=True, inline="always")
def ease(lo, hi, x):
    u = min(1., max(0., (x - lo) / (hi - lo)))
    return u * u * (3 - 2 * u)


@nb.njit(cache=True, inline="always")
def noise(x, y):
    value = np.sin(x * 127.1 + y * 311.7) * 43758.5453
    return value - np.floor(value)


@nb.njit(cache=True, inline="always")
def rounded(x, y, width, height, radius):
    a, b = abs(x) - width + radius, abs(y) - height + radius
    return np.hypot(max(a, 0), max(b, 0)) + min(max(a, b), 0) - radius


@nb.njit(cache=True, inline="always")
def figure(x, y, digit):
    d = .25
    for i in range(len(digit)):
        cx, cy, hw, hh = digit[i]
        u, v = abs(x - cx), abs(y - cy)
        if hw > hh:
            s = max(v - hh, u + .72 * v - hw)
        else:
            s = max(u - hw, v + .72 * u - hh)
        d = min(d, s)
    return d


@nb.njit(cache=True, parallel=True)
def glass(size, eye, right, up, forward, f, digit, cue, fired, t, backdrop, hot, shimmer):
    w, h = size
    hdr = np.empty((h, w, 3), np.float32)
    zbuf = np.empty((h, w), np.float32)
    length = RIGHT - LEFT
    rise = TOP - BOTTOM
    bw, bh = backdrop.shape[1], backdrop.shape[0]
    for i in nb.prange(h):
        py = (.5 * h - i - .5) / f
        for j in range(w):
            px = (j + .5 - .5 * w) / f
            dx = forward[0] + px * right[0] + py * up[0]
            dy = forward[1] + px * right[1] + py * up[1]
            dz = forward[2] + px * right[2] + py * up[2]
            depth = -eye[1] / dy
            x, z = eye[0] + dx * depth, eye[2] + dz * depth
            pitch = depth / f
            # The city has very little parallax. The glass and its reflected image slide past it.
            bx = int(min(bw - 1, max(0, (j / w + .11 * (eye[0] - .09)) * bw)))
            by = int(min(bh - 1, max(0, (i / h - .067 * eye[2]) * bh)))
            r, g, b = backdrop[by, bx]
            zbuf[i, j] = 14.
            plate = rounded(x, z + .002, .159, .117, .012)
            surround = rounded(x, z + .003, .172, .124, .015)
            cover = 1 - ease(-pitch, pitch, surround)
            if cover > 0:
                zbuf[i, j] = depth
                shade = (1. - ease(-.006, -.0015, plate)) * .52 + .48
                bezel = np.exp(-((surround + .0012) / .0015) ** 2)
                lip = np.exp(-((plate + .0008) / .0008) ** 2)
                streak = np.exp(-((z + .5 * x - .079) / .031) ** 2)
                r = r * (1 - cover) + cover * (.0012 * shade + .005 * bezel + .004 * lip + .0018 * streak)
                g = g * (1 - cover) + cover * (.0022 * shade + .013 * bezel + .010 * lip + .0048 * streak)
                b = b * (1 - cover) + cover * (.0041 * shade + .022 * bezel + .021 * lip + .012 * streak)
            # A reflected copy of the light field falls on the sloped shoulders of the glass desk.
            rx = (abs(x) - .170) * 1.26
            rz = -.049 + (z + .080) * .48 + np.sin(x * 19.) * .018
            if rx > -.008 and BOTTOM < rz < TOP:
                gi = int(min(ROWS - 1, max(0, (TOP - rz) / rise * ROWS)))
                gj = int(min(COLS - 1, max(0, rx / length * COLS)))
                rr, rg, rb = cue[gi, gj if x < 0 else COLS - gj - 1]
                gain = .075 * np.exp(-rx * 11) * np.exp(-((z + .050) / .043) ** 2)
                gain *= .33 + .67 * np.sin((z + .0006 * np.sin(x * 78)) * 349) ** 8
                r += rr * gain
                g += rg * gain
                b += rb * gain
            if plate < 0:
                div = np.exp(-((z - .025) / .00050) ** 2) * (1 - ease(.122, .144, abs(x)))
                marker = np.exp(-((x - (LEFT + length * t / 1.5)) / .00062) ** 2)
                bar = np.exp(-((z - .024) / .0014) ** 2) * ease(LEFT - pitch, LEFT + pitch, x)
                bar *= 1 - ease(-pitch, pitch, x - (LEFT + length * t / 1.5))
                r += .033 * div + .10 * bar
                g += .080 * div + .40 * bar
                b += .108 * div + .64 * bar
                if LEFT < x < RIGHT and BOTTOM < z < TOP:
                    gx, gy = (x - LEFT) / length * COLS, (TOP - z) / rise * ROWS
                    ix, iy = min(int(gx), COLS - 1), min(int(gy), ROWS - 1)
                    ux, uy = gx - ix - .5, gy - iy - .5
                    cell = 1 - ease(-.065, .075, rounded(ux, uy, .37, .36, .10))
                    glass_cell = .73 + .27 * ease(-.28, .29, -uy)
                    rr, rg, rb = cue[iy, ix]
                    trace = marker * (.095 + .12 * fired[iy, ix])
                    r += rr * cell * glass_cell + trace * .56
                    g += rg * cell * glass_cell + trace * .79
                    b += rb * cell * glass_cell + trace
                if abs(x) < .113 and z > .026:
                    s = figure(x + .009, z - .073, digit)
                    body = (1 - ease(-pitch, pitch, s)) * hot
                    echo = figure(x + .007, z - .0714, digit)
                    ghost = (1 - ease(pitch, 3 * pitch, echo)) * .045
                    r += body * .69 + ghost * .32
                    g += body * .94 + ghost * .73
                    b += body + ghost
                axis = (z - .025) / .093
                rules = abs((axis * 9.0) % 1 - .5)
                scale = (1 - ease(.03, .12, rules)) * (1 - ease(.001, .002, abs(abs(x) - .111)))
                scale *= ease(.02, .06, axis) * (1 - ease(.88, .93, axis))
                r += scale * .011
                g += scale * .033
                b += scale * .051
            if cover > 0:
                # RGB stripe and black matrix fade before they fall below the sensor's Nyquist limit.
                lattice = max(0., 1 - pitch / .0008) * .43
                subpixel = (x * 3810) % 1
                fill = 1 - .24 * ease(.35, .49, abs((z * 1350) % 1 - .5))
                r *= 1 - lattice * (1 - fill * (1 - abs(subpixel - .18)))
                g *= 1 - lattice * (1 - fill * (1 - abs(subpixel - .50)))
                b *= 1 - lattice * (1 - fill * (1 - abs(subpixel - .82)))
                u, v = x * 175, z * 175
                ci, cj = np.floor(u), np.floor(v)
                if noise(ci, cj) > .945:
                    dust = np.hypot(u - ci - .23 - .52 * noise(ci + 1, cj),
                                    v - cj - .23 - .52 * noise(ci, cj + 1))
                    fleck = (1 - ease(.010, .049 + pitch * 145, dust)) * max(.0, .081 * noise(ci + 8, cj + 2))
                    r += fleck * .66
                    g += fleck * .85
                    b += fleck
            # The fingertip lives on a separate near plane, with room for a dim reflected tip
            # on the cover. Its silhouette reaches in from the side and never reaches a cue.
            finger_depth = (-.065 - eye[1]) / dy
            fx, fz = eye[0] + dx * finger_depth, eye[2] + dz * finger_depth
            tip_x, tip_z = .112 - .0041 * shimmer, -.020 - .0040 * shimmer
            fu = .897 * (fx - tip_x) - .442 * (fz - tip_z)
            fv = .442 * (fx - tip_x) + .897 * (fz - tip_z)
            radius = .0122 + min(.015, max(0., fu * .17))
            d = np.hypot(min(0., fu), fv + .011 * ease(.032, .092, fu)) - radius
            shade = 1 - ease(-.0007, .0016, d)
            if shade > 0:
                zbuf[i, j] = finger_depth
                cross = fv / radius
                rim = np.exp(-((cross - .65) / .27) ** 2) * np.exp(-max(0., fu) / .081)
                digit_light = hot * np.exp(-(fu + .004) ** 2 / .001) * .043
                nail = 1 - ease(-.0008, .0009, rounded(fu - .002, fv - .0038, .011, .0052, .0045))
                lines = .94 + .06 * np.cos(fu * 2870 + 2.1 * np.sin(fv * 510))
                cuff = 1 - .67 * ease(.06, .084, fu + .65 * fv)
                skin = (.0042 + .097 * rim * lines + digit_light * nail) * cuff
                sweep = .012 * np.exp(-((x - (LEFT + length * t / 1.5)) / .048) ** 2) * (1 - abs(cross) * .3)
                r = r * (1 - shade) + shade * (skin * 1.02 + sweep * .30)
                g = g * (1 - shade) + shade * (skin * .53 + sweep * .77)
                b = b * (1 - shade) + shade * (skin * .43 + sweep)
            elif plate < 0:
                reflected = np.exp(-(((x - tip_x - .012) / .011) ** 2 + ((z - tip_z + .014) / .010) ** 2))
                r = r * (1 - .37 * reflected) + .021 * reflected
                g = g * (1 - .46 * reflected) + .013 * reflected
                b = b * (1 - .48 * reflected) + .010 * reflected
            hdr[i, j, 0] = r
            hdr[i, j, 1] = g
            hdr[i, j, 2] = b
    return hdr, zbuf


def frame(t, size, quality):
    cam = camera_at(S, t)
    phase = int(np.searchsorted([event["t"] for event in S["events"][:3]], t, side="right") - 1)
    phase = min(2, max(0, phase))
    digit = BARS[[ord(c) - ord("a") for c in DIGITS[2 - phase]]]
    cue, fired = firing(t - S["t0"])
    hot = 1.07 + 2.8 * np.exp(-(t - S["events"][phase]["t"]) / .106)
    shimmer = np.sin(np.pi * (t - S["t0"]) / 1.5)
    hdr, z = glass(size, cam.pos, cam.right, cam.up, cam.forward, cam.focal(size[1]), digit, cue, fired, t - S["t0"], city(), hot, shimmer)
    return Frame(hdr, z)
