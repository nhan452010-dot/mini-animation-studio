"""Lip sync to Vietnamese speech. Vietnamese spelling says exactly how a syllable sounds, so the mouth is read from the text; when every
word is spoken comes from the studio's audio timing (core/audio: from the voice service, or Whisper on the recording); how far the mouth
opens follows the loudness of the recording.

    s = Speech([{"text": "Vì", "start": 0, "end": .24}, ...], "question.wav", at=.5)
    s.curves(t)   # {expression: weights}, for acting.Face.say()"""

import json
import os
import re
import subprocess
import unicodedata
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter1d as gauss
from ..geo import smooth

ONSETS = ("ngh", "ng", "nh", "gh", "gi", "kh", "ph", "th", "tr", "ch", "qu", *"bcdđghklmnprstvx")
CODAS = ("ng", "nh", "ch", *"cmnpt")
TONES = {"\u0300": "huyen", "\u0301": "sac", "\u0309": "hoi", "\u0303": "nga", "\u0323": "nang"}
DIPHTHONGS = {"iê": "iê", "yê": "iê", "ia": "ia", "ya": "ia", "uô": "uô", "ua": "ua", "ươ": "ươ", "ưa": "ưa"}


def parse(word):
    """A written syllable as (onset, glide, nucleus, coda, tone), for example "nguyễn" -> ("ng", "w", "iê", "n", "nga")."""
    s = unicodedata.normalize("NFD", word.lower())
    tone = next((TONES[c] for c in s if c in TONES), "ngang")
    s = unicodedata.normalize("NFC", "".join(c for c in s if c not in TONES))
    s = re.sub(r"[^a-zăâđêôơư]", "", s)
    onset = next((o for o in ONSETS if s.startswith(o)), "")
    rest = s[len(onset) :]
    if onset == "gi" and (not rest or rest[0] not in "aăâeêioôơuưy"):  # "gì", "gìn"
        rest = "i" + rest
    glide = ""
    if onset == "qu":
        onset, glide = "k", "w"
    elif re.match(r"o[aăe]|u[âêơy]", rest):
        glide, rest = "w", rest[1:]
    coda = next((c for c in CODAS if rest.endswith(c) and len(rest) > len(c)), "")
    rest = rest[: len(rest) - len(coda)] if coda else rest
    if not coda and len(rest) > 1 and rest[-1] in "iyou" and rest not in DIPHTHONGS:
        coda, rest = {"i": "j", "y": "j", "o": "w", "u": "w"}[rest[-1]], ("ă" if rest in ("ay", "au") else rest[:-1])
    return onset, glide, DIPHTHONGS.get(rest, rest[:1] if rest not in ("oo",) else "o"), coda, tone


# ---------------------------------------------------------------- mouth shapes: expression weights at normal loudness
def _v(jaw, **k):
    return {"jawOpen": jaw, **k}


VOWELS = {
    "a": _v(0.36, mouthLowerDown=0.16, mouthUpperUp=0.10, mouthStretch=0.06),
    "ă": _v(0.32, mouthLowerDown=0.16, mouthUpperUp=0.10, mouthStretch=0.08),
    "â": _v(0.21, mouthLowerDown=0.12, mouthUpperUp=0.06),
    "e": _v(0.27, mouthLowerDown=0.20, mouthUpperUp=0.12, mouthStretch=0.22, mouthSmile=0.10),
    "ê": _v(0.16, mouthLowerDown=0.20, mouthUpperUp=0.10, mouthStretch=0.24, mouthSmile=0.14),
    "i": _v(0.09, mouthLowerDown=0.22, mouthUpperUp=0.10, mouthStretch=0.28, mouthSmile=0.18),
    "o": _v(0.30, mouthFunnel=0.38, mouthPucker=0.16),
    "ô": _v(0.20, mouthFunnel=0.34, mouthPucker=0.42),
    "ơ": _v(0.20, mouthLowerDown=0.12, mouthUpperUp=0.05),
    "u": _v(0.10, mouthFunnel=0.20, mouthPucker=0.70),
    "ư": _v(0.10, mouthLowerDown=0.18, mouthUpperUp=0.08, mouthStretch=0.16),
}
VOWELS["y"] = VOWELS["i"]
GLIDES = {"iê": "iê", "ia": "iơ", "uô": "uô", "ua": "uơ", "ươ": "ươ", "ưa": "ươ"}  # a diphthong slides from one vowel to the next
W = _v(0.10, mouthFunnel=0.22, mouthPucker=0.62)
J = _v(0.09, mouthLowerDown=0.16, mouthUpperUp=0.08, mouthStretch=0.20, mouthSmile=0.14)
# consonants: shape, how strongly it pulls on the jaw and on the lips (the rest is left to the vowel), tongue tip at the teeth, lips shut
_TIP = (_v(0.10, mouthLowerDown=0.12, mouthUpperUp=0.05), 0.8, 0.35, 1.0, 0.0)
_BACK = (_v(0.15), 0.35, 0.0, 0.0, 0.0)
_HISS = (_v(0.045, mouthLowerDown=0.26, mouthUpperUp=0.12, mouthStretch=0.16), 1.3, 0.8, 0.5, 0.0)
_PALATE = (_v(0.06, mouthLowerDown=0.22, mouthUpperUp=0.14, mouthFunnel=0.24), 1.1, 0.9, 0.4, 0.0)
_SHUT = (_v(0.05), 0.6, 0.15, 0.0, 1.0)
CONSONANTS = {
    **dict.fromkeys(("t", "th", "đ", "n", "l"), _TIP),
    **dict.fromkeys(("k", "c", "g", "gh", "ng", "ngh", "kh", "h"), _BACK),
    **dict.fromkeys(("s", "x", "d", "gi"), _HISS),
    **dict.fromkeys(("ch", "tr", "nh", "r"), _PALATE),
    **dict.fromkeys(("b", "m", "p"), _SHUT),
    **dict.fromkeys(("v", "ph"), (_v(0.07, mouthRollLower=0.45, mouthUpperUp=0.20), 0.9, 1.0, 0.0, 0.0)),
}
LIPS = ("mouthLowerDown", "mouthUpperUp", "mouthStretch", "mouthSmile", "mouthFunnel", "mouthPucker", "mouthRollLower")


