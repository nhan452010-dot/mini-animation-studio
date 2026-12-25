# REALISTIC: a new clip from what is there

The short way to a clip with people, for whoever writes the scenes. Everything here held up in the film "Treo gì bán nấy"
(62 s, 31 shots). Look things up in [PEOPLE.md](PEOPLE.md) and [FLOATING_MARKET.md](FLOATING_MARKET.md) only when a line below is not
enough; there is no need to read the code of the library or of older clips.

## Steps

1. Copy `blender/scenes/sale.py`, one file per shot. Second 0 is the start of the shot.
2. `render.py SHOT.py --preset look --still 0.5,1.5` and look at composition, faces and light. Two or three rounds are normal.
3. `check.py SHOT.py --at 0.2,1.5,2.8 --out check/`, then go through [CHECKLIST.md](CHECKLIST.md) with `check/sheet.jpg`.
4. `render.py SHOT.py --preset draft --clip draft.mp4` for the movement. The owner sees the draft of the whole clip first.
5. After the owner's yes: `render.py SHOT.py --preset final --clip shot.mp4 --jobs 2 --minutes 110`; the same command goes on.

| Preset | Size, samples | For | Time a picture at the market, 4 cores |
|---|---|---|---|
| `look` | 540 x 960, 12 | stills: composition, faces, light | 45 s, and 20 to 70 s to build the scene |
| `draft` | 405 x 720, 10, every second picture | movement and timing | 11 s with `--jobs 2` (9 GB) |
| `final` | 1080 x 1920, 8, heads 64 | the film | 35 to 55 s with `--jobs 2` (12 GB of memory) |

## A shot

```python
from realkit import Scene, shots
from realkit.delta.market import WIND, skiff, stage
from realkit.people import moves

def scene():
    s = Scene(sky="hazy", seconds=3.0, wind=WIND, size=(1080, 1920))
    m = stage(s, traders=(1, 3), rowers=(0,))            # market with room in front; large boats: m.pineapple, m.pumpkin
    b = m.pineapple.without("anchor")                    # also "pole", "wash"
    p = s.person("anh-bay", on=b)
    x, y, _ = b.spot("bow")
    q = p.stand(at=(x, y), yaw=moves.aim((x, y), b.here((0, 2, 0)))).sway()    # 1. stand, sit, squat, walk, b.row(p)
    q.look(b.here((0, 2, 1.7)))                                                # 2. head and trunk first
    moves.offer(q, 0.8)                                                        # 3. then hands
    p.perform(q, ("friendly", None, 0.7), ("salesman", 0.8), says=line)        # 4. moods, words
    s.lamp(**shots.key(p.eyes(), 1.6))
    return s.camera(**shots.on(p.eyes(), "waist"))
```

| What | Where | Choices |
|---|---|---|
| Gestures | `moves.*(m, a, b)`, seconds from and to | `thumb_up point on_heart offer present count_two show beckon on_hips arms_wide flail cheer weigh sing hug_knees recoil lean_in slump`; `hold_up(p, m, thing)` a fruit in both hands |
| Tears on the lids | `tears.well_up(p, a, b)` after `perform` | only from close: see the rules |
| Moods for comedy | `perform(m, (mood, a, b, amount))` | `deadpan blissful panicked caught enchanted pleading glaring bored sour crushed salesman brave`, besides the 14 of PEOPLE.md |
| Framings | `shots.on(face, size)`, `past(near, far)`, `two`, `wide` | `close chest waist body full`; `side`, `low`, `around` |
| Camera moves | `s.camera(move=shots.…)` | `push`, `cut_to`, `rise` (reveal), `drift`, `follow` |
| Light on faces | `s.lamp(**shots.key(face, strength))` | 0.4 to 0.9 in the open, 1.5 below a cap, 3 below a palm-leaf hat |
| Boats that act | `b.move_to`, `glide(metres of t)`, `knock(second)`, `without`, `put(name, mesh, at)`; `skiff(s, at, yaw)` | |
| Writing in the picture | `signs.card("500K\n/TRÁI", back="LỐP", lines=(1, 0.55))`, `signs.phone(image)`, `signs.lettering(text, size)` | on a boat `b.put(...)`, in a hand `moves.show(p, m, ...)` |

Picture sheets of gestures and moods: `realistic catalog.py gestures faces --out ../../../out/realistic/sheets`.

## Rules that save a round

- Tall pictures: put two people one behind the other (`shots.past`), not side by side.
- Everybody looks at something: `look(...)` for all, at the other person's `eyes()` or at the camera, and one change of gaze in a shot.
- A joke needs a still beat. Change one thing at a time: first the eyes, 0.2 s later the brows and mouth, then the hands.
- Sky `hazy` or `morning` for comedy; `golden` is too dark for faces. If the sun leaves a face in the shade of its hat, bring it round to
  the side of the camera: `s.sky = dict(s.sky, az=152, el=32)` (degrees from the direction of view, height). Hats sit further back with
  `wear=[("non-la", dict(tilt=0.42))]` in the head of `s.person(...)`.
- A price or a word that carries the joke: about 6 % of the width of the picture for each of its characters, square to the camera, beside
  the face that reads it, and there from the first second.
- The eyes jump to it with `perform(..., blinks=None)`; otherwise a blink hides the moment. Blinks of your own: `p.face.blink(second)`.
- Tears are hardly seen in a face of 12 % of the height. There brows, mouth and a tilted head must do it.
- The chest turns to us while the hand comes to the heart: `moves.on_heart(m, 2.6, turned=14)` with the degrees of the chest.
- Title words above, subtitles at 0.735 of the height and within the middle 816 of 1080 pixels; below 0.8 lie the words of TikTok.
- Render from a copy of `styles/realistic/blender`: an edit in `realkit/` starts the pictures of a clip again.

## How much thinking a step needs

Measured once, on 2026-12-25: two assistants of the same model got the same brief for a new shot of 3.5 s (a pineapple, a price, a broken
heart), the same library and no word about each other. One worked at the effort `high`, one at `xhigh`. One sample of each, so it shows a
direction, not a law.

| | `high` | `xhigh` |
|---|---|---|
| New tokens, read and written | 299,000 | 401,000 (+34 %) |
| Looks, measurements, renderings | 67 | 107 |
| Time from brief to finished scene | 110 min | 96 min |
| of it thinking and writing; the rest is rendering | 9 min | 16 min |
| Sharp render afterwards, 720 x 1280, 8 samples | 37 s a picture | 41 s a picture |

Both told the joke. Seen by the assistant that ran the comparison, not yet by the owner: `xhigh` had the larger, simpler sign, faces that
read at once, more depth and river, and it looked for faults more often. `high` left a dark hull across the lower half, a shadow of the sign
on the shirt and a mild smile, so the change of mood is weaker.

What we suggest from it:

- **`xhigh`**: a new shot with acting, a new person, place or movement. Most of the time goes into rendering either way.
- **`high`**: shots that vary one that exists, scripts, joining, checking with `check.py`.
- **`medium`**, not measured: starting and watching a render, sound and subtitles by a list.

A second rendering beside a shot with `--jobs 2` runs out of memory (15 GB), and the system stops one of them.
