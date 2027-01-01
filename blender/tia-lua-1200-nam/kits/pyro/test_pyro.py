"""Run with .venv/bin/python -m kits.pyro.test_pyro from the film directory."""
from statistics import median
from time import perf_counter

import numpy as np

from film import FILM, shot
from kits.pyro import api, grains

# One giant willow, 800 m wide: the largest single shell this kit has to carry. Fixed here, so that the film can change without this test.
GIANT = [dict(kind="shell", t=64.5, pos=[0, 0, 800], radius=400, stars=900, colour="white", to="gold", change=0.1, life=8.8, tail=3.4, nodes=22, drag=0.95, sink=62, settle=1.7, power=1100,
              tailPower=1.1, kelvin=2450, size=1.6, disorder=0.18, smoke=26, smokiness=0.4, wind=[2, 0, 0], seed=121)]
FINALE = shot("S21")["pyro"]


def frame(cues, t):
    return api.segments(cues, t), api.lights(cues, t), api.puffs(cues, t)


def arrays(result):
    seg, lamps, smoke = result
    return [seg.a, seg.b, seg.r, seg.rgb, smoke.pos, smoke.r, smoke.seed, smoke.density,
            *[x for lamp in lamps for x in (lamp.pos, lamp.rgb, lamp.size)]]


def check(cues, t):
    first = frame(cues, t)
    frame(cues, t - 0.27)
    a, b = arrays(first), arrays(frame(cues, t))
    assert len(a) == len(b)
    for x, y in zip(a, b):
        assert np.isfinite(x).all() and np.array_equal(x, y), (t, cues[0]["kind"])
    seg, lamps, smoke = first
    assert np.all(seg.rgb >= 0) and np.all(seg.r > 0) and np.all(smoke.density >= 0)
    if any(c["kind"] == "dust" for c in cues):
        return                                                                   # single sparks near the lens: seen, but too weak to light the land
    visible = seg.rgb.sum(axis=0)
    emitted = sum((lamp.rgb for lamp in lamps), np.zeros(3))
    few = 0.01 * visible.max() if any("grains" in c for c in cues) else 1e-9     # a lamp samples a trail with 200 grains: the weakest colour of a red star may be off by 1 % of its red
    assert np.allclose(emitted, visible, rtol=0.05, atol=few), (t, emitted, visible)
    if t < min(c["t"] for c in cues):
        assert not (len(seg.a) or lamps or len(smoke.r))


def test_contract():
    for s in FILM["shots"]:
        for c in s.get("pyro", []):
            check([c], c["t"] - 0.001)
            for dt in (0, 0.033, 0.23, 0.66):
                check([c], c["t"] + dt)
            if "t1" in c:
                check([c], c["t1"] + 0.08)
    for cues, t in ((GIANT, 65.6), (GIANT, 69.0), (shot("S17")["pyro"], 68.6), (shot("S12")["pyro"], 46.9), (FINALE, 82.0)):
        check(cues, t)


def test_burn():
    c = GIANT[0]
    # The break is an impulse. After the first half second the willow burns continuously, including after the heads die.
    span = c["life"] * 1.2 + c["tail"]
    energy = np.array([api.segments(GIANT, c["t"] + i / 30).rgb.sum() for i in range(int(span * 30))])
    assert energy[0] > energy[3] and energy[:15].max() > energy[15:].max()
    assert abs(np.diff(energy[15:])).max() < 0.04 * energy[15:].max()
    assert energy[int(c["life"] * 30)] > 0 and energy[-1] == 0
    assert len(api.lights([dict(c, pos=[0, 9000, 800])], 65.6)) == 1 and len(api.lights(GIANT, 69.0)) == 5      # one lamp far away, five when it fills the sky
    # Sampling a tail more finely must not add fuel.
    fine = api.segments([dict(c, nodes=c["nodes"] * 2)], 69.0)
    assert np.allclose(fine.rgb.sum(0), api.segments(GIANT, 69.0).rgb.sum(0), rtol=0.05)


