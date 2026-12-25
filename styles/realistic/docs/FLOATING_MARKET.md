# REALISTIC: the floating market of Cai Rang

Boats, goods, sales poles, river houses and people of the floating market near Can Tho, as parts for any scene and as a
ready-made setting (`blender/realkit/delta/`). The owner found the look "khá giống rồi đó" (quite like the real place) on
2026-12-22; the library keeps that look. Setup and rendering are as in [HOW_TO.md](HOW_TO.md), people as in
[PEOPLE.md](PEOPLE.md).

## The whole market

```python
from realkit import Scene
from realkit.delta.market import VIEWS, WIND, crew, floating_market

def scene():
    s = Scene(sky="hazy", seconds=4, wind=WIND, size=(1080, 1920))
    m = floating_market(s)          # 22 boats, water hyacinth, both banks, the road bridge
    crew(s, m)                      # 20 people who sell, buy, cook and row; leave it out and bring your own
    return s.camera(**VIEWS["lane"])
```

This is `blender/scenes/market.py`. `REALISTIC_VIEW=noodles realistic render.py scenes/market.py --still 2 --out look.png` shows
another camera: `lane` (between the boats, eye height on a deck), `low` (just over the water), `noodles` (the hu tieu boat),
`poles` (the sales poles), `above`.

`m` holds the boats by name (`m.noodles`, `m.rower`, `m.pumpkin`, `m.rows` ...), `crew` returns the people by name. So a story can
start from the market and change what it needs: `crew(s, m, far=False)` leaves out the people in the boats behind.

For a story, `stage(s)` gives the market with room in front of the camera: see [CLIPS.md](CLIPS.md).

## One boat

```python
s.ground("mud", height=...).water("river")          # first the river
b = s.boat("ghe-awning", at=(-4.5, 15.6), yaw=6, cargo="pineapple", number="CT - 03609", finish="grey")
b.pole(["pineapple"] * 4)                           # cay beo: samples of what is for sale, from the top down
b.basket("tomato", at=(0.4, -4.6))
lan = s.person("lan", on=b)                         # places and directions are now those of the boat
lan.act(lan.stand(at=b.spot("bow")[:2], yaw=20).sway().plant())

r = s.boat("sampan", at=(0, 9), yaw=50, speed=0.7)  # metres a second, over the bow
ut = s.person("ut", on=r)
ut.act(r.row(ut))                                   # stands at the stern and pushes two crossed oars
```

The frame of a boat: x to port, y towards the stern, z up from the waterline; at `yaw=0` the bow points at the camera (-y).
`b.spot(name)` gives a place on the planks, `b.spots` their names. Boats ride the waves, leave a wake, and keep the water out.

| What | Where | Choices |
|---|---|---|
| Boats | `craft.BOATS` | `ghe-awning`, `ghe-house`, `ghe-open` (trading boats, 14 m), `sampan`, `canoe` (with long-tail engine) |
| Finishes | `materials.FINISHES`, `SMALL` | `grey`, `pale`, `dark`, `blue`, `teal`; small boats `grey`, `teal`, `dark`, `green`, `blue` |
| Goods | `goods.KINDS` | 16 kinds, heaped (`cargo`, `heap`), in baskets (`basket`) or hung from the pole (`pole`) |
| Things on board | `pieces.PROPS` | stool, crate, bucket, stove, pots, kettle, bowls, ladle, glass case, parasol, flower pot, basket: `b.prop(name, at)` |
| River houses | `pieces.HOUSES` | `river-shed`, `stilt-house`, `town-house` with variants, `road-bridge`: `s.house(name, at, variant=2)` |
| Plants | `pieces.TREES`, `Scene.hyacinth` | `coconut`, `nipa`, `bank-tree`; rafts of water hyacinth that drift |
| Work | `market.passes`, `sorts`, `shows`, `rests`, `cooks`, `steers`, `Boat.row` | poses that move; `p.hold(thing, "r")` puts something into a hand |

Picture sheets: `realistic catalog.py boats goods river-houses props trees headwear people --out ../../../out/realistic/sheets`.

After moving boats, `craft.clashes(s.boats, times)` lists hulls that run into each other. `realistic test_delta.py` checks the rest:
goods stay inside the hulls, no water in the boats, hats clear of heads, hands on the oars.

## What it is based on

Checked against photographs of the place, for study only; no photograph is in a picture or texture. All are CC BY 2.0:

- Jean-Pierre Dalbéra, Cai Rang: [6642699407](https://www.flickr.com/photos/dalbera/6642699407),
  [6642793923](https://www.flickr.com/photos/dalbera/6642793923); Cai Be: [6654164661](https://www.flickr.com/photos/dalbera/6654164661),
  [6654160317](https://www.flickr.com/photos/dalbera/6654160317)
- Richard Allaway, Can Tho: [12065522566](https://www.flickr.com/photos/geographyalltheway_photos/12065522566)
- American Center Ho Chi Minh City, Cai Rang: [10959697884](https://www.flickr.com/photos/usconsulatehcm/10959697884)

| Seen in the photographs | Not confirmed by a source |
|---|---|
| Weathered grey hulls with a red headboard, painted eyes and a white anchor; turquoise wheelhouses; tyres as fenders; washing on board | Shape of the road bridge as seen from the market |
| Leaning bamboo poles with two to five samples near the top | Width of the river at the market, distances between the boats |
| Rusty sheet-metal sheds on crooked stilts, concrete houses behind them, few palms | Exact cloth and patterns of the ao ba ba |
| Rowers who stand and push two crossed oars; bright prints, caps and palm-leaf hats | |

The numbers on the boats and all people are invented.

## What it costs

Measured on 2026-12-24 with 4 processor cores and no graphics card:

| Step | Time |
|---|---|
| Market with 20 people | 1 minute to build; clothes for 4 s of film 3 to 5 minutes, once |
| Memory | about 7 GB; a person near the camera (`close=`) takes half a gigabyte more. One process per machine with 16 GB |
| `market`, 720 x 1280, `--spp 10`, moving camera | 42 s a frame |

## Known limits

- The river has no far bend: the market lies in a straight reach that ends in haze behind the bridge.
- Boats do not touch: nobody ties up, climbs over or hands goods from boat to boat yet. For such a shot, place the hulls side by
  side and check the hands in a close still.
- The poses of the crew are loops for the background. People in the foreground of a story need acting of their own.
- Banks hold the houses seen from the lane. A camera that turns round looks at open country.
