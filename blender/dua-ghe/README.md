# Boat race comedy, seen through the passenger's eyes

- `race.py`: the kit of this clip: bent canal, canoe that follows it, spray, wake, the water that the propeller throws up (`Rooster`), clear drops for slow motion drawn as
  small ball lenses into the finished picture (`draw_glass`), racers with
  helmet and life jacket, monkey bridge, start and finish banners, crowd on a jetty, washing line, kitchen with the rice cooker, the camera in the
  eyes of Tam or of grandmother and its motion blur.
- `engine.py`: grandmother's big four-cylinder long-tail engine, and the small one that it replaces.
- `board.py`: the shots of the script in motion (`RACE_SHOT` names one; shots 9 and 10 have a second half, 9b and 10b). It uses the market and the
  shorts of `../treo-gi-ban-nay/`. It writes where moving things are in the picture (`RACE_MARKS`), for the drawn effects.
- `take.py`: the heart of the race in one take of 8.8 s at 60 pictures a second (shot 6): path of the camera, slow motion, egrets, far land. Shot 0, the opening, is a piece of it (`HOOK`). `chop.py`: how the
  hull heaves, flies and slams over waves, and what that does to the head of the rider.
- `wash.py`: what a passing boat does to the canal: waves that run to both banks and break there, foam, palms that bend after the boat and swing back.
- `shots.py`: one small scene file for each shot, so that finished pictures are kept until something that this shot uses changes.
- `timing.py`: the cut (150 beats a minute, every cut on a beat, 63.2 s) and the lines with the pieces of the recordings.
- `metal.py`, `sound.py` (`brake` and `stillness`: time stops at the bridge), `voices.py`, `mix.py`: music, engine and hits (all synthesized), voices cut from the recordings, the mix. Checked by spectrum
  and loudness only, nobody has listened to it here. `words.py`: the times of the words for the lips.
- `fx.py`: hand-drawn 2D effects (brush strokes, words, flames, splashes, impact frames), redrawn 12 times a second. `film.py`: the film from the
  clips: effects that follow the marks, subtitles, sound.
- `fx_board.py`, `animatic.py`, `sheet.py`: the storyboard of stills that came before.

```sh
cp -r styles/realistic/blender /tmp/kit && cd /tmp/kit && CODE=REPO/blender/dua-ghe
python $CODE/mix.py VOICES SOUND                     # first: it also writes the single lines that move the lips
python $CODE/shots.py SHOTS
export RACE_VOICES=VOICES RACE_MARKS=MARKS
realistic render.py SHOTS/5.py --preset draft --clip CLIPS/5.mp4 --jobs 2      # 2 3a 3b 3c 4 5 6 8 9 9b 10 10b 11 12
python $CODE/film.py CLIPS MARKS look SHEET.jpg 5:3.9,4.3 9:1.6              # some finished pictures side by side
python $CODE/film.py CLIPS MARKS SOUND/mix.wav FILM.mp4
FILM_WIDTH=1080 python $CODE/film.py CLIPS MARKS SOUND/mix.wav FILM.mp4      # from the sharp clips: --scale 1 --spp 8 --crf 16 --minutes 110
```

A draft picture (405x720, 10 samples) takes 6 to 15 s with two processes on 4 cores, and there are about 900. Three processes do not fit into 15 GB.
The recordings and the font Bangers (OFL) are not in this repository.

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