def test_styles():
    base = dict(kind="shell", pos=[0, 0, 150], radius=50, t=1.0, life=3.0, seed=11)
    for style in ("peony", "chrysanthemum", "willow", "kamuro", "palm", "crossette", "pistil", "strobe"):
        c = dict(base, style=style)
        check([c], 2.6)
        assert len(api.segments([c], 2.6).a)
    single = dict(base, style="peony", stars=500)
    heads = api.segments([single], 1.8)
    assert 465 < len(heads.a) < 495
    assert np.ptp(heads.r) > 0.6 * np.mean(heads.r)
    assert np.ptp(heads.a[:, 1]) > base["radius"]
    more = api.segments([dict(single, stars=1000)], 1.8)
    assert np.allclose(more.rgb.sum(0), heads.rgb.sum(0), rtol=0.05)
    split = api.segments([dict(single, style="crossette", tail=0)], 2.4)
    assert len(split.a) % 4 == 0 and len(split.a) > 3 * len(heads.a)
    smoke = api.puffs([single], 6.0)
    assert len(smoke.r) and smoke.density.max() > 0
    assert api.puffs([single], 7.0).pos.mean(0)[0] > smoke.pos.mean(0)[0]


def test_sources():
    mine = dict(kind="mine", t=0, pos=[0, 0, 0], speed=10, seed=2, smoke=4)
    curtain = dict(kind="waterfall", t=0, t1=1, pos=[-2, 0, 5], along=[2, 0, 5], rate=100, colour="silver")
    for c in (mine, curtain):
        check([c], -0.001)
        check([c], 0.25)
    assert np.all(api.segments([mine], 0.2).a[:, 2] > -0.2)
    assert np.all(api.segments([curtain], 0.25).a[:, 2] < 5)
    for c in shot("S06")["pyro"]:
        trail = api.segments([c], c["t"] + 0.6)
        assert np.all(trail.a[:, 2] >= c["floor"]) and np.all(trail.b[:, 2] >= c["floor"])
    for c in shot("S11")["pyro"]:
        if c.get("whole"):
            assert len(api.segments([c], c["t"]).a) and not len(api.segments([c], c["t1"]).a)
    comet = next(c for c in shot("S20")["pyro"] if c["kind"] == "comet")
    check([comet], comet["t"] + comet["seconds"] + 0.1)
    # The last rocket can die before its plume.
    assert api.lights([comet], comet["t"] + comet["seconds"] + 0.1)


def test_energy():
    for c, key, t in ((dict(kind="mine", t=0, pos=[0, 0, 0], speed=10, count=400), "count", 0.03),
                      (dict(kind="fountain", t=0, t1=3, pos=[0, 0, 0], rate=1200), "rate", 2.1)):
        twice = {**c, key: c[key] * 2}
        assert np.allclose(api.segments([c], t).rgb.sum(0), api.segments([twice], t).rgb.sum(0), rtol=0.05)
    # A cut from the air (S17) to the bank right under a shell (S18): a change of viewpoint alone cannot cause a jump in local illumination.
    cut = shot("S18")["t0"]
    low = [dict(GIANT[0], t=cut - 2.5, pos=[0, -200, 150], radius=60)]
    shares = []
    for t in cut + np.arange(-2, 16) / 30:
        lamps = api.lights(low, t)
        shares.append(lamps[0].rgb.sum() / sum(lamp.rgb.sum() for lamp in lamps))
    assert shares[0] == 1 and shares[-1] < 0.25 and np.max(abs(np.diff(shares))) < 0.13


