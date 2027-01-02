# Look

One film, one eye. Whatever a card builds has to sit between its neighbours without a jolt that is not in the cut list.

## Light and exposure

- Night is dark. In most shots 60 to 75 % of the picture is below 8 % brightness (sRGB 0 to 20 of 255 is allowed, pure black only in space and in the written blacks).
- The fire is the light. No invisible film lights, except a cold moon or sky as thin edge light where `look.key` or `look.ambient` says so.
- Hot cores may burn out, coloured stars may not: the film curve in `kits/look` works on the brightest channel, so red stays red. Never clip colours yourself.
- `look.lightGain` in `shot.json` is the one honest cheat: how much stronger the fire lights the world than physics says. Below 10 it looks natural.
- 1.0 in linear light is white paper in the exposure of the shot. A matt grey card in full fire light should sit near 0.18 to 0.35.

## The bar: overwhelming

The owner's words about the first version: the pictures are not beautiful enough, the effect has to overwhelm. So "it works" is not done. A shot is done when all of this is true at full size:

1. **One picture to stop at.** Pause at the best second: it could hang on a wall. If you have to explain it, it is not there yet.
2. **Full width.** The eye finds something in the left third, the middle and the right third. Fire runs across the picture, not in a ball in the middle, except where `SHOT.md` wants one thing alone (S01, S15, S22, S28: there the dark around it is the effect).
3. **Three depths at least.** Something near and dark, the subject, something far with its own light; haze makes each depth paler than the one before it.
4. **Fire lights the world.** Every burst shows on water, walls, heads, smoke and haze, in its own colour. A burst that changes nothing around it looks pasted on.
5. **Fire has a life.** A white-hot core, a trail that cools from yellow through orange to dark red, sparks that split and fall, smoke that stays and is lit by the next burst. No two stars alike.
6. **Scale.** One thing of known size (a person, a window, a boat) stands small in the picture.
7. **Richness that holds at 1920 pixels.** Thousands of fine streaks, no dots, no blocks, no flat grey surface larger than a tenth of the picture.
8. **A dark place to look from.** Overwhelming needs contrast: keep the 60 to 75 % of darkness. More exposure and more bloom are not more beauty, they are mush.

**The benchmark is S17** (31 December): the owner found a great bloom seen from far away "not overwhelming at all" and asked to fly into it, through the single sparks, and out in an arc. So, for every shot with fireworks after S11, ask first:
can the camera be inside, or can sparks pass on both sides of it? Fire between us and the subject, fire behind us, something that rushes by close to the lens. A firework far away on a black sky is the last choice, not the first.

**Near fire is made of grains** (1 January: the owner liked the flight of S17, but "the sparks do not look real yet"). Pictures from inside real shells show no lines and no tubes:

- The star is a small white-hot point with a coloured glow, not a coloured ball.
- Its trail is a crowd of single sparks: so dense behind the star that they melt together, then loose, cooler, darker, gone. Every one flickers, a few burn white or gold.
- What rushes by the lens is a needle: thin, brightest in the middle, dark at both ends. A bar with straight ends, a square or a ribbon is a mistake.
- Close to the lens nearly everything is sharp (a flying camera has a small, wide lens): `fstop` 16 in the fire, no soft flat bands.

So a shell nearer than about 200 m gets `grains`, and the picture is judged at 1920×1080, at 100 %, never at half size: half size hides exactly these faults.

On 1 January the owner approved these sparks: "Đẹp rồi, dùng cho cả phim" (beautiful, use them for the whole film). So they are the standard for **every** fire in the film, far ones too:

- A shell seen from outside also gets `grains`, with `pale` .15 and `metal` .03, else thousands of white points wash out its colour. `look`: `crisp` 1, `whiteAt` 5, `exposure` about 1.2. S10, S12, S16, S18, S20 and S21 carry tested numbers
  in their `shot.json`. Start from them. They are a start, not a limit.
- Fat drops with round heads, like tadpoles or matchsticks, are the old look. Cure: less `power` and `size` for the star, more `tailPower` and a longer `tail`.
- Waterfalls, jets, crackers and comets are single sparks as well: at least 9,000 a second for a curtain that the camera comes near to, `size` .02, `uneven` 1, `streak` 0; a comet gets `grains` 5,000.
- A camera that flies gets `move=` in `world.finish`. Without it a near spark is a square, with it a needle.

