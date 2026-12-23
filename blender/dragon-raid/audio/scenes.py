"""Every sound of the film, placed from shots/timeline.py (global seconds). All material is synthesised here from seeded noise and oscillators."""
import re
import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from shots import timeline as tl
from assets import world as w
from synth import *

DUR = max(b for _, b in tl.SHOTS.values())
N = ns(DUR)
T = {name: t for t, name, _ in tl.CUES}
T["last_burst"] = tl.SHOTS["S10"][0] + 5.12     # the violet fire bursts out once more in the dark: STARE in comp/scenes.py
IGNITE = [(t + tl.LAG, x, y) for t, x, y in tl.IGNITE]      # when the flames show
STEMS = ("ambience", "creature", "fire", "foley", "music")
IRS = dict(field=dict(rt60=1.5, bright=.35, pre=.03, diffuse=.45, echoes=[(.09, .10), (.17, .07), (.31, .16), (.47, .09), (.66, .12), (.92, .05)]),
           lane=dict(rt60=.75, bright=.6, pre=.008, diffuse=.55, echoes=[(.013, .32), (.022, .28), (.031, .2), (.047, .22), (.064, .14), (.093, .1)]),
           sky=dict(rt60=3.6, bright=.12, pre=.05, diffuse=1.0, echoes=[(.21, .25), (.43, .22), (.78, .28), (1.2, .18), (1.75, .12)]))


def nums(name):
    """Numbers written in a cue's description (stroke times, end times)."""
    return [float(v) for v in re.findall(r"\d+\.\d+", next(d for _, n, d in tl.CUES if n == name))]


def ride(pts, n=N):
    """Level automation in dB from (global time, dB) points, returned as linear gain."""
    return db(env(n, pts))


def listener(t):
    """Camera position and (right, up, forward) rows at global time t."""
    shot = next((s for s, (a, b) in tl.SHOTS.items() if a <= t < b), list(tl.SHOTS)[-1]); u = t - tl.SHOTS[shot][0]
    pos, target, _ = tl.camera(shot, u); return np.asarray(pos, float), tl.cam_matrix(pos, target)


def where(x, y, t, z=1.5):
    """(pan, distance m) of a world point as heard at the camera of time t."""
    pos, m = listener(t); d = np.array([x, y, w.height(x, y) + z]) - pos; r, _, f = m @ d
    return float(.85 * r / (np.hypot(r, f) + 2.0)), float(np.linalg.norm(d))


class Bus:
    """Stereo stems with reverb sends; remembers where each tagged event really starts."""

    def __init__(self):
        self.dry = {s: np.zeros((2, N)) for s in STEMS}; self.wet = {}; self.onsets = {}

    def add(self, stem, x, t, level, p=0.0, send=None, rms=False, fin=.005, fout=.005, tag=None):
        """Place x (mono, panned with p, or stereo) at time t with peak (or rms) level in dB; send = {ir: amount}."""
        x = np.asarray(x, float); x = fade(pan(x, p) if x.ndim == 1 else x, fin, fout)
        ref = np.sqrt(np.mean(x ** 2)) if rms else np.max(np.abs(x)); x = x * (db(level) / (ref + 1e-12))
        if tag:
            a = np.max(np.abs(x), 0); self.onsets.setdefault(tag, []).append(t + np.argmax(a > .06 * a.max()) / SR)
        i = int(round(t * SR)); x = x[:, max(0, -i):]; i = max(0, i); m = min(x.shape[1], N - i)
        if m <= 0: return
        self.dry[stem][:, i:i + m] += x[:, :m]
        for ir, amt in (send or {}).items():
            self.wet.setdefault((stem, ir), np.zeros((2, N)))[:, i:i + m] += x[:, :m] * amt

    def point(self, stem, x, t, level, x_w, y_w, ref=6.0, ir="field", send=None, **kw):
        """Place a mono sound at a world position: pan, distance attenuation, air absorption and more reverb far away."""
        p, d = where(x_w, y_w, t); d = max(d, ref)
        self.add(stem, lp(x, 16000 / (1 + d / 45), 1), t, level - 14 * np.log10(d / ref), p, {ir: send if send is not None else min(1.1, .12 + d / 110)}, **kw)

    def render(self):
        """Stems with their reverb returns."""
        irs = {k: impulse_response(k, **v) for k, v in IRS.items()}; out = {s: self.dry[s].copy() for s in STEMS}
        for (stem, ir), x in self.wet.items(): out[stem] += convolve(x, irs[ir])
        return out


# ---------------------------------------------------------------- weather and countryside

def wind(bus):
    """Wind through ripe barley: gusts that travel from left to right, hiss, stalk rustle and dry ear clicks; a gale after the turn."""
    g = rng("wind"); t0 = T["wind_turns"]; gust = .5 + .5 * wander(g, N, .45)
    tv = T["ambience_village"]
    level = ride([(0, 1.5), (2.5, -.5), (T["scythe"], 1), (tv - .1, 0), (tv, -6.5), (t0 - .2, -6), (t0 + 1.4, 7), (17, 4), (T["dive"], 3), (T["flyover"], 5), (T["roar"], 0), (T["village_burning"], -3), (T["claw_1"], -5), (T["inhale"], -3), (T["final_fire"], 2), (DUR, 2)])
    body, hiss, ears, rustle = [], [], [], []
    for ch, lag in ((0, 0.0), (1, .45)):
        gg = np.interp(np.arange(N) - ns(lag), np.arange(N), gust); amp = (.22 + gg ** 1.7) * (1 + .22 * wander(g, N, 3.2))
        cut = 2600 + 3800 * gg + 1500 * np.clip((tt(N) - t0) / 1.5, 0, 1)
        hiss.append(svf(hp(coloured(g, N, .5), 900), cut, .6) * amp)
        body.append(bp(coloured(g, N, 1.0), 110, 750) * (.35 + gg))
        ears.append(crackle(g, N, 3 + 40 * gg ** 3, 2800, 9500, .004, 3.5))
        rustle.append(crackle(g, N, 12 + 110 * gg ** 2, 1500, 6000, .03, 3.5))
    ears, rustle = ([k * np.tanh(x / k) for x, k in zip(v, (.2, .2))] for v in (ears, rustle))  # no single click may stick out
    share = lambda v: np.stack([v[0] + .3 * v[1], v[1] + .3 * v[0]])
    for layer, lv, rms in ((hiss, -35.5, True), (body, -41, True), (rustle, -41, True), (ears, -46.5, True)):
        bus.add("ambience", share(layer) * level, 0, lv, rms=rms, fin=.02, send={"field": .12})


def gale(bus):
    """Storm wind and the low rumble that grows once the wind turns."""
    g = rng("gale"); t0 = T["wind_turns"]; n = ns(DUR - t0)

    def howl(gg):
        return svf(coloured(gg, n, 1.0), 420 + 230 * wander(gg, n, .5), 1.6, "bp") * (.7 + .5 * wander(gg, n, .8)) + .5 * bp(coloured(gg, n, .8), 180, 1800) * (.6 + .4 * wander(gg, n, 2.0))
    e = env(n, [(0, 0), (.05, .5), (.3, .4), (1.3, 1), (3, .7), (T["dive"] - t0, .8), (T["downwash"] - t0, 1.2), (T["roar"] - t0 + 1, .6), (T["claw_1"] - t0, .35), (n / SR, .4)])
    bus.add("ambience", wide(g, howl) * e, t0, -31, rms=True, fin=.3, send={"field": .2}, tag="wind_turns")
    rum = hp(lp(coloured(g, n, 2.0), 85, 4), 32, 4) * (1 + .5 * wander(g, n, 1.6))
    er = env(n, [(0, .03), (3, .35), (T["distant_roar"] - t0, .55), (T["dive"] - t0, 1), (T["roar"] - t0, .7), (T["village_burning"] - t0, .35), (T["growl"] - t0, .3), (T["growl_2"] - t0, .5), (T["inhale"] - t0, 1.1), (n / SR, .7)])
    bus.add("ambience", np.tanh(.8 * rum * er), t0, -29, rms=True, fin=.5)


