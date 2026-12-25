# REALISTIC: what to look for before the long render

A draft at 405 x 720 hides these faults; each of them was found in a finished clip only at full size. Make the sheet, then go down the list:

```sh
realistic check.py scenes/SHOT.py --at 0.2,1.5,2.8 --out check/      # seconds: start, every change of pose, end
```

`check.py` measures what it can and prints `LOOK ...` lines. "Eye" means that only looking at `check/sheet.jpg` finds it.

| Look at | Fault | Found by | What helped |
|---|---|---|---|
| **Hands** | do not reach what they hold (oars, a rail) | measured | put gestures after `look` and `lean`; `Motion.late` for a hold that must win |
| | hidden behind the subtitles at the moment they matter | measured | camera 5 cm lower, hand higher |
| | sink into the own body, another person or the side of a boat | measured | move the goal 3 to 5 cm out; other `pole` |
| | fingers go through a phone, a card, a fruit | eye | `moves.show`, `moves.CRADLE`; shift `hold(at=...)` out of the palm |
| | bent like a claw, twisted wrist | eye | give `reach` both `palm` and `fingers` |
| **Arms** | elbow shrinks to a thin neck | eye | solved in 0.3.1; if it returns, turn the palm less |
| **Faces** | too dark below a hat or against the sun | measured | `shots.key(face, 1.5 to 3)` |
| | cut off, below the subtitles or TikTok's buttons | measured | other framing |
| | too small for the mood | measured | closer: a head needs 6 % of the height, better 12 % |
| | eyes look past the other person; mouth open without words | eye | `look(other.eyes())`; `jawOpen` out of the mood |
| | shadow of a hand or thumb on the chin | eye | hand 5 cm lower or further out |
| **Hair** | dots against the sky | eye | heads need their own samples: preset `final`, not a draft |
| **Clothes** | sink in between ribs, stick to an arm, shake | eye | wider `ease` for the garment; slower movement |
| **Boats** | run into each other | measured | `move_to`, or lay them side by side |
| | leaves inside a hull, water in a boat | eye | solved in 0.4.0 for boats of the library |
| **Feet** | float or sink; toes through the planks | eye | `floor=` of the motion is the deck: `b.floor(x, y)` |
| **Dark parts** | black areas without drawing, a person who merges with what is behind | eye | lamp from the side of the camera, a lighter thing behind |
| **Words** | marks of capitals cut off (Ố, Ậ), a sign that cannot be read in a second | eye | more room above; fewer words |
| **Movement** | one flashing picture, a jump at the start of a shot | draft | `steady.py` runs in every clip; begin gestures 0.1 s after the cut |

Then ask of the whole picture: is it clear within one second who the shot is about, and does the eye go there first?
