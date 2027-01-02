"""Plays written notes with recorded instruments. A note is placed so that the ear hears it begin at its written time, however slowly the instrument speaks."""
from dataclasses import dataclass, field

import numpy as np
from numba import njit

from .library import SR, index, midi, sound

# patch: [(recordings, gain dB, pan, cents, delay ms, which neighbour)]. Two or three groups on slightly different seats make a large section out of small ones.
SUS = {
    "vln1": [("vln1.sus", 0, -0.45, 0, 0, 0), ("vln2.sus", -2, -0.60, -5, 17, 1)],
    "vln2": [("vln2.sus", 0, -0.15, 0, 0, 0), ("x.vln.sus", -3.5, 0.05, -4, 14, 1)],
    "vla": [("vla.sus", 0, 0.22, 0, 0, 0), ("x.vla.sus", -2.5, 0.34, 4, 12, 0)],
    "vc": [("vc.sus", 0, 0.45, 0, 0, 0), ("x.vc.sus", -2, 0.32, -3, 13, 0)],
    "cb": [("cb.sus", 0, 0.55, 0, 0, 0), ("x.cb.sus", -4, 0.40, 3, 9, 0)],
    "horns": [("horns", 0, -0.30, 0, 0, 0), ("x.horn.sus", -3, -0.12, -5, 15, 0), ("horns", -4, -0.45, 6, 21, 1)],
    "tpts": [("tpts.sus", 0, 0.12, 0, 0, 0), ("x.tpt.sus", -4, 0.22, 4, 9, 0)],
    "tbns": [("tbns.sus", 0, 0.30, 0, 0, 0), ("x.tbn.sus", -3, 0.42, -4, 12, 0)],
    "tuba": [("x.tuba.sus", 0, 0.40, 0, 0, 0), ("tuba.sus", -5, 0.34, 3, 8, 0)],
    "women": [("women", 0, -0.25, 0, 0, 0), ("women", -3, 0.25, 4, 19, 1)],
    "men": [("men", 0, 0.22, 0, 0, 0), ("men", -3, -0.25, -4, 17, 1)],
    "solo.vc": [("solo.vc", 0, 0.12, 0, 0, 0)], "solo.vln": [("solo.vln", 0, -0.15, 0, 0, 0)], "solo.tpt": [("solo.tpt", 0, 0.1, 0, 0, 0)],
    "aflute": [("aflute", 0, -0.12, 0, 0, 0)], "flute": [("flute", 0, 0.10, 0, 0, 0)], "recorder": [("recorder", 0, 0.16, 0, 0, 0)], "piccolo": [("piccolo", 0, 0.2, 0, 0, 0)],
    "organ": [("organ", 0, 0.0, 0, 0, 0)], "glass": [("glass", 0, 0.0, 0, 0, 0)], "vibes.bow": [("vibes.bow", 0, 0.1, 0, 0, 0)],
    "tranh.trm": [("tranh.trm", 0, 0.1, 0, 0, 0)], "timp.roll": [("timp.roll", 0, 0.05, 0, 0, 0)],
}
TRM = {k: [(f"{k}.trm", 0, p, 0, 0, 0), (f"{k}.trm", -4, p * 0.5, 6, 19, 1)] for k, p in (("vln1", -0.45), ("vln2", -0.1), ("vla", 0.25), ("vc", 0.45), ("cb", 0.5))}
HRM = {"vln1": [("vln1.hrm", 0, -0.35, 0, 0, 0), ("vln1.hrm", -3, 0.25, 5, 23, 1)]}
STC = {
    "vln1": [("vln1.stc", 0, -0.45, 0, 0, 0), ("x.vln.stc", -2, -0.25, 3, 4, 0)], "vln2": [("vln2.stc", 0, -0.12, 0, 0, 0), ("x.vln.stc", -3, 0.05, -3, 6, 1)],
    "vla": [("vla.stc", 0, 0.22, 0, 0, 0), ("x.vla.stc", -2, 0.35, 3, 5, 0)], "vc": [("vc.stc", 0, 0.42, 0, 0, 0), ("x.vc.stc", -1, 0.30, -3, 5, 0)],
    "cb": [("cb.stc", 0, 0.5, 0, 0, 0), ("x.cb.stc", -4, 0.4, 3, 4, 0)], "horns": [("horns.stc", 0, -0.28, 0, 0, 0), ("horns.stc", -3, -0.1, 7, 9, 1)],
    "tpts": [("tpts.stc", 0, 0.12, 0, 0, 0)], "tbns": [("tbns.stc", 0, 0.32, 0, 0, 0), ("tbns.stc", -4, 0.45, -6, 8, 1)], "tuba": [("tuba.stc", 0, 0.4, 0, 0, 0)],
    "recorder": [("recorder.stc", 0, 0.16, 0, 0, 0)],
}
PIZ = {k: [(f"{k}.piz", 0, p, 0, 0, 0)] for k, p in (("vln1", -0.45), ("vln2", -0.1), ("vla", 0.25), ("vc", 0.45), ("cb", 0.5))}
KEYS = {"tranh": 0.06, "tranh.vib": 0.06, "harp": -0.45, "piano": -0.08, "harpsi": 0.12, "celesta": -0.28, "glock": -0.34, "tubular": 0.48, "chimes": 0.22, "vibes": 0.28, "marimba": -0.2, "timp": 0.08}
PLUCK = {k: [(k, 0, p, 0, 0, 0)] for k, p in KEYS.items()}
BANK = {"sus": SUS, "trm": TRM, "hrm": HRM, "stc": STC, "piz": PIZ, "hit": PLUCK}
GROUP = {
    "strings": ("vln1", "vln2", "vla", "vc", "cb"), "brass": ("horns", "tpts", "tbns", "tuba"), "choir": ("women", "men"),
    "solo": ("solo.vc", "solo.vln", "solo.tpt", "aflute", "flute", "recorder", "piccolo"),
    "keys": ("organ", "glass", "vibes.bow", "tranh.trm", *(k for k in KEYS if k != "timp")), "drums": ("timp", "timp.roll"),
}
HOME = {p: g for g, members in GROUP.items() for p in members}
# Level of each patch at full strength, in dB. The balance of the orchestra lives here and nowhere else.
TRIM = {
    "vln1": 1.5, "vln2": 0, "vla": 0, "vc": 1, "cb": 1, "horns": 1.5, "tpts": -2, "tbns": 0, "tuba": -1, "women": 1, "men": 0.5, "solo.vc": 3, "solo.vln": 1, "solo.tpt": 0,
    "aflute": 1, "flute": 1, "recorder": -2, "piccolo": -5, "organ": -5, "glass": -3, "vibes.bow": -2, "tranh.trm": 0, "tranh": 2, "tranh.vib": 3, "harp": 1, "piano": 1, "harpsi": -4, "celesta": -3,
    "glock": -8, "tubular": -4, "chimes": -3, "vibes": -3, "marimba": -3, "timp": 4, "timp.roll": 0,
}