def syllable(g, kind, f, dur):
    """One bird note: a fast pitch gesture, sometimes trilled."""
    n = ns(dur); u = np.linspace(0, 1, n); a, b = f * g.uniform(.85, 1.15), f * g.uniform(.75, 1.3)
    fc = a + (b - a) * u + (kind == 1) * f * .25 * np.sin(np.pi * u) + (kind == 2) * f * .09 * np.sin(2 * np.pi * g.uniform(35, 70) * u * dur)
    ph = 2 * np.pi * np.cumsum(fc) / SR; return (np.sin(ph) + .08 * np.sin(2 * ph)) * np.sin(np.pi * u) ** g.uniform(.7, 1.6)


def skylark(g, dur, base):
    """Continuous warbling song: short motifs repeated a few times, then another one, with breaths in between."""
    y = np.zeros(ns(dur) + SR); t = g.uniform(0, .25)
    while t < dur:
        motif = [(syllable(g, g.integers(3), base * g.uniform(.68, 1.45), g.uniform(.018, .07)), g.uniform(.008, .045)) for _ in range(g.integers(1, 4))]
        amp = g.uniform(.35, 1.0)
        for _ in range(g.integers(2, 7)):
            for s, gap in motif:
                if t >= dur: break
                i = ns(t); y[i:i + len(s)] += s * amp * g.uniform(.8, 1.1); t += len(s) / SR + gap
        t += g.uniform(.02, .1) if g.random() < .8 else g.uniform(.4, 1.1)
    return y[:ns(dur)]


def birds(bus):
    """Two skylarks high over the field and a few sparrows in the lane; all fall silent when the wind turns."""
    g = rng("birds"); stop = T["wind_turns"]
    for k, (start, base, p, lv) in enumerate(((.25, 3700, -.45, -29), (1.9, 4300, .55, -33))):
        x = skylark(rng(f"lark{k}"), stop - start, base) * env(ns(stop - start), [(0, .6), (2, 1), (5, .7), (7, 1), (T["ambience_village"] - start, .45), (stop - start, .35)])
        bus.add("ambience", lp(x, 6500), start, lv, p, {"field": .35}, fout=.04)
    t = T["ambience_village"] + .3
    while t < stop - .15:
        x = np.concatenate([np.concatenate([syllable(g, 1, g.uniform(3200, 5200), g.uniform(.03, .07)), np.zeros(ns(g.uniform(.04, .14)))]) for _ in range(g.integers(2, 5))])
        bus.add("ambience", x[:ns(stop - t)], t, g.uniform(-33, -27), g.uniform(-.8, .8), {"lane": .5}); t += g.uniform(.5, 1.3)


def windmill(bus):
    """Far windmill: slow creak of the windshaft and a faint sail swish."""
    g = rng("mill"); t = .9
    while t < T["wind_turns"] + 2:
        d = g.uniform(.6, 1.2); x = stick_slip(g, d, [(0, g.uniform(16, 28)), (d * .5, g.uniform(38, 60)), (d, 14)], (212, 347, 585, 910, 1390), (.09, .07, .05, .035, .025), (1, .8, .6, .35, .2))
        bus.point("ambience", x, t, -17, *w.MILL, ref=25.0)
        n = ns(1.0); bus.point("ambience", svf(white(g, n), env(n, [(0, 200), (.5, 750), (1, 220)]), 1.2, "bp") * np.sin(np.pi * tt(n) / 1.0) ** 2, t + d * .8, -24, *w.MILL, ref=25.0)
        t += g.uniform(2.7, 3.8)


def bell_stroke(g, hard=1.0, length=6.5):
    """One stroke of a church bell (strike note D4): hum, prime, tierce, quint, nominal and upper partials with beating."""
    f = 293.66; ratio = (.5, 1.0, 1.19, 1.5, 2.0, 2.5, 2.67, 3.0, 4.0, 5.33, 6.67)
    amp = np.array((.45, .75, .6, .25, 1.0, .32, .25, .36, .3, .2, .12)) * hard ** np.linspace(0, 1, 11); t60 = np.array((7.5, 5.0, 4.0, 3.0, 3.2, 2.0, 1.7, 1.5, 1.0, .7, .45))
    y = modes(g, length, [f * r for r in ratio], t60 * length / 6.5, amp, .002, .0016)
    k = bp(white(g, ns(.02)), 900, 4500) * perc(ns(.02), .0005, .018); y[:len(k)] += k * .5 * hard
    return fade(y, .001, .4)


def far_bell(bus):
    """The single distant stroke of the morning."""
    bus.point("ambience", bell_stroke(rng("bell1")), T["church_bell"], -6.5, *w.CHURCH, ref=40.0, send=.8, tag="church_bell")


def alarm_bell(bus):
    """The bell rung wildly while the village burns."""
    g = rng("alarm"); t = T["village_burning"]; end = T["claw_1"] + .1; k = 0
    while t < end:
        lv = -11 - 2.5 * (k % 2) + g.uniform(-2, 1) - 7 * max(0, t - T["roof_collapse"])  / 2.8
        bus.point("ambience", bell_stroke(g, g.uniform(1.1, 1.6), 2.2), t, lv, *w.CHURCH, ref=80.0, send=.55, tag="village_burning_bell" if not k else None)
        t += g.uniform(.27, .36) if k % 2 == 0 else g.uniform(.34, .55); k += 1


# ---------------------------------------------------------------- people and farm

def scythe(bus):
    """Two strokes: blade swish rising then falling around 2-6 kHz, stalks shearing, faint ring of the steel, cut stalks falling."""
    g = rng("scythe")
    for k, t in enumerate(nums("scythe")[:2]):
        n = ns(.42); e = env(n, [(0, 0), (.025, .3), (.17, 1), (.27, .55), (.36, 0), (.42, 0)])
        fc = env(n, [(0, 1700), (.2, 5600 - 500 * k), (.36, 2600), (.42, 2200)])
        sw = (svf(white(g, n), fc, 2.2, "bp") + .45 * svf(white(g, n), fc * .55, 1.4, "bp")) * e
        p, _ = where(-1.0, 47.0, t)
        bus.add("foley", sw, t, -15, p - .1 + .12 * k, {"field": .15}, tag="scythe")
        cut = crackle(g, ns(.3), env(ns(.3), [(0, 40), (.08, 900), (.17, 1400), (.3, 20)]), 1200, 7500, .007, 1.8)
        bus.add("foley", cut, t + .07, -17, p, {"field": .1})
        bus.add("foley", modes(g, .6, (2870, 4410, 6630, 8150), (.4, .3, .2, .12), (1, .7, .4, .2), .03, .001), t + .09, -37, p, {"field": .3})
        fall = crackle(g, ns(.5), env(ns(.5), [(0, 30), (.1, 260), (.5, 5)]), 900, 4500, .03, 2.2)
        bus.add("foley", fall, t + .3, -26, p, {"field": .1})


def greeting(bus):
    """A warm wordless hello from a man and the answer of a woman."""
    t = T["greeting"]
    a = voice(rng("hello_m"), .72, [(0, 112), (.2, 138), (.45, 126), (.72, 104)], [(0, "m"), (.11, "m"), (.19, "e"), (.45, "a"), (.65, "o")], 1.0, .24, .03, 1.25)
    b = voice(rng("hello_f"), .66, [(0, 215), (.16, 262), (.4, 205), (.66, 232)], [(0, "a"), (.18, "a"), (.3, "m"), (.4, "a"), (.6, "o")], 1.17, .32, .026, 1.35)
    bus.add("foley", lp(a, 3800), t, -18, -.28, {"field": .3}, fin=.012, tag="greeting")
    bus.add("foley", lp(b, 4200), t + .68, -20, .36, {"field": .4}, fin=.012)


