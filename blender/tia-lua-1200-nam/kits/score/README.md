# The film music

116 seconds for orchestra, choir and đàn tranh, written as Python (`piece.py`) and played by recorded instruments in a hall made of numbers. Nothing here comes from a music generator.

```sh
kits/score/get.sh                                                   # once: the recordings, about 9 GB, into ~/samples
.venv/bin/python -m pip install soundfile soxr                      # once
.venv/bin/python -m kits.score out/nhac.wav                         # the music alone, and its seven parts
.venv/bin/python -m kits.sound out/temp.wav --score out/nhac.wav    # with fireworks and ambience: the sound of the film
```

About 20 seconds on four cores; a small change plays only the acts it touches. The result depends on the notes and the seeds only.

| File | What |
|---|---|
| `piece.py` | the music: one function for each group of shots, all times in film seconds. The story of the five notes is at its top |
| `pen.py` | shorthand: `line`, `tutti`, `motor`, `drums`, `taiko`, `swell` |
| `player.py` | plays a note with the nearest recordings. The balance of the orchestra is `TRIM` and nothing else |
| `library.py` | names of the recordings, and their measured pitch, onset and loudness |
| `hall.py`, `synth.py` | the room; pressure below the basses, a machine's pulse, rising air |
| `api.py` | acts, silences, tone, fader, limiter |

## Rules

- The silences of `docs/SOUND.md` cut the score into acts. No room sound passes through them.
- The last act rings into the first picture: the film is a ring.
- Choir: only the recordings at medium strength. The soft and the loud ones sound like single singers, and a chord of them like a bad organ.
- How loud a note is (`d`): pp .25, p .4, mf .6, f .8, ff 1. C4 is middle C.

## Recordings and credit

| Library | Licence | Used for |
|---|---|---|
| [Sonatina Symphonic Orchestra](https://github.com/peastman/sso) | CC Sampling Plus 1.0 | strings, brass, woodwind, celesta, timpani |
| [VSCO 2 Community Edition](https://github.com/sgossner/VSCO-2-CE) | CC0 | second desks, big drums, gongs |
| [VCSL](https://github.com/sgossner/VCSL) | CC0 | **đàn tranh**, harp, piano, harpsichord, organ, recorder, bells, glass, bass drum |
| [epic-choir](https://github.com/thepok/epic-choir), from VocalSet | CC BY 4.0 | choir |

Two of them ask for credit. This goes with every publication of the film:

> Music played with Sonatina Symphonic Orchestra by Mattias Westlund (CC Sampling Plus 1.0), VSCO 2 CE and VCSL by Versilian Studios (CC0). Choir samples derived from VocalSet
> (Wilkins, Seetharaman, Wahl, Pardo 2018), CC BY 4.0, https://doi.org/10.5281/zenodo.1442513, epic-choir by thepok.
