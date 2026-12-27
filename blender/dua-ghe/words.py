"""Lip sync: when every word of a line is spoken. Seconds of the words in the recordings, as the voice maker gave them; timing.SAID says
which pieces of a recording make a line and where the line lies."""

import os
import re
from timing import SAID, SCREAM

RAW = {
    "Ngoại": "Ờ .16 .60|Ngoại .96 1.12|già 1.2 1.44|rồi 1.52 1.87|chạy 2.2 2.4|chậm 2.48 2.72|lắm 2.8 3.05|Chết 4.55 4.96|cha 5.08 5.27|Nồi 5.6 5.76|cơm 5.84 6.15"
    "|Dìa 7.2 7.33|nấu 7.36 7.52|cơm 7.6 7.94|Tụi 8.24 8.35|bây 8.37 8.48|cũng 8.52 8.64|dìa 8.72 8.88|hả 8.96 9.2|Bảy 10.32 10.65|Má 11.04 11.16|con 11.2 11.36"
    "|khỏe 11.4 11.6|hôn 11.68 11.95|Ờ 12.88 13.27|ngoại 13.52 13.76|cũng 13.84 14.0|thấy 14.04 14.16|chậm 14.24 14.53|Nhà 15.59 15.68|ngoại 15.76 15.92"
    "|đâu 16.0 16.16|có 16.24 16.32|ở 16.4 16.43|đây 16.45 16.75|Ủa 17.7 17.94|Chưa 18.48 18.64|cắm 18.68 18.8|điện 18.88 19.14|Chết 20.24 20.48|cha 20.6 20.73"
    "|Gạo 21.2 21.36|để 21.44 21.52|quên 21.6 21.76|ngoài 21.8 21.92|chợ 22.0 22.26",
    "Tâm": "Chậm .07 .16|thôi .24 .4|nghen .43 .56|ngoại .64 1.08|con 1.2 1.28|yếu 1.36 1.44|tim 1.6 2.02|Ngoại 2.84 3.04|ơi 3.12 3.44|chậm 3.52 3.68|lại 3.76 4.2"
    "|Ngoại 4.96 5.12|ơi 5.2 5.46|cua 5.6 5.84|kìa 5.92 6.41|Thơm 7.12 7.44|mùi 7.52 7.76|nắng 7.84 8.34|Á 9.28 9.52|á 9.68 9.84|á 10.0 10.16|á 10.32 10.64",
    "Bảy": "Ngoại .08 .32|đi .36 .44|đâu .48 .56|đây .64 .72|ngoại .8 1.19",
    "Chú Ba": "Ngoại .08 .24|mới .32 .4|đi .44 .56|chợ .64 .76|dìa .8 1.04|hả 1.08 1.36|Quần 2.96 3.2|tao 3.28 3.72",
}


def said(shot, who, start=0.0):
    """What `who` says in a shot, as realkit speech. start: second of the shot at which the scene begins."""
    from realkit.people.speech import Speech

    out = []
    for i, (name, dt, speaker, _, parts, gap) in enumerate(SAID):
        if name != shot or speaker != who:
            continue
        words, t = [], dt
        for a, b in parts:
            for w, p, q in (x.split() for x in RAW[who].split("|")):
                if a - 0.02 <= float(p) and float(q) <= b + 0.1:
                    words.append(dict(text=w, start=float(p) - a + t - dt, end=min(float(q), b) - a + t - dt))
            t += b - a + gap
        wav = f"{os.environ.get('RACE_VOICES', '')}/line{i:02d}.wav"
        out.append(Speech(words, wav if os.path.exists(wav) else None, at=dt - start))
    return out


if __name__ == "__main__":  # every word of the script must have been found
    for name, dt, who, text, parts, gap in SAID:
        if who in RAW:
            n = sum(a - 0.02 <= float(p) and float(q) <= b + 0.1 for a, b in parts for _, p, q in (x.split() for x in RAW[who].split("|")))
            print(name, who, "ok" if n == len(re.findall(r"\w+", text)) else f"{n} words found: {text}")
    print(SCREAM)