@dataclass
class Note:
    t: float
    dur: float
    pitch: float
    d: float
    patch: str
    art: str = "sus"
    shape: tuple = (1.0,)
    legato: bool = False
    bend: tuple = ()          # [(part of the note 0..1, semitones)]
    release: float | None = None
    gain: float = 0.0
    pan: float = 0.0
    rate: float = 1.0
    skip: float = 0.0         # seconds of the recording to leave out
    stem: str = ""
    seed: int = 0


@dataclass
class Score:
    notes: list = field(default_factory=list)

    def add(self, **k):
        k["seed"] = len(self.notes)
        self.notes.append(Note(**k))


def strength(d):
    """Dynamic 0..1 to gain: pp .25, p .4, mf .6, f .8, ff 1."""
    return 10 ** (-34 * (1 - np.clip(d, 0, 1.1)) / 20)


@njit(cache=True, fastmath=True)
def _read(src, start, steps, out):
    """Cubic reading of a stereo sound at a changing speed. Returns how many samples were filled."""
    p = start
    last = src.shape[0] - 3
    for i in range(out.shape[1]):
        k = int(np.floor(p))
        if k >= last:
            return i
        if k >= 1:
            f = p - k
            for c in range(2):
                a, b, d, e = src[k - 1, c], src[k, c], src[k + 1, c], src[k + 2, c]
                out[c, i] = b + 0.5 * f * (d - a + f * (2 * a - 5 * b + 4 * d - e + f * (3 * (b - d) + e - a)))
        p += steps[i]
    return out.shape[1]


@njit(cache=True, fastmath=True)
def _darken(x, fc, sr):
    """Two-pole low pass whose corner follows the strength of the note."""
    for c in range(2):
        a = b = 0.0
        for i in range(x.shape[1]):
            g = np.tan(np.pi * min(fc[i], 0.45 * sr) / sr)
            k = 1.3
            h = 1 / (1 + g * (g + k))
            v3 = x[c, i] - b
            v1 = h * a + g * h * v3
            v2 = b + g * v1
            a, b = 2 * v1 - a, 2 * v2 - b
            x[c, i] = v2


def _curve(points, n):
    """Smooth curve through equally spaced values."""
    p = np.asarray(points, float)
    if len(p) == 1:
        return np.full(n, p[0])
    u = np.linspace(0, len(p) - 1, n)
    k = np.minimum(u.astype(int), len(p) - 2)
    f = u - k
    f = f * f * (3 - 2 * f)
    return p[k] * (1 - f) + p[k + 1] * f


