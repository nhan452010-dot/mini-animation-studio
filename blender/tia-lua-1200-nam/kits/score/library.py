"""Recorded instruments. The recordings stay outside the repository (see README.md); this file only knows how they are named.

Every recording is measured once: its real pitch, the moment it speaks and its loudness. Names cannot be trusted for that, the libraries count
octaves differently and a played note is never exactly in tune. The measurements are kept in a small file next to the recordings.
"""
import json
import math
import os
import re
import subprocess
import warnings
import zlib
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile

SR = 48000
VERSION = 3  # of the measurement
ROOT = Path(os.environ.get("TIA_SAMPLES", Path.home() / "samples"))
SSO, VSCO, VCSL = "sso/Sonatina Symphonic Orchestra/Samples", "vsco", "vcsl"
STEP = dict(c=0, d=2, e=4, f=5, g=7, a=9, b=11)


def midi(name):
    """'F#5' to 78. C4 is middle C."""
    m = re.fullmatch(r"([A-Ga-g])([#b]?)(-?\d)", name)
    return 12 * (int(m[3]) + 1) + STEP[m[1].lower()] + {"#": 1, "b": -1, "": 0}[m[2]]


def hertz(m):
    return 440.0 * 2 ** ((np.asarray(m, float) - 69) / 12)


NOTE = r"(?P<note>[A-Ga-g]#?\d)"
LOUD = {"2": 3, "3": 5, "4": 7} | dict(ppp=0, pp=1, p=2, mp=3, soft=2, mf=4, f=6, hard=6, ff=7, fff=8, v1=2, v2=5, v3=7, v4=8, v5=8, v7=8)

