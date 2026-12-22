"""Finds when each word of a known script is spoken, with OpenAI Whisper running on this machine.

This is forced alignment: Whisper is told the words and only has to place them, so misheard words
cannot appear. The recording may be at most 30 seconds long: use one file per narration line.

    python3 -m venv .venv-asr && .venv-asr/bin/pip install openai-whisper
    .venv-asr/bin/python scripts/audio/align_whisper.py line.wav line.txt line.whisper.json --model small

`npm run audio -- align` reads the result. `line.txt` holds the words as they are spoken ("xê ô hai",
not "CO2").
"""
import argparse
import json

import whisper
from whisper.audio import HOP_LENGTH, N_FRAMES, SAMPLE_RATE
from whisper.timing import find_alignment, merge_punctuations
from whisper.tokenizer import get_tokenizer

p = argparse.ArgumentParser()
p.add_argument("audio")
p.add_argument("script")
p.add_argument("output")
p.add_argument("--model", default="small")
p.add_argument("--language", default="vi")
a = p.parse_args()

text = " ".join(open(a.script, encoding="utf8").read().split())
audio = whisper.load_audio(a.audio)
if len(audio) > 30 * SAMPLE_RATE:
    raise SystemExit(f"{a.audio} is {len(audio) / SAMPLE_RATE:.1f} s long; the limit is 30 s. Split it into lines.")
model = whisper.load_model(a.model)
tokenizer = get_tokenizer(model.is_multilingual, num_languages=model.num_languages, language=a.language, task="transcribe")
mel = whisper.log_mel_spectrogram(whisper.pad_or_trim(audio), n_mels=model.dims.n_mels).to(model.device)
alignment = find_alignment(model, tokenizer, tokenizer.encode(" " + text), mel, min(N_FRAMES, len(audio) // HOP_LENGTH))
merge_punctuations(alignment, "\"'“¿([{-", "\"'.。,，!！?？:：”)]}、")
words = [{"word": w.word.strip(), "start": round(float(w.start), 3), "end": round(float(w.end), 3), "probability": round(float(w.probability), 3)}
         for w in alignment if w.word.strip()]
with open(a.output, "w", encoding="utf8") as f:
    json.dump({"model": a.model, "text": text, "words": words}, f, ensure_ascii=False, indent=1)
print(f"{len(words)} words, mean probability {sum(w['probability'] for w in words) / max(1, len(words)):.2f}")
