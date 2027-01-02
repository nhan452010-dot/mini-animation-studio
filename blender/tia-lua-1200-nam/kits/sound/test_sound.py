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
        # A stand-in for kits/score, whose recordings are not on every machine: a held chord that closes at 116 s like a ring, silent where the score is silent.
        t = np.arange(116 * SR) / SR
        chord = sum(np.sin(2 * np.pi * round(f * 116) / 116 * t) for f in (116.54, 174.61, 293.66, 466.16))
        level = np.interp(t, [0, 10, 12, 12.5, 25, 26, 44, 45, 58, 59.5, 64.5, 67, 82, 87, 102, 104, 107, 107.5, 109, 116], [.02, .1, .05, .8, .2, .5, .5, .8, .1, .6, .01, 1, 1, .02, .6, .05, .1, .8, .1, .02])
        for a, b in ((10.75, 11), (12.4, 12.5), (25.32, 25.75), (44.78, 45), (59, 59.5), (64.5, 67), (82.5, 84), (102.3, 103.7)):
            level[round(SR * a):round(SR * b)] = 0
        cls.score = np.stack([chord, chord]) * level
        cls.parts = stems(cls.score)
        cls.master = mix(cls.parts)
        cls.sketch = stems()["music"]

    def test_render(self):
        self.assertEqual(SR, 48000)
        self.assertEqual(set(self.parts), {"hits", "texture", "music", "beat"})
        for x in [self.master, *self.parts.values()]:
            self.assertEqual(x.shape, (2, 116 * SR))
            self.assertTrue(np.isfinite(x).all())
        self.assertAlmostEqual(synth.loudness(self.master), -14, delta=0.3)
        self.assertAlmostEqual(synth.loudness(self.parts["music"]), -15, delta=0.1)
        self.assertLessEqual(synth.peak4(self.master).max(), synth.db(-1))

    def test_repeat(self):
        again = stems(self.score)
        for name, track in again.items():
            self.assertTrue(np.array_equal(track, self.parts[name]), name)
        self.assertTrue(np.array_equal(mix(again), self.master))

    def test_rests(self):
        for a, b in [(10.75, 11), (12.4, 12.5), (25.32, 25.75), (44.78, 45), (59, 59.5), (102.3, 107.5)]:
            for name, x in [("master", self.master), *self.parts.items()]:
                if a == 102.3 and name in ("master", "music"):
                    continue  # in space one cello plays; nothing burns there and nothing blows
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
                elif name != "music":  # the score breathes in just before the great shell and sighs once over the water
                    self.assertLess(np.abs(y).max(), synth.db(-70), (name, a))
        for a, b in [(23.95, 25.75), (34.1, 36), (82.5, 87)]:
            self.assertFalse(_span(self.sketch, a, b).any())

    def test_sketch(self):
        # Without a score the synthesised music stands in, so that a draft has sound on every machine.
        self.assertEqual(self.sketch.shape, self.score.shape)
        self.assertGreater(synth.loudness(self.sketch), -30)
        with self.assertRaises(ValueError):
            stems(self.score[:, :-1])

    def test_silent_score(self):
        x = mix(stems(np.zeros_like(self.score)))
        self.assertTrue(np.isfinite(x).all())
        self.assertAlmostEqual(synth.loudness(x), -14, delta=0.3)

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
        blows = [_level(_span(self.parts["hits"], t, t + 0.2)) for t in (43, 43.75, 44.5)]          # of the fireworks alone: the music of the finale may be louder
        self.assertGreater(min(blows), synth.short_loudness(_span(self.parts["hits"], 80.4, 82.5), 0.2, 0.01).max())
        for t in (59.5, 67):
            phone = synth.hp(_span(self.master, t, t + 0.2), 150)
            self.assertGreater(_level(phone), attack(t) - 6)

    def test_balance(self):
        # The music leads; under the great bang it gives way, and the wind steps back while it plays.
        alone = {k: np.zeros_like(v) for k, v in self.parts.items()}
        music_only = _balance(alone | {"music": self.parts["music"]})
        np.testing.assert_allclose(music_only, self.parts["music"])
        under = _balance(self.parts) - _balance(self.parts | {"music": np.zeros_like(self.score)})
        # what remains is the music, turned down, minus the ambience that had to step back
        self.assertLess(_level(_span(under, 67.05, 67.25)), _level(_span(self.parts["music"], 67.05, 67.25)) - 1)
        self.assertAlmostEqual(_level(_span(under, 98.2, 98.8)), _level(_span(self.parts["music"], 98.2, 98.8)), delta=0.5)


if __name__ == "__main__":
    unittest.main()
