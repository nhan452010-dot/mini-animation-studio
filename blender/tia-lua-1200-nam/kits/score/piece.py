"""TIA LỬA 1.200 NĂM. The score.

One seed: five notes, F E A C D. A sigh, a reach up, a fall, a step home.
    S01      only the sigh, F E: the ember.
    S03      all five for the first time, dark, in the horns, over the burning house.
    S07/S08  F E A for the Empress; C and D arrive with the rockets of Rome and keep climbing.
    S12      turned upwards (F E A C' D'): colour.
    S14      as a music box for the lantern of the child. For the other lantern the cello plays four notes. The fifth is missing, as is the one who was sent off.
    S17/S18  the great statement, over 800 metres of fire.
    S26      in major (F# E A C#), one note for each colour in the dust. The missing fifth note is the light at 107.5.
    S27      whole and at home, on the đàn tranh.
Harmony: D minor until 82.5, D major from 87.2. The road between is silence.
Times are film seconds. What happens when is in the shot files; the numbers here follow them.
"""
from .library import midi
from .pen import Pen
from .synth import Synth

TAIL = 14 * 48000   # room after the last picture for what is carried over to the first
FIVE = -6    # đàn tranh sweep in F G A C D
MAJOR = 3    # in D E F# A B
FLAT = -1    # in Bb C D F G


def ember(p, s):  # S01, S02: 0 to 12.5
    # The floor of the film. It begins before the end, so that the last picture and the first share one sound.
    p.n("cb", "D1 D2", 113.3, 12.6, 0.34, shape=(0.0, 0.8, 1.0, 1.0, 0.95, 0.8))
    p.n("vc", "A2", 113.9, 9.6, 0.27, shape=(0.0, 0.8, 1.0, 1.0, 0.7))
    s.bed(112.9, 13.6, "D1 D2 A2", -33, 260, (0, 0.7, 1, 1, 1, 0.8, 0))
    p.hit("tam", 0.04, 0.22, -7, -0.2, 0.8)
    p.n("piano", "D1 D2", 0.04, 4.0, 0.42, "hit")
    p.n("vln1", "D6", 0.5, 3.6, 0.20, "hrm", (0.3, 1.0, 0.2))
    p.n("tranh.vib", "D3", 0.95, 2.5, 0.55, "hit")
    p.n("tranh", "A3", 1.25, 2.0, 0.42, "hit")
    p.n("tranh", "D4", 1.5, 2.0, 0.46, "hit")
    p.line("aflute", "F4:1.8 E4:3.2", 2.0, 0.56, shape=(0.55, 1.0, 0.62))
    p.n("harp", "D2 A2", 4.0, 3.0, 0.42, "hit")
    p.hit("tam", 4.25, 0.18, -9, 0.3, 0.9)
    p.tutti({"vla": "D3 A3", "vln2": "E4"}, 4.0, 3.15, 0.34, (0.3, 1.0, 0.85), None)
    p.line("aflute", "F4:1 E4:1 A4:2.5", 5.0, 0.60, shape=(0.7, 1.0, 0.6))
    p.n("tranh", "C4", 6.5, 1.6, 0.34, "hit")
    # sulphur, saltpetre, honey: three colours of sound
    p.n("tranh.vib", "D5", 7.2, 1.6, 0.56, "hit")
    p.n("celesta", "D6", 7.2, 1.6, 0.34, "hit")
    p.tutti({"vc": "Bb2", "vla": "F3", "vln2": "D4 C4"}, 7.15, 0.9, 0.37, (0.7, 1.0, 0.95), None)
    p.n("celesta", "A6 E7", 8.0, 1.5, 0.38, "hit")
    p.n("harp", "A5", 8.0, 1.5, 0.44, "hit")
    p.tutti({"vc": "A2", "vla": "E3", "vln2": "C4 B3"}, 8.0, 0.75, 0.36, (0.7, 1.0, 0.95), None)
    p.n("harp", "F3 C4 F4", 8.7, 1.5, 0.48, "hit")
    p.n("solo.vc", "F3", 8.7, 0.9, 0.44, shape=(0.5, 1.0, 0.9))
    p.tutti({"vc": "G2", "vla": "D3 Bb3", "vln2": "F4"}, 8.7, 0.85, 0.38, (0.8, 1.0), None)
    # a breath lifts it: everybody hopes
    p.tutti({"cb": "F1", "vc": "F2 C3", "vla": "A3 F4", "vln2": "A4 C5", "vln1": "F5 A5", "horns": "C4 F4"}, 9.5, 1.24, 0.66, (0.35, 0.75, 1.0), None)
    p.n("women", "A4 C5", 9.6, 1.14, 0.55, shape=(0.2, 1.0))
    p.line("flute", "C5:.5 F5:.5 A5:1.45", 9.5, 0.58)
    p.swell(10.74, 0.5, -9, 1.2)
    # the grain takes fire
    for k, (patch, text, at) in enumerate((("vla", "D4 Eb4", 11.1), ("vln2", "E4 F4", 11.4), ("vln1", "A4 Bb4", 11.7), ("vln1", "D5 Eb5", 11.95))):
        p.n(patch, text, at, 12.4 - at, 0.90, "trm", (0.35, 0.7, 1.0), release=0.02)
    low = "D2 Eb2 E2 F2 F#2 G2 Ab2 A2 Bb2 B2 C3 C#3 D3 Eb3 E3 F3 F#3 G3"
    p.line("vc", " ".join(f"{n}:1" for n in low.split()), 11.275, (0.45, 1.0), unit=0.0625, art="stc")
    p.swell(12.4, 0.9, -5, 1.3)
    s.rise(11.1, 12.4, -19, 200, 7000, ("D3", "D5"))


def house(p, s):  # S03, S04: 12.5 to 18.5
    full = {"cb": "D1 D2", "vc": "D2 A2", "vla": "D3 A3", "vln2": "F4 A4", "vln1": "D5 F5 A5", "horns": "D3 A3 D4", "tpts": "D4 F4 A4", "tbns": "D2 A2 D3", "tuba": "D1"}
    p.tutti(full, 12.5, 0.44, 1.0, (1.0, 0.8), 2, release=0.10)
    p.tutti({"men": "D3 A3 D4", "women": "A4 D5 F5"}, 12.5, 0.45, 0.98, (1.0, 0.9))
    p.taiko(12.5, 1.0, 1.5, 4)
    p.hit("tam", 12.5, 0.95, 2, -0.1)
    p.hit("piatti", 12.5, 0.9, 2, 0.2)
    s.drop(12.5, "D1", -6, 1.6)
    p.tutti({"cb": "Bb1", "vc": "Bb1 F2", "vla": "D3 Bb3", "vln2": "D4 F4", "vln1": "Bb4 D5", "tbns": "Bb2 F3", "tuba": "Bb1", "men": "Bb2 F3 D4", "women": "F4 Bb4 D5"}, 12.95, 0.55, 0.92, (1.0, 0.8), 1)
    p.tutti({"cb": "C#2", "vc": "C#2 A2", "vla": "E3 A3", "vln2": "C#4 E4", "vln1": "A4 C#5", "tbns": "C#3 E3", "tuba": "C#2", "men": "A2 E3 C#4", "women": "A4 C#5 E5"}, 13.5, 0.5, 0.86, (0.95, 0.9), 0)
    p.taiko(12.95, 0.95, 1.4, 2)
    p.hit("piatti.b", 12.95, 0.8, -3, -0.3)
    p.tutti({"cb": "F1", "vc": "F2 D3", "vla": "A3 D4", "vln2": "D4 F4", "vln1": "A4 D5", "tbns": "F2 D3", "tuba": "F1", "men": "F3 A3 D4", "women": "A4 D5 F5"}, 14.0, 1.0, 0.84, (1.0, 0.8), 0)
    p.tutti({"cb": "A1", "vc": "A2 E3", "vla": "A3 E4", "vln2": "C4 E4", "vln1": "A4 C5", "tbns": "A2 E3", "men": "A2 E3 C4"}, 15.0, 0.5, 0.70, (1.0, 0.85), None)
    p.tutti({"cb": "D1 D2", "vc": "D2 A2", "vla": "D3 A3", "vln2": "F4", "men": "D3 A3"}, 15.5, 0.62, 0.60, (1.0, 0.5), None)
    # the five notes, for the first time
    p.line("horns", "F4:1 E4:1! A4:2 C4:1 D4:1.3", 13.0, (1.0, 0.95, 0.72), attack=0)
    p.line("tbns", "F3:1 E3:1! A3:2 C3:1 D3:1.3", 13.0, (0.9, 0.85, 0.6), attack=-2)
    for a, b, low, high, d in ((13.0, 13.5, "Bb2 Bb2 D3 F3", "D4 Bb3 F4 Bb3", 0.95), (13.5, 14.0, "A2 A2 C#3 E3", "C#4 A3 E4 A3", 0.92), (14.0, 15.0, "D3 D3 F3 A3", "D4 A3 F4 A3", 0.85), (15.0, 15.5, "A2 C3 E3 A3", "C4 A3 E4 A3", 0.62)):
        p.motor("vc", low, a, b, d)
        p.motor("vla", high, a, b, d * 0.95)
    p.drums("X.coX.coX.o.x.c.X.oox.c.", 13.0, 0.125, (0.92, 0.8, 0.5), 0, 15.5)
    p.taiko(15.5, 0.5, 1.4, -2)
    # five strokes of the brush: the same five notes, very small
    for t, a, b in ((16.1, "F5", "F4"), (16.32, "E5", "E4"), (16.54, "A5", "A4"), (16.78, "C5", "C4"), (17.03, "D5", "D4")):
        p.n("tranh", a, t, 1.4, 0.60, "hit")
        p.n("harp", b, t, 1.2, 0.40, "hit")
        p.hit("block.lo", t, 0.3, -16, 0.2, 1.3)
    p.n("aflute", "D4", 16.3, 1.2, 0.42, shape=(0.3, 1.0, 0.4))
    p.n("cb", "D2", 16.1, 1.5, 0.30, shape=(0.5, 1.0, 0.8))
    # the ink breathes in and burns
    p.tutti({"cb": "D2", "vc": "D3 A3"}, 17.35, 1.13, 0.72, (0.2, 0.5, 1.0), None)
    p.n("vla", "D4 A4", 17.35, 1.13, 0.80, "trm", (0.2, 0.5, 1.0), release=0.04)
    p.n("vln1", "A5 D6", 17.5, 0.98, 0.80, "trm", (0.15, 0.5, 1.0), release=0.04)
    p.swell(18.48, 0.8, -6, 1.1)


