"""Numerical checks for the shared lens. Run with python -m unittest kits.look.test_look."""
import unittest

import numpy as np

from film import Camera, Segments

from . import api as look
from .sweep import smear, sweep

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


class Sweep(unittest.TestCase):
    """A camera that moves one metre to the right while a spark climbs one metre, both 10 m in front of the lens."""
    def swept(self, one):
        before, after = (Camera(np.array([x, 0., 0.]), CAM.right, CAM.up, CAM.forward, CAM.vfov) for x in (-.5, .5))
        seg = Segments(np.array([[0., 10., .5]]), np.array([[0., 10., -.5]]), RGB, np.array([1e-3]), None if one is None else np.array([one], np.uint8))
        hdr = np.zeros((256, 256, 3), np.float32)
        look.sparks(hdr, np.full((256, 256), np.inf, np.float32), CAM, sweep(seg, CAM, before, after, (256, 256)))
        return hdr[..., 0]

    def test_single_spark_draws_one_needle(self):
        line, area = self.swept(1), self.swept(None)
        np.testing.assert_allclose(line.sum(), area.sum(), rtol=.02)             # the same light
        self.assertLess((line > .02 * line.max()).sum(), .35 * (area > .02 * area.max()).sum())
        y, x = np.nonzero(line > .02 * line.max())
        self.assertLess(np.corrcoef(x, y)[0, 1] * -1, -.95)                      # the camera goes right, so the spark goes left while it climbs: a falling diagonal in pixels
        middle, tip = line[118:138].max(), max(line[y.min()].max(), line[y.max()].max())
        self.assertLess(tip, .5 * middle)


    def test_smeared_land_has_no_copies(self):
        """A lamp on a wall 10 m away becomes one soft stroke: no row of copies at full size, soft ends, the same light."""
        before, after = (Camera(np.array([x, 0., 0.]), CAM.right, CAM.up, CAM.forward, CAM.vfov) for x in (-.5, .5))
        hdr = np.zeros((1080, 600, 3), np.float32)
        hdr[538:542, 298:302] = 1
        line = smear(hdr, np.full((1080, 600), 10., np.float32), CAM, before, after)[540, :, 0].astype(float)
        on = np.nonzero(line > 0)[0]
        np.testing.assert_allclose(line.sum(), 4, rtol=.05)
        middle = line[on[0] + len(on) // 3:on[-1] - len(on) // 3]
        self.assertLess(np.ptp(middle) / middle.mean(), .35)
        self.assertLess(line[on[0] + 3], .3 * middle.mean())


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


class Film(unittest.TestCase):
    def test_exposure_across_presets(self):
        # Same angular size and intensity at every resolution, including an unresolved source.
        means = []
        for h in (270, 540, 1080):
            w = h * 16 // 9
            hdr = np.full((h, w, 3), .18, np.float32)
            hdr[:h//3] = .004
            hdr[h//2:3*h//4, w//3:2*w//3] = RGB[0] * 8
            seg = Segments(np.array([[0., 10., 1.]]), np.array([[.2, 10., 1.]]), RGB * .01, np.array([1e-4]))
            fire = np.zeros_like(hdr)
            look.sparks(fire, np.full((h, w), np.inf, np.float32), CAM, seg)
            total = fire.sum((0, 1), dtype=float) / (CAM.focal(h) / 10)**2
            np.testing.assert_allclose(total, RGB[0] * .01, rtol=1e-6)
            means.append(look.develop(hdr + fire, {"id": "S12"}, 45.9).mean((0, 1)))
        self.assertLess(np.ptp(means, axis=0).max(), .5)

    def test_grain_and_black(self):
        hdr = np.full((270, 480, 3), .18, np.float32)
        first = look.develop(hdr, {}, 1.)
        other = look.develop(hdr, {}, 1. + 1/30)
        np.testing.assert_array_equal(first, look.develop(hdr, {}, 1.))
        crop = first[95:175, 200:280, 0].astype(float)
        self.assertAlmostEqual(crop.std() / 255, .006, delta=.0003)
        self.assertGreater(np.abs(first.astype(float) - other).mean(), 1.)
        self.assertGreater(crop.mean(), first[:30, :30].mean())
        self.assertFalse(look.develop(hdr * 0, {"id": "S26"}, 106.).any())
        from film import shot
        for t in (44.78, 44.99):
            self.assertFalse(look.develop(hdr, shot("S11"), t).any())
        self.assertTrue(look.develop(hdr, shot("S11"), 45.).any())

    def test_bloom_and_red(self):
        from kits.pyro.palette import SALTS
        img = np.zeros((270, 480, 3), np.float32)
        img[135, 240] = SALTS["red"]
        for intensity in (8, 300):
            glow = look.bloom(img * intensity, .2)
            np.testing.assert_allclose(glow.sum((0, 1), dtype=float), np.array(SALTS["red"]) * intensity, rtol=1e-6)
            across, down = glow[135, 250, 0], glow[145, 240, 0]
            if intensity == 8:
                self.assertAlmostEqual(float(across), float(down), places=6)
            else:
                self.assertGreater(across, 2 * down)
            developed = look.develop(img * intensity, {"id": "S12"}, 45.9)
            red = developed[135, 240 if intensity == 8 else 242].astype(float)
            self.assertGreater(red[0], 3 * max(red[1:]))

    def test_unresolved_star_field(self):
        # The storyboard samples look at double size before the film curve.
        n = 3000
        xyz = np.random.default_rng(571).uniform([-.55, 1., -.3], [.55, 1., .3], (n, 3))
        stars = Segments(xyz, xyz, np.full((n, 3), 5 / CAM.focal(540)**2), np.full(n, 1e-5))
        means = []
        for h in (270, 540, 1080):
            scale = 2 if h == 270 else 1
            w = h * 16 // 9
            hdr = np.zeros((h * scale, w * scale, 3), np.float32)
            look.sparks(hdr, np.full(hdr.shape[:2], np.inf, np.float32), CAM, stars)
            if scale == 2:
                hdr = hdr.reshape(h, 2, w, 2, 3).mean((1, 3))
            means.append(look.develop(hdr, {}, .03).mean())
        self.assertLess(np.ptp(means), .01 * 255)
