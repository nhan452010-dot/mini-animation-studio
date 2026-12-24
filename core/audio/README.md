# core/audio: narration, music, effects and sync

Style-independent audio for the Core Engine (Layer A): word timings from real recordings, one mix described
in JSON, a mastered sound track, and motion driven by speech and beats. What a style *sounds* like belongs
to its Style Pack; the values here are neutral starting points.

**Status:** validated on synthetic sound: unit tests, `npm run audio:verify` (also in CI,
[report](../../docs/evidence/audio/verify-report.md)) and an inspected demo video (`Core-Audio-Mix`). Not yet
tried with a natural Vietnamese voice or real music, and not used in a delivered video.

## From recording to video

```sh
# 1. Word timings of each narration line (choose one source, best first)
npm run audio -- align line-01.mp3 --id line-01 --script line-01.txt --characters line-01.elevenlabs.json --out line-01.json
npm run audio -- align line-01.mp3 --id line-01 --script line-01.txt --transcript line-01.whisper.json --out line-01.json
npm run audio -- align line-01.mp3 --id line-01 --script line-01.txt --out line-01.json      # pauses only

# 2. Loudness and length of every file, written into the configuration
npm run audio -- measure audio.json narration.json --root assets

# 3. Beats and band levels, for motion that follows the music
npm run audio -- analyze assets/music/theme.mp3 --out theme.json

# 4. One mastered file, then the video with it
npm run audio -- mix audio.json --narration narration.json --root assets --seconds 30 --out out/mix.wav
npm run render -- <CompositionId> --quality production --audio out/mix.wav
npm run audio -- mux out/video.mp4 out/new-mix.wav --out out/video-2.mp4   # new sound, same picture

# 5. Check it
npm run qa -- out/video.mp4 --require-audio --lufs=-14
```

`--root` is the folder that file paths in the JSON files are relative to. In code, `mixdown()`
(`node/mixdown.ts`) and the `audio` field of a render job do steps 4.

### Where word timings come from

| `timing` | Source | Error of word starts on the test voice |
|---|---|---|
| `tts-alignment` | Character times returned by the speech service (ElevenLabs "with timestamps") | Not measured: no access yet |
| `recognition` | Whisper, running locally: `scripts/audio/align_whisper.py` is told the script and only places the words | mean 26 ms, worst 67 ms |
| `silence-alignment` | The script fitted to the pauses of the recording | mean 130 ms, worst 436 ms |
| `estimated` | `estimateWordTimings` of core/typography, no recording needed | mean 126 ms, worst 379 ms when told the length |

Pauses alone are no better than an estimate that knows the length of the recording, so use them for drafts
only and Whisper for delivery. The displayed text always comes from the script, never from the recognizer:
"\ce{CO2}" stays a formula although the voice says "xê ô hai".

Setting up Whisper takes about 2 GB; the instructions are at the top of `scripts/audio/align_whisper.py`.

## In a composition

```tsx
import { AudioMix, beatPulse, beatsInVideo, isPlaced, narrationWords } from "../core/audio";

<AudioMix mix={mix} narration={narration} identity={sound} resolveUrl={(p) => staticFile(p)} />

const cues = buildCues(narrationWords(narration), SUBTITLE_RULES.vertical);      // subtitles from the real voice
const beats = beatsInVideo(musicTrack, analysis, durationInFrames / fps);        // includes start, trim and loops
const scale = 1 + 0.1 * beatPulse(beats, frame / fps);
```

`<AudioMix>` is for listening in the Studio. **Deliver with the mixdown** ([ADR-018](../../docs/ARCHITECTURE_DECISIONS.md)):
with `--audio`, the render mutes the composition and uses the mixed file. A composition that shows only a part of a
video passes the length of the whole one as `durationInFrames`.

## Configuration

`narration.json` and `audio.json` follow `NarrationSchema` and `AudioMixSchema` in [`schema.ts`](schema.ts).
Times are seconds, gains dB, loudness LUFS.

```json
{
  "version": 1,
  "tracks": [
    { "id": "theme", "kind": "music", "file": "music/theme.mp3", "loop": { "crossfade": 0.5 },
      "fadeIn": { "seconds": 1 }, "fadeOut": { "seconds": 2 },
      "source": { "duration": 62.4, "lufs": -11.2, "truePeakDb": -0.3 } },
    { "id": "whoosh", "kind": "sfx", "file": "sfx/whoosh.wav", "start": 4.2, "gain": -3 }
  ],
  "ducking": { "amount": 8 }
}
```

- **Levels.** Each file is brought from its measured loudness to the level of its kind, so replacing a loud
  recording with a quiet one does not change the mix. `gain` and `automation` come on top.
- **Ducking** uses the known word times, not a compressor: music is already down when a word starts, and it
  stays down in pauses too short to come back up and down again.
- **Master.** The mix is brought to −14 LUFS; a look-ahead limiter keeps the true peak under −1 dBTP. Both are
  studio defaults. Check the platform's current requirement and override `master` where it differs.
- **Loops** repeat from exact times, so rounding to frames never adds up.
- **A line without `file`** is silent but still ducks the music: timing works before anything is recorded.

## Sound identity of a Style Pack

A pack supplies a `SoundIdentity` (`SoundIdentitySchema`): levels per kind, what ducks and how, delivery
loudness, and named `cues` such as `{ "transition": "sfx/whoosh.wav" }`. It lives in the field `sound` of the pack's
`style.json` ([STYLE_PACK_SPEC.md](../../docs/STYLE_PACK_SPEC.md#sound-identity)), and every video in that style starts
from it; a project's `audio.json` overrides it. A pack without one gets `NEUTRAL_SOUND`. No identity has been defined
for CELESTIAL: that is an artistic decision for the owner.

## Modules

| Module | What it provides |
|---|---|
| `schema` | Configuration schemas, `NEUTRAL_SOUND` |
| `plan`, `gain` | Configuration to clips with gain curves; ducking, fades, loops, automation, problems found |
| `timing` | Word timings from TTS characters, transcripts or pauses, matched to the script |
| `analysis` | Speech and silence detection, tempo and beats, band levels |
| `sync` | Beat position, pulses, snapping to beats, band level at a time |
| `limiter`, `pcm` | True-peak measurement and limiting |
| `node/` | Decoding, loudness measurement, mixdown, muxing |

Everything outside `node/` runs in the browser and is a pure function of time.

## Recordings and rights

- `narration.json` has a `voice.usage` field. Fill it in: it says whether a recording may be published.
- ElevenLabs' free plan does not include a commercial licence and asks for attribution
  (help pages read 2026-12-22). Check the current terms before publishing.
- This repository is public. Do not commit generated voices or licensed music without the right to redistribute them.

The test recordings in `demo/fixtures` were made for this project: speech by `scripts/audio/espeak_words.py`
(eSpeak NG, which also reports the true word times), music and tick by `scripts/audio/make-fixtures.ts`.
`timing-reference.json` holds the true word starts and the Whisper `small` result for the same files.

## Known limitations

- The test voice is robotic and evenly paced. Expect other errors with a natural voice; measure again when one exists.
- Beats were tested on synthetic music at 72 to 140 BPM (all beats within 12 ms). 174 BPM is read as 87.
  Free tempo and tempo changes are not handled: below a `confidence` of about 0.4, do not drive motion with it.
- Whisper alignment takes at most 30 seconds per file: use one file per line.
- Mono and stereo only. No noise reduction, equalizer or reverb: clean recordings before they come in.
- Levels were set by measurement, not judged by ear.
