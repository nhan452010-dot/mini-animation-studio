# Sound

Half of the suspense is sound, and most of that is silence. The sound follows the clock of `film.json`; the picture never waits for it.
Everything is synthesised by code (`kits/sound`, on top of `styles/realistic/blender/realkit/synth.py`): no samples, no copied melodies.

## The heartbeat

120 beats a minute for the music, 60 for the heart. Every cut lies on a multiple of 0.5 s. The heart is there in S01, S13, S15 (stops), S16 (two single beats), S23 (the sky beats with it) and S28.

## Written silences

| Seconds | Shot | Kind |
|---|---|---|
| 10.75 to 11.0 | S01 | everything stops before the ember lands |
| 25.32 to 25.75 | S07 | dead: not even room |
| 44.78 to 45.0 | S11 | black and dead |
| 59.0 to 59.5 | S15 | digital zero. The longest half second of the film |
| 64.5 to 67.0 | S17 | room tone, one dog far away, air that rises and breaks off just before the bang |
| 82.5 to 86.7 | S22 | water only |
| 103.0 to 107.5 | S26 | space: only the voice |

## Music: one theme

- **Seed**: a lullaby of five notes. First heard in S14 on a thin wooden instrument, for the lantern of the child; the same five notes slower for the other lantern.
- S07 has its first chord, S08 to S10 its bass, repeated until it tires. S12 is the drop: the full chord made of the three hits of S11.
- S17 after 67.0: seven rising glass notes, one for each colour we fly through. S18: the theme wide, strings and low brass, under the falling gold. S19 to S21: drive, drums, no melody, faster than comfortable. Cut off at 82.5 in mid roll.
- S23: the theme in major, played by glass. S25: bells, each a third higher. S26: everything, once. S27, S28: the lullaby alone, last note = first heartbeat.

## Shot by shot

The part "Sound" in each `shots/sNN/SHOT.md` is the brief. The hardest hits, in order of loudness: 67.0 (BOOM) > 12.5 (house) > 59.5 (THUMP) > 45.0 (drop) > 43.0 / 43.75 / 44.5 > 8 to 12 bursts of S21.
Everything far away comes late and dull: 343 metres a second. The BOOM at 67.0 is exactly right for people 857 metres from the burst (2.5 s): in S17 we hear with the ears of the crowd on the bank, while the camera breaks into the fire at the same moment.

## Mix

- Stems: voice, music, beat, hits, texture. 48 kHz, 24 bit, stereo.
- Whole film −14 LUFS integrated, true peak at most −1 dBTP. Voice about 9 to 12 dB over music and texture while somebody speaks. Music lower than one would like: the owner asked for that in an earlier film.
- The low end of THUMP and BOOM must also work on a phone: give both a second layer at 120 to 250 Hz and a short click.
- Loop: the last 20 ms and the first 20 ms are one continuous signal.

## Voice

28 lines, one male voice, close, calm, never "announcer". About 3.4 syllables a second with uneven natural pauses. Times in `film.json` are the frame; a recording may be 5 % longer or shorter, then the pauses take it up, not the cuts.
The recording is made by the owner's own account and is not part of this repository.