def cluck(g, long=False):
    """A hen: short nasal clucks, optionally ending in a drawn 'bawk'."""
    parts = []
    for _ in range(g.integers(2, 5)):
        f = g.uniform(380, 520); d = g.uniform(.05, .085)
        parts += [voice(g, d, [(0, f * 1.25), (d, f * .85)], [(0, "o"), (d, "a")], 2.1, .3, .05, .8, .006, .03) * g.uniform(.5, .9), np.zeros(ns(g.uniform(.09, .22)))]
    if long:
        f = g.uniform(430, 560); parts.append(voice(g, .34, [(0, f), (.1, f * 1.65), (.34, f * 1.05)], [(0, "o"), (.12, "a"), (.34, "e")], 2.0, .25, .06, .7, .012, .1))
    return np.concatenate(parts)


def footstep(g, hard=1.0):
    """Sole on a dirt lane: soft heel thud, then grit rolling under the foot."""
    n = ns(.2); y = lp(white(g, n), 220, 2) * perc(n, .004, .07) * 2.2 * hard
    y += crackle(g, n, env(n, [(0, 2500), (.04, 900), (.1, 600), (.2, 0)]), 900, 6500, .005, 2.0) * .28
    return hp(y + bp(white(g, n), 300, 1700) * perc(n, .012, .09) * .35, 75)


def murmur(g, dur, f0):
    """Someone talking some way off: syllables with drifting pitch and vowels, no words."""
    y = np.zeros(ns(dur)); t = g.uniform(0, .4)
    while t < dur - .5:
        for _ in range(g.integers(3, 9)):
            d = g.uniform(.09, .24); f = f0 * g.uniform(.85, 1.25)
            if t + d > dur: break
            s = voice(g, d, [(0, f), (d, f * g.uniform(.85, 1.1))], [(0, "maoeu"[g.integers(5)]), (d, "aoeiu"[g.integers(5)])], 1.0 if f0 < 160 else 1.17, .2, .02, 1.3, .03, .05)
            i = ns(t); y[i:i + len(s)] += s[:len(y) - i] * g.uniform(.4, 1); t += d * g.uniform(.85, 1.15)
        t += g.uniform(.3, 1.0)
    return y


def laugh(g, f0):
    """A child laughing: bright 'ha' bursts falling in pitch."""
    parts = []
    for i in range(g.integers(4, 8)):
        d = g.uniform(.085, .12); f = f0 * (1.12 - .05 * i) * g.uniform(.93, 1.07)
        parts += [voice(g, d, [(0, f * 1.12), (d, f * .9)], [(0, "a"), (d, "e" if i % 3 else "a")], 1.38, .45, .025, 1.0, .018, .04) * (1 - .08 * i), np.zeros(ns(g.uniform(.035, .075)))]
    return np.concatenate(parts)


def village(bus):
    """Life in the lane: hens, broom, a walker on the dirt, a cart, talk and children, all at natural distance."""
    g = rng("village"); t0 = T["ambience_village"]; end = T["wind_turns"]
    for dt, x, y, long in ((.01, 3.5, 137, False), (1.45, 4.5, 140, True), (2.9, 2.6, 135, False), (3.1, 5, 141, True)):
        bus.point("ambience", cluck(g, long), t0 + dt, -15, x, y, ref=5.0, ir="lane", send=.35, tag="ambience_village" if dt == .01 else None)
    t = t0 + .1
    while t < end - .1:
        n = ns(.5); e = env(n, [(0, 0), (.09, .7), (.22, 1), (.42, 0), (.5, 0)])
        x = svf(white(g, n), env(n, [(0, 1600), (.22, 3600), (.5, 1900)]), .9, "bp") * e + crackle(g, n, 900 * e, 2000, 8000, .006) * .4
        bus.point("foley", x, t, -16 + g.uniform(-2, 1), -4.2, 139, ref=5.0, ir="lane", send=.3); t += g.uniform(.68, .98)
    for i in range(int((end - t0) / .56)):
        u = i * .56 / (end - t0); bus.point("foley", footstep(g, 1.0 if i % 2 else .8), t0 + .03 + i * .56 + g.uniform(-.025, .025), -12, 3.0 - 5.2 * u, 133.5 + 5 * u, ref=4.0, ir="lane", send=.2)
    n = ns(end - t0 + .5); roll = lp(coloured(g, n, 2.0), 260) * (.6 + .5 * wander(g, n, 6))
    grit = crackle(g, n, 90 + 70 * wander(g, n, 3), 700, 4500, .006, 1.7) * .25
    pc, _ = where(2.0, 150, t0 + 2)
    bus.add("foley", roll * .12 + grit, t0, -27, np.linspace(pc + .25, pc - .2, n), {"lane": .3}, fin=.3, fout=.4)
    t = t0 + .5
    while t < end:
        k = resonate(np.pad(grain(g, .03, 80, 1800), (0, ns(.2))), (138, 263, 455, 790), (.14, .1, .07, .04), (1, .8, .5, .3))
        bus.point("foley", k, t, -18 + g.uniform(-4, 1), 2.0, 147, ref=5.0, ir="lane", send=.3); t += g.uniform(.34, .72)
    for dt in (.7, 2.4, 3.6):
        bus.point("foley", stick_slip(g, .45, [(0, 40), (.2, 95), (.45, 55)], (520, 870, 1340, 2100), (.05, .04, .03, .02), (1, .8, .5, .3)), t0 + dt, -23, 2.0, 147, ref=5.0, ir="lane", send=.3)
    for k, (f0, x, y) in enumerate(((118, -3.5, 150), (228, -5, 146), (135, 6, 152), (205, 3, 162))):
        v = murmur(rng(f"talk{k}"), end - t0, f0); bus.point("ambience", lp(v, 3200), t0 + .05, -21, x, y, ref=6.0, ir="lane", send=.5, fout=.25)
        far = murmur(rng(f"talkfar{k}"), t0 - .5, f0); bus.add("ambience", lp(far, 1400), .5, -41, (-.6, -.2, .3, .65)[k], {"field": .9}, fin=.5, fout=.5)
    for dt, f0, x, y in ((1.15, 430, -5.5, 153), (2.0, 390, -3.5, 156), (3.15, 465, -6, 150)):
        bus.point("ambience", laugh(g, f0), t0 + dt, -14, x, y, ref=6.0, ir="lane", send=.55)
    for dt, p in ((1.0, .5), (T["greeting"] + .4, -.6)):
        bus.add("ambience", lp(cluck(g, dt > 3), 2200), dt, -38, p, {"field": .9})


def morning_music(bus):
    """Sparse warm bed in D Dorian: soft bowed fifths and a few plucked notes, gone when the wind turns."""
    g = rng("music_am"); end = T["wind_turns"]; k = end / 14.0  # phrase written for a 14 s morning

    def bowed(f, dur):
        n = ns(dur); y = sum(harm(f * (1 + d + .0025 * np.sin(2 * np.pi * 4.6 * tt(n) + g.uniform(0, 6))), 14, 1.7, g, 3000) for d in (-.0022, .0024))
        return lp(y, 1100) * np.sin(np.pi * np.clip(tt(n) / dur, 0, 1)) ** 1.3
    D3, E3, G3, A3, B3, C4, D4, E4, F4, G4, A4, B4, D5 = 146.83, 164.81, 196.0, 220.0, 246.94, 261.63, 293.66, 329.63, 349.23, 392.0, 440.0, 493.88, 587.33
    for t, chord in ((0.0, (D3, A3)), (3.6, (G3, B3)), (6.8, (D3, A3, E4)), (9.9, (E3, C4)), (12.0, (D3, A3))):
        t *= k; d = min(4.6, end + 1.0 - t)
        for i, f in enumerate(chord): bus.add("music", bowed(f, d), t, -37 - 2 * i, (-.35, .35, .05)[i], {"field": .5}, fin=.6, fout=.6)
    for t, f in ((1.0, A4), (1.75, D5), (2.35, B4), (4.4, G4), (5.6, A4), (7.9, F4), (8.45, G4), (9.0, A4), (10.4, E4), (11.3, G4), (12.45, D4), (13.2, A3)):
        bus.add("music", pluck(g, f, 2.4, .35), t * k, -29, g.uniform(-.25, .25), {"field": .45})


