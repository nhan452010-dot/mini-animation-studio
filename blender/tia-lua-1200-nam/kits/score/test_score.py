"""The written music, without the recordings. Run .venv/bin/python -m unittest kits.score.test_score."""
import importlib.util
import unittest

MISSING = [m for m in ("soundfile", "soxr", "numba") if importlib.util.find_spec(m) is None]


@unittest.skipIf(MISSING, f"not installed: {MISSING}")
class ScoreTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from kits.score import api, library, piece, player
        cls.api, cls.library, cls.player = api, library, player
        cls.notes = piece.write(api.N)[0].notes

    def test_every_note_has_a_player(self):
        for q in self.notes:
            if q.patch in self.player.HOME:
                self.assertIn(q.patch, self.player.BANK[q.art], q)
                self.assertGreater(q.pitch, 20, q)
            else:
                self.assertIn(q.patch, self.library.HITS, q)
                self.assertTrue(q.stem or q.art == "hit", q)
            self.assertTrue(0 < q.d <= 1.1, q)

    def test_silence(self):
        # No note begins in a written silence, and none that began before it is held far into it.
        acts = self.api.ACTS
        for q in self.notes:
            a, b, _ = acts[self.api._act(q.t)]
            self.assertTrue(a - 0.06 <= q.t < b + 1e-6, q)
        for (_, end, _), (start, _, _) in zip(acts, acts[1:]):
            self.assertLess(end, start)
        for dead in ((10.75, 11.0), (12.4, 12.5), (25.32, 25.75), (44.78, 45.0), (59.0, 59.5)):
            self.assertTrue(any(abs(end - dead[0]) < 1e-6 and abs(start - dead[1]) < 1e-6 for (_, end, _), (start, _, _) in zip(acts, acts[1:])), dead)

    def test_hits_are_on_the_picture(self):
        struck = sorted({round(q.t, 2) for q in self.notes if q.patch == "giant"})
        for t in (12.5, 43.0, 43.75, 44.5, 45.0, 45.5, 46.0, 46.5, 47.0, 50.4, 59.5, 67.0, 70.5, 73.5, 75.9, 99.0, 99.75, 100.5, 101.25, 107.5):
            self.assertIn(t, struck)

    def test_five_notes(self):
        # The cello leaves the fifth note out twice, and the light at 107.5 is that note.
        def cello(a, b):
            return [round(q.pitch) % 12 for q in self.notes if q.patch == "solo.vc" and a <= q.t < b]
        self.assertEqual(cello(55, 57), [5, 4, 9, 0])
        self.assertEqual(cello(103.5, 107.4), [6, 4, 9, 1])
        self.assertIn(2, {round(q.pitch) % 12 for q in self.notes if q.patch == "vln1" and abs(q.t - 107.5) < 1e-6})


if __name__ == "__main__":
    unittest.main()
