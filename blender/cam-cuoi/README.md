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

All seconds are those of the source clip (23 s). Its cuts are at 0.73, 6.93 and 16.4 s; the feet can be seen between 6.93 and 16.4 s only.
Measured on 2026-12-25 with 4 cores: building 15 s (80 s more for the clothes after a change of the motion), a picture of 520 x 332 at 10 samples
13 s alone, or 30 s in each of three processes; 11 GB for three.

The lift does not know which of two crossed legs is in front, which tangles the trousers. `CROSSED` and `PRESSED` in `moves.py` say it, read
from the shoes in the source, and `_apart()` keeps the shins 15 cm apart.
