# Look

One film, one eye. Whatever a card builds has to sit between its neighbours without a jolt that is not in the cut list.

## Light and exposure

- Night is dark. In most shots 60 to 75 % of the picture is below 8 % brightness (sRGB 0 to 20 of 255 is allowed, pure black only in space and in the written blacks).
- The fire is the light. No invisible film lights, except a cold moon or sky as thin edge light where `look.key` or `look.ambient` says so.
- Hot cores may burn out, coloured stars may not: the film curve in `kits/look` works on the brightest channel, so red stays red. Never clip colours yourself.
- `look.lightGain` in `shot.json` is the one honest cheat: how much stronger the fire lights the world than physics says. Below 10 it looks natural.
- 1.0 in linear light is white paper in the exposure of the shot. A matt grey card in full fire light should sit near 0.18 to 0.35.

## Colour by chapter

| Shots | World | Fire | Notes |
|---|---|---|---|
| S01 to S04 | soot, brown, cold moon in S03 | ember 1,900 K, flame 2,100 K; blue-violet only on burning grains | the poorest palette of the film |
| S05 to S07 | red lacquer, dark wood | gold sparks 2,200 K | red is cloth and paper, never fire |
| S08 to S10 | stone, water, dusk brown | gold and amber only | must feel rich, then monotonous |
| S11, S12 | black | strontium red, barium green, copper blue, then all | first pure colours of the film: nothing before may spoil them |
| S13 to S18 | blue dusk, then night | gold 2,450 K, white only in the first tenth of a second of the great bloom | the emotional centre, softest contrast |
| S19 to S21 | cool city night, glass, water | all colours, silver | hardest contrast, fastest |
| S22 to S25 | deep blue, air you can see | blue-white, pearl, rose, pale gold: colours no salt can make (only the meteors of S24 burn in the colours of metals, thin and far) | no smoke at all |
| S26 | black | copper blue inside, barium green, strontium red outside | the salts of S11 again |
| S27, S28 | warm home, stars, no moon | iron sparks 2,300 K | back to the first palette |

The colours of the salts are in `kits/pyro/palette.py: SALTS`. Do not invent others.

## Lens

- Full frame camera held upright (36 mm high). Focal lengths are in the JSON as vertical angles; `./tia brief sNN` prints millimetres.
- Shutter 1/60 s. Motion blur belongs to everything fast: sparks (the kit does it), cables, debris, robes.
- Depth of field only where the lens is close (S01, S02, S04, S09, S11, S14, S19, S22, S27, S28). Focus follows the spark if the JSON says so.
- Bloom, vignette and grain are made in one place, `kits/look`. A shot must not add its own.

## Words in the picture

- Subtitles: Be Vietnam Pro, two lines at most, inside the middle 816 pixels, baseline near 73 % of the height, nothing below 80 %. Labels near 11 %. The buttons of TikTok cover the rest.
- Vietnamese marks must be complete (Ố, Ậ, ữ). Words are added at the end in Remotion; shots leave the two zones calm.
- `--words` shows them over any render. Check that the important thing of the shot is not under them.

## Safety: flashing light

Some people get seizures from flashing light. In any second of the film, at most three flashes that change the brightness of more than a quarter of the picture strongly (over 10 % of full white).
Saturated red flashes count double. The finale (S21) gets brighter and brighter, it does not flicker; the crackers (S05) stay smaller than a quarter of the picture.
`./tia flash` measures it on the rendered pictures. The film's description gets a line of warning.

## What we never show

Readable faces of historic persons · people who burn or bleed · a copy of a real print, photo, bridge, drum or product · brands · flags · borders · a text that explains the picture · lens flares as decoration · stock looking "particles".
