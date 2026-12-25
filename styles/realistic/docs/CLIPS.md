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
| Gestures | `moves.*(m, a, b)`, seconds from and to | `thumb_up point on_heart offer present count_two show beckon on_hips arms_wide flail cheer weigh sing hug_knees recoil lean_in slump` |
| Moods for comedy | `perform(m, (mood, a, b, amount))` | `deadpan blissful panicked caught enchanted pleading glaring bored sour crushed salesman brave`, besides the 14 of PEOPLE.md |
| Framings | `shots.on(face, size)`, `past(near, far)`, `two`, `wide` | `close chest waist body full`; `side`, `low`, `around` |
| Camera moves | `s.camera(move=shots.…)` | `push`, `cut_to`, `rise` (reveal), `drift`, `follow` |
| Light on faces | `s.lamp(**shots.key(face, strength))` | 0.4 to 0.9 in the open, 1.5 below a cap, 3 below a palm-leaf hat |
| Boats that act | `b.move_to`, `glide(metres of t)`, `knock(second)`, `without`, `put(name, mesh, at)`; `skiff(s, at, yaw)` | |
| Writing in the picture | `signs.card("120 TRIỆU", back="LỐP")`, `signs.phone(image)`, `signs.lettering(text, size)` | on a boat `b.put(...)`, in a hand `moves.show(p, m, ...)` |

Picture sheets of gestures and moods: `realistic catalog.py gestures faces --out ../../../out/realistic/sheets`.

## Rules that save a round

- Tall pictures: put two people one behind the other (`shots.past`), not side by side.
- Everybody looks at something: `look(...)` for all, at the other person's `eyes()` or at the camera, and one change of gaze in a shot.
- A joke needs a still beat. Change one thing at a time: first the eyes, 0.2 s later the brows and mouth, then the hands.
- Sky `hazy` or `morning` for comedy; `golden` is too dark for faces.
- Title words above, subtitles at 0.735 of the height and within the middle 816 of 1080 pixels; below 0.8 lie the words of TikTok.
- Render from a copy of `styles/realistic/blender`: an edit in `realkit/` starts the pictures of a clip again.

## How much thinking a step needs

Not measured yet. A comparison of the same shot made with more and with less reasoning effort is under way.
