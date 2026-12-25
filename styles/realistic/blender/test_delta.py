"""Self-test of the floating market in realkit/delta, without rendering: about two minutes, the first time some minutes more.

python test_delta.py"""

import os, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
import numpy as np
import manifest
from realkit import Scene
from realkit.delta import craft, goods, market, pieces
from realkit.people import cast, headwear
from realkit.people.person import Person


def vertices(o):
    """Of a Blender object, in the frame of the boat it is on."""
    V = np.empty(len(o.data.vertices) * 3, np.float32)
    o.data.vertices.foreach_get("co", V)
    M = np.array(o.matrix_basis)
    return V.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]


def river(seconds=0.2, **options):
    s = Scene(sky="hazy", seconds=seconds, wind=market.WIND, **options)
    s.ground("mud", height=lambda x, y: -3 + 0.0 * x, grass=0).water("river")
    return s


class Pieces(unittest.TestCase):
    def test_every_variant_builds(self):
        """In the size that is promised, and with a material for every face."""
        for name, p in pieces.PIECES.items():
            for i in range(p.variants):
                with self.subTest(name, variant=i):
                    V, T, Q, tm, qm, _ = p.make(i).arrays()
                    self.assertTrue(len(T) + len(Q) and np.isfinite(V).all())
                    self.assertLess(max(tm.max(initial=0), qm.max(initial=0)), len(p.slots(i)))
                    if name in pieces.HOUSES:
                        self.assertLess(np.abs(V[:, 0]).max(), p.foot[0] + 0.1)
                        self.assertLess(V[:, 1].max(), p.foot[1] + 0.1)
                    elif name in pieces.PROPS:
                        self.assertLess((np.abs(V[:, :2]).max(0) - p.foot).max(), 0.16)
                    self.assertLess(V[:, 2].max(), p.height * 1.03 + 0.15)

    def test_goods(self):
        for kind, k in goods.KINDS.items():
            for i in range(4):
                V = k["make"](i).arrays()[0]
                self.assertTrue(np.isfinite(V).all(), kind)
                self.assertLess(np.ptp(V, 0).max(), 0.6, kind)

    def test_manifest_lists_everything(self):
        listed = {e["id"] for part in manifest.library().values() for e in part}
        for prefix, names in dict(house=pieces.HOUSES, tree=pieces.TREES, prop=pieces.PROPS, boat=craft.BOATS, goods=goods.KINDS).items():
            self.assertTrue({f"{prefix}-{n}" for n in names} <= listed)


class Boats(unittest.TestCase):
    def test_goods_stay_in_the_hull(self):
        s = river()
        for i, kind in enumerate(goods.KINDS):
            for j, name in enumerate(("sampan", "ghe-open")):
                b = s.boat(name, (20 * i, 40 * j), load=0.4, seed=i, dressed=False)
                seen = []
                put, b._pile = b._pile, lambda *a: seen.append(a) or put(*a)
                b.cargo(kind, 0.18 + 0.5 * j)
                for k, P, which, R, _ in seen:
                    self.assertGreater(len(P), 20, f"{kind} on {name}")
                    self.assertLess(b._over(k, P, which, R).max(), 0.012, f"{kind} on {name}")

    def test_no_water_inside(self):
        s = river()
        for i, name in enumerate(craft.BOATS):
            b = s.boat(name, (0, 30 * i), yaw=25, seed=i, dressed=False).drift(0.7)
            x, y = np.meshgrid(np.arange(-8, 8, 0.05), np.arange(-8, 8, 0.05))
            V = np.stack([x.ravel() + b.at[0], y.ravel() + b.at[1], 0 * x.ravel()], 1)
            b.hollow(V)
            low = b.here(V)[V[:, 2] < -0.5]
            self.assertGreater(len(low) * 0.05**2, 0.45 * b.L * 0.6 * b.width, name)
            for spot in b.spots:
                at = b.spot(spot)
                self.assertLess(np.hypot(*(low[:, :2] - at[:2]).T).min(), 0.5, f"{name}: {spot}")
                self.assertGreater(at[2], -0.15, f"{name}: {spot}")

    def test_rides_the_waves(self):
        """A little, and the same way every time."""
        b = river(5).boat("sampan", (0, 5), 40, speed=0.5)
        t = np.arange(0, 5, 0.1)
        M = np.array([b.pose(k) for k in t])
        self.assertTrue(0.002 < np.ptp(M[:, 2, 3]) < 0.25)
        self.assertLess(np.degrees(np.arccos(M[:, 2, 2])).max(), 8)
        self.assertAlmostEqual(np.hypot(*(M[-1] - M[0])[:2, 3]), 0.5 * 4.9, places=2)
        np.testing.assert_array_equal(M[7], b.pose(t[7]))

    def test_plants_keep_out_of_the_hull(self):
        s = river()
        b = s.boat("sampan", (0, 5), 30, load=0.3)
        r = s.hyacinth((0, 5), 60, 1.5)
        for t in (0.0, 1.5):
            b.drift(t), r.drift(t)
            q = (r.now - b.M[:3, 3]) @ b.M[:3, :3]
            u = np.clip(-q[:, 1] / b.L + 0.5, 0.01, 0.99)
            in_length = np.abs(q[:, 1]) < 0.5 * b.L
            self.assertGreater((np.abs(q[:, 0]) - b.hull.h.half(u))[in_length].min(), 0.3)

    def test_glide_and_knock(self):
        b = river(3).boat("sampan", (0, 5), 90)
        calm = b.pose(1.2)
        b.glide(lambda t: 0.5 * t).knock(1.0)
        self.assertAlmostEqual(np.hypot(*(b.pose(1.2) - calm)[:2, 3]), 0.6, places=2)
        roll = [np.degrees(np.arccos(b.pose(t)[2, 2])) for t in (0.9, 1.2)]
        self.assertGreater(roll[1], roll[0] + 4)

    def test_clashes_are_found(self):
        s = river()
        a, b = s.boat("sampan", (0, 0), 90, speed=1.0), s.boat("sampan", (0, 4))
        self.assertEqual(craft.clashes([a, b], np.linspace(0, 1, 3)), [])
        b.at = np.array([a.at[0] + a.course[0] * 4.5, 0.0])
        self.assertEqual(len(craft.clashes([a, b], np.linspace(0, 3, 7))), 1)