def _choose(key, pitch, d, neighbour, turn):
    found = index(key)
    wanted = 1.5 + 6.5 * d
    layers = sorted({r["loud"] for r in found}, key=lambda v: abs(v - wanted))
    near = [r for r in found if r["loud"] == layers[0]]
    pitches = sorted({round(r["midi"], 1) for r in near}, key=lambda m: abs(m - pitch))
    if neighbour:  # another recording of the same section, so that two seats never play the same take
        side = [m for m in pitches if (m - pitch) * neighbour > 0.9] or pitches[1:] or pitches
        m = side[0]
    else:
        m = pitches[0]
        close = [q for q in pitches[:3] if abs(q - pitch) < abs(m - pitch) + 1.1 and abs(q - pitch) < 2.2]
        m = close[turn % len(close)] if close else m  # round robin among near recordings
    take = [r for r in near if round(r["midi"], 1) == m]
    return take[turn % len(take)]


def _place(track, x, i):
    a, b = max(0, -i), min(x.shape[1], track.shape[1] - i)
    if b > a:
        track[:, i + a:i + b] += x[:, a:b]


def _seat(x, pan, width=0.75):
    """Keep the recorded stereo picture, a little narrower, and move it to its seat."""
    m, s = 0.5 * (x[0] + x[1]), 0.5 * width * (x[0] - x[1])
    a = (np.clip(pan, -1, 1) + 1) * np.pi / 4
    left, right = np.cos(a) * np.sqrt(2), np.sin(a) * np.sqrt(2)
    return np.stack([left * m + s, right * m - s])


# art: (shortest fade in, fade in of a legato note, release)
TIMES = {"sus": (0.02, 0.085, 0.22), "trm": (0.03, 0.08, 0.16), "hrm": (0.05, 0.12, 0.35), "stc": (0.001, 0.001, 0.12), "piz": (0.001, 0.001, 0.25), "hit": (0.0005, 0.0005, 0.35)}


def _voice(note, part, g, turn):
    key, gain, pan, cents, delay, neighbour = part
    d0 = note.d * max(note.shape)
    if key == "horns":  # two recorded strengths, mixed
        loud = np.clip((d0 - 0.45) / 0.4, 0, 1)
        out = [_voice(note, (k, gain + 20 * np.log10(w), pan, cents, delay, neighbour), g, turn) for k, w in (("horns.mp", np.cos(loud * np.pi / 2)), ("horns.ff", np.sin(loud * np.pi / 2))) if w > 0.05]
        n = max(x.shape[1] for x, _ in out)
        first = min(i for _, i in out)
        mixed = np.zeros((2, n + max(i for _, i in out) - first), np.float32)
        for x, i in out:
            mixed[:, i - first: i - first + x.shape[1]] += x
        return mixed, first
    if key in ("women", "men"):  # twenty singers in four parts. They close their mouths when they sing softly
        part = ("S" if note.pitch >= 71 else "A") if key == "women" else ("T" if note.pitch >= 57 else "B")
        key = f"{part}.{'oo' if d0 < 0.5 else 'oh' if d0 < 0.8 else 'ah'}"
        r = _choose(key, note.pitch, 0.4, neighbour, turn)  # always the recordings at medium strength: the soft and the loud ones sound like ten soloists, not like a choir
    else:
        r = _choose(key, note.pitch, d0, neighbour, turn)
    src = sound(r["path"])
    held = note.art in ("sus", "trm", "hrm")
    fade_in, fade_leg, release = TIMES[note.art]
    release = note.release if note.release is not None else release * (1.5 if note.patch in ("women", "men") else 1)
    speed = 2 ** ((note.pitch + (cents + g.normal(0, 2.5)) / 100 - r["midi"]) / 12) * note.rate
    if held:
        before = min(r["on"], 0.16) if not note.legato else 0.05 / 1
        n = int((before / speed + note.dur + release) * SR)
        start = (r["on"] - before) * SR if not note.legato else (r["on"] + 0.10) * SR
        lead = before / speed if not note.legato else 0.045
    else:
        before = min(r["on"], 0.03)
        ring = (r["end"] - r["on"]) / speed
        n = int((before / speed + (min(note.dur + release, ring) if note.art != "stc" else min(ring, max(0.14, note.dur + release)))) * SR)
        start = (r["on"] - before) * SR
        lead = before / speed
    n = max(n, 64)
    steps = np.full(n, speed)
    if note.bend:
        u = (np.arange(n) / SR - lead) / max(note.dur, 1e-3)
        steps = steps * 2 ** (np.interp(u, [p[0] for p in note.bend], [p[1] for p in note.bend]) / 12)
    out = np.zeros((2, n), np.float32)
    filled = _read(src, max(1.0, start), steps, out)
    usable = int((r["end"] - 0.35 - r["on"]) / speed * SR)
    if held and n > usable:  # longer than the recording: a new bow stroke, hidden by a slow cross-fade
        cross = int(0.45 * SR)
        at = max(usable - cross, cross)
        pos = at
        ramp = np.sin(np.linspace(0, np.pi / 2, cross)) ** 1
        out[:, min(filled, at + cross):] = 0
        out[:, at:at + cross] *= ramp[::-1][: out[:, at:at + cross].shape[1]]
        while pos < n:
            more = np.zeros((2, n - pos), np.float32)
            got = _read(src, (r["on"] + 0.18) * SR, steps[pos:], more)
            k = min(cross, more.shape[1])
            more[:, :k] *= ramp[:k]
            span = max(2 * cross, got - cross)
            if pos + span < n:
                more[:, span:span + cross] *= ramp[::-1][: more[:, span:span + cross].shape[1]]
                more[:, span + cross:] = 0
            out[:, pos:] += more
            pos += span
    elif filled < n:
        k = min(filled, int(0.02 * SR))
        out[:, filled - k:filled] *= np.linspace(1, 0, k)
    # strength over time: written shape, then release
    body = int((lead + note.dur) * SR)
    shape = np.empty(n)
    shape[:min(body, n)] = _curve(note.shape, max(body, 2))[: min(body, n)]
    shape[min(body, n):] = note.shape[-1]
    d = note.d * shape
    level = strength(d)
    a = int((fade_in if not note.legato else fade_leg) * SR)
    a = max(a, 8)
    level[:a] *= np.sin(np.linspace(0, np.pi / 2, a)[: len(level[:a])]) ** 2
    if n > body:
        k = n - body
        level[body:] *= np.cos(np.linspace(0, np.pi / 2, k)) ** 2
    if note.art not in ("hit", "hrm") and not key.startswith(("glass", "vibes", "timp", "tranh")):
        fc = 1250 * 2 ** (4.1 * np.clip(d, 0, 1.05)) * 2 ** ((note.pitch - 60) / 30)
        _darken(out, fc.astype(np.float64), SR)
    elif note.art == "hit" and key in ("harp", "piano", "harpsi", "marimba", "celesta", "tranh", "tranh.vib"):
        _darken(out, np.full(n, 2400 * 2 ** (3.2 * min(note.d, 1.0)) * 2 ** ((note.pitch - 60) / 36)), SR)
    ref = (0.1 if held else 0.2) / max(r["level"], 1e-5)
    out *= (ref * level * 10 ** ((gain + note.gain + TRIM.get(note.patch, 0)) / 20)).astype(np.float32)
    jitter = g.normal(0, 0.0035 if held else 0.0018)
    return _seat(out, pan + note.pan), int(round((note.t - lead + delay / 1000 + jitter) * SR))