def sounds(word, start, end, loud=1.0):
    """The mouth shapes of one syllable: (centre, half width, shape, pull on jaw, pull on lips, tongue, shut)."""
    onset, glide, nucleus, coda, tone = parse(word)
    d = max(end - start, 0.08)
    out = []
    a, b = start, end
    louder = lambda v: {k: x * (loud if k == "jawOpen" else 0.5 + 0.5 * loud) for k, x in v.items()}
    if onset:
        n = min(0.085, 0.32 * d)
        shape, jaw, lips, tip, shut = CONSONANTS[onset]
        c = a + {"m": 0.55, "v": 0.5, "ph": 0.5}.get(onset, 0.25) * n
        out.append((c, 0.5 * n + 0.012, shape, jaw, lips, tip, shut))
        a += n
    if glide:
        n = min(0.06, 0.2 * d)
        out.append((a + 0.4 * n, 0.5 * n + 0.01, louder(W), 0.8, 1.0, 0.0, 0.0))
        a += n
    if coda:
        n = min(0.12, 0.38 * d) if coda in "jw" else min(0.08, 0.30 * d)
        b -= n
    steps = [VOWELS[c] for c in GLIDES.get(nucleus, nucleus or "ơ")]
    for i, v in enumerate(steps):
        n = (b - a) / len(steps)
        out.append((a + (i + 0.5) * n, 0.5 * n, louder(v), 1.0, 1.0, 0.0, 0.0))
    if coda:
        c = b + 0.5 * (end - b)
        if coda == "j":
            out.append((c + 0.01, 0.4 * (end - b), louder(J), 0.9, 0.9, 0.0, 0.0))
        elif coda == "w":
            rounded = VOWELS["o"] if nucleus in "ae" else W
            out.append((c + 0.01, 0.4 * (end - b), louder(rounded), 0.9, 1.0, 0.0, 0.0))
        elif coda in ("ng", "c") and nucleus in ("o", "ô", "u"):  # "ông", "học": the lips close behind a rounded vowel
            out.append((c + 0.01, 0.4 * (end - b), {**W, "jawOpen": 0.07}, 0.9, 0.8, 0.0, 0.85))
        else:
            shape, jaw, lips, tip, shut = CONSONANTS[coda]
            out.append((c + 0.01, 0.4 * (end - b), shape, 0.8 * jaw, 0.6 * lips, tip, shut))
    return out