# ---------------------------------------------------------------- the dragon

def roar(name, dur, f0, open_=1.0, scream=1.0):
    """A dragon roar: rough tiger-like growl through a moving throat, brassy formants, snarl, breath and sub. Returns stereo."""
    g = rng(name); n = ns(dur); f = env(n, f0) * (1 + .08 * wander(g, n, 26) + .035 * wander(g, n, 75))
    rough = np.clip(1 + .65 * wander(g, n, 34) + .2 * wander(g, n, 90), .1, None)
    src = (norm(harm(f, 70, .9, g, 4500)) + .7 * norm(harm(f * .5, 60, 1.1, g, 2500)) + .55 * lp(white(g, n), 3200)) * rough
    u = [(0, 0), (.12 * dur, .5), (.38 * dur, 1), (.7 * dur, .65), (dur, .1)]; mouth = env(n, u) * open_
    throat = sum(a * svf(src, fa + (fb - fa) * mouth * (1 + .08 * wander(g, n, 5)), q, "bp") for fa, fb, q, a in ((230, 620, 2.6, 1.0), (640, 1180, 3.0, .85), (1900, 2500, 3.5, .4)))
    growl = norm(throat + .5 * lp(src, 260))
    sf = f * 4.7 * (1 + .09 * wander(g, n, 45))
    snarl = norm(bp(harm(sf, 14, .8, g), 500, 3200) * rough) * env(n, [(0, .2), (.2 * dur, 1), (.6 * dur, .5), (dur, 0)]) * scream
    bf = f * 2.01 * (1 + .012 * np.sin(2 * np.pi * 6 * tt(n)))
    brass = harm(bf, 30, .65, g, 4000); brass = norm(svf(brass, 480, 2.5, "bp") + .7 * svf(brass, 1330, 3.5, "bp"))
    voice_ = np.tanh(2.1 * norm(growl + .42 * snarl + .45 * brass))
    sub = np.sin(2 * np.pi * np.cumsum(np.maximum(f * .5, 36)) / SR) * (1 + .3 * wander(g, n, 12))
    air = np.stack([bp(white(g, n), 900, 6500) for _ in range(2)]) * (.6 + .4 * rough)
    y = voice_ + .6 * sub + .16 * air
    return y * env(n, [(0, 0), (.03, .45), (min(.3, .15 * dur), .9), (.4 * dur, 1), (.72 * dur, .75), (dur, 0)])


def wing_beat(g, size=1.0):
    """One down-stroke of a huge wing: low air burst below 200 Hz, leather membrane crack, trailing turbulence."""
    n = ns(.85); e = env(n, [(0, 0), (.02, .45), (.09, 1), (.25, .25), (.5, .06), (.85, 0)])
    low = norm(hp(lp(white(g, n), 190, 4), 34)) * e
    sub = np.sin(2 * np.pi * np.cumsum(env(n, [(0, 62), (.3, 36), (.85, 33)])) / SR) * e
    air = svf(coloured(g, n, .6), env(n, [(0, 1400), (.1, 800), (.4, 260), (.85, 150)]), .8, "bp") * env(n, [(0, 0), (.06, 1), (.2, .6), (.6, .1), (.85, 0)])
    cloth = crackle(g, n, env(n, [(0, 700), (.06, 300), (.2, 40), (.85, 0)]), 350, 3200, .012, 1.8) + norm(bp(white(g, n), 250, 1500)) * perc(n, .003, .09) * .5
    return low + .8 * sub + .55 * norm(air) * size + .4 * norm(cloth) * size


def shadow_pass(bus):
    """The shadow sweeps over: a deep whoomph of displaced air, the barley hissing flat behind it."""
    g = rng("shadow"); t = T["shadow_pass"]; n = ns(2.4)
    e = env(n, [(0, 0), (.03, .28), (.5, 1), (.95, .45), (2.4, 0)])
    y = wide(g, lambda gg: svf(coloured(gg, n, 1.0), env(n, [(0, 160), (.5, 750), (1.1, 220), (2.4, 90)]), .9) * e)
    sub = np.sin(2 * np.pi * np.cumsum(env(n, [(0, 52), (.6, 38), (2.4, 33)])) / SR) * e
    air = wide(g, lambda gg: bp(coloured(gg, n, .8), 250, 2200) * env(n, [(0, 0), (.035, .5), (.45, 1), (1.3, .25), (2.4, 0)]))
    bus.add("creature", norm(y) + .45 * sub + .4 * norm(air), t, -7, send={"field": .2}, tag="shadow_pass")
    h = wide(g, lambda gg: bp(white(gg, n), 2200, 8000) * (.6 + .4 * wander(gg, n, 9))) * env(n, [(0, 0), (.35, .1), (.75, 1), (2.4, 0)])
    bus.add("creature", h, t, -20, send={"field": .2})


def approach(bus):
    """Roar inside the clouds, three wing beats coming closer, the dive."""
    p, _ = where(40.0, 500.0, T["distant_roar"], 250.0)
    far = lp(roar("far_roar", 2.2, [(0, 66), (.45, 98), (1.2, 80), (2.2, 46)], .7, .5), 1100, 2)
    bus.add("creature", far, T["distant_roar"], -14, send={"sky": 1.0}, tag="distant_roar")
    for k, t in enumerate(nums("wing_beats")):
        g = rng(f"wing{k}"); x = lp(wing_beat(g, .9 + .3 * k), (1500, 3000, 6000)[k])
        bus.add("creature", x, t, (-6, -3.5, -1)[k], p * (1 - .4 * k), {"sky": (.7, .45, .2)[k]}, tag="wing_beats")
    g = rng("dive"); t = T["dive"]; d = T["flyover"] - t - .06; n = ns(d); u = tt(n) / d
    fc = 330 * 9.0 ** (u ** 1.4) * (1 + .03 * wander(g, n, 18))
    y = wide(g, lambda gg: (svf(white(gg, n), fc, 5.0, "bp") + .5 * svf(white(gg, n), fc * 1.52, 7.0, "bp") + .5 * svf(coloured(gg, n, 1.0), fc * .4, 1.0, "bp")) * (1 + .3 * wander(gg, n, 17)), .45)
    whistle = sum(np.sin(2 * np.pi * np.cumsum(fc * r * (1 + .012 * wander(g, n, 30))) / SR) * a for r, a in ((1.0, 1.0), (1.26, .5))) * .12
    bus.add("creature", (y + 1.6 * whistle) * (.2 + u ** 1.6), t, -4, send={"field": .15}, fout=.05, tag="dive")