def test_grains():
    """The trail of single grains is the same trail: as bright as the smooth one, equally bright from near and far, and no grain jumps from one moment to the next."""
    shell = dict(kind="shell", t=0, pos=[0, 0, 200], radius=80, stars=60, colour="red", tail=2.0, life=4.0, power=5, sparks=False, seed=9)
    for style in (None, "crossette"):
        for t, most in ((0.8, 0.25), (1.6, 0.12), (2.2, 0.12), (3.0, 0.12)):         # grains carry more of the light close to the star, so a trail that still grows is brighter
            smooth, single = (api.segments([{**shell, "style": style, **g}], t) for g in ({}, {"grains": {}}))
            assert len(single.r) > 2 * len(smooth.r) and abs(single.rgb.sum() / smooth.rgb.sum() - 1) < most, (style, t, single.rgb.sum() / smooth.rgb.sum())

    # The four arms of a broken star: the newest grains sit right behind every head, not on the way the whole star would have gone.
    arms = api.segments([{**shell, "style": "crossette", "stars": 1, "disorder": 0, "grains": {}}], 2.6)
    heads, trail = arms.a[:4], arms.a[4:]
    assert min(np.linalg.norm(heads[i] - heads[j]) for i in range(4) for j in range(i)) > 15
    assert all(np.sort(np.linalg.norm(trail - h, axis=1))[5] < 1.5 for h in heads)

    rest = dict(x0=np.zeros(3), v0=np.array([[30.0, 0, 20]]), k=1.2, breeze=np.zeros((1, 3)), sink=np.array([8.0]), settle=0.8, lives=np.array([5.0]), power=np.ones(1),
                first=np.array([1.0, 0.1, 0.05]), second=np.array([1.0, 0.1, 0.05]), turn=np.array([2.0]), tail=1.5, shutter=1 / 60, seed=4)
    near, far = (grains.shed(**rest, age=2.0, eye=np.array([0, -d, 10.0])) for d in (25.0, 900.0))
    assert len(near.r) > 20 * len(far.r) and abs(near.rgb.sum() / far.rgb.sum() - 1) < 0.25
    assert near.one.all() and np.isfinite(near.a).all()
    before, after = (grains.shed(**rest, age=a, eye=np.array([0, -60.0, 10])) for a in (2.0, 2.0 + 1e-3))
    gap = np.sqrt(((before.a[:, None] - after.a[None, :]) ** 2).sum(2)).min(1)
    assert np.quantile(gap, 0.99) < 0.05                                         # in a thousandth of a second the grains only drift on, a few die


def test_single_sparks():
    """What is one spark says so (the flight draws it as a needle), and a trail of single sparks gives the light of the smooth trail."""
    curtain = dict(kind="waterfall", t=0, t1=4, pos=[-9, 0, 30], along=[9, 0, 30], rate=4000, life=3.0, seed=5)
    for c in (curtain, dict(kind="blast", t=0, pos=[0, 0, 0], speed=9, flash=0), dict(kind="crackers", t=0, t1=4, count=900, pos=[0, 0, 0], along=[0, 0, 5])):
        seg = api.segments([c], 0.4)
        assert seg.one[:len(seg.r) // 2].all(), c["kind"]
    even, uneven = (api.segments([{**curtain, "uneven": u}], 3.0) for u in (0, 1))
    assert np.array_equal(even.a, uneven.a) and abs(uneven.rgb.sum() / even.rgb.sum() - 1) < 0.05
    light = lambda seg: seg.rgb.sum(1)
    assert np.quantile(light(uneven), 0.5) < 0.6 * np.quantile(light(even), 0.5) and light(uneven).max() > 2 * light(even).max()
    comet = dict(kind="comet", t=0, pos=[0, 0, 0], to=[0, 0, 150], seconds=2.0, tail=1.2, power=8, size=0.1, seed=3)
    for t in (0.6, 1.2, 1.8):
        smooth, single = (api.segments([{**comet, **g}], t) for g in ({}, {"grains": 4000}))
        assert len(single.r) > 10 * len(smooth.r) and single.one.all() and not smooth.one[1:].any()
        assert 0.6 < single.rgb.sum() / smooth.rgb.sum() < 1.6, (t, single.rgb.sum() / smooth.rgb.sum())


def test_speed():
    for name, cues, t, limit in (("giant", GIANT, 69.0, 0.060), ("finale", FINALE, 82.0, 1.5)):
        times = []
        for _ in range(7):
            start = perf_counter()
            frame(cues, t)
            times.append(perf_counter() - start)
        print(f"{name} segments + lights + puffs: {median(times) * 1000:.2f} ms")
        assert median(times) < limit


if __name__ == "__main__":
    test_contract()
    test_burn()
    test_styles()
    test_sources()
    test_energy()
    test_grains()
    test_single_sparks()
    test_speed()
    print("pyro OK")
