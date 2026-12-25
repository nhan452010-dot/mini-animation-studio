"""Mouth shapes of the singing, from the words that Whisper heard in the source sound (words with seconds, not kept here) and its loudness.

    python lips.py words.json sound.wav      # writes mouth.npz: expression weights at 120 steps a second for the dancer (0) and the partner (1)

The mouths follow the syllables as in ordinary speech (realkit.people.speech), opened wider, because singers hold their vowels."""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "../../styles/realistic/blender")]
import numpy as np
from moves import SECONDS
from realkit.people import motion
from realkit.people.speech import Speech

HEARD = {"im": "in", "tháng": "tháp", "ngàn": "ngân", "quý": "quỳ", "trần": "chân"}  # what the picture and the sense say instead
TURN = 13.0  # second at which the partner takes over
LATE = 18.62  # the partner starts again


def main(words, sound):
    words = [{"text": HEARD.get(w["word"], w["word"]), "start": w["start"], "end": w["end"]} for w in json.load(open(words, encoding="utf8"))]
    for a, b in zip(words, words[1:]):  # a held vowel goes on until the next syllable, unless there is a rest
        a["end"] = min(b["start"], a["end"] + 0.12)
    t = motion.clock(SECONDS)
    out = {}
    for who, own in enumerate(([w for w in words if w["start"] < TURN], [w for w in words if w["start"] >= TURN])):
        for w in own:
            if w["start"] > 17 and w["end"] > LATE:
                w["start"] = max(w["start"], LATE)
        s = Speech(own, sound, energy=1.45)
        for k, v in s.curves(t).items():
            out[f"{k}{who}"] = v.astype(np.float16)
        out[f"accents{who}"] = np.array(s.accents(0.25))
    np.savez_compressed(f"{HERE}/mouth.npz", **out)


if __name__ == "__main__":
    main(*sys.argv[1:])