def flyover(bus):
    """The pass over the camera with true Doppler shift along the dragon's S06 path, then membrane snap and sub drop."""
    g = rng("flyover"); a = tl.SHOTS["S06"][0]; pos, _ = listener(a + .5)
    ts = np.arange(-.9, 3.2, .005); path = np.array([tl.dragon_path("S06", u)[0] for u in ts]); rel = path - pos; r = np.linalg.norm(rel, axis=1)
    n = ns(4.4); body = norm(bp(coloured(g, n, 1.0), 90, 2600)) * (1 + .3 * wander(g, n, 13))
    membrane = norm(bp(white(g, n), 500, 4000)) * np.clip(wander(g, n, 22), 0, 1) ** 2
    vocal = roar("fly_growl", n / SR, [(0, 92), (2.0, 118), (4.4, 70)], .8, 1.2).mean(0) / .9
    wail = sum(np.sin(2 * np.pi * np.cumsum(f * (1 + .025 * wander(g, n, 11))) / SR) * k for f, k in ((196, 1), (293, .6), (587, .35)))
    y, te, t_first = doppler(body + .7 * membrane + .75 * vocal + .12 * wail, ts[0], ts, r)
    rr = np.interp(te, ts, r); y = svf(y, 17000 / (1 + rr / 30), .707) * (14 / rr) ** 1.25
    side = .4 * np.clip((te - ts[np.argmin(r)]) / .45, -1, 1)
    t = a + t_first; fade_end = env(len(y), [(0, 0), (max(.01, T["dive"] + .3 - t), 1), (T["roar"] - t - .4, .8), (T["roar"] - t + .4, 0), (len(y) / SR, 0)])
    at = lambda x: x - t
    fade_end *= np.interp(tt(len(y)), [at(T["flyover"]) - .07, at(T["flyover"]) - .02, at(T["flyover"]) + .02, at(T["downwash"]) - .05, at(T["downwash"]), at(T["downwash"]) + .5], [1, .25, .5, .55, .5, .8])
    bus.add("creature", y * fade_end, t, -1.5, side, {"field": .25})
    t = T["flyover"]; n = ns(.5)
    crack = bp(white(g, n), 700, 11000) * perc(n, .0008, .07) * 2.6 + modes(g, .5, (96, 143, 231, 388, 615), (.3, .24, .17, .11, .07), (1, .9, .7, .5, .35), .001)
    crack += crackle(g, n, env(n, [(0, 1200), (.1, 250), (.3, 0), (.5, 0)]), 600, 5000, .009, 1.6) * .8
    bus.add("creature", np.tanh(2.4 * norm(crack)), t, 1, 0.0, {"field": .35}, fin=.001, tag="flyover")
    n = ns(1.6); sub = np.sin(2 * np.pi * np.cumsum(env(n, [(0, 92), (.25, 52), (1.6, 34)])) / SR) * env(n, [(0, 0), (.012, 1), (.35, .5), (1.0, .1), (1.6, 0)])
    bus.add("creature", np.tanh(1.8 * sub), t, -7.5)


def stone_hit(g, rate, n, f):
    """Sparse hits ringing one short stone resonance."""
    rate = np.broadcast_to(np.asarray(rate, float), (n,)); imp = np.where(g.random(n) < rate / SR, np.minimum(g.pareto(1.6, n) * .25 + .05, 1), 0.0)
    return resonate(imp, (f * g.uniform(.9, 1.1), f * g.uniform(1.35, 1.6)), (.028, .016), (.5, .3))


def debris(g, n, rate, size=1.0):
    """Flying grit and stones: clicks of mineral modes and soft clods."""
    stone = sum(stone_hit(g, rate * .25, n, f) for f in (900 / size, 1550 / size, 2600 / size, 4100 / size))
    return stone + crackle(g, n, rate, 1200, 8000, .004, 1.7) * .6 + lp(crackle(g, n, rate * .15, 120, 600, .04, 2.0), 700) * .8 * size


def downwash(bus):
    """The blast of air behind the dragon: gust front, straw and grit, flapping cloth."""
    g = rng("downwash"); t = T["downwash"]; n = ns(2.6)
    e = env(n, [(0, 0), (.03, .6), (.18, 1), (.9, .65), (2.6, 0)])
    blast = wide(g, lambda gg: svf(coloured(gg, n, .8), env(n, [(0, 1200), (.2, 4500), (1.0, 1600), (2.6, 500)]) * (1 + .3 * wander(gg, n, 7)), .7) * (1 + .4 * wander(gg, n, 8)))
    bus.add("creature", hp(blast, 110) * e, t, -3, send={"field": .15}, tag="downwash")
    straw = np.stack([crackle(g, n, 700 * e, 1500, 7500, .016, 2.0) + .6 * debris(g, n, 260 * e) for _ in range(2)])
    bus.add("foley", straw, t + .01, -6, send={"field": .12})
    flap_rate = env(n, [(0, 13), (1.0, 10), (2.6, 6)]) * (1 + .3 * wander(g, n, 4)); ph = np.cumsum(flap_rate) / SR % 1
    flap = bp(white(g, n), 220, 2400) * (np.exp(-ph * 7) * (.5 + .5 * wander(g, n, 10))) * e
    bus.add("foley", flap, t + .02, -7, -.35, {"field": .2})


def attack_creature(bus):
    """Full roar, wings while it hovers and circles, landing, claws, growls, the inhale."""
    bus.add("creature", roar("big_roar", 2.9, [(0, 70), (.35, 122), (1.0, 104), (1.9, 86), (2.9, 44)]), T["roar"], -2.5, send={"field": .35, "sky": .15}, tag="roar")
    g = rng("wings_late")
    for dt in (1.75, 2.95, 4.2):
        t = T["breath"] + dt; bus.add("creature", lp(wing_beat(g), 2500), t, -11 + 1.2 * dt, g.uniform(-.2, .2), {"field": .3})
    s0, s1 = tl.SHOTS["S08"]; t = s0 + .25
    while t < s1 - .3:
        c, _ = tl.dragon_path("S08", t - s0); p, _ = where(c[0], c[1], t, c[2])
        bus.add("creature", lp(wing_beat(g, .7), 900), t, -14 + g.uniform(-1.5, 1), p, {"sky": .5}); t += g.uniform(1.2, 1.45)
    bus.add("creature", lp(roar("circle_roar", 1.9, [(0, 74), (.4, 108), (1.9, 52)], .8), 1700), s0 + 1.7, -13, -.25, {"sky": .8})
    for k, dt in enumerate((-.38, -.02)):
        bus.add("creature", wing_beat(g, 1.0), T["claw_1"] + dt - .1, -9 + 2 * k, (-.3, .3)[k], {"lane": .3})
    for k, name in enumerate(("claw_1", "claw_2", "claw_3")):
        t = T[name]; g = rng(name); n = ns(2.0)
        sub = np.tanh(2.2 * np.sin(2 * np.pi * np.cumsum(env(n, [(0, 110), (.12, 48), (.6, 36), (2, 33)])) / SR) * perc(n, .004, 1.1))
        slam = lp(white(g, n), 320, 3) * perc(n, .002, .28) + .5 * bp(white(g, n), 500, 3500) * perc(n, .001, .09) + .4 * modes(g, 2.0, (61, 97, 143, 212), (.7, .45, .3, .2), (1, .8, .6, .4), .002)
        p = (-.3, .25, 0)[k]
        bus.add("creature", np.tanh(2.0 * norm(slam)) + .8 * sub, t, (-1.5, .5, 1.5)[k], p * .6, {"lane": .3}, fin=.001, tag=name)
        e = env(n, [(0, 900), (.15, 500), (.4, 150), (.9, 50), (2, 0)])
        st = np.stack([debris(g, n, e * (1 + .4 * k), 1.5) for _ in range(2)]) * env(n, [(0, 1), (.5, .7), (2, .15)])
        bus.add("foley", st, t + .03, (-8, -6, -5)[k], send={"lane": .25})
        spray = bp(white(g, n), 1800, 7000) * env(n, [(0, 0), (.04, 1), (.3, .3), (1.0, 0), (2, 0)])
        bus.add("foley", spray, t + .02, -22 + 2 * k, p, {"lane": .2})
    t = T["growl"]; g = rng("growl"); n = ns(.45); x = white(g, n)
    bus.add("creature", (svf(x, env(n, [(0, 380), (.45, 900)]), 1.8, "bp") + .5 * svf(x, 1700, 2.5, "bp")) * env(n, [(0, 0), (.36, 1), (.45, 0)]), t - .42, -12, .1, {"lane": .2})
    bus.add("creature", roar("rearing_roar", 2.15, [(0, 60), (.22, 116), (.9, 104), (1.55, 84), (2.15, 42)], 1.0, 1.15), t, -1.0, send={"lane": .3, "sky": .3}, tag="growl")
    t = T["growl_2"]; d = T["inhale"] - t + .1
    y = roar("growl_2", d, [(0, 40), (d * .7, 58), (d, 76)], .45, .25); n = y.shape[1]
    bus.add("creature", lp(y, 1800) * env(n, [(0, .3), (d * .6, .8), (d * .85, 1), (d, .15)]), t, -9, send={"lane": .25}, fin=.08, fout=.2, tag="growl_2")
    t = T["inhale"]; d = T["final_fire"] - t - .07; n = ns(d); u = tt(n) / d; g = rng("inhale")
    fc = 420 + 2600 * u ** 1.5
    y = wide(g, lambda gg: (svf(coloured(gg, n, .5), fc, 1.8, "bp") + .5 * svf(white(gg, n), fc * 2.3, 3.0, "bp")) * (1 + .25 * wander(gg, n, 14)), .5)
    throat = svf(harm(55 + 40 * u, 30, 1.0, g), 300 + 500 * u, 3.0, "bp")
    bus.add("creature", (norm(y) + .45 * norm(throat)) * (.22 + u ** 1.6), t, -3.5, send={"lane": .2}, fout=.03, tag="inhale")
    rattle = np.stack([crackle(g, n, 30 + 400 * u ** 2, 1800, 9000, .006, 1.3) for _ in range(2)])
    bus.add("fire", rattle * (.3 + u), t, -15, fout=.02)