def lane(p, s):  # S05, S06: 18.5 to 25.3
    run = "A5 C6 D6 F6 G6 F6 D6 C6 A5 C6 D6 C6 A5 G5 F5 G5"
    p.line("recorder", " ".join(f"{n}:1" for n in run.split()), 18.5, (0.95, 0.8), unit=0.125, art="stc", gain=3)
    p.line("piccolo", " ".join(f"{n}:1" for n in run.split()), 18.5, (0.85, 0.7), unit=0.125, gain=0)
    p.line("tranh", " ".join(f"{n}:1" for n in run.split()), 18.5, (0.9, 0.75), unit=0.125, art="hit", oct=-1)
    p.drums("XocoxcooXococxoo", 18.5, 0.125, (0.95, 0.72), 0, 20.5)
    for k in range(16):
        p.hit("block.hi" if k % 4 in (0, 3) else "block.lo", 18.5 + k * 0.125, 0.7 - 0.2 * (k % 2), -9, 0.35)
    for t in (18.5, 19.25, 19.5, 20.0):
        p.hit("piatti", t, 0.45, -11, -0.35, 1.5, 0.35)
    p.motor("vc", "D2 - D3 - A2 D3 - A2", 18.5, 20.5, 0.85, gain=1)
    p.motor("cb", "D2 - - - A1 - - -", 18.5, 20.5, 0.85)
    p.tutti({"horns": "D4 A4", "tpts": "D5"}, 18.5, 0.2, 0.9, (1.0, 0.6), 2)
    p.gliss(20.05, 0.8, FIVE, gain=0, dur=0.55)
    # the ground rat: always three, three and two
    for a, b, low, mid, high in ((20.5, 21.5, "D2", "D3", "A3"), (21.5, 22.5, "F2", "F3", "C4"), (22.5, 23.25, "G2", "G3", "D4"), (23.25, 23.9, "A2", "A3", "E4")):
        d = 0.68 + 0.10 * (a - 20.5)
        p.motor("vc", f"{low} {mid} {mid} {low} {mid} {mid} {low} {mid}", a, b, d, accents=(1, 0.7, 0.7, 1, 0.7, 0.7, 1, 0.7))
        p.motor("vla", f"{mid} {high} {high} {mid} {high} {high} {mid} {high}", a, b, d, accents=(1, 0.7, 0.7, 1, 0.7, 0.7, 1, 0.7))
        p.motor("cb", f"{low} - - {low} - - {low} -", a, b, d, oct=-1 if low in "G2 A2" else 0, art="piz")
        p.drums("x.ox.cxo", a, 0.125, d * 0.9, -4, b)
    chase = "F5:1 E5:1 A5:1 C5:1 D5:1 F5:1 E5:1 D5:1 A5:1 G5:1 C6:1 E5:1 F5:1 A5:1 G5:1 F5:1"
    higher = "Bb5:1 A5:1 D6:1 F5:1 G5:1 Bb5:1 C#6:1 A5:1 E6:1 C#6:1 A5:1"
    for patch, art, g, o in (("vln1", "piz", 3, 0), ("tranh", "hit", 1, 0), ("recorder", "stc", 0, 0)):
        p.line(patch, chase, 20.5, (0.72, 0.85), unit=0.125, art=art, gain=g, oct=o)
        p.line(patch, higher, 22.5, (0.85, 0.98), unit=0.125, art=art, gain=g, oct=o)
    p.tutti({"tbns": "F3 C4", "horns": "F4 C5"}, 22.2, 0.14, 0.85, (1.0, 0.5), 2)          # the guards hop aside
    p.n("vln2", "A4 D5", 22.5, 1.42, 0.72, "trm", (0.3, 0.7, 1.0), release=0.05)
    for t, n, o in ((23.95, "D", 0), (24.2, "F", 0), (24.45, "A", 0)):                       # three steps of the throne
        p.tutti({"cb": f"{n}2", "vc": f"{n}3", "vla": f"{n}4", "horns": f"{n}4", "tbns": f"{n}3"}, t, 0.12, 0.92, (1.0, 0.5), 3, release=0.08)
        p.taiko(t, 0.8, 1.0, -1)
    p.n("vln1", "E6", 24.5, 0.82, 0.50, "hrm", (0.4, 1.0), release=0.01)
    p.n("vln2", "Bb4 A4", 24.6, 0.72, 0.52, "trm", (0.3, 1.0), release=0.01)
    p.n("cb", "D1", 24.6, 0.72, 0.60, "trm", (0.4, 1.0), release=0.01)


def phoenix(p, s):  # S07, S08: 25.75 to 32.5
    p.tutti({"cb": "D1 D2", "vc": "D2 A2", "vla": "D3 A3", "vln2": "F4 D4", "vln1": "A4 D5", "men": "D3 A3 D4", "women": "A4 D5", "tuba": "D2"}, 25.75, 0.66, 0.84, (0.75, 1.0), None)
    p.hit("gran", 25.76, 0.7, 0, 0, 0.85)
    p.hit("cym.soft", 25.76, 0.7, -6, 0.2)
    s.drop(25.75, "D1", -12, 1.8)
    p.gliss(25.76, 0.75, FIVE, gain=-3)
    p.tutti({"cb": "C2", "vc": "C3 G3", "vla": "E4 G3", "vln2": "G4 C5", "vln1": "E5 C5", "men": "C3 G3 C4", "women": "G4 C5 E5", "tbns": "C3 G3"}, 26.4, 0.5, 0.86, (0.9, 1.0), None)
    p.tutti({"cb": "Bb1", "vc": "Bb2 F3", "vla": "D4 F4", "vln2": "F4 A4", "vln1": "D5 A5", "men": "Bb2 F3 D4", "women": "A4 D5 F5", "tbns": "Bb2 F3 D4", "tuba": "Bb1"}, 26.9, 0.62, 0.92, (0.9, 1.0), None)
    p.tutti({"cb": "C2", "vc": "C3 G3", "vla": "E4 G4", "vln2": "G4 C5", "vln1": "E5 G5", "men": "C3 G3 E4", "women": "G4 C5 E5", "tbns": "C3 G3 E4", "tuba": "C2"}, 27.5, 0.52, 0.96, (0.95, 1.0), None)
    p.line("horns", "F4:1.3 E4:1 A4:1.2 G4:.5 A4:.5", 25.75, (0.85, 1.0), gain=1)
    p.line("solo.vc", "F4:1.3 E4:1 A4:1.2 G4:.5 A4:.5", 25.75, 0.8)
    p.hit("gran", 26.9, 0.7, -2)
    p.swell(28.24, 0.85, -5, 1.4)
    # Rome: a dance in three, one bar for each wave of rockets, each higher than the last
    q = 0.375
    p.line("tpts", "F4:.25! A4:.25!", 28.0, 0.8, unit=0.5, attack=0)
    bars = (
        ("F", {"cb": "F1", "vc": "F2 C3", "vla": "A3 C4", "vln2": "F4 A4", "men": "F3 C4", "women": "A4 C5"}, "C5:1.5! A4:.5! C5:1!", "A4:1.5! F4:.5! A4:1!", 0.78),
        ("Gm", {"cb": "G1", "vc": "G2 D3", "vla": "Bb3 D4", "vln2": "G4 Bb4", "men": "G3 D4", "women": "Bb4 D5"}, "D5:1.5! C5:.5! D5:1!", "Bb4:1.5! A4:.5! Bb4:1!", 0.84),
        ("Bb", {"cb": "Bb1", "vc": "Bb2 F3", "vla": "D4 F4", "vln2": "Bb4 D5", "men": "Bb3 F4", "women": "D5 F5"}, "F5:1.5! Eb5:.5! F5:1!", "D5:1.5! C5:.5! D5:1!", 0.90),
        ("C", {"cb": "C2", "vc": "C3 G3", "vla": "E4 G4", "vln2": "C5 E5", "men": "C4 E4", "women": "E5 G5"}, "G5:1.5! F5:.5! G5:.9!", "E5:1.5! D5:.5! E5:.9!", 0.98),
    )
    bell = ("C5", "D5", "D5", "C5")
    for k, (_, chord, top, second, d) in enumerate(bars):
        t = (28.25, 29.375, 30.5, 31.6)[k]
        p.tutti(chord, t, 1.1, d * 0.92, (1.0, 0.85), None)
        p.tutti({"tbns": chord["vc"], "tuba": chord["cb"]}, t, 0.9, d, (1.0, 0.75), 1)
        p.line("tpts", top, t, d, unit=q, attack=1)
        p.line("tpts", second, t, d * 0.92, unit=q, attack=0)
        p.line("horns", second, t, d, unit=q, attack=0, oct=-1, gain=-2)
        p.line("vln1", top, t, d, unit=q, oct=0 if k > 1 else 1, attack=0)
        p.line("recorder", top.replace("!", ""), t, d, unit=q, oct=1 if k < 2 else 0)
        p.n("organ", chord["vc"] + " " + chord["vla"], t, 1.05, d)
        p.n("tubular", bell[k], t, 3.0, 0.72, "hit")
        for j, (at, lev) in enumerate(((0, 1), (1, 0.6), (1.5, 0.7), (2, 0.85), (2.5, 0.65))):
            p.hit("frame" if j % 2 == 0 else "frame.sm", t + at * q, d * lev, 0, -0.2)
            p.hit("tambourine", t + at * q, d * lev * 0.8, -14, 0.4)
        p.n("timp", ("F2", "G2", "F2", "C3")[k], t, 1.2, d, "hit")
        p.n("timp", ("C3", "D3", "F2", "G2")[k], t + 2 * q, 0.6, d * 0.8, "hit")
        p.hit("gran", t, d * 0.85, -1)
        p.hit("piatti", t, d * 0.75, -6, 0.3)


