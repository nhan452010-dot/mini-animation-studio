# Boat race comedy, seen through the passenger's eyes

- `race.py`: the kit of this clip: bent canal, canoe that follows it, spray, wake, racers with helmet and life jacket, monkey bridge, start and
  finish banners, crowd on a jetty, washing line, kitchen with the rice cooker, the camera in Tam's eyes and its motion blur.
- `board.py`: the ten scenes of the approved script as storyboard stills. It uses the market and the shorts of `../treo-gi-ban-nay/`.
- `sheet.py`: puts the stills with their lines on two sheets.
- `pov.py`: the first test of speed, see below.

```sh
cp -r styles/realistic/blender /tmp/kit && cd /tmp/kit
RACE_SHOT=5 realistic render.py REPO/blender/dua-ghe/board.py --preset look --scale 0.5 --still 1 --out st_5.png    # 1a 1b 2 ... 10
python REPO/blender/dua-ghe/sheet.py FOLDER_WITH_STILLS OUT_FOLDER
```

A still at 540x960 takes about half a minute to one and a half minutes with its scene, two at a time on 4 cores. Not done yet: motion of the
people (every scene is built for second 1), voices, and grandmother's hand on the tiller seen from the front.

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