# name: (folder, pattern of the file name, kind). Kinds: sus = held tone, short = struck or plucked with a pitch, bell = struck with inharmonic partials, hit = no pitch
SETS = {
    "vln1.sus": (f"{SSO}/1st Violins", rf"1st-violins-sus-{NOTE}", "sus"), "vln1.stc": (f"{SSO}/1st Violins", rf"1st-violins-stc-rr\d-{NOTE}", "short"),
    "vln1.trm": (f"{SSO}/1st Violins", rf"1st-violins-trm-{NOTE}", "sus"), "vln1.piz": (f"{SSO}/1st Violins", rf"1st-violins-piz-rr\d-{NOTE}", "short"),
    "vln1.hrm": (f"{SSO}/1st Violins", rf"1st-violins-hrm-{NOTE}", "sus"),
    "vln2.sus": (f"{SSO}/2nd Violins", rf"2nd-violins-sus-{NOTE}", "sus"), "vln2.stc": (f"{SSO}/2nd Violins", rf"2nd-violins-stc-rr\d-{NOTE}", "short"),
    "vln2.trm": (f"{SSO}/2nd Violins", rf"2nd-violins-trm-{NOTE}", "sus"), "vln2.piz": (f"{SSO}/2nd Violins", rf"2nd-violins-piz-rr\d-{NOTE}", "short"),
    "vla.sus": (f"{SSO}/Violas", rf"violas-sus-{NOTE}", "sus"), "vla.stc": (f"{SSO}/Violas", rf"violas-stc-rr\d-{NOTE}", "short"),
    "vla.trm": (f"{SSO}/Violas", rf"violas-trm-{NOTE}", "sus"), "vla.piz": (f"{SSO}/Violas", rf"violas-piz-rr\d-{NOTE}", "short"),
    "vc.sus": (f"{SSO}/Celli", rf"celli-sus-{NOTE}", "sus"), "vc.stc": (f"{SSO}/Celli", rf"celli-stc-rr\d-{NOTE}", "short"),
    "vc.trm": (f"{SSO}/Celli", rf"celli-trm-{NOTE}", "sus"), "vc.piz": (f"{SSO}/Celli", rf"celli-piz-rr\d-{NOTE}", "short"),
    "cb.sus": (f"{SSO}/Basses", rf"basses-sus-{NOTE}", "sus"), "cb.stc": (f"{SSO}/Basses", rf"basses-stc-rr\d-{NOTE}", "short"),
    "cb.trm": (f"{SSO}/Basses", rf"basses-trm-{NOTE}", "sus"), "cb.piz": (f"{SSO}/Basses", rf"basses-piz-rr\d-{NOTE}", "short"),
    "x.vln.sus": (f"{VSCO}/Strings/Violin Section/susVib", rf"VlnEns_susVib_{NOTE}_(?P<dyn>v\d)", "sus"),
    "x.vln.stc": (f"{VSCO}/Strings/Violin Section/Spic", rf"VlnEns_Spic_{NOTE}_(?P<dyn>v\d)_rr\d", "short"),
    "x.vla.sus": (f"{VSCO}/Strings/Viola Section/susvib", rf"ViolaEns_susvib_{NOTE}_(?P<dyn>v\d)_\d", "sus"),
    "x.vla.stc": (f"{VSCO}/Strings/Viola Section/spic", rf".*spic_{NOTE}_(?P<dyn>v\d)_.*", "short"),
    "x.vc.sus": (f"{VSCO}/Strings/Cello Section/susvib", rf"susvib_{NOTE}_(?P<dyn>v\d)_\d", "sus"),
    "x.vc.stc": (f"{VSCO}/Strings/Cello Section/spic", rf"spic_{NOTE}_(?P<dyn>v\d)_RR\d", "short"),
    "x.cb.sus": (f"{VSCO}/Strings/Solo Contrabass/SusVib", rf"BKCtbss_SusVib_{NOTE}_(?P<dyn>v\d)_rr\d", "sus"),
    "x.cb.stc": (f"{VSCO}/Strings/Solo Contrabass/Spic", rf".*{NOTE}_(?P<dyn>v\d)_.*", "short"),
    "solo.vc": (f"{SSO}/Cello", rf"cello-(?:sus-)?{NOTE}", "sus"), "solo.vln": (f"{SSO}/Violin 2", rf"violin_arco_vib_{NOTE}", "sus"),
    "horns.mp": (f"{SSO}/Horns", rf"horns-sus-mp-{NOTE}-PB-loop", "sus"), "horns.ff": (f"{SSO}/Horns", rf"horns-sus-ff-{NOTE}-PB-loop", "sus"),
    "horns.stc": (f"{SSO}/Horns", rf"horns-stc-rr\d-{NOTE}", "short"),
    "tpts.sus": (f"{SSO}/Trumpets", rf"trumpets-sus-{NOTE}", "sus"), "tpts.stc": (f"{SSO}/Trumpets", rf"trumpets-stc-rr\d-{NOTE}", "short"),
    "tbns.sus": (f"{SSO}/Trombones", rf"trombones-sus-{NOTE}", "sus"), "tbns.stc": (f"{SSO}/Trombones", rf"trombones-stc-rr\d-{NOTE}", "short"),
    "tuba.sus": (f"{SSO}/Tuba", rf"tuba-sus-{NOTE}", "sus"), "tuba.stc": (f"{SSO}/Tuba", rf"tuba-stc-rr\d-{NOTE}", "short"),
    "x.horn.sus": (f"{VSCO}/Brass/F Horn/sus", rf"MOHorn_sus_{NOTE}_(?P<dyn>v\d)_\d", "sus"),
    "x.tpt.sus": (f"{VSCO}/Brass/Trumpet/sus", rf"Sum_SHTrumpet_sus_{NOTE}_(?P<dyn>v\d)_rr\d", "sus"),
    "x.tbn.sus": (f"{VSCO}/Brass/Tenor Trombone/sus", rf"tenortbn_sus_{NOTE}_(?P<dyn>v\d)_\d", "sus"),
    "x.tuba.sus": (f"{VSCO}/Brass/Tuba/sus", rf"Tuba3_sus_{NOTE}_(?P<dyn>v\d)_rr\d_Mid", "sus"),
    "solo.tpt": (f"{SSO}/Trumpet", rf"trumpet-{NOTE}", "sus"),
    **{f"{v}.{a}": (f"epic-choir/samples/{v}", rf"{v}_{a}_(?P<dyn>p|mf|f)_(?P<note>[A-G]s?\d)", "sus") for v in "SATB" for a in ("ah", "oh", "oo")},
    "aflute": (f"{SSO}/Alto Flute", rf"alto_flute-{NOTE}", "sus"), "flute": (f"{VSCO}/Woodwinds/Flute/expvib", rf".*{NOTE}.*", "sus"),
    "recorder": (f"{VCSL}/Aerophones/Edge-blown Aerophones/Baroque Alto Recorder/SusVib", rf"AltRecorder_SusVib_{NOTE}_rr\d_Main", "sus"),
    "recorder.stc": (f"{VCSL}/Aerophones/Edge-blown Aerophones/Baroque Alto Recorder/Staccato", rf".*_{NOTE}_.*", "short"),
    "piccolo": (f"{SSO}/Piccolo", rf"piccolo-{NOTE}", "sus"),
    "organ": (f"{VCSL}/Aerophones/Edge-blown Aerophones/Renaissance Organ/Full", rf".*_{NOTE}.*", "sus"),
    "tranh": (f"{VCSL}/Chordophones/Zithers/Dan Tranh/Normal", rf"{NOTE}_(?P<dyn>m?f+)_\d", "short"),
    "tranh.vib": (f"{VCSL}/Chordophones/Zithers/Dan Tranh/Vibrato", rf"{NOTE}_vib_(?P<dyn>m?f+)_\d", "short"),
    "tranh.trm": (f"{VCSL}/Chordophones/Zithers/Dan Tranh/Tremolo", rf"{NOTE}_Trem_\d", "sus"),
    "harp": (f"{VCSL}/Chordophones/Composite Chordophones/Concert Harp", rf"KSHarp_{NOTE}_(?P<dyn>m?[fp]+)\d", "short"),
    "piano": (f"{VCSL}/Chordophones/Zithers/Grand Piano, Steinway B/Sus", rf"JHPiano_Sus_Close_{NOTE}_vl(?P<dyn>\d)_rr\d", "short"),
    "harpsi": (f"{VCSL}/Chordophones/Zithers/Harpsichord, Flemish/Sustains/Low", rf".*_{NOTE}_.*", "short"),
    "celesta": (f"{SSO}/Celeste", rf"celeste-{NOTE}-(?P<dyn>soft|hard)", "bell"),
    "glock": (f"{SSO}/Percussion", rf"glockenspiel-{NOTE}", "bell"), "tubular": (f"{VCSL}/Idiophones/Struck Idiophones/Tubular Bells 2", rf"TB_hit_{NOTE}_(?P<dyn>v\d)_\d", "bell"),
    "chimes": (f"{VCSL}/Idiophones/Struck Idiophones/Hand Chimes", rf"sus_{NOTE}_r\d+_main", "bell"),
    "vibes.bow": (f"{VCSL}/Idiophones/Struck Idiophones/Vibraphone/Bowed", rf"Vibes_bowed_{NOTE}_rr\d_Main", "sus"),
    "vibes": (f"{VCSL}/Idiophones/Struck Idiophones/Vibraphone/Soft Mallets", rf".*_{NOTE}_.*", "bell"),
    "glass": (f"{VCSL}/Idiophones/Friction Idiophones/Wine Glasses/Sustains/Slow", rf"glass\d_{NOTE}_Slow_\d_Main", "sus"),
    "marimba": (f"{VSCO}/Percussion/Marimba", rf".*_{NOTE}_.*", "bell"),
    "timp": (f"{SSO}/Percussion", rf"timpani-(?P<dyn>f|p)-[lr]h-{NOTE}", "bell"), "timp.roll": (f"{SSO}/Percussion", rf"timpani-roll-{NOTE}", "sus"),
}
# Struck metal and skins: where their strongest partial lies above the written note, and how far below it the note is that we hear (semitones). Read from their spectra.
BELLS = {"glock": (24, 0), "chimes": (12, 0), "vibes": (12, 0), "marimba": (12, 0), "celesta": (0, 0), "tubular": (12, -12), "timp": (12, 0), "timp.roll": (12, 0)}
DRUMS = f"{VCSL}/Membranophones/Struck Membranophones"
METAL = f"{VCSL}/Idiophones/Struck Idiophones"
V1 = f"{VSCO}/VSCO 1 Percussion"
HITS = {  # no pitch: a folder and a pattern with (?P<dyn>…)
    "gran": (f"{DRUMS}/Bass Drum 2", r"bassdrum_hit_(?P<dyn>[mpf]+)\d?"), "gran.roll": (f"{DRUMS}/Bass Drum 2", r"bassdrum_roll_(?P<dyn>[mpf]+)"),
    "gran.cresc": (f"{DRUMS}/Bass Drum 2", r"bassdrum_cresc_med"), "gran.new": (f"{DRUMS}/Bass Drum 1", r"BDrumNew_hit_(?P<dyn>v\d)_rr\d_Sum"),
    "giant": (f"{V1}/drums/other/ethnic/giant/mallet", r"EthnicLargeMallet_hit_(?P<dyn>[mpf]+)_\d"),
    "giant.stick": (f"{V1}/drums/other/ethnic/giant/sticks", r"EthnicLargeSticks_hit_(?P<dyn>[mpf]+)_\d"), "giant.rim": (f"{V1}/drums/other/ethnic/giant", r"EthnicLargeStick_rimshot_\d"),
    "tom.hi": (f"{DRUMS}/Tom 1/Mallet", r"TomH_HitM_(?P<dyn>v\d)_rr\d_Mid"), "tom.lo": (f"{DRUMS}/Tom 2/Mallet", r".*_HitM_(?P<dyn>v\d)_rr\d_Mid"),
    "tom.hi.stk": (f"{DRUMS}/Tom 1/Stick", r".*_Hit\w*_(?P<dyn>v\d)_rr\d_Mid"), "tom.lo.stk": (f"{DRUMS}/Tom 2/Stick", r".*_Hit\w*_(?P<dyn>v\d)_rr\d_Mid"),
    "frame": (f"{DRUMS}/Frame Drum", r"HDrumL_Hit_(?P<dyn>v\d)_rr\d_Sum"), "frame.sm": (f"{DRUMS}/Frame Drum", r"HDrumS_Hit_(?P<dyn>v\d)_rr\d_Sum"),
    "snare": (f"{SSO}/Percussion", r"snare-[lr]h-(?P<dyn>[mpf]+)"), "snare.roll": (f"{SSO}/Percussion", r"snare-roll"),
    "piatti": (f"{METAL}/Clash Cymbals 1", r".*"), "piatti.b": (f"{SSO}/Percussion", r"piatti"),
    "cym.roll": (f"{V1}/varMetal/Cymbals/susp", r"susp_hit_softmall_roll2_cresc"), "cym.long": (f"{V1}/varMetal/Cymbals/susp", r"susp_hit_softmall_roll4_fff_long"),
    "cym.soft": (f"{V1}/varMetal/Cymbals/susp", r"susp_hit_softmall_(?P<dyn>[mpf]+)"), "cym.scrape": (f"{V1}/varMetal/Cymbals/susp", r"susp_FX_scrape_\d"),
    "tam": (f"{V1}/varMetal/Gong", r"gong_hit_(?P<dyn>[mpf]+)"), "tam.scrape": (f"{V1}/varMetal/Gong", r"gong_scrape_\d"), "tam.roll": (f"{V1}/varMetal/Gong", r"gong_roll_long_(?P<dyn>f+)"),
    "gong": (f"{METAL}/Gong 1", r"gong_(?P<dyn>[mpf]+)"), "anvil": (f"{METAL}/Anvil", r".*"), "belltree": (f"{SSO}/Percussion", r"bell_tree"),
    "marktree": (f"{SSO}/Percussion", r"bar_chimes-[abc]"), "nepal": (f"{METAL}/Hand Bells, Nepalese", r".*"), "block.hi": (f"{SSO}/Percussion", r"wood_block-hi"),
    "block.lo": (f"{SSO}/Percussion", r"wood_block-lo"), "fingercym": (f"{SSO}/Percussion", r"finger_cymbal-hi"), "tambourine": (f"{SSO}/Percussion", r"tambourine-hit-(?P<dyn>m?f)"),
    "gliss.up": (f"{VCSL}/Chordophones/Zithers/Dan Tranh/Gliss", r"Gliss_Up_(?:Med|Slw|Swl)_(?P<dyn>m?f+)_\d"), "gliss.down": (f"{VCSL}/Chordophones/Zithers/Dan Tranh/Gliss", r"Gliss_Dwn_(?:Med|Slw|Swl)_(?P<dyn>m?f+)_\d"),
}
SETS |= {k: (*v, "hit") for k, v in HITS.items()}