def london(p, s):  # S09, S10: 32.5 to 40
    # a little overture with dots and trumpets, our own; the paper catches fire in the middle of a phrase
    p.line("solo.tpt", "F5:.75! G5:.25! A5:.75! F5:.25! Bb5:.75! A5:.25! G5:.2! A5:.2!", 32.5, 0.86, gain=2)
    p.line("vln1", "F5:.75! G5:.25! A5:.75! F5:.25! Bb5:.75! A5:.25! G5:.2! A5:.2!", 32.5, 0.72, attack=0)
    p.line("tpts", "C5:.75! C5:.25! F5:.75! C5:.25! D5:.75! C5:.25! C5:.2! C5:.2!", 32.5, 0.66, attack=0)
    for t, low, chord in ((32.5, "F2", "F3 A3 C4 F4"), (33.0, "D2", "D3 A3 D4 F4"), (33.5, "G2", "G3 Bb3 D4 G4"), (33.875, "C3", "G3 C4 E4")):
        p.n("harpsi", f"{low} {chord}", t, 0.6, 0.8, "hit")
        p.n("vc", low, t, 0.42, 0.7, shape=(1.0, 0.7))
        p.n("vla", chord.split()[2], t, 0.42, 0.66, shape=(1.0, 0.7))
        p.n("timp", {"F2": "F2", "D2": "D2", "G2": "G2", "C3": "C3"}[low], t, 0.5, 0.66, "hit")
        p.n("timp", {"F2": "F2", "D2": "D2", "G2": "G2", "C3": "C3"}[low], t + 0.375, 0.3, 0.5, "hit")
    p.line("harpsi", "A4:1 G4:1 F4:1 E4:1 F4:1 A4:1 D5:1 F5:1 G5:1 F5:1 D5:1 Bb4:1 C5:1", 32.5, 0.66, unit=0.125, art="hit")
    p.n("solo.tpt", "A5", 34.1, 0.42, 0.80, shape=(1.0, 0.5), bend=((0, 0), (0.2, -0.3), (1, -5.5)), gain=1)          # the trumpeter sees it too
    p.n("harpsi", "E3 F3 B3 C4", 34.12, 0.4, 0.8, "hit")
    p.n("vln2", "D4 F4 Ab4", 34.3, 1.72, 0.90, "trm", (0.2, 0.5, 1.0))
    p.n("vla", "B3 D4", 34.3, 1.72, 0.90, "trm", (0.2, 0.5, 1.0))
    p.tutti({"cb": "D2", "vc": "D3 Ab3", "tbns": "D3 Ab3"}, 34.6, 1.4, 0.84, (0.7, 0.6, 1.0), 0)
    p.taiko(34.6, 0.72, 1.2, -1)
    p.line("vla", "D4:1 F4:1 Ab4:1 B4:1 D5:1 F5:1 Ab5:1 B5:1 D6:1", 34.85, (0.55, 0.95), unit=0.125, art="stc")
    p.line("vln1", "D5:1 F5:1 Ab5:1 B5:1 D6:1", 35.35, (0.7, 0.95), unit=0.125, art="stc")
    p.swell(36.0, 0.8, -6, 1.3)
    # seven hundred years and one colour: the same bar, again and again, while the players grow old and change their clothes
    bar = "D4 A4 F4 A4 D5 A4 F4 A4"
    p.motor("tranh", bar, 36.0, 37.0, 0.66, art="hit", accents=(1, 0.8, 0.85, 0.8))
    p.motor("harp", bar, 37.0, 38.0, 0.72, art="hit", accents=(1, 0.8, 0.85, 0.8))
    p.line("recorder", "D5:1 C5:.5 D5:.5", 37.0, 0.66, gain=1)
    p.motor("harpsi", bar, 37.65, 39.0, 0.82, art="hit", gain=3, accents=(1, 0.8, 0.85, 0.8))
    for patch in ("vla", "vln2"):
        p.motor(patch, bar, 38.0, 38.625, (0.66, 0.9))
        p.motor(patch, "C#4 A4 E4 A4 C#5", 38.625, 39.25, (0.9, 0.7))
    p.tutti({"cb": "D2", "vc": "D3 A3"}, 36.0, 1.0, 0.58, (1.0, 0.9), None)
    p.tutti({"cb": "D2", "vc": "D3 A3", "horns": "A3 D4"}, 37.0, 1.0, 0.66, (1.0, 0.95), None)
    p.tutti({"cb": "D1 D2", "vc": "D3 A3", "horns": "A3 D4 F4", "tbns": "D3 A3", "men": "D3 A3 D4"}, 38.0, 0.65, 0.84, (0.85, 1.0), None)
    p.tutti({"cb": "A1", "vc": "A2 E3", "horns": "A3 C#4 E4", "tbns": "A2 E3", "men": "A2 E3 C#4"}, 38.65, 0.6, 0.84, (1.0, 0.6), None)
    p.line("vln1", "F5:2 E5:2", 36.0, 0.66, gain=0)
    p.line("vln1", "F5:1.3! E5:1.5", 38.0, 0.90, oct=0, gain=1)
    p.line("vln1", "F5:1.3! E5:1.5", 38.0, 0.86, oct=1, gain=-3)
    p.line("women", "F5:1.3 E5:1.5", 38.0, 0.82)
    for k, t in enumerate((36.35, 37.0, 37.65, 38.4, 39.0)):
        p.hit("gran", t, 0.72 - 0.03 * k, -2, 0.15 * (-1) ** k, 0.8)
    p.n("timp.roll", "D2", 37.9, 1.3, 0.7, shape=(0.2, 1.0, 0.6))
    # one ember falls out of the gold
    p.line("solo.vln", "A5:1 G5:.3 F5:.3 E5:.4 D5:1.6", 39.2, (0.78, 0.45), unit=0.222, gain=2)
    p.tutti({"vla": "D4", "vc": "A3"}, 39.25, 0.8, 0.44, (1.0, 0.3), None)


