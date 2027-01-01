"""Original intaglios. Millimetres from the centre of each plate, up towards the far edge."""
import cv2
import numpy as np

SCALE = 4


def engrave(london):
    rng = np.random.default_rng(1749 if london else 1481)
    ink = np.zeros((860 * SCALE, 620 * SCALE), np.uint8)
    pi, sin, cos = np.pi, np.sin, np.cos

    def pixels(xy):
        return np.rint((np.asarray(xy) * [1, -1] + [310, 430]) * SCALE).astype(np.int32)

    def shape(xy, tone=0):
        cv2.fillPoly(ink, [pixels(xy)], tone, cv2.LINE_AA)

    def path(xy, w=.53, tone=250):
        cv2.polylines(ink, [pixels(xy)], False, tone, max(1, round(SCALE * w)), cv2.LINE_AA)

    def cut(x, y, a, b, w=.75, bow=0, tone=250):
        # The lozenge point digs in, swings slightly and lifts out.
        d = np.hypot(a - x, b - y) or 1.
        dx, dy = (y - b) / d, (a - x) / d
        m, n = (x + a) / 2, (y + b) / 2
        p = bow + rng.uniform(-.18, .18)
        r = w * rng.uniform(.68, 1.22)
        shape([(x, y), (m + dx * (p - r), n + dy * (p - r)), (a, b), (m + dx * (p + r), n + dy * (p + r))], tone)

    def rect(x, y, a, b, w=.55, fill=None):
        corners = [(x, y), (a, y), (a, b), (x, b), (x, y)]
        if fill is not None:
            shape(corners, fill)
        path(corners, w)

    def arc(x, y, r, h, w=.5, stop=2 * pi, fill=None):
        t = np.linspace(0, stop, 45)
        points = np.column_stack((x + r * cos(t), y + h * sin(t)))
        if fill is not None:
            shape(points, fill)
        path(points, w)

    def star(x, y, r):
        arc(x, y, r * .57, r * .57, .32, fill=0)
        for i, a in enumerate(np.arange(16) * pi / 8):
            k = r * (.54 if i % 2 else rng.uniform(.79, 1.4))
            cut(x, y, x + k * cos(a), y + k * sin(a), .59)
        arc(x, y, 1.3, 1.3, fill=0)

    # Ruling the night sky. Light is the copper left untouched between cuts.
    for j, y in enumerate(np.arange(-124, 379, 1.96)):
        x = -262
        while x < 261:
            a = min(262, x + rng.uniform(28, 126))
            density = .35 + .54 * min(1, ((x + a) / 480)**2 + ((y - 160) / 220)**2)
            cut(x, y, a, y + rng.uniform(-.48, .48), density, .65 * sin(.04 * y + x / 92), 217)
            x = a + rng.uniform(-3, 3)
    for side in (-1, 1):
        for k in range(11):
            x, y = side * rng.uniform(75, 250), rng.uniform(60, 327)
            for i in range(14):
                r = rng.uniform(18, 32) - i
                arc(x, y, r, 22 - 1.36 * i, .29, pi)
        for i in range(145):
            x = side * rng.uniform(135, 261)
            y = rng.uniform(-87, 48)
            arc(x, y, rng.uniform(3, 14), rng.uniform(3, 11), .43, pi, int(rng.choice([0, 210])))
    # The park or river. Short horizontal strokes break up a reflection.
    for y in np.arange(-377, -113, 1.9):
        for _ in range(22):
            x = rng.uniform(-260, 253)
            cut(x, y, min(262, x + rng.uniform(5, 42)), y + rng.uniform(-.62, .62), rng.uniform(.21, .9), tone=222)
    if london:
        for side in (-1, 1):
            for x in (105, 125, 146, 169, 192, 215, 234):
                y = 362 - (x - 101) * .91 + rng.normal(0, 15)
                a = side * min(239, x * 1.13)
                for j in (-2, 0, 2):
                    cut(side * x + j, 10, a + j, y, 1.22 if j == 0 else .48, 4 * side, 0 if j else 255)
                star(a, y, rng.uniform(10, 19))
        for i in range(6):
            arc(0, 195, 82 - 5 * i, 82 - 5 * i, .28, fill=0 if not i else None)
        for i, a in enumerate(np.arange(96) * pi / 48):
            r = (91, 49, 66, 51)[i % 4]
            cut(27 * cos(a), 195 + 27 * sin(a), r * cos(a), 195 + r * sin(a), 1.65 if i % 2 == 0 else .68, 1.6)
        for r in (33, 29, 26, 22):
            arc(0, 195, r, r, 1 if r == 29 else .4, fill=0 if r == 33 else None)
        star(0, 195, 16)
        for x, roof, half, cols in ((-140, -4, 49, 5), (140, -4, 49, 5), (-219, 35, 37, 3), (219, 35, 37, 3), (0, 55, 97, 7)):
            left, right = x - half, x + half
            rect(left, -120, right, roof, 1.2, 0)
            for y in np.arange(-105, roof - 9, 1.65):
                cut(left, y, right, y, 1.5, .25)
            for a in np.linspace(left + 3, right - 3, cols + 1):
                for d in (-2.8, 2.8):
                    u = a + d
                    rect(u - 2, -109, u + 2, roof - 14, .58, 0)
                    cut(u - 1.05, -109, u - 1, roof - 15, .57)
                    for k in (-109, -106, roof - 16, roof - 14):
                        rect(u - 3.5, k, u + 3.5, k + 1.6, .54, 0)
            for j in range(cols):
                a = left + 3 + (j + .5) * (half * 2 - 6) / cols
                r = (half - 3) / cols - 6
                rect(a - r, -104, a + r, roof - 39, .5, 251)
                for k in (0, 1.5, 3.1):
                    arc(a, roof - 39, r + k, 15 + k, .69, pi, 240 if not k else None)
                for k in np.arange(-r, r, 2.7):
                    cut(a + k, -98, a + k, roof - 33, .52, tone=0)
                arc(a, roof - 20, 1.6, 1.6, fill=0)
            for k in (0, 2, 5, 10, 13):
                path([(left - 3, roof - k), (right + 3, roof - k)], 1.2 if k in (0, 10) else .48)
            for u in np.arange(left, right, 3):
                cut(u, roof - 5, u, roof - 10, .92)
            if roof > 0:
                peak = roof + .43 * half
                shape([(left, roof), (x, peak), (right, roof)])
                for k in (0, 3, 6, 10):
                    path([(left + k * 2, roof), (x, peak - k), (right - k * 2, roof)], .9)
                for u in np.arange(7, half - 12, 3):
                    for side in (-1, 1):
                        cut(x + side * u, roof + 2, x + side * u, peak - .43 * u - 6, 1.05)
                star(x, peak - .26 * half, min(11, half * .14))
                for u in (left, x, right):
                    y = peak if u == x else roof
                    rect(u - 3, y, u + 3, y + 7, fill=0)
                    arc(u, y + 10, 3.3, 4, fill=233)
                    cut(u, y + 12, u, y + 23, 1.4)
        for y in range(-125, -109, 3):
            path([(-261, y), (261, y)], 1.4 if y % 2 else .6)
        for x in np.linspace(-258, 258, 32):
            cut(x, -128, np.clip(2.5 * x, -261, 261), -376, .55)
    else:
        for j, a in enumerate(np.linspace(-1.32, 1.32, 45)):
            x, y = 246 * sin(a), 77 + (248 + rng.uniform(-32, 32)) * cos(a)
            start = 96 * sin(a)
            for k in (-4, 4, 0):
                cut(start + k * .5, 20, x + k, y, 4 if k else 1.7, 7 * sin(a), 0 if k else 255)
            for i in range(16):
                f = rng.uniform(.22, 1)
                u = start + f * (x - start) + rng.normal(0, 6)
                v = 20 + f * (y - 20)
                cut(u, v, u + sin(a) * 4, v + cos(a) * 6, .62)
            star(x, y, rng.uniform(7, 17))
        for w, base, top, curve in ((38, 35, 94, 0), (123, -96, 48, 13), (180, -208, -96, 0)):
            rect(-w, base, w, top, 1, 0)
            for y in np.arange(base, top, 3.4):
                u = np.linspace(-1, 1, 46)
                path(np.column_stack((w * u, y - curve * (1 - np.sqrt(1 - u * u)))), .37)
                for x in np.arange(-w + rng.uniform(1, 9), w, 11):
                    v = y - curve * (1 - np.sqrt(1 - (x / w)**2))
                    cut(x, v, x, v + 3.4, .4)
            for a in np.arange(-1.54, 1.56, .017):
                x = w * sin(a)
                if abs(a) > .63 or rng.random() < .18:
                    cut(x, base, x, top, .5 + .55 * abs(a), .38)
            for x in np.arange(-w + 11, w - 4, 21):
                v = top - 27 - curve * (x / w)**2
                rect(x - 3.6, v - 11, x + 3.6, v, fill=250)
                rect(x - 5, v, x + 5, v + 2, fill=0)
                cut(x, v - 10, x, v - 1, .7, tone=0)
            for y in (top - 12, top - 7, top - 5, top):
                u = np.linspace(-1, 1, 46)
                path(np.column_stack(((w + 3) * u, y - curve * (1 - np.sqrt(1 - u * u)))), 1.3)
            for x in np.arange(-w, w - 4, 11):
                v = top - curve * (1 - np.sqrt(1 - (x / w)**2))
                rect(x, v, x + 6, v + 8, .81, 62)
        for x in np.arange(-239, -108, 44):
            for r in range(18, 24, 2):
                arc(x, -222, r, r * 1.5, 1, pi)
        rect(-261, -193, -86, -186, 1, 60)
    # Small onlookers in the park and boatmen give the architecture its scale.
    for i in range(80 if london else 6):
        x, y = rng.uniform(-228, 228), rng.uniform(-335, -164 if london else -269)
        h = (-y - 67) * .16
        if not london:
            shape([(x - 27, y), (x + 28, y), (x + 16, y - 8), (x - 19, y - 8)], 242)
            cut(x - 12, y + 12, x + 34, y - 13, 1)
        arc(x, y + h, h * .074, h * .106, fill=245)
        cut(x - h * .16, y + h * 1.05, x + h * .16, y + h * 1.05, 1.7)
        width = h * (.24 if i % 3 else .10)
        shape([(x - width, y), (x - 2, y + h * .88), (x + 2, y + h * .88), (x + width, y)], 246)
        cut(x, y, x + 2, y + h * .65, .81, tone=0)
        cut(x - 2, y, x - h * .55, y - 4, 1.)
    # A double fillet with a small foliate ornament at each corner.
    for d in (0, 3, 8, 10):
        rect(-275 + d, -391 + d, 275 - d, 391 - d, 1.36 if d == 3 else .36)
    for side in (-1, 1):
        for end in (-1, 1):
            for i in range(9):
                a = i * pi / 16
                cut(265 * side, end * 381, side * (265 - 37 * cos(a)), end * (381 - 37 * sin(a)), 1.48, 4)
            star(262 * side, 378 * end, 7)
    return ink


