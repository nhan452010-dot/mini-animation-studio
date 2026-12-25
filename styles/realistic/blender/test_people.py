"""Self-test of the people in realkit/people, without rendering: about a minute, after the first download of the data.

python test_people.py"""

import json, os, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from realkit.people import acting, body, cast, data, face, motion, moves, rig, speech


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

    def test_gestures_arrive(self):
        """The hands of tall and short people get where the gestures send them."""
        for name in ("tam", "ba-ngoai"):
            for gesture, (_, make) in moves.GESTURES.items():
                if gesture in ("show", "hold-up"):  # need a person who holds something
                    continue
                with self.subTest(gesture, name=name):
                    low = dict(seat=0.05, forward=0.36, spread=0.10, lean=0.32, hands=None)
                    sk = skeleton(name)
                    m = motion.sit(sk, 1, **low) if gesture == "hug-knees" else motion.stand(sk, 1, at=(1, 2), yaw=40, floor=0.5)
                    before = m.R.copy()
                    make(None, m)
                    self.assertGreater(np.abs(m.R - before).max(), 0.1)
                    self.assertEqual(m.misses(0.045), [])

    def test_missed_goals_are_found(self):
        m = motion.stand(skeleton(), 1)
        moves.thumb_up(m)
        self.assertEqual(m.misses(), [])
        m.lean(np.ones(len(m.t)), twist=0.8)  # the chest turns afterwards and takes the hand along
        self.assertEqual([q[0] for q in m.misses()], ["r"])

    def test_repeatable(self):
        a, b = (motion.stand(skeleton(), 1).sway(1, 3).breathe().plant() for _ in range(2))
        np.testing.assert_array_equal(a.R, b.R)


class Faces(unittest.TestCase):
    def test_moods_use_known_expressions(self):
        known = {str(n) for n in data.head()["names"]}
        for name, mood in acting.MOODS.items():
            for k in mood:
                self.assertTrue(k in known or f"{k}_L" in known, f"{name}: {k}")

    def test_eyes_stay_open_where_a_joke_needs_them(self):
        t = np.arange(0, 2, 1 / 60)
        gaze = np.stack([30.0 * (t > 1), 0 * t], 1)
        shut = lambda **o: acting.Face(t, **o).look(gaze).curves()[0][:, [str(n) for n in data.head()["names"]].index("eyeBlink_L")].max()
        self.assertGreater(shut(blinks=0), 0.9)  # a jump of the eyes comes with a blink
        self.assertLess(shut(blinks=None), 0.05)

    def test_cast(self):
        for name, c in cast.CAST.items():
            self.assertTrue(c["about"], name)
            self.assertEqual(face.identity(c["face_seed"], **c["face"]).shape, (100,))
            self.assertTrue({"shirt", "trousers"} <= {k for k, _ in c["clothes"]}, f"{name} is not dressed")