def metals(p, s):  # S11, S12: 40 to 48.5
    s.bed(40.1, 4.68, "D1 D2", -27, 330, (0, 0.6, 0.8, 1.0))
    p.n("glass", "D5", 40.55, 2.4, 0.52, shape=(0.2, 1.0, 0.6))
    p.n("glass", "A5", 41.3, 1.7, 0.48, shape=(0.2, 1.0, 0.8))
    p.n("celesta", "D6", 40.55, 1.5, 0.42, "hit")
    p.n("celesta", "E6", 41.3, 1.5, 0.38, "hit")
    p.n("cb", "D1", 40.55, 2.4, 0.5, "trm", (0.2, 0.6, 1.0))
    for k in range(16):   # a clock in the laboratory
        p.hit("block.hi", 41.0 + k * 0.125, 0.30 + 0.022 * k - 0.12 * (k % 2), -12, 0.3 * (-1) ** k, 1.25)
    p.n("vln2", "D5 E5", 41.0, 1.95, 0.80, "trm", (0.1, 0.35, 1.0), release=0.03)
    p.n("vla", "A3 Bb3", 41.5, 1.45, 0.80, "trm", (0.1, 0.4, 1.0), release=0.03)
    p.motor("vc", "D3 D3 D3 D3", 41.5, 43.0, (0.3, 0.9))
    s.rise(41.4, 42.96, -22, 250, 5000)
    for t, low, mid, top, sung in ((43.0, "D2", "D3", "D4", "D4"), (43.75, "A1", "A3", "A4", "A4"), (44.5, "F2", "F3", "F4 F5", "F4 F5")):
        end = 44.78 - t
        p.tutti({"tbns": mid, "horns": top.split()[0], "tpts": top, "tuba": low, "cb": low, "vc": mid}, t, min(end, 1.78), 0.98, (1.0, 0.62, 0.7), 3, release=0.01)
        p.tutti({"men": "D4" if sung == "D4" else ("A3" if sung == "A4" else "F4"), "women": {"D4": "D5", "A4": "A4"}.get(sung, "F5")}, t, end, 0.95, (1.0, 0.75), release=0.01)
        p.taiko(t, 0.95, 1.2, 2)
        p.hit("anvil", t, 0.8, -9, 0.2, 0.8)
        p.n("piano", f"{low}", t, 0.7, 0.95, "hit")
        s.drop(t, low if low != "F2" else "F1", -11, 0.9)
    # colour. The three notes D A F turn out to belong to another chord: B flat
    hue = (
        (45.0, 0.5, "Bb1", "Bb2 F3", "D4 F4", "Bb4 D5", "Bb2 F3 D4", "F5 D5"),
        (45.5, 0.5, "C2", "C3 G3", "E4 G4", "C5 E5", "C3 G3 E4", "E5 C5"),
        (46.0, 0.5, "D2", "D3 A3", "F4 A4", "D5 F5", "D3 A3 F4", "A5 D5"),
        (46.5, 0.5, "F1", "F2 C3", "A3 F4", "C5 F5", "F3 C4", "C6 A5"),
        (47.0, 0.78, "Bb1", "Bb2 F3", "D4 F4", "D5 F5", "Bb2 F3 D4", "C6 F5"),
        (47.78, 0.72, "G1", "G2 D3", "Bb3 D4", "G4 Bb4", "G2 D3 Bb3", "Bb5 D5"),
    )
    for k, (t, dur, cb, vc, vla, v2, men, women) in enumerate(hue):
        d = 1.0 if k < 5 else 0.72
        shape = (1.0, 0.95) if k < 5 else (0.95, 0.4)
        p.tutti({"cb": cb, "vc": vc, "vla": vla, "vln2": v2, "tbns": men, "tuba": cb}, t, dur, d, shape, 2 if k < 5 else None)
        p.tutti({"men": men, "women": women}, t, dur, d, shape)
        p.n("horns", vla, t, dur, d * 0.95, shape=shape)
        if k < 5:
            p.taiko(t, 1.0, 1.3, 2)
            p.hit("piatti", t, 0.9 if k in (0, 3) else 0.7, 0 if k in (0, 3) else -5, 0.25 * (-1) ** k)
    s.drop(45.0, "Bb0", -6, 2.2)
    s.drop(46.5, "F1", -9, 1.8)
    p.hit("tam", 45.0, 0.9, 0, -0.1)
    for patch, o, g in (("tpts", 0, 2), ("vln1", 0, 2), ("vln1", 1, 0), ("horns", -1, 1)):
        p.line(patch, "F5:1! E5:1! A5:1! C6:1! D6:1.6! D6:1.3", 45.0, (1.0, 1.0, 1.0, 0.62), oct=o, attack=1, gain=g)
    p.motor("vln2", "D5 F5 Bb5 F5 E5 G5 C6 G5 F5 A5 D6 A5 F5 A5 C6 A5 F5 Bb5 D6 Bb5 F5 Bb5 D6 Bb5", 45.0, 48.0, (1.0, 0.95, 0.5))
    p.motor("vla", "Bb3 D4 F4 D4 C4 E4 G4 E4 D4 F4 A4 F4 C4 F4 A4 F4 Bb3 D4 F4 D4 Bb3 D4 F4 D4", 45.0, 48.0, (1.0, 0.95, 0.5))
    p.drums(".ooc.oco.cocoocc", 45.0, 0.125, (0.85, 0.95), -2, 47.0)
    p.drums("X..oX.coX.", 47.0, 0.125, (0.95, 0.6), -1, 48.1)
    p.gliss(45.0, 0.9, FLAT, gain=0)
    p.gliss(46.5, 0.9, FLAT, down=True, gain=-1)
    p.hit("belltree", 46.5, 0.7, -8, -0.3)


def katakai(p, s):  # S13, S14: 48.5 to 57
    p.tutti({"cb": "D1 D2", "vc": "D2 A2"}, 48.5, 2.3, 0.44, (0.9, 0.8, 1.0), None)
    p.hit("gran", 48.5, 0.45, -3, 0, 0.75)
    p.n("vln1", "A6", 48.6, 2.3, 0.32, "hrm", (0.3, 1.0, 0.7))
    p.line("aflute", "A4:1.9 Bb4:.35 A4:.9 G4:.5 Eb4:.7 D4:1.6", 48.9, (0.68, 0.52), shape=(0.6, 1.0, 0.7), gain=2)
    for t, n, d in ((48.55, "D3", 0.6), (49.05, "A3", 0.45), (49.55, "Eb4", 0.5), (50.0, "D4", 0.45), (51.1, "G3", 0.5), (51.35, "A3", 0.45), (51.6, "D4", 0.5), (52.0, "Eb4", 0.48), (52.4, "D4", 0.4)):
        p.n("tranh.vib", n, t, 1.6, d, "hit")
    # men walk into the picture: that is how large it is
    p.tutti({"cb": "D1", "vc": "D2 A2", "tuba": "D1 D2", "tbns": "D2 A2 Eb3", "men": "D3 A3 Bb3", "horns": "D3 A3"}, 50.3, 1.25, 0.74, (0.25, 1.0, 0.5), None)
    p.taiko(50.4, 0.8, 1.7, 0)
    p.hit("tam", 50.4, 0.55, -4, -0.2, 0.85)
    s.drop(50.4, "D1", -12, 2.4)
    for t, n in ((51.55, "D2"), (51.95, "C2"), (52.3, "Bb1"), (52.65, "A1")):                # down into the mortar
        p.tutti({"cb": n, "vc": n}, t, 0.42, 0.55 - 0.04 * (t - 51.5), (1.0, 0.85), None)
    # two lanterns
    for t, n in zip((53.25, 53.5, 54.0, 54.25, 54.625), "F5 E5 A5 C5 D5".split()):
        p.n("celesta", n, t, 2.2, 0.66, "hit", gain=5)
        p.n("harp", n, t, 2.0, 0.44, "hit")
    p.n("harp", "Bb2 F3 D4", 53.25, 2.0, 0.42, "hit")
    p.n("harp", "F3 C4", 54.25, 2.0, 0.38, "hit")
    p.tutti({"vc": "Bb2", "vla": "F3 D4", "vln2": "C5 D4"}, 53.2, 1.1, 0.42, (0.3, 1.0, 0.9), None)
    p.tutti({"vc": "A2", "vla": "F3 C4", "vln2": "A4 F4"}, 54.25, 0.95, 0.42, (0.9, 1.0, 0.7), None)
    p.line("solo.vc", "F4:.7 E4:1.2 A4:.8 C4:1.9", 55.2, (0.74, 0.50), shape=(0.7, 1.0, 0.75), gain=2)  # four notes. One place stays empty
    p.tutti({"cb": "G1", "vc": "G2 D3", "vla": "Bb3 D4"}, 55.15, 1.0, 0.44, (0.5, 1.0, 0.8), None)
    p.tutti({"cb": "A1", "vc": "A2 E3", "vla": "A3"}, 56.15, 0.95, 0.38, (0.9, 0.8, 0.2), None)
    p.n("piano", "G2 D3", 55.2, 2.0, 0.42, "hit")
    p.n("piano", "A2", 56.15, 2.0, 0.36, "hit")