@lru_cache(maxsize=900)
def sound(path):
    """Stereo float32 at 48 kHz."""
    if path.endswith(".flac"):  # ffmpeg comes with setup.sh, a FLAC reader for Python does not
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ar", str(SR), "-ac", "2", "-f", "f32le", "-"], capture_output=True, check=True).stdout
        return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", wavfile.WavFileWarning)  # loop points and the makers' notes, which we do not need
        sr, x = wavfile.read(path)
    x = x.reshape(len(x), -1).astype(np.float32) / (1.0 if x.dtype.kind == "f" else -float(np.iinfo(x.dtype).min))
    if sr != SR:
        g = math.gcd(sr, SR)
        x = signal.resample_poly(x, SR // g, sr // g, axis=0, window=("kaiser", 9.0))
    return np.ascontiguousarray((x if x.shape[1] > 1 else np.repeat(x, 2, 1))[:, :2], dtype=np.float32)


def _level(x, win=0.01):
    """Short-time level of a stereo sound, one value each 2.5 ms."""
    hop, n = 120, int(win * SR)
    power = np.concatenate([[0], np.cumsum((x ** 2).mean(1, dtype=float))])
    at = np.arange(0, max(1, len(x) - n), hop)
    return np.sqrt((power[np.minimum(at + n, len(x))] - power[at]) / n + 1e-20)


def _pitch(x, guesses, bell, reach=90):
    """Best pitch within `reach` cents of one of the guesses: tones at its multiples, little half way between."""
    n = 1 << 17
    seg = x[: min(len(x), int(1.6 * SR))].mean(1)
    spectrum = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), n)) ** 0.4
    width = n / SR
    best = []
    for g in guesses:
        f = hertz(g + np.arange(-reach, reach + 1, 2) / 100)
        k = np.arange(1, 2 if bell else 9)[:, None]
        k = k[(k[:, 0] * f.max()) < 15000]
        tone = np.interp(k * f * width, np.arange(len(spectrum)), spectrum)
        between = np.interp((k - 0.5) * f * width, np.arange(len(spectrum)), spectrum)
        score = (tone - (0.0 if bell else 1.0) * between).mean(0)
        i = int(np.argmax(score))
        best.append((float(score[i]), g + (2 * i - reach) / 100))
    return best