# ---------------------------------------------------------------- fire

def flame(g, n, bright=1.0):
    """Turbulent gas flame: low roar, ragged mid-band and hiss, each fluttering at 5-30 Hz. Stereo."""
    def one(gg):
        fl = lambda a, r: np.clip(1 + a * wander(gg, n, r) + .6 * a * wander(gg, n, r * 2.6), .08, None)
        y = 1.0 * norm(hp(lp(coloured(gg, n, 1.6), 300, 3), 35), 1.0) * 1.4 * fl(.35, 8)
        y += norm(bp(coloured(gg, n, .7), 140, 1700)) * 1.1 * fl(.45, 12)
        y += norm(bp(white(gg, n), 1800, 7500)) * .38 * bright * fl(.55, 16)
        return np.tanh(y * .9)
    return wide(g, one, .65)


def fire_jet(bus):
    """The breath from its first whoosh to the sputtering end."""
    g = rng("jet"); t = T["breath"]; end = nums("breath")[-1]; d = end - t + .45; n = ns(d)
    e = env(n, [(0, 0), (.025, .55), (.22, 1.15), (.6, .9), (1.8, .8), (3.2, 1.0), (end - t - .15, .9), (end - t + .1, .35), (d, 0)]) * (1 + .12 * wander(g, n, 1.7))
    for ti, _, _ in IGNITE: e = e * (1 - .45 * np.where(tt(n) + t >= ti - .01, np.exp(-np.clip(tt(n) + t - ti, 0, None) / .16), 0) * np.clip((tt(n) + t - ti + .01) / .01, 0, 1))
    y = flame(g, n) * e
    p = np.interp(tt(n), [0, d], [.12, -.08]); y[0] *= 1 - p; y[1] *= 1 + p
    bus.add("fire", y, t, -14.5, rms=True, send={"field": .18}, tag="breath")
    k = ns(.7); w_ = svf(white(g, k), env(k, [(0, 200), (.15, 3200), (.7, 500)]), 1.0, "bp") * env(k, [(0, 0), (.04, 1), (.7, 0)])
    bus.add("fire", w_, t, -8, send={"field": .25})


def ignitions(bus):
    """A thump of catching fire where the breath touches the field, nearer every time."""
    for k, (t, x, y) in enumerate(IGNITE):
        g = rng(f"ignite{k}"); n = ns(1.1)
        low = norm(svf(white(g, n), env(n, [(0, 120), (.08, 420), (.4, 180), (1.1, 90)]), .9)) * env(n, [(0, 0), (.015, 1), (.12, .75), (.45, .25), (1.1, 0)])
        sub = np.sin(2 * np.pi * np.cumsum(env(n, [(0, 80), (.25, 40), (1.1, 34)])) / SR) * perc(n, .012, .5)
        burst = crackle(g, n, env(n, [(0, 600), (.2, 180), (.6, 40), (1.1, 0)]), 700, 7000, .008, 1.5)
        p, d = where(x, y, t, .5)
        bus.add("fire", np.tanh(1.5 * (low + .7 * sub)) + .5 * norm(burst), t, -6 + 7 * (1 - min(d, 120) / 120), p, {"field": .3}, fin=.001, tag="ignitions")


def fire_bed(bus):
    """Burning field and village: 1/f roar with flutter, hiss of sap, Poisson crackle that grows with every ignition."""
    g = rng("bed"); t0 = IGNITE[0][0]; n = ns(DUR - t0); t = tt(n) + t0
    grow = sum(np.clip((t - ti) / 1.2, 0, 1) for ti, _, _ in IGNITE) / len(IGNITE)
    level = db(np.interp(t, [t0, T["village_burning"] - .1, T["village_burning"] + .4, T["claw_1"] - .1, T["claw_1"] + .3, T["inhale"], T["final_fire"] - .1, T["final_fire"] + .2, T["fire_dies"], T["stare"] + .4, DUR], [-3, -1, 1, 0, -8, -8, -11, 2, 0, -24, -40]))

    def bed(gg):
        fl = np.clip(1 + .38 * wander(gg, n, 9) + .22 * wander(gg, n, 22) + .2 * wander(gg, n, .9), .1, None)
        return (norm(hp(coloured(gg, n, 1.25), 40), 1) * .9 + .2 * norm(bp(white(gg, n), 2500, 9000)) * np.clip(1 + wander(gg, n, 3), 0, None)) * fl
    y = wide(g, lambda gg: lp(bed(gg), 5200, 1), .7)
    bus.add("fire", y * np.sqrt(grow) * level, t0, -23, rms=True, fin=.3, send={"field": .1})
    cr = np.stack([crackle(g, n, 8 + 85 * grow, 1400, 8500, .0045, 1.25) + .9 * crackle(g, n, 1 + 9 * grow, 300, 1600, .018, 1.4) for _ in range(2)])
    bus.add("fire", cr * np.sqrt(grow) * level, t0, -26, rms=True, fin=.05, send={"field": .15})


def timber(bus):
    """Sap and timber popping in the burning houses."""
    g = rng("timber"); t = T["village_burning"]
    while t < T["inhale"]:
        k = resonate(np.pad(grain(g, .012, 300, 6000), (0, ns(.3))), (g.uniform(180, 320), g.uniform(480, 800), g.uniform(1100, 1900)), (.11, .07, .04), (1, .8, .6))
        snap = grain(g, .006, 1500, 9000); k[:len(snap)] += snap * np.max(np.abs(k)) * .6 / np.max(np.abs(snap))
        quiet = 7 if t > T["claw_1"] else 0
        bus.add("fire", k, t, g.uniform(-17, -7) - quiet, g.uniform(-.8, .8), {"lane": .35}, fin=.001)
        t += g.exponential(.3 if t < T["claw_1"] else .7) + .05