More fire never means more flashing: stagger the bursts and run `./tia flash` again. The limit stays 3 flashes in one second. One exception, decided by the owner on 1 January: S17 stays at 4, and the film is published with a warning about flashing light.
The storyboard shows place, size, number and time. It is the floor, not the goal: put your picture beside it, yours has to be better in every point above.

## Colour by chapter

| Shots | World | Fire | Notes |
|---|---|---|---|
| S01 to S04 | soot, brown, cold moon in S03 | ember 1,900 K, flame 2,100 K; blue-violet only on burning grains | the poorest palette of the film |
| S05 to S07 | red lacquer, dark wood | gold sparks 2,200 K | red is cloth and paper, never fire |
| S08 to S10 | stone, water, dusk brown | gold and amber only | must feel rich, then monotonous |
| S11, S12 | black | strontium red, barium green, copper blue, then all | first pure colours of the film: nothing before may spoil them |
| S13 to S16 | blue dusk, then night | gold 2,450 K | the emotional centre, softest contrast |
| S17, S18 | night, a river of lanterns | all seven colours of the rainbow, red outside, violet in the heart; white only in the first tenth of a second | the peak of the film: we are inside the fire |
| S19 to S21 | cool city night, glass, water | all colours, the gold of the waterfall | hardest contrast, fastest |
| S22 to S25 | deep blue, air you can see | blue-white, pearl, rose, pale gold: colours no salt can make (only the meteors of S24 burn in the colours of metals, thin and far) | no smoke at all |
| S26 | black | copper blue inside, barium green, strontium red outside | the salts of S11 again |
| S27, S28 | warm home, stars, no moon | iron sparks 2,300 K | back to the first palette |

The colours of the salts are in `kits/pyro/palette.py: SALTS`. Do not invent others.

## Lens

- The picture is WIDE, 1920×1080. Full frame camera, 36 mm wide and 20.25 mm high. Focal lengths are in the JSON as vertical angles; `./tia brief sNN` prints millimetres.
- Sizes and jumps given as "part of the picture" are parts of its HEIGHT, for both directions.
- Shutter 1/60 s. Motion blur belongs to everything fast: sparks (the kit does it), cables, debris, robes.
- Depth of field only where the lens is close (S01, S02, S04, S09, S11, S14, S19, S22, S27, S28). Focus follows the spark if the JSON says so.
- Bloom, vignette and grain are made in one place, `kits/look`. A shot must not add its own.

## Words in the picture

The film has no voice: pictures, captions and music tell it. The captions are in `film.json`, drawn by `kits/words` over the finished pictures (`--words`), so a new text needs no new picture.

- **A letter is fire too.** It catches fire where the pen passes, throws needles, cools to gold with a grain of ember, and burns away from left to right into rising embers. In the future (S23 to S25) it is cold light. Salts have the colour of their flame. "Hỏa dược" (S04) is ink on paper and burns with it; "33.615 drone" (S21) is made of drones.
- **One hand for each world** (`kits/words/letters.py: FACES`): a dry brush for China and Japan, letters cut in copper for Rome and the 1830s, an engraver's round hand for London, a thin line of light for our time and the future, a running brush for what the film says by itself. A broad pen tells the story through all of them.
- Place: in the dark part of the picture, mostly upper left from 6 % of the width. Never on the important thing, never on a face. Shots leave the upper left calm.
- Time: a row stands whole for at least 0.6 s and asks for at most 4.8 syllables a second. `./tia check` measures it, and that the font has every letter (Ố, Ậ, ữ). Look at N, ộ and ữ of a new brush font first.
- At most one caption at a time, none where the picture speaks alone (S02, S12, S18, S20).

## Safety: flashing light

Some people get seizures from flashing light. In any second of the film, at most three flashes that change the brightness of more than a quarter of the picture strongly (over 10 % of full white).
Saturated red flashes count double. The finale (S21) gets brighter and brighter, it does not flicker; the crackers (S05) stay smaller than a quarter of the picture.
`./tia flash` measures it on the rendered pictures. The film's description gets a line of warning.

## What we never show

Readable faces of historic persons · people who burn or bleed · a copy of a real print, photo, bridge, drum or product · brands · flags · borders · a text that explains the picture · lens flares as decoration · stock looking "particles".
