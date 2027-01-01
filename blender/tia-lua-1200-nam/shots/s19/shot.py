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
DIGITS = ("hij", "abged", "abgcd")
BARS = np.array([
    [0., .035, .025, .0036, 0.], [.026, .019, .0041, .014, 0.],
    [.026, -.019, .0041, .014, 0.], [0., -.035, .025, .0036, 0.],
    [-.026, -.019, .0041, .014, 0.], [-.026, .019, .0041, .014, 0.], [0., 0., .024, .0036, 0.],
    [.006, .001, .0041, .031, 0.], [-.004, .023, .0118, .0037, .59], [.006, -.032, .017, .0036, 0.],
])


def firing(t):
    """Cues fall on hundredths of a second. Several tubes can share one instant."""
    y, x = np.mgrid[:ROWS, :COLS]
    sweep = 1.03 * x / (COLS - 1) + .31 * y / (ROWS - 1)
    rhythm = .071 * np.sin(y * .35 + x * .115) + .065 * np.sin(y * .24 - x * .29)
    when = np.rint((sweep + rhythm) * 100) / 100
    age = t - np.maximum(0, when)
    attack = np.exp(-np.maximum(age, 0) / .037)
    echo = .23 * np.exp(-((age - .140 - .016 * np.sin(y * .57)) / .023)**2)
    fired = np.where(age >= 0, .115 + 1.58 * attack + echo, .0).astype(np.float32)
    family = (y // 4 + (x + y // 2) // 14) % len(PALETTE)
    rgb = PALETTE[family] * fired[..., None] + [.0062, .012, .018]
    return rgb.astype(np.float32), fired, cv2.GaussianBlur(rgb.astype(np.float32), (0, 0), 1.55, sigmaY=1.95)


@lru_cache(1)
def city():
    """A soft night skyline with a few large bokeh discs behind the desk."""
    w, h = 1200, 620
    rng = np.random.default_rng(1192)
    img = np.empty((h, w, 3), np.float32)
    yy, xx = np.ogrid[:h, :w]
    glow = np.exp(-((xx - 575) / 525) ** 2 - ((yy - 285) / 208) ** 2)
    img[:] = [.0011, .0016, .0026]
    img += glow[..., None] * [.0078, .013, .020]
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
        cx, cy, hw, hh, angle = digit[i]
        xx, yy = x - cx, y - cy
        u = abs(xx * np.cos(angle) + yy * np.sin(angle))
        v = abs(yy * np.cos(angle) - xx * np.sin(angle))
        if hw > hh:
            s = max(v - hh, u + .72 * v - hw)
        else:
            s = max(u - hw, v + .72 * u - hh)
        d = min(d, s)
    return d


@nb.njit(cache=True, parallel=True)
def glass(size, eye, right, up, forward, f, digit, cue, fired, reflection, t, backdrop, hot, shimmer):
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
            # Cool city lights refract around the raised frame and are lost to the desk below.
            r *= .86
            g *= .86
            b *= .86
            desk = np.exp(-((z + .063 - .11 * x) / .123)**2 - ((abs(x) - .207) / .075)**2)
            desk *= .70 + .30 * np.cos(z * 14 + x * 6)**2
            desk *= 1 + .60 * (1 - ease(.25, .98, t))
            r += desk * .020
            g += desk * .031
            b += desk * .044
            zbuf[i, j] = 14.
            plate = rounded(x, z + .002, .159, .117, .012)
            surround = rounded(x, z + .003, .174, .124, .015)
            cover = 1 - ease(-pitch, pitch, surround)
            if cover > 0:
                zbuf[i, j] = depth
                shade = (1. - ease(-.006, -.0015, plate)) * .52 + .48
                bezel = np.exp(-((surround + .0012) / .0015) ** 2)
                lip = np.exp(-((plate + .0008) / .0008) ** 2)
                streak = np.exp(-((z + .55 * x - .064) / .043) ** 2)
                rim_light = np.exp(-((z - .083 + x * .35) / .078) ** 2)
                lip *= .58 + 1.7 * rim_light
                bezel *= .60 + 1.25 * rim_light
                r = r * (1 - cover) + cover * (.0012 * shade + .005 * bezel + .004 * lip + .0018 * streak)
                g = g * (1 - cover) + cover * (.0022 * shade + .013 * bezel + .010 * lip + .0048 * streak)
                b = b * (1 - cover) + cover * (.0041 * shade + .022 * bezel + .021 * lip + .012 * streak)
                wash = cover * np.exp(-((z - .067 + .34 * x) / .087)**2 - ((x + .041) / .109)**2)
                wash *= (.78 + .22 * np.cos(10 * x + 27 * z)) * (.93 + .06 * hot)
                r += wash * .023
                g += wash * .036
                b += wash * .054
            # Curving shoulders of the desk pick up broad reflected cue waves, behind the bevel.
            rx = (abs(x) - .168) * 1.91
            rz = -.045 + (z + .047) * .51 + np.sin(x * 13.) * .019
            if -.010 < rx < .29 and BOTTOM - .019 < rz < TOP + .018:
                gy = min(ROWS - 1.001, max(0., (TOP - rz) / rise * (ROWS - 1)))
                unmirrored = rx / length
                gx = min(COLS - 1.001, max(0., (unmirrored if x < 0 else 1 - unmirrored) * (COLS - 1)))
                ii, jj = int(gy), int(gx)
                a, c = gx - jj, gy - ii
                gain = .33 * np.exp(-max(0., rx) * 7.9 - ((z + .035) / .071) ** 2)
                gain *= ease(-.010, .010, rx) * (1 - ease(.25, .29, rx))
                gain *= ease(BOTTOM - .019, BOTTOM + .004, rz) * (1 - ease(TOP - .006, TOP + .018, rz))
                gain *= .43 + .57 * np.sin((z + .0016 * np.sin(x * 58)) * 245) ** 6
                rr = rg = rb = 0.
                for k in range(3):
                    colour = ((1 - a) * reflection[ii, jj, k] + a * reflection[ii, jj + 1, k]) * (1 - c)
                    colour += ((1 - a) * reflection[ii + 1, jj, k] + a * reflection[ii + 1, jj + 1, k]) * c
                    if k == 0:
                        rr = colour
                    elif k == 1:
                        rg = colour
                    else:
                        rb = colour
                r += rr * gain
                g += rg * gain
                b += rb * gain
            # A narrow reflection from a light beyond the workstation bends at the glass bevel.
            glass_edge = np.exp(-((abs(x) - .181 - .18 * (z + .01)**2) / .0028) ** 2)
            glass_edge *= np.exp(-((z - .054) / .046) ** 2)
            r += glass_edge * (.018 if x < 0 else .003)
            g += glass_edge * (.010 if x < 0 else .016)
            b += glass_edge * (.005 if x < 0 else .028)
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
                    echo = figure(x + .004 - .003 * x / .11, z - .0689 + .016 * x, digit)
                    ghost = (1 - ease(.0011, .0032, echo)) * .032
                    r += body * .69 + ghost * .32
                    g += body * .94 + ghost * .73
                    b += body + ghost
                axis = (z - .025) / .093
                rules = abs((axis * 9.0) % 1 - .5)
                scale = (1 - ease(.03, .12, rules)) * (1 - ease(.001, .002, abs(abs(x) - .111)))
                scale *= ease(.02, .06, axis) * (1 - ease(.88, .93, axis))
                # A hairline reflected in the cover gently bends across the actual row of ticks.
                cover_glint = .009 * np.exp(-((z - .096 - .86 * (x + .018) ** 2) / .00160) ** 2)
                cover_glint *= (1 - ease(.044, .120, abs(x + .036))) * ease(.028, .072, abs(x))
                scale += cover_glint * 5
                r += scale * .011
                g += scale * .033
                b += scale * .051
            if cover > 0:
                # RGB stripe and black matrix fade before they fall below the sensor's Nyquist limit.
                lattice = max(0., 1 - pitch / .0008) * .33
                subpixel = (x * 2440) % 1
                fill = 1 - .24 * ease(.35, .49, abs((z * 1350) % 1 - .5))
                r *= 1 - lattice * (1 - fill * (1 - abs(subpixel - .18)))
                g *= 1 - lattice * (1 - fill * (1 - abs(subpixel - .50)))
                b *= 1 - lattice * (1 - fill * (1 - abs(subpixel - .82)))
                u, v = x * 175, z * 175
                ci, cj = np.floor(u), np.floor(v)
                if noise(ci, cj) > .945:
                    dust = np.hypot(u - ci - .23 - .52 * noise(ci + 1, cj),
                                    v - cj - .23 - .52 * noise(ci, cj + 1))
                    fleck = (1 - ease(.010, .049 + pitch * 145, dust)) * (.016 + .091 * noise(ci + 8, cj + 2))
                    r += fleck * .66
                    g += fleck * .85
                    b += fleck
            # The fingertip lives on a separate near plane, with room for a dim reflected tip
            # on the cover. Its silhouette reaches in from the side and never reaches a cue.
            finger_depth = (-.065 - eye[1]) / dy
            fx, fz = eye[0] + dx * finger_depth, eye[2] + dz * finger_depth
            tip_x, tip_z = .121 - .0051 * shimmer, -.017 - .0040 * shimmer
            fu = .897 * (fx - tip_x) - .442 * (fz - tip_z)
            fv = .442 * (fx - tip_x) + .897 * (fz - tip_z)
            radius = .0108 + min(.019, max(0., fu * .147))
            bend = .013 * ease(.025, .092, fu)
            d = np.hypot(min(0., fu), fv + bend) - radius
            shade = 1 - ease(-.0007, .0016, d)
            if shade > 0:
                zbuf[i, j] = finger_depth
                cross = (fv + bend) / radius
                dome = np.sqrt(max(0., 1 - cross * cross - (min(0., fu) / radius)**2))
                rim = np.exp(-((cross - .67) / .33) ** 2) * np.exp(-max(0., fu) / .056)
                tip_light = np.exp(-((fu + .002) / .020) ** 2)
                nail_curve = rounded(fu - .002 + .28 * fv, fv - .0039, .0091, .0050, .0033)
                nail = 1 - ease(-.001, .0004, nail_curve)
                cuticle = np.exp(-((nail_curve - .0003) / .0012) ** 2) * ease(-.004, .008, fu)
                pores = .92 + .08 * np.cos(fu * 2320 + 2.1 * np.sin(fv * 660)) * np.cos(fv * 1410)
                crease = 1 - .26 * np.exp(-((fu - .029 + .006 * cross**2) / .0017) ** 2)
                cuff = 1 - .85 * ease(.057, .091, fu + .65 * fv)
                skin = (.0035 + (.059 * rim + .016 * dome) * pores * crease) * cuff
                specular = (1.08 * hot * nail + cuticle) * .027 * tip_light
                specular *= .18 + .82 * np.exp(-((cross - .53) / .27) ** 2)
                sweep = .046 * np.exp(-((x - (LEFT + length * t / 1.5)) / .061) ** 2) * (1 - abs(cross) * .52) * cuff
                screen_bounce = .0055 * dome * np.exp(-max(0., fu) / .037) * cuff
                r = r * (1 - shade) + shade * (skin + specular * .63 + sweep * .25)
                g = g * (1 - shade) + shade * (skin * .41 + specular * .80 + sweep * .73 + screen_bounce)
                b = b * (1 - shade) + shade * (skin * .32 + specular + sweep + screen_bounce * 1.4)
            elif plate < 0:
                xr, zr = x - tip_x + .012, z - tip_z + .015
                along, cross = .897 * xr - .442 * zr, .442 * xr + .897 * zr
                reflected = np.exp(-((along / .020) ** 2 + (cross / .0075) ** 2))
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
    cue, fired, reflection = firing(t - S["t0"])
    hot = 1.07 + 2.8 * np.exp(-(t - S["events"][phase]["t"]) / .106)
    shimmer = np.sin(np.pi * (t - S["t0"]) / 1.5)
    hdr, z = glass(size, cam.pos, cam.right, cam.up, cam.forward, cam.focal(size[1]), digit, cue, fired, reflection, t - S["t0"], city(), hot, shimmer)
    return Frame(hdr, z)
