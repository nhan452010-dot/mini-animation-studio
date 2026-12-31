"""Numerical checks for the shared lens. Run with python -m unittest kits.look.test_look."""
import unittest

import numpy as np

from film import Camera, Segments

from . import api as look

CAM = Camera.looking([0, 0, 0], [0, 1, 0], 60)
RGB = np.array([[1., 0.3, 0.05]])


def stroke(x, end, size=64, lens=None, wall=False):
    # Place a source at f metres so one metre in the test plane spans one pixel.
    f = CAM.focal(size)
    hdr = np.zeros((size, size, 3), np.float32)
    z = np.full(hdr.shape[:2], np.inf, np.float32)
    if wall:
        z[:, :size // 2] = 1
    seg = Segments(np.array([[x, f, .5]]), np.array([[end, f, .5]]), RGB, np.array([1e-4]))
    look.sparks(hdr, z, CAM, seg, lens=lens)
    return hdr


class Sparks(unittest.TestCase):
    def test_tenth_pixel(self):
        centres = []
        for x in np.arange(-10, 11) / 10:
            img = stroke(x, x)
            np.testing.assert_allclose(img.sum((0, 1), dtype=float), RGB[0], rtol=1e-6)
            centres.append(img[..., 0].sum(0) @ (np.arange(64) + .5 - 32))
        np.testing.assert_allclose(np.diff(centres), .1, atol=.005)

    def test_ends_and_visibility(self):
        img = stroke(-9.5, 9.5)
        np.testing.assert_allclose(img.sum((0, 1), dtype=float), RGB[0], rtol=1e-6)
        tip = img[31, 41:45, 0]
        self.assertTrue(np.all(np.diff(tip) < 0))
        np.testing.assert_allclose(tip, img[31:35, 41, 0])
        hidden = stroke(-9.5, 9.5, wall=True)
        self.assertFalse(hidden[:, :32].any())
        np.testing.assert_array_equal(hidden[:, 32:], img[:, 32:])


class Defocus(unittest.TestCase):
    def test_disc(self):
        h = 512
        z = np.full((h, h), np.inf, np.float32)
        hdr = np.zeros((h, h, 3), np.float32)
        hdr[256, 256] = RGB[0]
        lens = (1., 40 / CAM.focal(h))
        blurred = look.defocus(hdr, z, CAM, lens)
        np.testing.assert_allclose(blurred.sum((0, 1), dtype=float), RGB[0], rtol=1e-6)
        np.testing.assert_allclose(blurred[256], blurred[:, 256], atol=1e-8)
        centre, rim, outside = blurred[256, [256, 274, 278], 0]
        self.assertLess(centre, rim)
        self.assertLess(rim, 1.2 * centre)
        self.assertLess(outside, 1e-6)
        light = stroke(.5, .5, h, lens)
        np.testing.assert_allclose(light.sum((0, 1), dtype=float), RGB[0], rtol=1e-6)
        self.assertGreater(light[255, 274, 0], light[255, 256, 0])

    def test_sharp_occluder(self):
        z = np.full((240, 180), np.inf, np.float32)
        hdr = np.full((*z.shape, 3), .025, np.float32)
        z[:, :90] = 1
        hdr[:, :90] = 50
        np.testing.assert_allclose(look.defocus(hdr, z, CAM, (1., .09)), hdr, atol=1e-6)

    def test_mixed_depth_energy(self):
        rng = np.random.default_rng(4)
        hdr = rng.random((240, 180, 3), dtype=np.float32)
        hdr[120, 89] *= 10000
        z = np.full(hdr.shape[:2], np.inf, np.float32)
        z[:, 90:] = 1
        z[150:] = .8
        out = look.defocus(hdr, z, CAM, (1., .09))
        np.testing.assert_allclose(out.sum((0, 1), dtype=float), hdr.sum((0, 1), dtype=float), rtol=1e-6)
