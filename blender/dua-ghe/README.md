# Boat race comedy, seen through the passenger's eyes

- `race.py`: the kit of this clip: bent canal, canoe that follows it, spray, wake, the water that the propeller throws up (`Rooster`), racers with
  helmet and life jacket, monkey bridge, start and finish banners, crowd on a jetty, washing line, kitchen with the rice cooker, the camera in the
  eyes of Tam or of grandmother and its motion blur.
- `engine.py`: grandmother's big four-cylinder long-tail engine, and the small one that it replaces.
- `board.py`: the 17 shots of the script as storyboard stills. It uses the market and the shorts of `../treo-gi-ban-nay/`.
- `timing.py`: the cut (150 beats a minute, every cut on a beat, 60 s) and the lines. The three files below read it.
- `fx.py`, `fx_board.py`: hand-drawn 2D effects (brush strokes, words, flames, splashes, impact frames), redrawn 12 times a second; what appears
  where in every shot. The places are read off the stills by eye, so a new framing needs new places.
- `sound.py`: music, engine and hits, all synthesized. Checked by spectrum and loudness only, nobody has listened to it yet.
- `animatic.py`: stills, effects, subtitles and sound as a moving storyboard. `sheet.py`: the stills with their lines on three sheets.

```sh
cp -r styles/realistic/blender /tmp/kit && cd /tmp/kit
RACE_SHOT=5 realistic render.py REPO/blender/dua-ghe/board.py --preset look --scale 0.5 --still 1 --out STILLS/st_5.png    # 1a 1b 2 3a 3b 3c 4 5 6a 6b 7a 7b 8 9 10 11 12
python REPO/blender/dua-ghe/fx_board.py STILLS 5                      # one still with its effects: STILLS/fx_5.png
python REPO/blender/dua-ghe/sheet.py STILLS OUT_FOLDER
python REPO/blender/dua-ghe/sound.py SOUND_FOLDER
python REPO/blender/dua-ghe/animatic.py STILLS SOUND_FOLDER/mix.wav OUT.mp4
```

A still at 540x960 takes about half a minute to one and a half minutes with its scene, two at a time on 4 cores; the animatic about 50 s. The words
use the font Bangers (OFL), which is not in this repository. Not done yet: motion of the people (every scene is built for second 1) and voices.

## The test of speed

`pov.py` is a test of speed, not a shot of the film: a motor canoe (vo lai) at 12 m/s on a narrow canal between nipa palms, seen through the
eyes of the passenger at the bow. It uses the REALISTIC library unchanged (`styles/realistic/docs/HOW_TO.md`).

```sh
cp -r styles/realistic/blender /tmp/kit && cp blender/dua-ghe/pov.py /tmp/kit/scenes/ && cd /tmp/kit
realistic render.py scenes/pov.py --preset look --scale 0.375 --spp 10 --clip fast.mp4
POV_CAM=high POV_CANAL=wide POV_BODY=0 POV_RACER=0 realistic render.py scenes/pov.py --preset look --scale 0.375 --spp 10 --clip slow.mp4
```

The second command is the comparison: the same speed on a wide river, from 2.6 m, with a narrower lens.

What it adds to the library, inside the file: a canal that bends (`Canal`), a boat that follows it, leans and hops (`follow`), a monkey bridge,
spray (`Spray`), and motion blur of the camera from depth (`blurred`; the library blurs only people).

Known faults of the test (the first and the last are mended in `race.py`): the wood grain inside the hull is stretched, the overtaken canoe leaves no wake, and other boats are blurred as if they stood still.