def mortar(p, s):  # S15, S16: 57 to 64.5
    p.n("vln1", "A6", 57.0, 1.98, 0.55, "hrm", (0.3, 0.7, 1.0), release=0.01)
    p.n("cb", "D1", 57.0, 1.98, 0.70, "trm", (0.3, 0.6, 1.0), release=0.01)
    p.n("vla", "D4 Eb4", 57.5, 1.48, 0.85, "trm", (0.1, 0.45, 1.0), release=0.01)
    p.n("vln2", "A4 Bb4", 58.0, 0.98, 0.92, "trm", (0.1, 0.5, 1.0), release=0.01)
    t, gap = 57.0, 0.30
    while t < 58.93:
        u = (t - 57.0) / 1.95
        p.n("vc", "D2" if int(u * 8) % 2 == 0 else "Eb2", t, 0.08, 0.45 + 0.5 * u, "stc")
        p.hit("block.hi", t, 0.3 + 0.35 * u, -12, 0.7 - 1.4 * u, 1.3)
        t, gap = t + gap, max(0.055, gap * 0.91)
    s.rise(57.4, 58.98, -20, 200, 5200, ("D3", "A4"))
    # the blow in the chest, then up
    p.tutti({"cb": "D1 D2", "tuba": "D1 D2", "tbns": "D2 A2 D3", "men": "D3 A3", "horns": "D3"}, 59.5, 0.9, 1.0, (1.0, 0.7, 0.6), 3)
    p.taiko(59.5, 1.0, 1.9, 3)
    s.drop(59.5, "D1", -4, 2.4)
    p.hit("tam", 59.5, 0.7, -3)
    climb = ((60.0, 0.75, "D", "D4 F4 A4 D5 F5 A5", "D2", "D3 A3", "D3 A3 D4", "A4 D5"), (60.75, 0.65, "F", "F4 A4 C5 F5 A5 C6", "F1", "F2 C3", "F3 C4", "A4 C5 F5"))
    for a, dur, _, arp, cb, vc, men, women in climb:
        p.motor("vln1", arp, a, a + dur, (0.72, 0.9) if a < 60.5 else (0.9, 1.0), oct=0)
        p.motor("vln2", arp, a, a + dur, (0.72, 0.9) if a < 60.5 else (0.9, 1.0), oct=0)
        p.motor("vla", arp, a, a + dur, (0.72, 0.9) if a < 60.5 else (0.9, 1.0), oct=-1)
        p.tutti({"cb": cb, "vc": vc, "men": men, "women": women, "tbns": men}, a, dur, 0.80 if a < 60.5 else 0.92, (0.75, 1.0), None)
    p.line("horns", "D4:1 F4:.5 A4:.5 C5:.8", 60.0, (0.8, 1.0), attack=0, gain=1)
    p.drums("X.ooXocoXoccX", 60.0, 0.125, (0.75, 0.95), -1, 61.375)
    s.pulse(60.0, 61.375, [(60.0, "D1"), (60.75, "F1")], gain=-20, open_=(300, 2200))
    p.swell(61.4, 0.9, -3, 1.3)
    # through the cloud: moonlight
    p.tutti({"cb": "Bb1", "vc": "Bb2 F3", "vla": "D4 F4", "vln2": "Bb4 D5", "vln1": "F5 A5 D6", "horns": "D4 F4", "men": "Bb2 F3 D4", "women": "D5 F5 A5", "tuba": "Bb1", "tbns": "Bb2 F3"}, 61.4, 0.9, 0.96, (1.0, 0.85), 0)
    p.taiko(61.4, 0.95, 1.6, 1)
    p.hit("piatti", 61.4, 0.8, -2, 0.3)
    p.hit("marktree", 61.45, 0.7, -8, -0.3)
    for k, n in enumerate("D4 F4 A4 D5 F5 A5 D6 F6".split()):
        p.n("harp", n, 61.4 + 0.07 * k, 2.0, 0.66, "hit")
    p.tutti({"cb": "C2", "vc": "C3 G3", "vla": "E4 G4", "vln2": "C5 E5", "vln1": "G5 C6 E6", "women": "E5 G5 C6", "men": "C3 G3 E4"}, 62.3, 0.95, 0.80, (1.0, 0.7, 0.3), None)
    p.line("horns", "A4:1.8 G4:1.9", 61.4, (0.95, 0.5), gain=1)
    # nothing weighs anything
    p.n("vln1", "A6", 63.1, 1.35, 0.46, "hrm", (0.5, 1.0, 0.0), release=0.05)
    p.n("glass", "D6", 63.1, 1.3, 0.50, shape=(0.5, 1.0, 0.1), release=0.05)
    for t, n in ((63.2, "E6"), (63.5, "A6"), (63.85, "D6"), (64.15, "A5")):
        p.n("celesta", n, t, 1.5, 0.52, "hit")
    p.n("women", "A4 E5", 63.1, 1.3, 0.42, shape=(0.8, 1.0, 0.0), release=0.04)


def great_shell(p, s):  # S17, S18: 64.5 to 72
    # two and a half seconds of night. Only at the very end the orchestra breathes in
    p.n("women", "D5 F5", 66.15, 0.80, 0.80, shape=(0.0, 0.3, 1.0), release=0.01)
    p.n("vln2", "Bb4 D5 F5", 66.05, 0.90, 0.95, "trm", (0.0, 0.3, 1.0), release=0.01)
    p.n("cb", "F1", 66.05, 0.90, 0.85, "trm", (0.0, 0.3, 1.0), release=0.01)
    p.swell(66.96, 0.95, -3, 1.1)
    # the loudest chord of the film
    grand = (
        (67.0, 1.0, "Bb1", "Bb2 F3", "D4 F4", "Bb4 D5 F5", "Bb2 F3 D4", "D5 F5 Bb5", 1.0),
        (68.0, 0.5, "C2", "C3 G3", "E4 G4", "C5 E5 G5", "C3 G3 E4", "C5 E5 G5", 0.88),
        (68.5, 0.7, "D2", "D3 A3", "F4 A4", "D5 F5", "D3 A3 F4", "D5 F5 A5", 0.76),
        (69.2, 0.8, "F1", "F2 C3", "A3 F4", "C5 F5", "F3 C4", "C5 F5 A5", 0.84),
        (70.0, 0.5, "C2", "C3 G3", "E4 G4", "C5 E5", "C3 G3 E4", "E5 G5 C6", 0.94),
        (70.5, 0.75, "Bb1", "Bb2 F3", "D4 F4", "Bb4 D5 F5", "Bb2 F3 D4", "D5 F5 Bb5", 1.0),
        (71.25, 0.375, "G1", "G2 D3", "Bb3 D4", "Bb4 D5", "G2 D3 Bb3", "D5 G5 Bb5", 1.0),
        (71.625, 0.375, "A1", "A2 E3", "A3 E4", "A4 C#5 E5", "A2 E3 C#4", "C#5 E5 A5", 1.0),
    )
    for k, (t, dur, cb, vc, vla, v2, men, women, d) in enumerate(grand):
        hard = 2 if k in (0, 5, 6, 7) else None
        p.tutti({"cb": cb, "vc": vc, "vla": vla, "vln2": v2, "tbns": men, "tuba": cb}, t, dur, d, (1.0, 0.93), hard)
        p.tutti({"men": men, "women": women}, t, dur, min(1.0, d + 0.04), (1.0, 0.95), gain=1)
        p.n("horns", vla, t, dur, d * 0.92)
    for patch, o, g in (("tpts", 0, 2), ("vln1", 0, 2), ("vln1", 1, 1), ("horns", -1, 2)):   # the five notes, turned upwards
        p.line(patch, "F5:2! E5:1 A5:2 C6:2 D6:2! F6:.5! E6:.5!", 67.0, (1.0, 0.85, 0.82, 1.0, 1.0), oct=o, attack=1, gain=g)
    p.taiko(67.0, 1.0, 2.0, 5)
    p.taiko(67.03, 1.0, 1.2, 1)
    p.hit("tam", 67.0, 1.0, 3, -0.1)
    p.hit("piatti", 67.0, 1.0, 3, 0.25)
    p.hit("piatti.b", 67.02, 0.9, -2, -0.35)
    s.drop(67.0, "Bb0", -2, 3.0)
    p.drums("X.oocxoocxocxo", 67.125, 0.125, (0.9, 0.55), -3, 68.2)
    p.motor("vln2", "Bb4 D5 F5 Bb5 F5 D5", 67.0, 68.2, (1.0, 0.8))
    p.motor("vla", "F4 Bb4 D5 F5 D5 Bb4", 67.0, 68.2, (1.0, 0.8))
    # the violet heart: time slows, small flowers everywhere
    bright = "D5 A5 F5 D6 A5 F6 C6 A6 F5 C6 A5 F6 C6 A6 F6 C7"
    for k, n in enumerate(bright.split()):
        p.n("celesta", n, 68.2 + 0.085 * k, 1.5, 0.62, "hit", pan=0.5 * (-1) ** k)
        p.n("harp", n, 68.24 + 0.085 * k, 1.5, 0.62, "hit", pan=-0.3 * (-1) ** k)
    p.gliss(68.15, 0.85, FIVE, gain=-1)
    p.hit("marktree", 68.5, 0.7, -7, 0.3)
    p.hit("cym.soft", 68.2, 0.6, -6, -0.2)
    p.n("timp.roll", "F2", 69.3, 1.2, 0.95, shape=(0.1, 0.5, 1.0), gain=2, release=0.03)
    p.swell(70.48, 0.95, -2, 1.3)
    p.drums("..o.c.oocoocooo", 69.2, 0.0833, (0.35, 0.95), -3, 70.48)
    # down among the people
    p.taiko(70.5, 1.0, 1.8, 4)
    p.hit("piatti", 70.5, 1.0, 2, 0.25)
    p.hit("tam", 70.5, 0.85, -1, 0.1)
    s.drop(70.5, "Bb0", -5, 2.0)
    p.drums("..oX.oXco" + "oXo", 70.5, 0.125, 0.95, 0, 72.0)
    p.taiko(71.25, 1.0, 1.4, 2)
    p.taiko(71.625, 1.0, 1.4, 2)
    p.motor("vln2", "Bb5 F5 D5 F5", 70.5, 71.25, 1.0)
    p.motor("vla", "F4 D4 Bb3 D4", 70.5, 71.25, 1.0)
    p.motor("vln2", "G5 D5 Bb4 A5 E5 C#5", 71.25, 72.0, 1.0)
    p.motor("vla", "D4 Bb3 G3 E4 C#4 A3", 71.25, 72.0, 1.0)