def _measure(job):
    path, name, kind, key = job
    x = sound(path)
    level = _level(x)
    top = level[: int(1.5 * SR / 120)].max() if kind != "hit" else level.max()
    if kind == "sus":  # the tone counts from half of the level it settles at
        body = level[int(0.25 * SR / 120): int(1.6 * SR / 120)]
        steady = float(np.median(body)) if len(body) else float(top)
        on = int(np.argmax(level > 0.5 * steady))
    else:
        steady = float(top)
        on = int(np.argmax(level > 0.3 * top))
    quiet = np.nonzero(level > 0.02 * top)[0]
    end = int(quiet[-1]) * 120 / SR if len(quiet) else len(x) / SR
    out = dict(path=path, on=on * 120 / SR, level=steady, end=min(end, len(x) / SR), guess=[])
    if kind != "hit":
        nominal = midi(name.replace("s", "#"))
        part = x[int(on * 120 + 0.03 * SR):]
        if key in BELLS:
            ring, strike = BELLS[key]
            out["guess"] = [(1.0, _pitch(part, [nominal + ring], True, 140)[0][1] + strike)]
        else:
            out["guess"] = _pitch(part, [nominal + o for o in (-24, -12, 0, 12, 24)], False, 140 if kind == "short" else 90)
        out["nominal"] = nominal
    return out


