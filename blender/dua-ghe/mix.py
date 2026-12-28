"""The whole sound: python mix.py FOLDER_WITH_RECORDINGS OUT_FOLDER -> music.wav, engine.wav, hits.wav, voices.wav, mix.wav"""

import sys
import numpy as np
import soundfile as sf
from metal import music
from sound import R, T, band, brake, engine, hits, stillness
from timing import START, at
from voices import voices

folder, out = sys.argv[1:3]
M, E, H = music(), engine(), hits()
V, S = voices(folder)
E = E / np.abs(E).max()
H = H / np.abs(H).max()
s = START
# the music as a whole: quiet on the calm river, small while the cord is pulled
k = [(0, 0.72), (s["2"] - 0.01, 0.72), (s["2"], 0.60), (s["3a"], 0.62), (s["3c"], 0.6), (at("3c", 1.5), 0.6), (at("3c", 1.6), 0.74), (s["4"], 0.5), (s["5"], 0.62), (s["6"], 0.74), (s["12"], 0.6)]
music_level = np.interp(T, *zip(*k))
duck = 1 - 0.68 * S  # the band steps back while somebody speaks, most of all where the voice lives
speech = band(M.T, 700, 4200).T
y = (M - 0.45 * speech * S[:, None]) * (music_level * duck)[:, None]
y += 0.50 * E * (1 - 0.62 * S)[:, None] + 0.60 * H * (1 - 0.35 * S)[:, None]
under = np.interp(T, [at("9", 1.75), at("9", 1.85), at("9", 3.05), at("9", 3.2)], [0, 1, 1, 0])  # a face full of shorts hears little else
y *= (1 - 0.5 * under)[:, None]
still = stillness(y, s["8"])
y = brake(y, s["8"]) + 0.75 * still * (1 - 0.35 * S)[:, None]
y += 0.98 * V[:, None] * np.array([[1.0, 1.0]])
y = np.tanh(1.05 * y)
y *= 0.89 / np.abs(y).max()
for name, a in (("music", M), ("engine", 0.9 * E), ("hits", 0.9 * H), ("voices", V), ("still", still), ("mix", y)):
    sf.write(f"{out}/{name}.wav", np.asarray(a, np.float32), R, subtype="PCM_16")
w = np.broadcast_to(V[:, None], y.shape)
speaking = S > 0.9
ratio = 20 * np.log10(np.sqrt((V[speaking] ** 2).mean()) / np.sqrt(((y[speaking] - 0.95 * w[speaking]) ** 2).mean()))
print("voices over the rest, dB:", round(float(ratio), 1))