class Files(unittest.TestCase):
    def test_recordings_are_found(self):
        """Beside the narration file, in its assets folder, or below a given root."""
        with tempfile.TemporaryDirectory() as d:
            path = f"{d}/narration.json"
            Path(path).write_text(json.dumps(dict(lines=[dict(id="a", file="narration/a.mp3", words=[])])))
            with self.assertRaises(FileNotFoundError):
                speech.narration(path, "a")
            for folder, root in (("assets", None), ("", None), ("elsewhere", f"{d}/elsewhere")):
                sound = Path(d, folder, "narration/a.mp3")
                sound.parent.mkdir(parents=True)
                sound.touch()
                self.assertTrue(os.path.samefile(speech.narration(path, "a", root)[1], sound))

    def test_another_process_downloads_faster(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(data, "ROOT", d):

            def fill(part):
                Path(part, "mine").touch()
                Path(d, "thing").mkdir()
                Path(d, "thing", "theirs").touch()

            self.assertEqual(os.listdir(data._once("thing", fill)), ["theirs"])
            self.assertEqual(os.listdir(d), ["thing"])


class Performance(unittest.TestCase):
    def test_sixty_pictures_a_second(self):
        """Neighbouring pictures share steps of the clock; the clothes must be there in all of them. Words belong to the signature."""
        from realkit.people.person import Person

        with tempfile.TemporaryDirectory() as d:
            p = Person("nam", seconds=0.2, fps=60)
            with mock.patch.object(data, "ROOT", d):
                Path(d, "draped").mkdir()
                p.act(p.stand())
            for name, X in p.draped.items():
                self.assertGreater(np.abs(X).max((1, 2)).min(), 0.5, name)
            silent = p.signature
            words = speech.Speech([dict(text="ba", start=0.0, end=0.15)])
            p.act(p.stand(), acting.Face(p.stand().t).say(words))
            self.assertNotEqual(p.signature, silent)

    def test_a_fruit_between_two_hands(self):
        """It stands on the right palm, and the left hand lies beside it, also while the person moves."""
        from realkit.people.person import Person

        p = Person("di-tu", seconds=0.5)
        m = p.stand().sway()
        p.perform(moves.GESTURES["hold-up"][1](p, m).lean(moves.ramp(m, 0, 0.4), pitch=0.1))
        self.assertEqual([q for q in m.misses(0.02) if q[0] == "l"], [])
        h, k = (m.sk.index[f"hand_{s}"] for s in "lr")
        apart = np.linalg.norm(m.P[:, h] - m.P[:, k], axis=1)
        self.assertLess(np.ptp(apart), 0.01)

    def test_tears_well_up(self):
        """They grow on the lower lid and stay there while the face moves."""
        from realkit.people import tears
        from realkit.people.person import Person

        p, wide = Person("tam", seconds=1.0), []
        p.perform(p.stand(), ("happy", None, 0.4), ("crushed", 0.6))
        o = tears.well_up(p, 0.2, 0.8).figure.head.root.children[-1]
        for t in (0.0, 1.0):
            p.show(t)
            V = np.array([v.co for v in o.data.vertices])
            lids = p.figure.head.mesh.at(*p.face.at(p.frames[p.now]))[np.r_[tears.LIDS]]
            wide.append(max(np.linalg.norm(lids - v, axis=1).min() for v in V))
        self.assertLess(wide[0], 0.0025)
        self.assertGreater(wide[1], wide[0])
        self.assertLess(wide[1], 0.006)

    def test_a_hand_in_the_chest_is_found(self):
        import check
        from realkit.people.person import Person

        p, deep = Person("tam", seconds=0.2), []
        for y in (-0.45, -0.06):  # in front of the chest, in it
            m = p.stand()
            here, _ = moves.around(m)
            p.perform(m.reach("r", here(-0.05, y, -0.15), palm=(0, 1, 0), fingers=(1, 0, 0)))
            deep.append(check.inside(check.surface(p.show(0.1)), check.hands(p)["r"]))
        self.assertEqual(deep[0], 0)
        self.assertGreater(deep[1], 0.02)

    def test_people_go_on_while_a_moving_camera_rests(self):
        from realkit.scene import Scene

        s, person = Scene.__new__(Scene), mock.Mock()
        s.cam, s.waves, s.fixed, s.blur, s._plate, s.stamp = mock.Mock(), None, False, True, {}, None
        s.boats, s.rafts, s.people = [], [], [person]
        person.show.return_value.crown.return_value = np.ones((8, 3))
        s._heads, s._solid = mock.Mock(return_value=[]), mock.Mock(side_effect=lambda *a, **k: {})
        view = (0, 0, 40.0, np.eye(4), np.eye(3), 1.0)
        for t in (0.0, 1.0):
            s._layers(t, 64, 64, 1, view)
        self.assertEqual([c.args[0] for c in person.show.call_args_list], [0.0, 1.0])

    def test_small_faces_have_plain_skin(self):
        """Light below the skin leaves coloured dots on people far away; near the camera it must stay."""
        from realkit.people.person import Person
        from realkit.scene import Scene

        s, p = Scene.__new__(Scene), Person("nam", seconds=0.2)
        s.blur, s.people = False, [p]
        full = [n for _, n in p._below]
        self.assertGreater(sum(n > 0 for n in full), 5)
        for away, share in ((2.0, 1), (60.0, 0), (2.0, 1)):
            with mock.patch.object(p, "show", return_value=p), mock.patch.object(p, "crown", return_value=np.full((8, 3), [0, 0, away])):
                s._show(0.0, (np.zeros(3), 0, 0, 0, np.eye(3), 1000.0), 1000)
            np.testing.assert_allclose([q.default_value for q, _ in p._below], np.multiply(full, share), atol=1e-6)


class Flicker(unittest.TestCase):
    def test_flash_goes_and_movement_stays(self):
        from steady import steady

        rng = np.random.default_rng(1)
        ground = cv2.GaussianBlur(rng.uniform(0, 255, (120, 160)).astype(np.float32), (0, 0), 3)
        ground = np.clip((ground - 127) * 4 + 127, 60, 190)
        frames = [np.repeat(np.roll(ground, 2 * i, 1)[..., None], 3, 2).astype(np.uint8) for i in range(9)]
        clean = [f.copy() for f in frames]
        frames[4] = frames[4].copy()
        frames[4][50:62, 80:92, 2] -= 25
        out = list(steady(lambda i: frames[i], len(frames)))
        off = lambda a, b: float(np.abs(a[50:62, 80:92].astype(float) - b[50:62, 80:92]).mean())
        self.assertLess(off(out[4], clean[4]), 0.35 * off(frames[4], clean[4]))
        for i in (2, 6):
            self.assertLess(off(out[i], clean[i]), 2.5)


if __name__ == "__main__":
    unittest.main()