def _index(key):
    folder, pattern, kind = SETS[key]
    jobs, extra = [], []
    for p in sorted((ROOT / folder).iterdir()):
        m = re.fullmatch(pattern, p.stem) if p.suffix in (".wav", ".flac") else None
        if m:
            g = m.groupdict()
            jobs.append((str(p), g.get("note"), kind, key))
            extra.append(LOUD.get((g.get("dyn") or "mf").lower(), 4))
    if not jobs:
        raise FileNotFoundError(f"{key}: no recording fits {pattern} in {ROOT / folder}")
    found = [_measure(j) | {"loud": e} for j, e in zip(jobs, extra)]
    if kind != "hit":  # one octave offset for the whole folder: the one that most recordings vote for
        votes = np.sum([[s for s, _ in r["guess"]] for r in found], 0)
        o = int(np.argmax(votes))
        for r in found:
            r["midi"] = r["guess"][o][1]
            r["octave"] = round((r["midi"] - r["nominal"]) / 12)
            r["cents"] = 100 * (r["midi"] - r["nominal"]) - 1200 * r["octave"]
            del r["guess"]
    if key == "tranh.vib":  # the finger bends these notes, so their pitch is that of the same string plucked plainly
        plain = {r["nominal"]: r["midi"] for r in index("tranh")}
        for r in found:
            r["midi"] = plain[r["nominal"]]
    if folder.startswith("epic-choir"):  # ten voices with vibrato blur every measurement; the makers have tuned them already
        for r in found:
            r["midi"] = float(r["nominal"])
    return found


@lru_cache(maxsize=None)
def index(key):
    store = ROOT / ".index" / f"{key}-{zlib.crc32(repr((SETS[key], BELLS.get(key), VERSION)).encode()):08x}.json"
    if store.exists():
        return json.loads(store.read_text())
    found = _index(key)
    store.parent.mkdir(exist_ok=True)
    store.write_text(json.dumps(found))
    return found


def _try(key):
    try:
        return key, index(key), None
    except Exception as e:  # noqa: BLE001
        return key, None, repr(e)


def measure_all():
    with ProcessPoolExecutor(4) as pool:
        return list(pool.map(_try, SETS))
