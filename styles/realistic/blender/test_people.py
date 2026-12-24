"""Self-test of the people in realkit/people, without rendering: about a minute, after the first download of the data.

python test_people.py"""

import os, sys, unittest
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from realkit.people import acting, body, cast, data, face, motion, rig, speech


def skeleton(name="nam"):
    return rig.Skeleton(body.shape(**cast.CAST[name]["build"]))


class Words(unittest.TestCase):
    def test_syllables(self):
        for word, parts in {
            "bầu": ("b", "", "â", "w", "huyen"),
            "nghiêng": ("ngh", "", "iê", "ng", "ngang"),
            "quả": ("k", "w", "a", "", "hoi"),
            "giữa": ("gi", "", "ưa", "", "nga"),
            "ngoài": ("ng", "w", "a", "j", "huyen"),
            "thuyền": ("th", "w", "iê", "n", "huyen"),
            "gì": ("gi", "", "i", "", "huyen"),
        }.items():
            self.assertEqual(tuple(speech.parse(word)), parts, word)

    def test_lips_close(self):
        """b, m and p need closed lips in the middle of a sentence, a needs an open mouth."""
        words = [dict(text=w, start=0.3 * i, end=0.3 * i + 0.3) for i, w in enumerate(("ta", "ba", "ma"))]
        t = np.arange(0, 1, 0.005)
        c = speech.Speech(words).curves(t)
        gap = c["jawOpen"] - c.get("mouthClose", 0 * t)
        opened = gap[(t > 0.1) & (t < 0.25)].max()
        for start in (0.3, 0.6):
            self.assertLess(gap[np.abs(t - start) < 0.09].min(), 0.35 * opened)


class Movement(unittest.TestCase):
    def test_feet_stay(self):
        sk = skeleton()
        for m in (motion.stand(sk, 2), motion.gait(sk, "walk", motion.line((0, 0), (0, -4)), 3), motion.play(sk, "talk", 3)):
            self.assertLess(m.plant().slide, 0.004)

    def test_floor(self):
        """On a slope the soles follow the ground."""
        slope = lambda x, y: 0.1 * np.asarray(y)
        m = motion.gait(skeleton(), "walk", motion.line((0, 0), (0, -4)), 3, floor=slope).plant()
        for s in rig.SIDES:
            i = m.sk.index[f"ball_{s}"]
            p = m.P[m.contact[s], i]
            self.assertLess(np.abs(p[:, 2] - slope(p[:, 0], p[:, 1]) - m.sk[f"ball_{s}"][2]).max(), 0.01)

    def test_hands_clear_the_hips(self):
        sk = skeleton("ba-sau")
        m = motion.stand(sk, 1).clear_hips()
        z, wide, mid, deep = sk.girth
        for s in rig.SIDES:
            p = m.P[:, sk.index[f"middle_01_{s}"]] - m.root + sk.H[0]
            w, c, d = (np.interp(p[:, 2], z, v) for v in (wide, mid, deep))
            self.assertGreater(((p[:, 0] / (w + 0.02)) ** 2 + ((p[:, 1] - c) / (d + 0.02)) ** 2).min(), 1)

    def test_look_and_reach(self):
        sk = skeleton()
        target = np.array([0.8, -2.0, 1.5])
        m = motion.stand(sk, 2).look(target)
        i, head = len(m.t) // 2, sk.index["head"]
        yaw, pitch = np.radians(m.gaze[i])
        eye = m.R[i, head] @ [np.sin(yaw) * np.cos(pitch), -np.cos(yaw) * np.cos(pitch), np.sin(pitch)]
        want = target - m.eyes()[i]
        self.assertGreater(eye @ want / np.linalg.norm(want), np.cos(np.radians(3)))
        point = np.array([-0.2, -0.4, 1.2])
        m.reach("r", point, along=0.0)
        self.assertLess(np.linalg.norm(m.P[i, sk.index["hand_r"]] - point), 0.02)

    def test_repeatable(self):
        a, b = (motion.stand(skeleton(), 1).sway(1, 3).breathe().plant() for _ in range(2))
        np.testing.assert_array_equal(a.R, b.R)


class Faces(unittest.TestCase):
    def test_moods_use_known_expressions(self):
        known = {str(n) for n in data.head()["names"]}
        for name, mood in acting.MOODS.items():
            for k in mood:
                self.assertTrue(k in known or f"{k}_L" in known, f"{name}: {k}")

    def test_cast(self):
        for name, c in cast.CAST.items():
            self.assertTrue(c["about"], name)
            self.assertEqual(face.identity(c["face_seed"], **c["face"]).shape, (100,))
            self.assertTrue({"shirt", "trousers"} <= {k for k, _ in c["clothes"]}, f"{name} is not dressed")


if __name__ == "__main__":
    unittest.main()
