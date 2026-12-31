"""Full render tests. Run .venv/bin/python -m unittest kits.sound.test_sound."""

import unittest

import numpy as np

from film import shot
from kits.sound.api import SR, _balance, mix, stems, synth


def _span(x, a, b):
    return x[:, round(SR * a):round(SR * b)]


def _level(x):
    return synth.short_loudness(x, x.shape[1] / SR)[0]


class SoundTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parts = stems()
        cls.master = mix(cls.parts)

    def test_render(self):
        self.assertEqual(SR, 48000)
        self.assertEqual(set(self.parts), {"hits", "texture", "music", "beat"})
        for x in [self.master, *self.parts.values()]:
            self.assertEqual(x.shape, (2, 116 * SR))
            self.assertTrue(np.isfinite(x).all())
            self.assertLess(np.abs(x).max(), 1)
        self.assertAlmostEqual(synth.loudness(self.master), -14, delta=0.3)
        self.assertLessEqual(synth.peak4(self.master).max(), synth.db(-1))

    def test_repeat(self):
        again = stems()
        for name, track in again.items():
            self.assertTrue(np.array_equal(track, self.parts[name]), name)
        self.assertTrue(np.array_equal(mix(again), self.master))

    def test_rests(self):
        for a, b in [(10.75, 11), (12.4, 12.5), (25.32, 25.75), (44.78, 45), (59, 59.5), (102.3, 107.5)]:
            for x in [self.master, *self.parts.values()]:
                y = _span(x, a, b)
                self.assertLess(np.abs(y).max(), synth.db(-70), a)
                if a == 59:
                    self.assertFalse(y.any())
        # Only the explicitly requested room/dog and water/reeds can remain here.
        for a, b in [(64.5, 67), (82.5, 86.7)]:
            for name, track in self.parts.items():
                y = _span(track, a, b)
                if name == "texture":
                    self.assertTrue(y.any())
                else:
                    self.assertLess(np.abs(y).max(), synth.db(-70), (name, a))
        for a, b in [(23.95, 25.75), (34.1, 36), (82.5, 87)]:
            self.assertFalse(_span(self.parts["music"], a, b).any())

    def test_loop(self):
        # Compare a continuous 40 ms neighbourhood, including slope at the wrap.
        n = round(SR * 0.02)
        y = np.hstack((self.master[:, -n:], self.master[:, :n]))
        self.assertGreater(np.std(y[:, :n]), 0.001)
        self.assertGreater(np.std(y[:, n:]), 0.001)
        for order in (1, 2):
            d = np.abs(np.diff(y, n=order))
            self.assertLess(d[:, n-order:n].max(), np.quantile(d, 0.99))
        beat = self.parts["beat"]
        np.testing.assert_array_equal(np.hstack((beat[:, -n:], beat[:, :n])), _span(beat, 0.98, 1.02))

    def test_attacks(self):
        # Locate an actual crack in the samples, independently of the synthesizer.
        # The top octave distinguishes new fronts from overlapping bass and room tails.
        times = {12.5, 43, 43.75, 44.5, 45, 59.5, 67}
        for sid in ("S03", "S07", "S10", "S12", "S20", "S21"):
            times.update(c["t"] for c in shot(sid)["pyro"] if c["kind"] in ("blast", "shell"))
        for t in sorted(times):
            with self.subTest(second=t):
                y = synth.hp(_span(self.parts["hits"], t - 0.03, t + 0.02), 10000, 6)
                rms = np.sqrt((y.reshape(2, -1, 48)**2).mean(axis=(0, 2)))         # 1 ms windows, the shell opens at window 30
                # In a barrage the next shell opens 10 ms later and may be louder: look for a front at this shell, not for the loudest one around.
                front = rms[29:33].max()
                self.assertGreater(front, max(synth.db(-55), 4 * rms[24:28].max()))

    def test_hierarchy_and_phone(self):
        def attack(t):
            return _level(_span(self.master, t, t + 0.2))

        metals = [attack(t) for t in (43, 43.75, 44.5)]
        self.assertGreater(attack(67), attack(12.5))
        self.assertGreater(attack(12.5), attack(59.5))
        self.assertGreater(attack(59.5), attack(45))
        self.assertGreater(attack(45), max(metals))
        self.assertGreater(min(metals), synth.short_loudness(_span(self.master, 80.4, 82.5), 0.2, 0.01).max())
        for t in (59.5, 67):
            phone = synth.hp(_span(self.master, t, t + 0.2), 150)
            self.assertGreater(_level(phone), attack(t) - 6)

    def test_dialogue(self):
        # A synthetic test input in memory only. Its tail crosses a dead stop.
        noise = synth.rng("test speech")
        voice = np.zeros_like(self.master)
        for a, b in ((28.5, 32), (58.4, 59.5), (103.5, 107.3)):
            y = _span(voice, a, b)
            y[:] = synth.fade(synth.bp(synth.white(noise, y.shape[1]), 120, 2800)) * 0.15
        mastered = mix(self.parts, voice)
        self.assertAlmostEqual(synth.loudness(mastered), -14, delta=0.3)
        self.assertLessEqual(synth.peak4(mastered).max(), synth.db(-1))
        self.assertFalse(_span(mastered, 59, 59.5).any())
        spoken = _balance(self.parts, voice)
        self.assertFalse(_span(spoken, 59, 59.5).any())
        self.assertTrue(_span(spoken, 103.5, 107.3).any())
        # The supplied input must not alter the stems, and even an absent take
        # must leave space for speech at the left lantern.
        empty = _balance(self.parts, None)
        self.assertLess(_level(_span(empty, 53.25, 54.8)), _level(_span(self.parts["music"], 53.25, 54.8)) - 5)
        self.assertFalse(_span(empty, 103, 107.5).any())
        _span(voice, 59, 59.5)[:] = 0
        voice *= synth.db(-17 - synth.loudness(voice))
        # Rome has no hit or heartbeat here. Measure the backing in isolation.
        section = _span(voice, 28.6, 31.9)
        backing = _span(spoken, 28.6, 31.9) - section
        self.assertAlmostEqual(_level(section) - _level(backing), 10.5, delta=1.5)


if __name__ == "__main__":
    unittest.main()
