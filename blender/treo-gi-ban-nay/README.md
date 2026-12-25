# Treo gì bán nấy: a comedy clip at the floating market

A 62 s vertical clip (1080 × 1920, 30 fps) for TikTok, made with the REALISTIC style. At the market of Cái Răng a boat sells what hangs
on its pole. Tâm, 25, takes this rule too literally and ends up on the pole with a price sign. Ten scenes, 31 shots, a narrator and six people
who speak. The people are invented. Renders, voices and the sound mix are not in the repository.

| File | What it does |
|---|---|
| `things.py` | Props of the clip: signs, the basket on the pole, phone, shorts and so on |
| `story.py` | The ten scenes as storyboard stills |
| `clip.py` | The 31 moving shots, cut to the voices (`timing.json` of the sound mix) |
| `draft.py` | Renders a shot: single pictures, a small draft, or `--final` |
| `edit.py` | Cuts, zooms, rewind, words on the picture, subtitles and sound |

```sh
export TREO_AUDIO=...   # folder with timing.json and mix.wav
export TREO_FONTS=...   # Bangers, Baloo 2, Be Vietnam Pro, Patrick Hand
python draft.py 4b --at 0,.5,1 --out look/          # look at a few pictures first
python draft.py 4b --final --out film/              # goes on where it was stopped
python edit.py --frames film/ --final --out film.mp4
```

## Cost

A final picture takes 65 to 118 s in each of two processes on 4 CPU cores, so 35 to 55 s a picture on one machine and about a day for the
1,844 pictures. Two processes need about 12 GB. Split the shots over machines by name; every shot is independent.

## Learned on the way

- Look at one full-size picture of every shot before the long render. Hands that miss the oars, a pinched elbow, fingers through the phone and
  a thumb's shadow under a chin were invisible in the draft at 405 × 720.
- Heads need their own samples in the final. Without them hair is dotted where it stands against the sky.
- Known and kept: in 3a and 9a leaves of water hyacinth reach through the hull of the boat at the bottom of the picture.
