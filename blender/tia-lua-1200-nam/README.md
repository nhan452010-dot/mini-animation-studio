# TIA LỬA 1.200 NĂM · a film about fireworks

116 seconds, 1920×1080 (wide, 16:9), 30 pictures a second, captions in Vietnamese and music, no voice, 28 shots. From the first accident with gunpowder (about 850) over the giant shells of today
to fireworks that do not exist yet. Look: realistic, cinematic. Owner: Kazan (reply in Vietnamese; everything in the repository is English).

**This folder is built so that several agents, in several accounts, can work at the same time without waiting for each other.** Read `AGENTS.md` in this folder
(the rules, one page), this page completely, `tasks/README.md`, then your card in `tasks/`, then start. Of the
`AGENTS.md` at the root of the repository, "Non-negotiable rules" and "Phase control" count here too; where it names another size or style, this folder wins.

## Start

```sh
bash blender/tia-lua-1200-nam/setup.sh          # once per machine: Python 3.13, Blender as a module, ffmpeg
cd blender/tia-lua-1200-nam
./tia still 68.2 --preset draft                 # the worked example of a real shot (S17), first picture in under a minute
./tia sheet --shots s08,s09 --per 5             # what a shot looks like today: storyboard or real, whatever exists
./tia brief s08                                 # everything about one shot on one page
./tia status                                    # which cards and shots are done
./tia check                                     # must pass before every commit
```

Pictures go to `out/`. **This repository is public: never commit a render, a sound file or a private recording.** `./tia share <CARD> <files>` shows them to the owner in a private repository.

## The idea in five sentences

1. *They looked for a medicine against death and found something that lives for a few seconds.* Every shot serves this sentence.
2. **The one spark.** One glowing spark runs through the whole film. At most cuts it stands at the same place of the picture before and after, so the eye is never lost.
   Its path is the `spark` list of each `shot.json`; the cuts are listed in `film.json`; `./tia check` measures them.
3. **The ladder.** Things grow from 1 cm to 1 m, 10 m, 100 m, 800 m, a city, the planet, a nebula, and end as a spark of 1 cm. Each step must feel larger than the last.
4. **Silence before every bloom.** The silences are written down (`docs/SOUND.md`). They are the suspense of this film. Do not fill them.
5. **The loop.** The last picture is the first one.

## Map

| Path | What | Who changes it |
|---|---|---|
| `film.json` | shots, cuts, captions, all times in film seconds | nobody (frozen; ask with a request) |
| `film/` | camera, curves, types: the common language | nobody |
| `shots/sNN/shot.json` | camera, spark, fire, look of one shot | the card that owns the shot |
| `shots/sNN/SHOT.md` | what the shot must be: feeling, picture, light, build, sound, acceptance | nobody |
| `shots/sNN/shot.py` | the real shot. As long as it does not exist the storyboard stands in | the card that owns the shot |
| `kits/pyro` `kits/world` `kits/look` `kits/sound` `kits/ember` `kits/words` | shared tools (words: the captions). Version 0 works; the names in each `api.py` are frozen, the inside gets better | one card each |
| `kits/score` | the film music, played by recorded instruments that stay outside the repository; its README has the credit line that every publication needs | music thread |
| `previs/` | the moving storyboard, drawn by code | nobody |
| `tasks/` | the cards, one per pull request; `reports/` and `requests/` | each card its own report |
| `docs/` | LOOK, SOUND, PIPELINE, SOURCES (English) · KICH_BAN (the script in Vietnamese, for the owner) | nobody |
| `run.py` `tools/` `tia` | rendering, checks | nobody |

**The film always plays.** `./tia film --words` renders it from end to end at any moment: real shots where they exist, storyboard where not.

## Rules of working in parallel

1. One card = one branch `tia-lua/<card>-<word>` = one pull request to `main`, titled `tia-lua <CARD>: …`.
2. Change only the files that your card lists. `./tia scope <CARD>` compares; CI does the same with the branch name and refuses everything else.
3. You need something from a kit, or a number in `film.json` is wrong? Do not touch it. Work around it inside your own folder and write `tasks/requests/<card>-<topic>.md`
   (what, why, your workaround). The owner of the file picks it up.
4. A kit may change its inside at any time, never its names, arguments, units or meaning. So take only what `api.py` offers.
5. Merge `main` into your branch before you ask for the merge, and run `./tia check` again.

## How a shot becomes real

Read `shots/s17/shot.py` first: 63 lines, commented, complete (a flying camera; most shots need the simpler way "Plates"). Then `docs/PIPELINE.md`. In short:

- `shots/sNN/shot.py` has `prepare(size, quality)` (slow things, once) and `frame(t, size, quality) -> film.Frame` (linear light and depth).
- Camera from `film.camera_at(shot, t)`, spark from `film.spark_at`, fire from `kits.pyro.api`. **Never copy numbers out of the JSON files into code.**
- The unit of light is the same everywhere: a star of intensity I looks as bright, and lights the ground as much, as physics says (`film/types.py`).
- Every picture is a function of `t` and seeds only. No state between pictures, no clock, no global random numbers: pictures are rendered out of order on several machines.
- Compare with the storyboard all the time: `./tia sheet --shots sNN --per 9` and the same with `--previs`. Framing and timing of the storyboard are the contract; its shapes are only placeholders.

## Finished means

- `./tia check` and `./tia scope <CARD>` pass.
- You looked at your own pictures: a sheet of 9 over the shot, and **three stills at full size (1920×1080 (wide, 16:9))**. You listed what is wrong and repaired it, at least twice.
- The points under "Done when" in `SHOT.md` are answered one by one, with the second of the film that proves it.
- `tasks/reports/<card>.md` says: what was built, seconds per picture for draft and final on your machine, what is still weak. No pictures in it.
- The owner can see it: `./tia share <CARD> <sheet> <stills> <draft clip>`.
- The answer to the owner is in Vietnamese, short, with the links, and says honestly what is not good yet.
