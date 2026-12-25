# REALISTIC: people who act

Fourteen invented people with body, skeleton, clothes, hair, expressions and lip sync to Vietnamese speech
(`blender/realkit/people/`). The owner chose faces like real people, not exaggerated ones, on 2026-12-24.
Setup and rendering are as in [HOW_TO.md](HOW_TO.md). The full example is `blender/scenes/greeting.py`.

## A person in a scene

```python
from realkit import Scene
from realkit.people import acting, speech

def scene():
    s = Scene(sky="morning", seconds=5)
    s.ground("meadow")
    nam = s.person("nam")
    line = speech.Speech(*speech.narration("audio/narration.json", "question"), at=0.45)

    m = nam.stand(at=(0, 4), yaw=20)                                     # a pose to build on
    talk = nam.play("talk", at=(0, 4), yaw=20, keep_place=True)          # a recorded performance
    m.arms_from(talk, 0.5 * m.span(0.4, line.end)).sway().breathe()      # the arms of the one on the other
    m.look((0, 0, 1.5)).nod(*zip(*line.accents())).plant()               # eyes, stressed words, feet on the ground
    m.hand("r", "explain", 0.5, line.end).fingers()

    face = acting.Face(m.t).look(m.gaze).feel("friendly").feel("happy", line.end, 9).say(line)
    nam.act(m, face)                                                     # solves the clothes, once per performance
    return s.camera(at=(0, 0, 1.5), to=(0, 4, 1.2), vfov=34)
```

Places are metres on the ground, `yaw=0` looks towards the camera (-y), positive turns to the right of the picture.
Everything is seeded: the same scene gives the same film.

| What | Where | Choices |
|---|---|---|
| People | `cast.CAST` | `lan`, `nam`, `mai`, `tam`, `ba-sau`, `ong-tu`; dressed for the market: `ut`, `chi-hai`, `di-tu`, `di-bay`, `ba-ngoai`, `chu-ba`, `anh-bay`, `anh-tam` |
| Poses and gaits | `Person.stand`, `.sit(seat=...)`, `.squat()`, `.walk(motion.line(a, b))` | speed, path, height of the seat |
| Recorded performances | `Person.play(name)`, `motion.CLIPS` | talk, listen, shrug, quarrel, laugh, drink, wave, sit ... or any CMU clip such as `"18_08"` |
| Layers on a motion | `motion.Motion` | `sway breathe nod lean look reach hand fingers plant` |
| Things in the hand | `Person.hold(mesh, "r")`, `"l"` or `"both"` | any mesh, such as `s.piece("ladle")` or `s.goods("pumpkin")[0]`; bring the hand there with `reach` |
| Gestures | `moves.GESTURES`, [CLIPS.md](CLIPS.md) | thumb up, point, offer, cheer, flail, sing ... |
| Hands | `rig.HANDS` | rest, open, flat, fist, point, grip, pinch, explain, claw, thumb-up, count-two |
| Moods | `acting.MOODS` | neutral, friendly, happy, laughing, surprised, worried, sad, angry, shouting, disgusted, doubtful, thinking, sly, embarrassed; for comedy see [CLIPS.md](CLIPS.md) |

Picture sheets of all of them: `realistic catalog.py people portraits faces hands --out ../../../out/realistic/sheets`.

## Speech

`speech.narration(file, line)` reads the studio's `narration.json` ([core/audio](../../../core/audio/README.md)): words with
times and the recording. Each Vietnamese syllable is taken apart by its spelling (onset, glide, vowel, final), the parts get
mouth shapes, and the loudness of the recording decides how far the mouth opens. Word times from Whisper are right for
delivery; estimated ones are only good for drafts. Start the same recording at the same second in the sound mix:
`npm run audio -- mix` with a file like `blender/scenes/greeting.audio.json`, then `npm run audio -- mux clip.mp4 mix.wav --out film.mp4`.

## Light and picture

- The sun leaves one side of a face dark. `s.lamp(at, to, strength)` is a soft film light that the camera does not see;
  strength 1 is as much light as the whole sky gives.
- People far away: `s.person(name, detail=0)` has lighter clothes, skin pictures and hair and needs about 0.25 GB instead of 0.5 GB.
  Heads below 4.5 % of the picture height get no extra samples, because each extra pass costs about 13 s in a full scene, and plain
  skin: light that scatters below the surface needs many samples, with few it leaves coloured dots that change with every frame.
- Faces need pixels: from about 150 pixels between chin and hairline the lips can be read.
- Heads get up to 64 samples whatever `--spp` says, because hair is finer than a pixel. So 6 to 10 are enough for the rest.
- In front of a fixed camera only the part of the picture around the people and their shadows is rendered for each frame.
- Few samples leave patches on skin and hair that change for one frame. `render.py --clip` takes them out while it writes the
  film (`steady.py`); lips, blinks and gestures stay.
- `Scene(blur=False)` switches motion blur off for a sharp still.

## A new person

One entry in `cast.CAST`: measurements of the face (`face.identity` lists them; a seed adds the rest), skin tone and age,
build, hair, clothes from `Tailor` (`shirt`, `trousers`, `scarf`, `sandals`) in plain or printed cotton, silk or denim
(`fabrics.PATTERNS`: floral, dots, stripes, plaid, check), hats in `head=dict(wear=[("non-la", {})])` (`headwear.WEAR`: palm-leaf
hat, cap, checked scarf). Look at them with
`realistic catalog.py people --only <name> --fresh`, then run `realistic manifest.py`. Always look at people dressed.

## What it costs

Measured on 2026-12-24 with 4 processor cores and no graphics card:

| Step | Time |
|---|---|
| Scene with two people | 10 to 50 s to build; clothes 1 to 11 s per performance, once |
| `greeting`, 720 x 1280, `--spp 6`, fixed camera | about 41 s a frame, 162 frames in just under two hours |
| The same with two processes (`--part 1/2`, `2/2`) | included above; one process leaves cores idle between pictures. 4.2 GB of memory each |
| One tile of a picture sheet | 40 to 70 s |

A frame is mostly the grass and ground in the shadow around the people; each head adds about 8 s. A moving camera renders the
whole picture every time.

## Sources and rights

Nothing of this is stored in the repository; it is downloaded once, at fixed versions, into `$REALISTIC_WORK/people`.

| What | Source | Terms |
|---|---|---|
| Heads and 53 expressions | [ICT-FaceKit](https://github.com/ICT-VGL/ICT-FaceKit), USC Institute for Creative Technologies | MIT |
| Body shapes, skeleton, skin weights | [MPFB2](https://github.com/makehumancommunity/mpfb2) / MakeHuman, data files only (its code is GPL and not used) | CC0 |
| Skin photographs | [MakeHuman system assets](https://github.com/Makehuman-2/MH2_Asset_Repository_CCO) | CC0 |
| Recorded movement | CMU Graphics Lab Motion Capture Database, BVH conversion by Bruce Hahne ([copy](https://github.com/una-dinosauria/cmu-mocap)) | Free, commercial use included; CMU asks for the credit below |

> The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217.

Voices have their own terms: see `voice.usage` in the narration file.

## Known limits

- The recorded gestures are those of American actors. They fit Vietnamese talk when used at 0.3 to 0.6 of their size.
- Nobody touches anybody: people and clothes do not collide with each other or with props. Check hands near other people.
- Hair is stiff. Long loose hair does not lie on the shoulders; use the pony tail, the bun or short hair.
- Clothes: straight tops, trousers, shorts, scarves, flip-flops, three kinds of headwear. Jackets, dresses and shoes are missing.
- Adults only.
