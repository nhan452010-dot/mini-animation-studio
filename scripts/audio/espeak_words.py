"""Speaks text with eSpeak NG and writes the audio plus the exact time of every word.

The synthesizer reports when it starts each word, so its recordings measure how accurate a timing
method is. The voice is robotic: use it for tests, never in a video.

    apt-get install espeak-ng
    python3 scripts/audio/espeak_words.py "Xin chào các bạn." out/line.wav out/line.words.json
"""
import ctypes
import json
import sys
import wave

WORD, END = 1, 5


class Event(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("unique_identifier", ctypes.c_uint), ("text_position", ctypes.c_int),
                ("length", ctypes.c_int), ("audio_position", ctypes.c_int), ("sample", ctypes.c_int),
                ("user_data", ctypes.c_void_p), ("id", ctypes.c_char * 8)]


def speak(text, voice="vi", speed=150):
    lib = ctypes.CDLL("libespeak-ng.so.1")
    rate = lib.espeak_Initialize(2, 0, None, 0)  # AUDIO_OUTPUT_SYNCHRONOUS
    if rate <= 0:
        raise RuntimeError("eSpeak NG did not start")
    samples, words = bytearray(), []

    @ctypes.CFUNCTYPE(ctypes.c_int, ctypes.POINTER(ctypes.c_short), ctypes.c_int, ctypes.POINTER(Event))
    def callback(wav, count, events):
        i = 0
        while events[i].type != 0:
            if events[i].type == WORD:
                words.append((events[i].text_position - 1, events[i].length, events[i].audio_position / 1000))
            i += 1
        if wav and count:
            samples.extend(ctypes.string_at(wav, count * 2))
        return 0

    lib.espeak_SetSynthCallback(callback)
    if lib.espeak_SetVoiceByName(voice.encode()) != 0:
        raise RuntimeError(f"No eSpeak voice {voice}")
    lib.espeak_SetParameter(1, speed, 0)
    data = text.encode()
    lib.espeak_Synth(data, len(data) + 1, 0, 1, 0, 1, None, None)
    lib.espeak_Synchronize()
    return rate, bytes(samples), [{"text": text[p:p + n], "start": t} for p, n, t in words]


if __name__ == "__main__":
    text, wav_path, json_path = sys.argv[1:4]
    rate, pcm, words = speak(text, *(sys.argv[4:5]))
    with wave.open(wav_path, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(pcm)
    with open(json_path, "w", encoding="utf8") as f:
        json.dump({"text": text, "words": words}, f, ensure_ascii=False, indent=1)