class People(unittest.TestCase):
    def test_hats_clear_the_head(self):
        """Nobody's skull shows through the palm-leaf hat."""
        seen = []

        def non_la(V, **options):
            w = headwear.non_la(V, **options)
            seen.append((V, w.parts[0][1]))
            return w

        before = headwear.WEAR["non-la"]
        headwear.WEAR["non-la"] = non_la
        self.addCleanup(headwear.WEAR.__setitem__, "non-la", before)
        for name in cast.CAST:
            Person(name, seconds=0.1, detail=0, head=dict(cast.CAST[name]["head"], wear=[("non-la", {})]))
            V, hat = seen[-1]
            tip = hat[:96].mean(0)
            down = hat[-96:].mean(0) - tip
            down /= np.linalg.norm(down)
            out = lambda X: ((X - tip) @ down, np.linalg.norm(X - tip - np.outer((X - tip) @ down, down), axis=1))
            deep, wide = out(V)
            z, r = out(hat)
            order = np.argsort(r)
            near = wide < 0.9 * r.max()
            self.assertGreater((deep[near] - np.interp(wide[near], r[order], z[order])).min(), 0.002, name)

    def test_rower_holds_the_oars(self):
        s = river(1.0)
        b = s.boat("sampan", (0, 5))
        p = s.person("ut", on=b, detail=0)
        m = b.row(p).look((2.0, 3.0, 1.6))  # the hands stay on the oars while the chest turns
        p.act(m)
        (oars, pins, grip), i = b.oars[0], len(m.t) // 2
        for side, s_ in (("l", -1), ("r", 1)):
            hand = p.P[i, m.sk.index[f"middle_01_{side}"]]
            d = pins[s_] - grip(m.t[i], s_)
            off = hand - (grip(m.t[i], s_) - 0.05 * d / np.linalg.norm(d))  # from the middle of the crossbar
            bar = np.cross([0, 0, 1.0], d) / np.linalg.norm(np.cross([0, 0, 1.0], d))
            self.assertLess(abs(off @ bar), 0.10)
            self.assertLess(np.linalg.norm(off - bar * (off @ bar)), 0.05)
        b.drift(m.t[i])
        for s_, o in oars.items():
            self.assertLess(np.linalg.norm(np.array(o.matrix_basis)[:3, 3] - grip(m.t[i], s_)), 1e-4)


class Market(unittest.TestCase):
    def test_everything_has_its_place(self):
        """Things stand inside the small boats, and no boat runs into another for five seconds."""
        s = Scene(sky="hazy", seconds=0.5, wind=market.WIND)
        m = market.floating_market(s, banks=False)
        for b in (m.noodles, m.coffee, m.rower, m.buyer):
            for o in b.objects:
                if o.type == "MESH" and "hull" not in o.name and len(o.data.vertices):
                    V = vertices(o)
                    V = V[V[:, 2] < b.hull.top - 0.01]
                    if len(V):
                        over = np.abs(V[:, 0]) - b.hull.h.width(-V[:, 1], np.maximum(V[:, 2], -0.05))
                        self.assertLess(over.max(), 0.01, o.name)
        self.assertEqual(craft.clashes(s.boats, np.linspace(0, 5, 6)), [])

    def test_views_and_goods_exist(self):
        for row in market.ROWS:
            for kind in np.ravel([row[2]]).tolist() + row[5]:
                self.assertIn(kind, goods.KINDS)
        self.assertTrue(all({"at", "to", "vfov"} == set(v) for v in market.VIEWS.values()))

    def test_unknown_names_are_explained(self):
        s = river()
        for ask in (
            lambda: s.boat("junk", (0, 0)),
            lambda: s.boat("sampan", (0, 0), finish="pale"),
            lambda: s.goods("durian"),
            lambda: s.boat("sampan", (0, 0)).prop("anvil", (0, 0)),
        ):
            with self.assertRaisesRegex(KeyError, "there are"):
                ask()


if __name__ == "__main__":
    bpy.context.preferences.edit.use_global_undo = False
    unittest.main()
