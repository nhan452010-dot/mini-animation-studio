"""Render the soundtrack: python audio/mix.py [--out mix.wav]. Writes a 48 kHz / 24-bit stereo master and five stems that sum to it."""
import argparse
import json
import os
import time
from pathlib import Path

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"): os.environ[_v] = "2"
import numpy as np
from synth import SR, db, hp, limiter_gain, loudness, peak4, write_wav24
import scenes

TARGET, CEILING = -15.0, -1.25
# ride of the whole mix over the story: (cue, offset s, dB)
RIDE = [("ambience_field", 0, 2.0), ("wind_turns", -.3, 2.0), ("wind_turns", 1.0, 0.0), ("final_fire", -.1, 0.0), ("final_fire", 0, 2.0), ("cut_to_black", 0, 2.0)]


def master(stems):
    """Sub filter, automation, loudness normalisation and true-peak limiting; the same gain curve goes to every stem."""
    n = scenes.N; t = np.arange(n) / SR
    pts = [(scenes.T[c] + o, v) for c, o, v in RIDE]; ride = db(np.interp(t, *zip(*pts)))
    end = np.ones(n); k = int(.004 * SR); end[-k:] = .5 + .5 * np.cos(np.pi * np.arange(k) / k); end[-1] = 0
    stems = {s: hp(x, 31, 6) * ride * end for s, x in stems.items()}
    mix = sum(stems.values()); gain = db(TARGET - loudness(mix))
    for _ in range(5):
        g = limiter_gain(mix * gain, CEILING); err = TARGET - loudness(mix * gain * g)
        if abs(err) < .15: break
        gain *= db(err)
    g = g * gain
    return mix * g, {s: x * g for s, x in stems.items()}


def main():
    """Command line entry."""
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default="/home/user/work/dragon/audio/mix.wav")
    out = Path(ap.parse_args().out); out.parent.mkdir(parents=True, exist_ok=True); t0 = time.time()
    raw, onsets = scenes.build(); mix, stems = master(raw)
    write_wav24(out, mix)
    for s, x in stems.items(): write_wav24(out.with_name(f"{out.stem}_{s}.wav"), x)
    tp = 20 * np.log10(peak4(mix).max()); corr = float(np.corrcoef(mix)[0, 1])
    info = dict(duration_s=mix.shape[1] / SR, lufs=round(loudness(mix), 2), true_peak_dbtp=round(float(tp), 2), correlation=round(corr, 3), dc=[float(v) for v in mix.mean(1)], onsets={k: [round(float(v), 3) for v in a] for k, a in onsets.items()})
    out.with_suffix(".json").write_text(json.dumps(info, indent=1))
    print(f"{out}  {info['duration_s']:.2f} s  {info['lufs']} LUFS  {info['true_peak_dbtp']} dBTP  corr {info['correlation']}  ({time.time() - t0:.0f} s)")


if __name__ == "__main__":
    main()