def impression(london, h):
    """The tooth breaks up ink. The paper was pressed down around the raised ink."""
    ink = engrave(london)
    rng = np.random.default_rng(801 + london)
    rows, cols = ink.shape

    def noise(x, y):
        grid = rng.standard_normal((round(rows / y), round(cols / x)), dtype=np.float32)
        return cv2.resize(grid, (cols, rows), interpolation=cv2.INTER_CUBIC)

    tooth = noise(2, 4)
    fib = .056 * tooth + .057 * noise(9, 1.5) + .045 * noise(1.8, 7) + .039 * noise(24, 32) + .049 * noise(128, 202)
    x = abs(np.arange(cols, dtype=np.float32) / SCALE - 310)
    y = abs(np.arange(rows, dtype=np.float32)[:, None] / SCALE - 430)
    dist = np.maximum(x - 282, y - 398) + .1 * tooth
    line = ink.astype(np.float32) / 255
    relief = .10 * line - .21 * np.tanh(-dist * 2) + .027 * tooth
    rake = cv2.Sobel(relief, cv2.CV_32F, 1, 0, scale=SCALE / 8)
    glints = np.clip(rake * 4, 0, 1)**3 * line
    alb = (.86 + fib) * (1 - line * np.clip(.97 + .05 * tooth, .78, .987))
    alb *= np.clip(1 + rake * 1.35 - .24 * np.exp(-dist**2), .25, 1.8)
    # Filter on the plate, before projection. Fine lines must not disappear between samples.
    sigma = 1180 / h
    return cv2.GaussianBlur(np.dstack((alb, glints)), (0, 0), sigma, sigmaY=sigma * 1.3)
