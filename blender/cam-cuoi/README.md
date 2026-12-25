# "Cấm cười": the duet on a floating stage

Scenes 6 and 7 of the owner's second comedy clip at the floating market. By the owner's wish (2026-12-25) the singing is the sound of
a clip that they recorded, and the two people move exactly as in that clip: chú Ba dances, Tâm laughs until he cannot sing. Faces and
names are those of the library's invented characters. The source clip, its sound and all renders stay outside this repository.

| File | What it is |
|---|---|
| `track.npz` | Joints, heads, hands and framing of both people, 30 pictures a second, tracked in the source with MediaPipe and lifted to metres |
| `mouth.npz` | Mouth shapes of the singing at 120 steps a second (`lips.py`) |
| `moves.py` | Both performances on our own bodies: `perform()` the motion, `face()` the expressions, `camera()` the framing of the source |
| `duet.py` | The scene, and the renderer of single pictures or of the whole test |
| `join.py` | Film with the sound of the source, and the same beside the source |
| `short.py` | Scenes 6 and 7 upright (9:16, 26.4 s): three fixed cameras, egret, slipper, and the seconds after the source |
| `egret.py`, `things.py` | A white egret that draws up a leg; banner, post, stars, the loose slipper |
| `arms.py`, `arms.npz` | How far every elbow swings outwards so that no arm goes through the trunk (the lift guesses the depth); run `arms.py` again after a change of the motion |
| `lids.py` | Shut eyes and brows of Tâm: finds them in every picture without rendering, and draws them over the finished ones |
| `edit.py` | Words, the meter "độ nhịn cười", slow zooms, the source's sound and the laugh after it |

All seconds are those of the source clip (23 s). Its cuts are at 0.73, 6.93 and 16.4 s; the feet can be seen between 6.93 and 16.4 s only.
Measured on 2026-12-25 with 4 cores: building 15 s (80 s more for the clothes after a change of the motion), a picture of 520 x 332 at 10 samples
13 s alone, or 30 s in each of three processes; 11 GB for three.

The lift does not know which of two crossed legs is in front, which tangles the trousers. `CROSSED` and `PRESSED` in `moves.py` say it, read
from the shoes in the source, and `_apart()` keeps the shins 15 cm apart.

## The upright film

The owner approved the dance on 2026-12-25 and asked for scenes 6 and 7 as a clip of its own. Up to second 23 nothing in the performances
changes, with two exceptions that the source does not show: from 16.4 s the feet stand still from the first picture on (`stand_firm()`),
and between 20.8 and 23 s Tâm's eyes follow the slipper.

- The kick throws the slipper at `OFF`; `DRIFT` says when and where it comes back. `duet.hide_when()` hides what is not there at a second.
- After second 23: `collapse()` (Tâm) and `look_again()` (chú Ba takes his own pose of second 8.42 again). `HA` holds the seconds of every
  "ha" in the recording of the laugh; body, head and jaw follow them. The recording: "Male Laughter.wav" by Eneasz, freesound.org/s/119459, CC0.
- A picture of 405 x 720 at 10 samples takes 16 to 25 s on 4 cores, so 396 pictures for the draft (15 a second) take about 2 hours.
- For the film itself: `--all --size 1080x1920 --spp 8`. Measured: 60 s a picture on 4 cores (24 samples: about 180 s, with hardly a
  visible difference), so 792 pictures take about 13 hours on one machine. Split them with `--part k/n`.
- `python lids.py lids.npz` (2 s a picture) before `edit.py ... --final --lids lids.npz`. Without it a face that laughs with shut eyes looks
  blank at this distance: the lashes of the library's heads sink into the skin when the eye shuts, and brows are thinner than a pixel.