def machine(p, s):  # S19, S20: 72 to 78
    p.tutti({"cb": "D1 D2", "tuba": "D1", "tbns": "D2 A2", "vc": "D2"}, 72.0, 0.22, 0.95, (1.0, 0.6), 2, release=0.12)
    s.drop(72.0, "D1", -6, 1.2)
    s.pulse(72.0, 78.0 - 0.25, [(72.0, "D1"), (74.5, "Bb0"), (75.4, "F1"), (75.9, "C1"), (76.6, "G1"), (77.2, "Bb0"), (77.5, "C1")], gain=-15, open_=(260, 2600))
    for k, t in enumerate((72.0, 72.5, 73.0)):
        p.taiko(t, 0.8 + 0.06 * k, 1.1, 0)
        p.n("piano", "D1 D2", t, 0.45, 0.9, "hit", gain=-5)
        p.hit("anvil", t, 0.7, -12, 0.35, 1.2)
    p.motor("vln2", "D5", 72.0, 73.375, (0.35, 0.9))
    p.motor("vla", "D4 D4 F4 D4 A4 D4 F4 D4", 72.0, 73.375, (0.4, 0.9))
    p.motor("vc", "D3", 72.5, 73.375, (0.5, 0.95))
    for k in range(18):
        p.hit("snare", 72.5 + 0.9 * (k / 18) ** 0.72, 0.30 + 0.036 * k, -7, 0.1 * (-1) ** k)
    s.rise(72.3, 73.42, -17, 300, 8000, ("D4", "D6"))
    p.swell(73.42, 0.9, -4, 1.1)
    # the dive
    road = (
        (73.5, 1.0, "D1 D2", "D", "D3 A3 D4", "D4 F4 A4", "D5 F5", ("D3", "A3", "D4", "F4", "A4", "D5")),
        (74.5, 0.9, "Bb1", "Bb", "Bb2 F3 D4", "D4 F4", "D5 F5", ("Bb2", "F3", "D4", "F4", "Bb4", "D5")),
        (75.4, 0.5, "F1", "F", "F3 C4", "C4 F4", "C5 F5", ("F3", "C4", "F4", "A4", "C5", "F5")),
        (75.9, 0.7, "C2", "C", "C3 G3 E4", "C4 E4 G4", "E5 G5 C6", ("C3", "G3", "E4", "G4", "C5", "E5")),
        (76.6, 0.6, "G1", "Gm", "G2 D3 Bb3", "D4 G4", "D5 G5", ("G2", "D3", "G3", "Bb4", "D5", "G5")),
        (77.2, 0.3, "Bb1", "Bb", "Bb2 F3 D4", "D4 F4", "D5 F5", ("Bb2", "F3", "D4", "F4", "Bb4", "D5")),
        (77.5, 0.28, "C2", "C", "C3 G3 E4", "E4 G4", "E5 G5 C6", ("C3", "G3", "E4", "G4", "C5", "E5")),
    )
    for a, dur, cb, _, low, mid, high, (r, f, o, t3, t5, t8) in road:
        slow = a == 75.9
        if not slow:
            n = dur
            p.motor("vc", f"{r} {r} {o} {r} {r} {o} {r} {f}", a, a + n, 0.97, accents=(1, 0.75, 0.9, 1, 0.75, 0.9, 1, 0.85))
            p.motor("cb", f"{r} - - {r} - - {r} -", a, a + n, 0.97, oct=-1 if a not in (76.6, 75.4) else 0)
            p.motor("vla", f"{o} {t3} {t5} {o} {t3} {t5} {o} {t3}", a, a + n, 0.95, accents=(1, 0.75, 0.9, 1, 0.75, 0.9, 1, 0.85))
            p.motor("vln2", f"{t5} {t3} {t8} {t5} {t3} {t8} {t5} {t8}", a, a + n, 0.95, accents=(1, 0.75, 0.9, 1, 0.75, 0.9, 1, 0.85))
            for at in (0, 0.375, 0.75):
                if at < dur - 0.05:
                    p.tutti({"tbns": low, "tuba": cb.split()[0], "horns": mid}, a + at, 0.16, 0.95, (1.0, 0.6), 2, release=0.1)
        p.tutti({"cb": cb, "men": low}, a, dur, 0.90 if not slow else 1.0, (1.0, 0.9), None)
        if slow:                                                                            # inside the waterfall everything opens and hangs
            p.tutti({"women": high, "vln2": "E5 G5", "vla": "C4 G4", "vc": "C3 G3", "tbns": low, "horns": mid}, a, dur + 0.05, 1.0, (0.9, 1.0), None)
            p.hit("piatti.b", a, 0.85, -2, 0.2)
            p.gliss(a - 0.1, 0.9, FLAT, gain=-1)
    p.line("vln1", "F5:1.5! E5:.5! A5:1! C6:.8! D6:1! E6:1.4! D6:.6! G5:.6! F5:.6! E5:.56!", 73.5, 0.97, attack=1, gain=2)
    p.line("horns", "F4:1.5! E4:.5! A4:1! C5:.8! D5:1! E5:1.4! D5:.6! G4:.6! F4:.6! E4:.56!", 73.5, 1.0, attack=1, gain=3)
    p.drums("XocXocXo" * 3, 73.5, 0.125, (0.95, 1.0), 1, 75.9)
    p.taiko(75.9, 1.0, 1.8, 3)
    p.drums("XocXocXoXo", 76.6, 0.125, 1.0, 1, 77.75)
    for t in (73.5, 74.5, 75.4, 76.6, 77.2, 77.5):
        p.hit("piatti", t, 0.85, -3, 0.3)
    s.drop(73.5, "D1", -4, 1.8)
    s.drop(75.9, "C1", -5, 1.8)
    # for one moment the sky is empty
    p.tutti({"cb": "D1 D2", "vc": "D2 A2", "tbns": "D2 A2 D3", "tuba": "D1", "horns": "D4"}, 77.78, 0.12, 1.0, (1.0, 0.5), 3, release=0.1)
    p.taiko(77.78, 1.0, 1.5, 3)


