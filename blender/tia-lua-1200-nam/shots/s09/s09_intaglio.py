"""Burin strokes in millimetres, measured from the centre of each copper plate."""
import cv2
import numpy as np

SCALE = 4


def engrave(london):
    ink = np.zeros((860 * SCALE, 620 * SCALE), np.uint8)

    def line(x, y, u, v, w=1):
        point = lambda x, y: (round((310 + x) * SCALE), round((430 - y) * SCALE))
        cv2.line(ink, point(x, y), point(u, v), 255, round(w * SCALE), cv2.LINE_AA)

    for s in (-1, 1):
        line(-280, s * 400, 280, s * 400)
        line(s * 280, -400, s * 280, 400)
    if london:
        for x, y, w in ((0, 55, 185), (-140, -5, 90), (140, -5, 90), (-219, 35, 68), (219, 35, 68)):
            line(x - w / 2, y, x + w / 2, y, 2)
            for a in np.arange(x - w / 2, x + w / 2, 9):
                line(a, y, a, -120, 2)
        line(-255, -120, 255, -120, 3)
        for a in np.arange(48) * np.pi / 24:
            line(25 * np.sin(a), 190 + 25 * np.cos(a), 74 * np.sin(a), 190 + 74 * np.cos(a))
    else:
        for w, y, top in ((185, -210, -95), (120, -95, 30), (39, 30, 75)):
            for x in np.arange(-w, w, 6):
                line(x, y, x, top)
            line(-w, top, w, top, 3)
        for a in np.linspace(-1.35, 1.35, 46):
            line(105 * np.sin(a), 40, 258 * np.sin(a), 40 + 290 * np.cos(a))
    return ink