def _drum(note, g, turn):
    found = index(note.patch)
    wanted = 1.5 + 6.5 * note.d
    best = min({r["loud"] for r in found}, key=lambda v: abs(v - wanted))
    takes = [r for r in found if r["loud"] == best]
    r = takes[turn % len(takes)]
    src = sound(r["path"])
    speed = note.rate * 2 ** (g.normal(0, 0.12) / 12)
    before = min(r["on"], 0.02)
    if note.skip:
        before = 0.0
    ring = (r["end"] - r["on"] - note.skip) / speed
    length = min(ring, note.dur) if note.dur else ring
    n = int((before / speed + length) * SR)
    out = np.zeros((2, n), np.float32)
    filled = _read(src, max(1.0, (r["on"] + note.skip - before) * SR), np.full(n, speed), out)
    n = filled
    out = out[:, :n]
    k = min(n, int((note.release or 0.08) * SR))
    out[:, n - k:] *= np.cos(np.linspace(0, np.pi / 2, k)) ** 2
    out *= np.float32(0.25 / max(r["level"], 1e-5) * strength(note.d) * 10 ** (note.gain / 20))
    if len(note.shape) > 1:
        out *= _curve(note.shape, n).astype(np.float32)
    return _seat(out, note.pan, 0.9), int(round((note.t - before / speed + g.normal(0, 0.001)) * SR))


def stem_of(note):
    return note.stem or HOME.get(note.patch, "drums")


def play(notes, total):
    """All notes of one stem to a stereo track of `total` samples."""
    track = np.zeros((2, total))
    turns = {}
    for note in sorted(notes, key=lambda q: (q.t, q.seed)):
        g = np.random.default_rng([1200, note.seed])
        turn = turns[note.patch, note.art] = turns.get((note.patch, note.art), -1) + 1
        if note.patch in HOME:
            for part in BANK[note.art][note.patch]:
                x, i = _voice(note, part, g, turn)
                _place(track, x, i)
        else:
            x, i = _drum(note, g, turn)
            _place(track, x, i)
    return track


def pitch(p):
    return midi(p) if isinstance(p, str) else p
