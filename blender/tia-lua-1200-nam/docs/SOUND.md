# Sound

Half of the suspense is sound, and most of that is silence. The sound follows the clock of `film.json`; the picture never waits for it.
The film has no narrator. Owner, 2 January 2027: "phim này mình dự định không lời luôn. Nên bạn chú ý nhạc phim phải hoành tráng và kỹ lưỡng nhé". So the music tells the story.

- Fireworks, ambience and heart are synthesised by code (`kits/sound`, on top of `styles/realistic/blender/realkit/synth.py`).
- The music is written by code and played by recorded instruments with free licences (`kits/score`; read its README, two libraries ask for credit). The recordings stay outside this repository.
  Without them `kits/sound` puts a synthesised sketch in the place of the music. No copied melodies.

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
| 82.5 to 86.7 | S22 | water, and the sigh of two notes on one cello, hardly there |
| 102.3 to 103.7 | S26 | space. Then one cello, one note for each colour, until the light at 107.5 |

## Music: five notes

F E A C D: a sigh, a reach up, a fall, a step home. D minor until 82.5, D major from 87.2; the road between is silence.

| Shots | What happens to the five notes |
|---|---|
| S01 | only the sigh, F E, on an alto flute over a low D |
| S03, S04 | all five for the first time, dark, in the horns over the burning house; then five strokes of the brush on the đàn tranh |
| S05, S06 | lane and palace: recorder, plucked strings, wood; always three, three and two |
| S07, S08 | F E A for the Empress; Rome is a dance in three, each wave of rockets a step higher |
| S09, S10 | a small overture with trumpets that catches fire; then one bar that returns while the instruments grow old |
| S11, S12 | three blows D A F; they turn out to belong to B flat, and the five notes turn upwards: colour |
| S13 | hush, a flute and plucked strings in a Japanese scale, men's voices when the size of the shell is seen |
| S14 | a music box for the lantern of the child. For the other lantern the cello plays four notes. The fifth is missing |
| S17, S18 | the great statement: everybody, over 800 metres of fire |
| S19 to S21 | the machine, the dive, and the đàn tranh for Chim Lạc; the finale outruns the beat and is cut off |
| S23 to S25 | glass, bells and voices in D major, no drum; then once round the world, each chord a third higher |
| S26 | one cello, a note for each colour. The missing fifth note is the light at 107.5 |
| S27, S28 | whole and at home, on the đàn tranh. The last bar rings into the first heartbeat |

## Shot by shot

The part "Sound" in each `shots/sNN/SHOT.md` is the brief. The hardest hits, in order of loudness: 67.0 (BOOM) > 12.5 (house) > 59.5 (THUMP) > 45.0 (drop) > 43.0 / 43.75 / 44.5 > 8 to 12 bursts of S21.
Everything far away comes late and dull: 343 metres a second. The BOOM at 67.0 is exactly right for people 857 metres from the burst (2.5 s): in S17 we hear with the ears of the crowd on the bank, while the camera breaks into the fire at the same moment.

## Mix

- Stems: music, beat, hits, texture. 48 kHz, 24 bit, stereo. The music also in seven parts.
- Whole film −14 LUFS integrated, true peak at most −1 dBTP. The music leads; it gives way for a moment under the largest bangs, and ambience steps back while it plays.
- The low end of THUMP and BOOM must also work on a phone: give both a second layer at 120 to 250 Hz and a short click.
- Loop: the last 20 ms and the first 20 ms are one continuous signal.