def lac(p, s):  # S21: 78 to 82.5. Thirty-three thousand points become the bird on the bronze drum
    p.gliss(78.05, 0.95, FIVE, gain=3, dur=1.3)
    for k, n in enumerate("D3 A3 D4 F4 G4 A4 C5 D5 F5 G5 A5".split()):
        p.n("tranh", n, 78.35 + 0.058 * k, 1.2, 0.72, "hit", gain=1)
    p.n("vln1", "A5 D6", 78.1, 0.88, 0.80, "trm", (0.1, 0.5, 1.0), release=0.05)
    p.n("vla", "D4 A4", 78.1, 0.88, 0.80, "trm", (0.1, 0.5, 1.0), release=0.05)
    p.swell(78.98, 0.8, -5, 0.9)
    chords = (
        (79.0, 0.75, "D2", "D3 A3", "D4 A4", "D5 F5", "D3 A3 D4", "A4 D5 F5", 0.92), (79.75, 0.65, "F1", "F2 C3", "A3 F4", "C5 F5", "F3 C4", "A4 C5 F5", 0.92),
        (80.4, 0.55, "Bb1", "Bb2 F3", "D4 F4", "D5 F5", "Bb2 F3 D4", "Bb4 D5 F5", 0.92), (80.95, 0.5, "C2", "C3 G3", "E4 G4", "E5 G5", "C3 G3 E4", "C5 E5 G5", 0.95),
        (81.45, 0.5, "G1", "G2 D3", "Bb3 G4", "D5 G5", "G2 D3 Bb3", "D5 G5 Bb5", 0.98), (81.95, 0.55, "A1", "A2 E3", "D4 G4", "E5 A5", "A2 E3 D4", "E5 A5 Bb5", 1.0),
    )
    for t, dur, cb, vc, vla, v2, men, women, d in chords:
        p.tutti({"cb": cb, "vc": vc, "vla": vla, "vln2": v2, "tbns": men, "tuba": cb}, t, dur, d, (0.95, 1.0), 0, release=0.06 if t > 81.9 else None)
        p.tutti({"men": men, "women": women}, t, dur, d, (0.95, 1.0), release=0.05 if t > 81.9 else None)
    # the melody belongs to the đàn tranh; flute and violins only carry it further
    song = "A5:.75 C6:.25 D6:.5 C6:.25 A5:.25 G5:.5 A5:.3"
    for patch, art, o, g in (("tranh", "hit", 0, 4), ("tranh", "hit", -1, 2), ("flute", "sus", 0, 2), ("vln1", "sus", 0, 1)):
        p.line(patch, song, 79.0, 0.95, unit=0.5, art=art, oct=o, gain=g)
    p.n("tranh.trm", "A5 D5", 79.0, 1.4, 0.8, gain=2)
    p.line("horns", "D4:1.5! F4:1.3! F4:1.1! G4:1! Bb4:1! A4:1.1!", 79.0, (0.9, 1.0), attack=0, gain=1)
    for t in (79.0, 80.0, 81.0, 82.0):  # one beat of the wings each second, on the bronze drum
        p.taiko(t, 0.95, 1.9, 2)
        p.hit("gong", t, 0.5, -6, 0.0, 1.1)
    p.drums("..o..oc.", 79.0, 0.125, 0.7, -2, 80.375)
    # the finale outruns the beat
    p.line("vln1", "D6:1 C6:1 D6:1 F6:1 E6:1 D6:1 E6:1 G6:1 F6:1 E6:1 F6:1 A6:1 G6:1 F6:1 G6:1 Bb6:1 A6:1", 80.4, (0.88, 1.0), unit=0.1235, art="stc", gain=2)
    p.line("vln2", "D5:1 C5:1 D5:1 F5:1 E5:1 D5:1 E5:1 G5:1 F5:1 E5:1 F5:1 A5:1 G5:1 F5:1 G5:1 Bb5:1 A5:1", 80.4, (0.88, 1.0), unit=0.1235, art="stc", gain=2)
    p.line("tpts", "D5:1.1 E5:1 G5:1 A5:.55! Bb5:.55!", 80.4, (0.85, 1.0), attack=0, gain=2)
    for k in range(64):
        t = 80.4 + 2.08 * (k / 64) ** 0.78
        d = 0.5 + 0.5 * k / 63
        p.hit("snare", t, d, -6, 0.15 * (-1) ** k)
        if k % 2 == 0:
            p.tap(t, d, -1, 0.5 * (-1) ** (k // 2))
        if k % 4 == 0:
            p.taiko(t, d * 0.95, 1.0, -1)
    p.n("timp.roll", "A2", 81.3, 1.19, 1.0, shape=(0.4, 1.0), gain=2, release=0.01)
    p.swell(82.49, 1.0, 0, 1.6)
    s.rise(80.9, 82.49, -15, 300, 9000, ("A3", "A5"))


def water(p, s):  # S22: 82.5 to 89
    # the sigh of the beginning. It is dying
    p.line("solo.vc", "F4:1.8 E4:2.6", 84.15, (0.50, 0.30), shape=(0.45, 1.0, 0.25), gain=1)
    # 87.2 it does not die. The first sound of the future
    p.n("glass", "D6", 87.2, 3.2, 0.60, shape=(0.15, 0.9, 1.0, 0.5))
    p.n("vibes.bow", "D5", 87.25, 2.6, 0.5, shape=(0.3, 1.0, 0.7))
    p.n("celesta", "D7", 87.2, 2.0, 0.34, "hit")
    p.n("glass", "A5", 87.85, 2.8, 0.52, shape=(0.15, 1.0, 0.6))
    p.n("glass", "F#6", 88.3, 2.6, 0.52, shape=(0.15, 1.0, 0.5))                                 # the first bright third of the film
    p.n("chimes", "F#5", 88.3, 2.4, 0.42, "hit")
    p.n("vln1", "D6 A6", 88.1, 1.4, 0.40, "hrm", (0.1, 1.0, 0.8))


FLOWERS = ((89.35, 0, "D6"), (90.0, -5.5, "A5"), (90.2, -10.5, "F#5"), (90.4, 4.3, "E6"), (90.7, 10.4, "B5"), (90.9, -5.2, "F#6"), (91.1, -15.5, "D6"), (91.3, 4.4, "B5"), (91.5, 15.8, "F#6"), (91.6, -15.1, "A5"),
           (91.8, -24, "B6"), (92.0, -2.4, "D6"), (92.15, 24.5, "F#6"), (92.3, 16, "B6"), (92.3, -38, "G5"), (92.6, -18.8, "D7"), (93.0, -0.4, "A6"), (93.3, -26.2, "F#6"), (93.6, 20.4, "D7"))


def garden_of_light(p, s):  # S23: 89 to 95. Not one drum stroke, and it grows all the same
    for k, (t, x, n) in enumerate(FLOWERS):
        side = max(-0.8, min(0.8, x / 30))
        p.n(("chimes", "celesta", "vibes")[k % 3] if n not in ("B6", "D7", "A6") else "celesta", n, t, 3.0, 0.62, "hit", pan=side, gain=2)
        p.n("harp", n, t + 0.01, 2.0, 0.42, "hit", pan=side)
    p.n("glass", "D6 A5", 89.35, 2.8, 0.50, shape=(0.2, 1.0, 0.4))
    s.bed(89.0, 6.2, "D2 A2 D3", -30, 420, (0, 0.5, 0.8, 1.0, 1.0, 0.4))
    parts = (
        (88.9, 2.1, "D2", "D3 A3", "F#4 A3", "A4 D4", "A3 D4", "A4", (0.42, 0.50)), (91.0, 1.3, "B1", "B2 F#3", "D4 B3", "F#4 B4", "B2 F#3 D4", "B4 F#5", (0.52, 0.60)),
        (92.3, 1.0, "G1", "G2 D3", "B3 D4", "G4 B4", "G2 D3 B3", "B4 D5", (0.64, 0.68)), (93.3, 0.7, "F#1", "F#2 C#3", "A3 C#4", "F#4 A4", "F#3 C#4", "A4", (0.68, 0.72)),
        (94.0, 0.5, "G1", "G2 D3", "B3 D4", "G4 B4", "G2 D3 B3", "B4", (0.72, 0.76)), (94.5, 0.5, "A1", "A2 E3", "A3 D4", "E4 A4", "A2 E3 A3", "A4 E5", (0.76, 0.82)),
    )
    for t, dur, cb, vc, vla, v2, men, women, (a, b) in parts:
        p.tutti({"cb": cb, "vc": vc, "vla": vla, "vln2": v2}, t, dur, b, (a / b, 1.0), None)
        p.tutti({"women": women, "men": men}, t, dur, b * 0.95, (a / b, 1.0))
    p.line("vln1", "F#5:2 E5:1.6 A5:3 C#5:1.4 D5:1.4", 90.0, (0.56, 0.84), gain=2)                 # the lullaby in the light, slow
    p.line("women", "F#5:2 E5:1.6 A5:3 C#5:1.4 D5:1.4", 90.0, (0.50, 0.80), gain=1)
    p.line("solo.vc", "F#4:2 E4:1.6 A4:3 C#4:1.4 D4:1.4", 90.0, (0.5, 0.75))
    for t, d in ((92.3, 0.5), (93.3, 0.56), (94.3, 0.62)):                                     # the sky beats like a heart
        p.hit("gran", t, d, -1, 0, 0.72)
        p.hit("gran", t + 0.24, d * 0.7, -3, 0, 0.72)
        p.n("timp", "F#2" if t == 93.3 else "D2", t, 0.8, d * 0.9, "hit")


def earth(p, s):  # S24, S25: 95 to 102.3. Up, out, and once round the world
    steps = (
        (95.0, 0.9, "B1", "B2 F#3", "D4 F#4", "B4 D5", "B2 F#3 D4", "B4 D5 F#5", 0.74), (95.9, 1.1, "G1", "G2 D3", "B3 D4", "G4 D5", "G2 D3 B3", "B4 D5 G5", 0.84),
        (97.0, 0.75, "A1", "A2 E3", "C#4 E4", "A4 E5", "A2 E3 C#4", "C#5 E5 A5", 0.90), (97.75, 0.65, "F#1", "F#2 D3", "A3 D4", "D5 F#5", "F#3 D4", "D5 F#5 A5", 1.0),
        (98.4, 0.6, "G1", "G2 D3", "B3 E4", "B4 E5", "G2 D3 B3", "E5 G5 B5", 0.97),
    )
    for t, dur, cb, vc, vla, v2, men, women, d in steps:
        p.tutti({"cb": cb, "vc": vc, "vla": vla, "vln2": v2}, t, dur, d, (0.9, 1.0), None)
        p.tutti({"men": men, "women": women}, t, dur, d, (0.9, 1.0))
        if t > 95.5:
            p.tutti({"tbns": men, "tuba": cb}, t, dur, d * 0.95, (0.85, 1.0), None)
    for patch, o, g in (("horns", -1, 3), ("vln1", 0, 2), ("vln1", 1, -1)):
        p.line(patch, "B4:1.8 D5:2.2 E5:1.5 A5:1.3! G5:1.2", 95.0, (0.74, 1.0), oct=o, gain=g)
    for a, b, arp in ((95.0, 95.875, "B4 D5 F#5 B5"), (95.875, 97.0, "G4 B4 D5 G5 B5 D6"), (97.0, 97.75, "A4 C#5 E5 A5 C#6 E6"), (97.75, 99.0, "D5 F#5 A5 D6 F#6")):
        p.motor("vln2", arp, a, b, (0.66, 0.85), gain=0)
        p.motor("harp", arp, a, b, (0.62, 0.8), art="hit")
        p.motor("celesta", arp, a + 0.0625, b, (0.55, 0.7), art="hit", oct=1 if arp[1] == "4" else 0)
    for k in range(7):                                                                         # seven pairs of meteors, then twelve at once
        t = 95.92 + k * 0.26
        p.n("glock", ("D6", "F#6", "A6", "B6", "D7", "E7", "F#7")[k], t, 1.0, 0.72, "hit", pan=0.6 * (-1) ** k, gain=2)
        p.n("celesta", ("B6", "D7", "F#6", "G6", "B6", "C#7", "D7")[k], t + 0.03, 1.0, 0.66, "hit", pan=-0.5 * (-1) ** k, gain=2)
    p.gliss(97.6, 0.9, MAJOR, gain=1)
    p.hit("marktree", 97.75, 0.8, -5, 0.2)
    p.taiko(97.75, 0.85, 1.8, 0)
    p.hit("piatti", 97.75, 0.8, -2, 0.3)
    p.n("timp.roll", "A2", 98.3, 0.7, 0.9, shape=(0.2, 1.0), gain=1, release=0.03)
    p.swell(98.98, 0.9, -3, 1.3)
    # midnight runs from city to city, each chord a third above the last, until the circle closes
    circle = (
        (99.0, "D2", "D3 A3", "D4 F#4", "D5 A5", "D3 A3 F#4", "D5 F#5 A5", "A5", "D5"), (99.75, "F#1", "F#2 C#3", "C#4 F#4", "C#5 F#5", "F#3 C#4 A#3", "C#5 F#5 A#5", "C#6", "F#5"),
        (100.5, "Bb1", "Bb2 F3", "D4 F4", "Bb4 D5", "Bb2 F3 D4", "D5 F5 Bb5", "D6", "D5"), (101.25, "D2", "D3 A3", "F#4 A4", "D5 A5", "D3 A3 D4", "F#5 A5 D5", "F#6", "D5"),
    )
    for k, (t, cb, vc, vla, v2, men, women, top, bell) in enumerate(circle):
        dur = 0.75 if k < 3 else 1.04
        end = {"release": 0.05} if k == 3 else {}
        p.tutti({"cb": cb, "vc": vc, "vla": vla, "vln2": v2, "tbns": men, "tuba": cb}, t, dur, 0.95 + 0.0167 * k, (1.0, 0.96), 1, **end)
        p.tutti({"men": men, "women": women}, t, dur, 1.0, (1.0, 0.98), gain=1, **end)
        for patch, o in (("vln1", 0), ("tpts", 0), ("horns", -1), ("vln1", -1)):
            p.n(patch, _oct(top, o), t, dur, 1.0, shape=(1.0, 0.97), gain=2, **end)
        p.taiko(t, 0.95, 1.7, 2)
        p.hit("piatti", t, 0.85, -1, 0.25 * (-1) ** k)
        p.drums("..oX.o", t, 0.125, 0.85, -1, min(t + 0.75, 102.1))
        s.drop(t, cb if k != 1 else "F#1", -10, 1.0)
        p.n("tubular", bell, t, 0.6 if k < 3 else 3.0, 0.9, "hit", gain=5)
        p.n("glock", top, t, 0.5 if k < 3 else 1.5, 0.8, "hit", gain=1)
    for patch, arps in (("vln2", ("D5 F#5 A5 D6 A5 F#5", "C#5 F#5 A#5 C#6 A#5 F#5", "D5 F5 Bb5 D6 Bb5 F5", "F#5 A5 D6 F#6 D6 A5")), ("vla", ("D4 F#4 A4 D5 A4 F#4", "C#4 F#4 A#4 C#5 A#4 F#4", "D4 F4 Bb4 D5 Bb4 F4", "F#4 A4 D5 F#5 D5 A4"))):
        for k, arp in enumerate(arps):
            p.motor(patch, arp, 99.0 + 0.75 * k, 99.75 + 0.75 * k if k < 3 else 102.25, 0.95)


def _oct(name, o):
    return midi(name) + 12 * o


def home(p, s):  # S26, S27, S28: 102.3 to 116
    # space. One cello, and for each colour it wakes one note of the five
    p.n("solo.vc", "F#4", 103.8, 0.97, 0.70, shape=(0.4, 1.0, 0.9), gain=2)
    p.n("solo.vc", "E4", 104.75, 1.27, 0.74, shape=(0.8, 1.0, 0.85), legato=True, gain=2)
    p.n("solo.vc", "A4", 106.0, 0.92, 0.80, shape=(0.8, 1.0, 0.95), legato=True, gain=2)
    p.n("solo.vc", "C#5", 106.9, 0.62, 0.92, shape=(0.8, 1.0), legato=True, gain=2)
    for t, text, n, dur in ((103.8, "F#4 B4", "F#6", 0.95), (104.75, "G4 E5", "E6", 1.4), (106.0, "A4 C#5", "A6", 1.6)):
        p.n("women", text, t, dur, 0.42, shape=(0.15, 1.0, 0.5))
        p.n("celesta", n, t, 2.5, 0.50, "hit", gain=2)
        p.n("glass", "D6" if n == "F#6" else n.replace("A6", "A5"), t, dur + 0.3, 0.42, shape=(0.15, 1.0, 0.3))
    p.n("vc", "D3", 103.9, 1.0, 0.36, shape=(0.2, 1.0, 0.8))
    p.n("vc", "G2 D3", 104.8, 1.25, 0.42, shape=(0.5, 1.0, 0.8))
    p.tutti({"cb": "A1", "vc": "A2 E3", "vla": "E4 A3", "vln2": "E4 A4"}, 106.0, 1.46, 0.90, (0.35, 0.5, 1.0), None)
    p.n("vln1", "C#6 E6", 106.5, 0.96, 0.92, "trm", (0.1, 0.5, 1.0), release=0.04)
    p.n("horns", "E4 A4", 106.7, 0.78, 0.9, shape=(0.1, 1.0))
    p.n("timp.roll", "A2", 106.6, 0.9, 0.95, shape=(0.1, 1.0), gain=2, release=0.02)
    p.swell(107.48, 0.95, -2, 1.3)
    # the fifth note
    p.tutti({"cb": "D1 D2", "vc": "D2 A2 D3", "vla": "F#4 A4", "vln2": "D5 F#5", "vln1": "A5 D6", "horns": "D4 F#4 A4", "tpts": "F#5 A5 D5", "tbns": "D3 A3 D4", "tuba": "D1 D2", "men": "D3 A3 D4 F#4", "women": "D5 F#5 A5"}, 107.5, 1.1, 1.0, (1.0, 0.95), 2, gain=3)
    p.n("vln1", "D7 D6", 107.5, 2.0, 0.95, gain=1, shape=(1.0, 0.9))
    p.n("organ", "D2 A2 D3 F#3 A3 D4", 107.5, 1.1, 1.0, gain=3)
    p.taiko(107.5, 1.0, 2.0, 5)
    p.hit("piatti", 107.5, 0.95, 1, 0.25)
    p.hit("tam", 107.5, 0.8, -2, -0.1)
    s.drop(107.5, "D1", -5, 3.0)
    p.n("tubular", "D5 D4", 107.5, 4.0, 0.9, "hit", gain=5)
    p.hit("marktree", 107.55, 0.8, -4, -0.3)
    p.gliss(107.45, 0.95, MAJOR, gain=1)
    p.tutti({"cb": "D2", "vc": "D3 G3", "vla": "G4 B4", "vln2": "D5 G5", "vln1": "B5 D6", "horns": "D4 G4 B4", "tbns": "D3 G3 B3", "tuba": "D2", "men": "D3 G3 B3", "women": "D5 G5 B5"}, 108.6, 0.95, 1.0, (1.0, 0.62), None)
    p.n("organ", "D2 D3 G3 B3 D4", 108.6, 0.9, 0.95, gain=2)
    p.taiko(108.6, 0.7, 1.7, -1)
    # a garden, the night before Tết
    p.tutti({"cb": "D2", "vc": "D3 A3", "vla": "F#4", "vln2": "A4 D5"}, 109.5, 1.3, 0.52, (0.9, 0.85), None)
    p.tutti({"cb": "B1", "vc": "B2 F#3", "vla": "D4", "vln2": "A4 F#4"}, 110.75, 1.05, 0.48, (0.9, 0.95), None)
    p.tutti({"cb": "A1", "vc": "A2 E3", "vla": "C#4", "vln2": "A4 E4"}, 111.75, 0.52, 0.48, (0.95, 1.0), None)
    p.tutti({"cb": "G1", "vc": "G2 D3", "vla": "B3", "vln2": "G4 E4"}, 112.25, 0.52, 0.47, (1.0, 0.9), None)
    p.tutti({"cb": "D2", "vc": "D3 A3", "vla": "F#4 D4", "vln2": "A4"}, 112.75, 2.0, 0.44, (1.0, 0.8, 0.0), None)
    p.n("women", "A4 D5", 109.5, 2.25, 0.38, shape=(0.9, 1.0, 0.8))
    p.n("women", "A4", 111.75, 1.6, 0.36, shape=(0.9, 1.0, 0.2))
    for t, n, d in ((109.75, "F#5", 0.78), (110.25, "E5", 0.66), (110.75, "A5", 0.76), (111.75, "C#5", 0.66), (112.25, "E5", 0.56), (112.75, "D5", 0.70)):
        ring = 0.6 if n in ("C#5", "E5") else 2.6
        p.n("tranh.vib" if n in ("F#5", "A5", "D5") else "tranh", n, t, ring, d, "hit", gain=4)
        p.n("piano", _oct(n, -1), t, ring, d * 0.72, "hit")
        p.n("celesta", _oct(n, 1), t, min(ring, 2.0), d * 0.6, "hit")
    for t, n in ((109.5, "D3"), (110.0, "A3"), (110.5, "D4"), (110.75, "B2"), (111.25, "F#3"), (111.75, "A2"), (112.0, "E3"), (112.25, "G2"), (112.5, "D3"), (112.75, "D2"), (113.0, "A3"), (113.25, "D4")):
        p.n("harp", n, t, 0.9 if t < 112.7 else 2.4, 0.46, "hit")
    # the last drop of fire lets go; what answers it is the first heartbeat of the film
    p.n("tranh.vib", "F#4", 113.75, 2.2, 0.50, "hit", gain=3)
    p.n("tranh", "E4", 114.4, 2.4, 0.46, "hit", gain=3)
    p.n("vln1", "D6", 113.0, 2.9, 0.28, "hrm", (0.3, 1.0, 0.0))


PARTS = (ember, house, lane, phoenix, london, metals, katakai, mortar, great_shell, machine, lac, water, garden_of_light, earth, home)


def write(total):
    p, s = Pen(), Synth(total + TAIL)
    for part in PARTS:
        part(p, s)
    return p, s
