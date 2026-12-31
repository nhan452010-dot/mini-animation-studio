"""Run with .venv/bin/python -m unittest kits.world.test_world (one Blender process)."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from film import Camera, Light, Segments
from kits.look.api import sparks

from . import api as world
from .sky import mirror

SIZE = (144, 224)
CAM = Camera.looking((0, -1, 1), (0, 3, 1), 48)
DARK = {"ambient": (0, 0, 0)}
LAMPS = [Light(np.array(pos), np.array(rgb), 0.01) for pos, rgb in (
    ((-0.9, 0., 2.), (4., 4., 4.)), ((1., 0., 0.), (2., 3., 4.)))]


def wall(scene):
    from realkit import bl, geo
    g = geo.Geo()
    g.add(np.array([[-4, 3, -3], [4, 3, -3], [4, 3, 5], [-4, 3, 5]], float), quads=np.array([[0, 1, 2, 3]]))
    white = bl.material("white", lambda n: n.out(n.bsdf("diffuse", (1, 1, 1, 1), 0.0)))
    bl.obj("wall", bl.mesh("wall", g, [white], smooth=False))


class WorldTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        world.WORK.mkdir(parents=True, exist_ok=True)
        cache = tempfile.TemporaryDirectory(dir=world.WORK)
        cls.addClassCleanup(cache.cleanup)
        work = patch.object(world, "WORK", Path(cache.name))
        work.start()
        cls.addClassCleanup(work.stop)
        cls.p = world.plates("wall", wall, CAM, SIZE, LAMPS)

    def test_white_wall(self):
        lit = world.relit(self.p, LAMPS[:1], CAM, DARK)
        w, h = SIZE
        y, x = np.mgrid[:h, :w]
        surface = CAM.pos + 4 * (CAM.forward + ((x + 0.5 - w / 2) / CAM.focal(h))[..., None] * CAM.right
                                 + ((h / 2 - y - 0.5) / CAM.focal(h))[..., None] * CAM.up)
        delta = surface - LAMPS[0].pos
        d = np.linalg.norm(delta, axis=-1)
        expected = (delta[..., 1] / (np.pi * d ** 3))[..., None] * LAMPS[0].rgb
        np.testing.assert_allclose(lit.hdr[8:-8, 8:-8], expected[8:-8, 8:-8], rtol=0.03)

    def test_addition(self):
        both = world.relit(self.p, LAMPS, CAM, DARK)
        parts = [world.relit(self.p, [li], CAM, DARK).hdr for li in LAMPS]
        np.testing.assert_allclose(both.hdr, sum(parts), rtol=1e-6)

    def test_turn(self):
        turned = Camera.looking(CAM.pos, (np.tan(np.radians(3)), 0, 1), CAM.vfov)
        fresh = world.plates("wall", wall, turned, SIZE, LAMPS)
        a, b = [world.relit(p, LAMPS, turned, DARK) for p in (self.p, fresh)]
        # Exclude the 13-pixel strip revealed by the turn and the reconstruction filter.
        crop = np.s_[18:-18, 18:-18]
        np.testing.assert_allclose(a.hdr[crop], b.hdr[crop], rtol=0.02)
        np.testing.assert_allclose(a.z[crop], b.z[crop], rtol=0.001)

    def test_disk(self):
        with patch.object(world, "_render", side_effect=AssertionError("cache miss")), patch.object(world.np, "load", wraps=np.load) as read:
            again = world.plates("wall", wall, CAM, SIZE, LAMPS)
            read.assert_called_once()
        np.testing.assert_array_equal(again.lit, self.p.lit)

    def test_perfect_mirror(self):
        # The waterline is the foot of the burst at the same distance, below the horizon.
        p = np.array([[0.2, 8., 1.8]])
        seg = Segments(p, p, np.ones((1, 3)), np.array([0.12]))
        line = CAM.project([*p[0, :2], 0], SIZE)[1]
        ys = []
        for c in (CAM, mirror(CAM)):
            view = world.lake(CAM, SIZE)
            sparks(view.hdr, np.full_like(view.z, np.inf), c, seg)
            energy = view.hdr.sum(axis=(1, 2))
            ys.append(np.average(np.arange(SIZE[1]) + 0.5, weights=energy))
        self.assertLess(ys[0], line)
        self.assertAlmostEqual(line - ys[0], ys[1] - line, delta=0.1)
        self.assertTrue(view.wet[int(ys[1]), SIZE[0] // 2])

    def test_slide(self):
        # A red post at two metres hides a different strip of a blue wall in each plate.
        from .api import Plates, slide
        w, h = SIZE
        f = CAM.focal(h)

        def plate(x, blue):
            cam = Camera.looking([x, -1, 1], [x, 3, 1], CAM.vfov)
            post = np.abs((np.arange(w) + 0.5 - w / 2) * 2 / f + x) < 0.10
            z = np.tile(np.where(post, 2, 4), (h, 1)).astype(np.float32)
            blank = np.zeros_like(z)
            own = np.stack([z == 2, blank, blue * (z == 4)], -1).astype(np.float32)
            black = np.zeros_like(own)
            return Plates(cam, [], cam.pos, np.empty((0, h, w, 3), np.float32), black, black, own, z, blank, blank)

        a, b, c = (plate(i / f, val) for i, val in [(-80, 1), (80, 1), (48, 0.5)])
        target = plate(0, 1)
        pair = slide(a, b, [], CAM, DARK)
        np.testing.assert_allclose(pair.hdr[:, 22:-22], target.own[:, 22:-22], atol=1e-5)
        np.testing.assert_allclose(pair.z[:, 22:-22], target.z[:, 22:-22])
        three = slide(a, b, [], CAM, DARK, plates_c=c)
        self.assertTrue(0.5 < three.hdr[100, 30, 2] < 1)
        np.testing.assert_array_equal(slide(a, b, [], a.cam, DARK).hdr, a.own)

    def test_wide_slide(self):
        size = (384, 216)
        cams = [Camera.looking((x, -1, 1), (x, 3, 1), 48) for x in (-0.02, 0.02)]
        a, b = [world.plates("wall", wall, c, size, LAMPS) for c in cams]
        target = Camera.looking(CAM.pos, (0, 3, 1), 48.8)
        moved = world.slide(a, b, LAMPS, target, DARK)
        self.assertEqual(moved.z.shape, size[::-1])
        self.assertFalse(moved.sky.any())
        np.testing.assert_allclose(moved.z, 4, atol=1e-4)
        self.assertGreater(moved.hdr[:, [0, -1]].min(), 0)

    def test_traced(self):
        calls = []

        def build(scene):
            wall(scene)
            calls.append(scene)
            return lambda t: calls.append(t)

        def picture(t, lights):
            return world.traced("steady", build, CAM, SIZE, lights, DARK, t, spp=24)

        a = picture(0, LAMPS)
        b = picture(1 / 30, LAMPS)
        self.assertEqual(calls, [world._open["scene"], 0, 1 / 30])
        self.assertLess(np.mean(np.abs(a.hdr - b.hdr)) / a.hdr.mean(), 0.001)
        self.assertGreater(a.hdr.mean(), 0.1)
        self.assertFalse(a.sky.any())
        self.assertLess(picture(2 / 30, []).hdr.max(), 1e-6)


class EffectsTest(unittest.TestCase):
    def test_drop(self):
        from .paint import ripple
        w, h = SIZE
        cam = Camera.looking([0, -1, 0.45], [0, 0, 0], 45)
        stripes = np.repeat(np.linspace(0, 1, h, dtype=np.float32)[:, None, None], w, axis=1)
        img = np.repeat(stripes, 3, axis=2)
        events = [{"pos": (0, 0), "t": 86.0}]
        still = lambda t, drops: ripple(img, cam, SIZE, t, 1.0, drops=drops)[0]
        np.testing.assert_array_equal(still(85.9, events), still(85.9, []))
        waves = still(86.4, events)
        self.assertGreater(np.max(np.abs(waves - still(86.4, []))), 0.01)
        np.testing.assert_array_equal(waves, still(86.4, events))

    def test_wave_edges(self):
        from .paint import ripple
        w, h = 384, 216
        cam = Camera.looking([0, 0, 4], [0, 10, 1], 40)

        def reflected(offset):
            img = np.zeros((h, w, 3), np.float32)
            img[:, [offset, -1 - offset]] = 1
            lit, _ = ripple(img, cam, (w, h), 2, 0.45)
            return lit.reshape(h, 2, w // 2, 3).sum(axis=(0, 2, 3))

        # A narrow light on either edge loses some facets outside the crop, but still reflects.
        edge = reflected(0)
        self.assertTrue((edge > 0).all())
        self.assertTrue((edge < reflected(28)).all())

    def test_smoke(self):
        from film import Puffs
        from .paint import smoke_over
        p = Puffs(np.array([[0., 3., 1.]]), np.array([1.]), np.array([1.]), np.array([42]))
        img = np.zeros((SIZE[1], SIZE[0], 3), np.float32)
        z = np.full(img.shape[:2], np.inf, np.float32)
        z[:100] = 2
        smoke_over(img, z, CAM, p, [Light(np.array([2., 3., 1.]), np.ones(3))], DARK)
        self.assertFalse(img[:100].any())
        self.assertGreater(img[:, 72:].sum(), img[:, :72].sum())

    def test_burn(self):
        y, x = np.mgrid[-0.025:0.025:256j, -0.04:0.04:384j]
        q = np.stack([x, y], -1)
        a, b = (world.burn(q, x, t) for t in (17.8, 17.9))
        for k in ("hole", "char", "rim", "toast", "flakes"):
            v = getattr(a, k)
            self.assertTrue((v >= 0).all() and (v <= 1).all())
        self.assertTrue((a.hole[:, 0] == 0).all() and (a.hole[:, -1] == 1).all())
        self.assertGreater(a.flake_lift.max(), 0.01)
        self.assertGreater(a.shade.std(), 0.02)
        self.assertGreater(np.abs(a.flakes - b.flakes).sum(), 1)
        cropped = world.burn(q[:, 50:], x[:, 50:], 17.8)
        for k in vars(a):
            np.testing.assert_array_equal(getattr(a, k)[:, 50:], getattr(cropped, k))

    def test_sleeve(self):
        from .people import _sleeve
        # A vertical forearm must not collapse into a line, even at a right-angle bend.
        shoulder = np.array([0.16, 0, 1.4])
        elbow = np.array([0.46, 0, 1.4])
        wrist = np.array([0.46, 0, 1.68])
        v, tri = _sleeve(shoulder, elbow, wrist)
        a, b, c = v[tri].transpose(1, 0, 2)
        self.assertTrue((np.linalg.norm(np.cross(b - a, c - a), axis=1) > 1e-9).all())
        self.assertGreater(np.linalg.norm(v - elbow, axis=1).min(), 0.055)