def loudness(path, rate=120):
    """Loudness curve of a recording (0 to about 1, `rate` values a second)."""
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", "24000", "-f", "f32le", "-"], capture_output=True, check=True
    ).stdout
    x = np.frombuffer(raw, np.float32)
    n = 24000 // rate
    x = x[: len(x) // n * n].reshape(-1, n)
    e = gauss(np.sqrt((x**2).mean(1)), 3.0)
    return e / max(np.quantile(e, 0.92), 1e-5)


def narration(path, line, root=None):
    """Words and sound file of one line of a studio narration file (see core/audio). root: the folder that the sound files are relative
    to, as in `npm run audio -- mix --root`; without it they are looked for beside the narration file and in its `assets` folder."""
    d = json.loads(Path(path).read_text(encoding="utf8"))
    q = next(x for x in d["lines"] if x["id"] == line)
    here = os.path.dirname(os.path.abspath(path))
    places = (
        [f"{root}/{q['file']}"] if root else [f"{here}/{q['file']}", f"{here}/assets/{q['file']}", f"{here}/{os.path.basename(q['file'])}"]
    )
    found = next((p for p in places if os.path.exists(p)), None)
    if found is None:
        raise FileNotFoundError(f"no recording of line {line!r}: looked for {', '.join(places)}")
    return q["words"], found


class Speech:
    """Words with their times, `at` seconds into the scene."""

    def __init__(self, words, audio=None, at=0.0, energy=1.0):
        """words: [{"text", "start", "end"}]; a missing end is the start of the next word. energy: how lively the mouth moves."""
        self.words, self.audio, self.at, self.energy = [], audio, at, energy
        for i, w in enumerate(words):
            text = w.get("text", w.get("word", ""))
            end = w.get("end") or (words[i + 1]["start"] if i + 1 < len(words) else w["start"] + 0.3)
            parts = [p for p in re.split(r"[\s\-]+", text) if re.search(r"\w", p)]
            for k, p in enumerate(parts):  # several syllables under one time share it
                d = (end - w["start"]) / len(parts)
                self.words.append((p, at + w["start"] + k * d, at + w["start"] + (k + 1) * d))
        self.level = loudness(audio) if audio else None
        self.start = self.words[0][1] if self.words else at
        self.end = self.words[-1][2] if self.words else at
        self.loud = [self._loud(a, b) for _, a, b in self.words]

    def _loud(self, a, b):
        if self.level is None:
            return 0.8
        q = self.level[int((a - self.at) * 120) : int((b - self.at) * 120) + 1]
        return float(q.max()) if len(q) else 0.6

    def curves(self, t):
        """Expression weights at the seconds t, plus "tongueUp" and "talk" (1 while speaking)."""
        n = len(t)
        num = {k: np.zeros(n) for k in ("jawOpen", *LIPS)}
        den = {k: np.full(n, 0.10) for k in num}
        tongue, shut, talk = np.zeros(n), np.zeros(n), np.zeros(n)
        ramp = 0.055  # seconds a shape needs to build up; neighbours overlap, which is how speech runs together
        for (word, a, b), level in zip(self.words, self.loud):
            gain = self.energy * float(np.clip(0.45 + 0.65 * level, 0.5, 1.2))
            talk = np.maximum(talk, smooth(a - 0.16, a - 0.02, t) * smooth(b + 0.20, b + 0.02, t))
            for c, half, shape, jaw, lips, tip, closed in sounds(word, a, b, gain):
                w = smooth(c - half - ramp, c - half + 0.3 * ramp, t) * smooth(c + half + ramp, c + half - 0.3 * ramp, t)
                for k in num:
                    s = (jaw if k == "jawOpen" else lips) * w
                    num[k] += s * shape.get(k, 0.0)
                    den[k] += s
                if tip:
                    tongue = np.maximum(tongue, tip * w)
                if closed:
                    q = max(half, 0.026)
                    shut = np.maximum(shut, closed * smooth(c - q - 0.045, c - q, t) * smooth(c + q + 0.045, c + q, t))
        out = {k: gauss(num[k] / den[k], 1.4) for k in num}
        jaw = out["jawOpen"] * (1 - 0.55 * shut)
        out["jawOpen"], out["mouthClose"] = jaw, jaw * shut
        for k in ("mouthLowerDown", "mouthUpperUp", "mouthStretch", "mouthRollLower"):
            out[k] = out[k] * (1 - shut)
        out["mouthPress"] = 0.22 * shut
        return {**out, "tongueUp": tongue * talk, "talk": talk}

    def accents(self, share=0.3):
        """Seconds and strengths of the syllables that stand out: a speaker nods, blinks or moves the hands there."""
        if not self.words:
            return []
        level = np.array(self.loud)
        mid = np.array([a + 0.4 * (b - a) for _, a, b in self.words])
        order = np.argsort(-level)
        chosen = []
        for i in order:
            if len(chosen) >= max(1, share * len(level)):
                break
            if all(abs(mid[i] - mid[j]) > 0.38 for j in chosen):
                chosen.append(i)
        return sorted((float(mid[i]), float(level[i] / level.max())) for i in chosen)

    def phrases(self, gap=0.16):
        """(first second, last second) of the stretches between pauses."""
        out = []
        for _, a, b in self.words:
            if out and a - out[-1][1] < gap:
                out[-1][1] = b
            else:
                out.append([a, b])
        return [tuple(p) for p in out]