def roof_collapse(bus):
    """A groan, beams cracking, the crash of timber and tiles, a burst of embers."""
    g = rng("collapse"); t = T["roof_collapse"]; p = -.3
    bus.add("foley", stick_slip(g, .75, [(0, 14), (.4, 36), (.75, 110)], (131, 228, 392, 640, 1010), (.13, .1, .07, .05, .03), (1, .9, .7, .5, .3)), t - .72, -8, p, {"lane": .4})
    for k, (dt, lv) in enumerate(((0, 1), (.11, -3), (.27, -1), (.52, -5))):
        x = resonate(np.pad(grain(g, .02, 200, 8000), (0, ns(.4))), (168, 307, 515, 870, 1480), (.2, .15, .1, .07, .045), (1, 1, .8, .6, .5))
        x[:ns(.05)] += norm(bp(white(g, ns(.05)), 800, 9000) * perc(ns(.05), .0005, .04)) * np.max(np.abs(x)) * .9
        bus.add("foley", np.tanh(2 * norm(x)), t + dt, lv, p + g.uniform(-.2, .2), {"lane": .45}, fin=.001, tag="roof_collapse" if not k else None)
    n = ns(2.4); e = env(n, [(0, 0), (.12, .5), (.4, 1), (.8, .55), (1.5, .15), (2.4, 0)])
    wood = sum(stone_hit(g, 90 * e, n, f) for f in (190, 340, 560)) * 2 + debris(g, n, 420 * e, 1.6) + norm(lp(white(g, n), 260, 3)) * e * 1.5
    bus.add("foley", np.tanh(2.2 * norm(wood)), t + .12, -1, p, {"lane": .4})
    thud = np.sin(2 * np.pi * np.cumsum(env(n, [(0, 75), (.3, 40), (2.4, 34)])) / SR) * perc(n, .004, 1.0)
    bus.add("foley", np.tanh(2 * thud), t + .14, -5, p * .5)
    embers = wide(g, lambda gg: crackle(gg, n, 900 * e, 2000, 10000, .004, 1.3) + .08 * bp(white(gg, n), 3000, 9000) * e)
    bus.add("fire", embers, t + .35, -13, send={"lane": .3})


def jet(bus, name, at, long=False, lv=-8.5):
    """One burst of violet fire: it tears open like a gas jet and dies down."""
    g = rng(name); d = 2.3 if long else 1.3; n = ns(d); hold = .75 if long else .35
    hiss = np.stack([svf(white(g, n), env(n, [(0, 500), (.05, 4200), (.4, 1900), (d, 600)]), 1.1, "bp") for _ in range(2)]) * env(n, [(0, 0), (.018, 1), (.25, .5), (d, 0)])
    fire = flame(g, n, 1.7) * env(n, [(0, 0), (.03, 1), (.5 * d, hold), (d, 0)]); thump = np.sin(2 * np.pi * np.cumsum(env(n, [(0, 130), (.12, 55), (d, 40)])) / SR) * perc(n, .004, .45)
    whine = sum(np.sin(2 * np.pi * np.cumsum(f * (1 + .012 * wander(g, n, 6))) / SR) for f in (415, 622, 933)) * env(n, [(0, 0), (.06, 1), (.6 * d, .4), (d, 0)])
    bus.add("fire", norm(fire) + .55 * norm(hiss) + .5 * thump + .06 * whine, at, lv, send={"lane": .25, "sky": .12}, fin=.002, fout=.1)


def violet_jets(bus):
    """The wounds under pressure; the last burst of S09 lasts as long as the roar."""
    from shots.dragon import BURSTS
    for shot, times in BURSTS.items():
        for k, dt in enumerate(times): jet(bus, f"jet_{shot}_{k}", tl.SHOTS[shot][0] + dt, shot == "S09" and k == len(times) - 1)


def blast(bus, g, at, f, lv):
    """The pressure wave of a fire that goes off all at once."""
    m = ns(1.6); boom = np.sin(2 * np.pi * np.cumsum(env(m, [(0, f), (.15, 48), (1.6, 34)])) / SR) * env(m, [(0, 0), (.006, 1), (.5, .5), (1.6, 0)]); hit = lp(white(g, m), 900, 2) * perc(m, .002, .45)
    bus.add("fire", np.tanh(1.8 * boom) + .8 * norm(hit), at, lv, fin=.001, fout=.05)


def final_fire(bus):
    """The breath that ends the film: it tears out of the throat, hits the lens a third of a second later, beats around it and sputters out while the ears close."""
    g = rng("final"); t = T["final_fire"]; die = T["fire_dies"] - t; d = die + 1.3; n = ns(d); hit_ = .33
    e = env(n, [(0, 0), (.012, .8), (.24, .6), (hit_, .75), (hit_ + .03, 1.3), (.75, 1.05), (die, 1.0), (die + .2, .42), (die + .45, .08), (die + .9, .02), (d, 0)]) * (1 + .16 * wander(g, n, 9)) * (1 + .22 * np.sin(2 * np.pi * 8.7 * tt(n)) * env(n, [(0, 1), (die, 1), (die + .5, 0), (d, 0)]))
    close = env(n, [(0, 15000), (hit_, 15000), (.6, 9500), (die, 7000), (die + .6, 1700), (d, 700)]); y = np.stack([svf(c, close, .7) for c in np.tanh(2.2 * flame(g, n, 1.5) * e)])
    bus.add("fire", y, t, -6.5, rms=True, fin=.002, fout=.05, tag="final_fire")
    for dt, f, lv in ((0, 120, -9), (hit_, 150, -5)): blast(bus, g, t + dt, f, lv)
    bus.add("creature", roar("last_roar", die + .25, [(0, 90), (.8, 130), (die, 108), (die + .25, 80)], 1.0, 1.4), t + .04, -2.5, fout=.2)


def stare(bus):
    """The dragon in the dark: ears that ring from the blast, two slow heart beats, a breath through its throat; then the violet fire bursts out of its whole body with a growl, embers tick and go out."""
    g = rng("stare"); a, t, b = T["fire_dies"] + .2, T["stare"], T["cut_to_black"]; n = ns(b - a); k = tt(n)
    ring = (np.sin(2 * np.pi * 3170 * k) + .5 * np.sin(2 * np.pi * 3177 * k) + .25 * np.sin(2 * np.pi * 4730 * k)) * env(n, [(0, 0), (.35, 1), (b - a, .3)]); bus.add("ambience", ring, a, -35, fin=.05, fout=.05)
    for dt, lv in ((.36, -7), (.58, -11), (.92, -6), (1.12, -10)): bus.add("creature", lp(drum(g, 43, .35), 260), t + dt, lv, send={"sky": .15}, fin=.001)
    y = roar("dark_breath", 1.3, [(0, 34), (.45, 45), (1.3, 32)], .22, .05); bus.add("creature", lp(y, 950, 2) * (1 + .4 * wander(g, y.shape[1], 17)), t - .02, -10, send={"sky": .2}, fin=.12, fout=.25)
    jet(bus, "jet_dark", T["last_burst"], True, 1.5); blast(bus, rng("dark_blast"), T["last_burst"], 140, -5); y = roar("last_growl", b - T["last_burst"], [(0, 52), (.25, 74), (.9, 60), (b - T["last_burst"], 48)], .75, .5); bus.add("creature", lp(y, 2600, 2), T["last_burst"] + .02, -5, send={"sky": .25}, fin=.03, fout=.1)
    bus.add("fire", np.stack([crackle(g, n, env(n, [(0, 90), (.6, 34), (b - a, 14)]), 1800, 9000, .004, 1.3) for _ in range(2)]), a, -20, send={"lane": .2}, fin=.05, fout=.08)


# ---------------------------------------------------------------- panic

def shout(g, f0, dur, child=False):
    """A wordless cry: pitch jumps up and falls, open vowel."""
    v = "aoea"[g.integers(4)]
    x = voice(g, dur, [(0, f0 * .75), (dur * .2, f0 * g.uniform(1.1, 1.35)), (dur * .6, f0), (dur, f0 * g.uniform(.6, .85))], [(0, v), (dur, "a" if v != "a" else "o")], 1.35 if child else (1.0 if f0 < 300 else 1.18), .3, .045, .75, .02, min(.15, dur * .4))
    return np.tanh(1.8 * x)


def crowd(bus):
    """People shouting, screaming and running; no words."""
    g = rng("crowd"); t0 = T["crowd_panic"]; end = T["claw_1"]
    bus.add("foley", shout(g, 310, .55), t0, -9, -.35, {"lane": .4}, fin=.008, tag="crowd_panic")
    t = t0 + .18
    while t < end + 1.2:
        near = g.random() ** 1.7; f0 = g.choice([g.uniform(190, 300), g.uniform(330, 520), g.uniform(420, 620)])
        x = shout(g, f0, g.uniform(.22, .7), f0 > 500)
        lv = -22 + 11 * near - (8 if t > end else 0) - (3 if t < t0 + 3 else 0)
        bus.add("foley", lp(x, 2000 + 6000 * near), t, lv, g.uniform(-.9, .9), {"lane": .8 - .5 * near})
        t += g.exponential(.22 if t < T["village_burning"] + 3 else .4) + .06
    for dt, f0, p in ((1.3, 820, .55), (4.4, 760, -.6), (6.3, 930, .3), (8.0, 700, -.2)):
        d = g.uniform(.7, 1.1); bus.add("foley", shout(g, f0, d), t0 + dt, -13, p, {"lane": .6})
    for k in range(9):
        start = t0 + (0 if k < 3 else g.uniform(0, 6.5)); d = g.uniform(1.4, 3.2); rate = g.uniform(2.7, 3.5); p0 = g.uniform(-1, 1); p1 = np.clip(p0 - np.sign(p0) * g.uniform(.6, 1.5), -1, 1); near = g.uniform(0, 1)
        for i in range(int(d * rate)):
            u = i / (d * rate); env_ = np.sin(np.pi * (u * .85 + .075))
            bus.add("foley", footstep(g, 1.6), start + i / rate + g.uniform(-.02, .02), -19 + 9 * near * env_ + g.uniform(-2, 1), p0 + (p1 - p0) * u, {"lane": .25})


# ---------------------------------------------------------------- score

def drum(g, f=56.0, hard=1.0):
    """Large frame drum: membrane modes with a falling pitch and a soft skin slap."""
    n = ns(1.6); t = tt(n); drop = 1 + .35 * np.exp(-t / .03)
    y = sum(a * np.sin(2 * np.pi * np.cumsum(f * r * drop) / SR + g.uniform(0, 1)) * np.exp(-6.91 * t / d) for r, a, d in ((1, 1, 1.3), (1.59, .5, .7), (2.14, .3, .45), (2.65, .18, .3)))
    return y * np.minimum(1, t / .002) + lp(white(g, n), 900 * hard) * perc(n, .001, .07) * .35


def drone(g, freqs, n, cutoff):
    """Dark sustained strings: detuned sawtooth-like partials through a slowly moving low-pass."""
    def one(gg):
        y = sum(harm(np.full(n, f * (1 + d)) * (1 + .0015 * wander(gg, n, 1.5)), 40, 1.1, gg, 2500) for f in freqs for d in (-.004, .0037))
        return svf(y, cutoff * (1 + .25 * wander(gg, n, .3)), .8)
    return wide(g, one, .55)


def dark_score(bus):
    """Low drones, slow drum pulses and dissonant swells from the moment the wind turns."""
    g = rng("score"); t0 = T["wind_turns"]; n = ns(DUR - t0); D1, A1, D2, Eb3, D3, A3, Bb3 = 36.71, 55.0, 73.42, 155.56, 146.83, 220.0, 233.08
    at = lambda name: T[name] - t0
    e = env(n, [(0, 0), (.4, .12), (3, .6), (at("dive"), .9), (at("roar"), .7), (at("village_burning"), .85), (at("claw_1"), .6), (at("growl_2"), .55), (at("inhale"), 1.0), (at("final_fire") - .12, .15), (at("final_fire"), .9), (n / SR, .9)])
    bus.add("music", drone(g, (D1, D2, A1), n, 230) * e, t0, -25, fin=.3, send={"sky": .15})
    hits = [(at_, -17) for at_ in np.arange(t0 + 3.0, T["dive"] - .5, 1.5)] + [(T["dive"], -15), (T["dive"] + .62, -13), (T["roar"], -10)]
    hits += [(at_, -16) for at_ in np.arange(T["village_burning"], T["claw_1"] - .4, 1.15)] + [(T["growl"], -15), (T["growl"] + 1.2, -15)]
    hits += [(at_ + dt, lv) for at_, lv in zip(np.arange(T["growl_2"], T["inhale"] + .3, .9), (-17, -15, -13)) for dt in (0, .22)] + [(T["final_fire"], -8)]
    for k, (t, lv) in enumerate(hits):
        bus.add("music", drum(g, 52 if k % 3 else 46, 1.0), float(t), lv, g.uniform(-.15, .15), {"sky": .3}, fin=.001)
    for a, peak, out, freqs, lv in ((t0 + 2.4, T["distant_roar"] + .3, 1.8, (D3, Eb3), -24), (T["wing_beats"] + 1.0, T["flyover"], .9, (D3, Eb3, A3, Bb3), -20),
                                    (T["village_burning"], T["roof_collapse"], 1.6, (A3, Bb3, D3), -22), (T["growl"] + .8, T["final_fire"] - .1, .08, (D3, Eb3, A3, Bb3, 2 * Eb3), -19)):
        m = ns(peak - a + out); sw = drone(g, freqs, m, env(m, [(0, 250), (peak - a, 1900), (m / SR, 300)]))
        bus.add("music", sw * env(m, [(0, 0), ((peak - a) * .5, .25), (peak - a, 1), (m / SR, 0)]), a, lv, fin=.05, fout=.05, send={"sky": .35})


def tail(out):
    """The light goes out: everything fades within a fifth of a second under one deep stroke that rings until the end."""
    i = ns(T["light_out"]); k = np.clip((np.arange(N) - i) / (ns(T["cut_to_black"]) - i), 0, 1); g = rng("tail"); n = N - i; d = n / SR
    for x in out.values(): x *= .5 + .5 * np.cos(np.pi * k)
    y = modes(g, d, (46, 62, 93, 139), (d * 2.4, d * 1.8, d, d * .6), (1, .9, .4, .18), .003)[:n]; y = np.tanh(1.6 * norm(y)) + .9 * norm(np.sin(2 * np.pi * np.cumsum(env(n, [(0, 120), (.12, 52), (d, 44)])) / SR) * perc(n, .003, .7)) + .30 * norm(lp(white(g, n), 700) * perc(n, .002, .22))
    y = fade(y * (1 - np.linspace(0, 1, n) ** 2.5), .002, .15); out["creature"][:, i:] += pan(y, 0) * (db(1.0) / np.max(np.abs(y)))


def build():
    """All stems of the film as {name: (2, N) array}, plus the onsets of the tagged events."""
    bus = Bus()
    for scene in (wind, gale, birds, windmill, far_bell, scythe, greeting, village, morning_music, shadow_pass, approach, flyover, downwash,
                  attack_creature, fire_jet, ignitions, fire_bed, crowd, alarm_bell, timber, roof_collapse, violet_jets, final_fire, stare, dark_score):
        scene(bus)
    out = bus.render()
    suck = ride([(0, 0), (T["inhale"] - .1, 0), (T["inhale"] + .25, -7), (T["final_fire"] - .12, -11), (T["final_fire"] - .01, -14), (T["final_fire"], 0), (DUR, 0)])
    out["fire"] *= suck; out["ambience"] *= suck; out["music"] *= suck
    hush = [(0, 0), (T["fire_dies"], 0), (T["stare"] + .3, 1), (DUR, 1)]; out["ambience"] *= ride([(t, -20 * v) for t, v in hush]); out["foley"] *= ride([(t, -30 * v) for t, v in hush]); out["music"] *= ride([(t, -9 * v) for t, v in hush])
    room = ride([(0, 0), (T["roof_collapse"] - .75, 0), (T["roof_collapse"] - .4, -5), (T["roof_collapse"] + .8, -5), (T["roof_collapse"] + 1.8, 0), (DUR, 0)])
    out["fire"] *= room; out["ambience"] *= room; out["creature"] *= room; out["music"] *= room
    tail(out)
    return out, bus.onsets
