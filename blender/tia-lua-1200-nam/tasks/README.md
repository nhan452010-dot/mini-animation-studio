# Cards

One card = one agent = one branch = one pull request. Cards never share a file, so any number of them can run at the same time. `./tia status` shows what is done.

| Card | What | Size | Account | Wave |
|---|---|---|---|---|
| T0 | Hello: does this machine do the job? | XS | each account once | 0 |
| A1 | `kits/pyro`: fire that looks like fire | L | A | 1 |
| B1 | `kits/world`: places, water, smoke, burning paper | L | B | 1 |
| C1 | `kits/look`: lens, film, grain | M | C | 1 |
| C2 | `kits/sound`: music, hits, silences | L | C | 1 |
| C7 | Titles, subtitles and assembly in Remotion | M | C | 1 |
| A2 | S10 gold only, S12 colour | L | A | 2 |
| A3 | S13 giant shell, S14 two lanterns, S15 hold your breath | XL | A | 2 |
| A4 | S16 fly along, S18 under the rain of colours (S17 is done) | XL | A | 2 |
| A5 | S20 through the bridge, S21 33,615 drones and the finale | XL | A | 2 |
| B2 | S01 ember, S02 grains catch fire, `kits/ember` | XL | B | 2 |
| B3 | S03 the house, S05 string of crackers | L | B | 2 |
| B4 | S06 ground rat, S07 under the throne | XL | B | 2 |
| B5 | S08 castle of fire, S09 burning engraving | L | B | 2 |
| B6 | S11 metal in the flame | M | B | 2 |
| C3 | S04 "fire medicine", S19 the computer | M | C | 2 |
| C4 | S22 the ember that stays, S23 fireworks without a sound | L | C | 2 |
| C5 | S24 meteors, S25 midnight round the Earth, S26 home | XL | C | 2 |
| C6 | S27 sparkler, S28 the last ember | M | C | 2 |
| F0 | Final render, only after the owner has approved the draft film | L | each account once | 5 |

Version 0 of every kit works, so no card has to wait for another. Wave 1 first is only better, because every shot gets more beautiful by itself when a kit does.

| Wave | What happens | Who |
|---|---|---|
| 0 | T0 tells whether the machine can do the job | three accounts |
| 1 | kits, sound, words | A1 B1 C1 C2 C7, all at the same time |
| 2 | the 28 shots | A2 to A5, B2 to B6, C3 to C6, all at the same time |
| 3 | the draft film: `./tia film --preset draft --sound …`, `./tia flash`, a sheet. **The owner watches it** | whoever looks after the pull requests |
| 4 | the owner's remarks: the same card again, with the remarks in the prompt | the account that built the shot |
| 5 | F0: 1920×1080 | three accounts |
| 6 | voice, sound and words on the final clips, cover picture | one place, because the voice is private |

A merged card is not an approval of its picture. Only the owner approves, in own words.
The prompt of the owner names the card in its first line (`PHIẾU: A1`). Where it says more than the card, the prompt counts.
Letters only spread the seconds of the film evenly over three accounts; any account may take any free card.

## How every shot card works

Where texts disagree: `shot.json` decides times, camera and the spark; `SHOT.md` decides what is seen; the card decides the way; the storyboard shows place, size and rhythm, not detail.
What `SHOT.md` names and the storyboard does not draw (mist, needles, dust, fingers) is yours to add; what both show has to agree in place, size and time. Write a contradiction into your report.

1. `git fetch origin`. Is there a branch `tia-lua/<card>-…` already? Go on with it. Else `git switch -c tia-lua/<card>-<word> origin/main`. No folder `blender/tia-lua-1200-nam` there? Stop and tell the owner. Then `bash blender/tia-lua-1200-nam/setup.sh`.
2. `./tia brief sNN` for each of your shots, and `./tia sheet --shots sNN --per 9 --previs`: open the sheet, look at it. This is the framing and the timing you must keep. Then `docs/PIPELINE.md`.
3. **Blocks**: `shots/sNN/shot.py` with simple shapes in the right places, right sizes, right light. Compare with the storyboard, same seconds. Commit.
4. **Light**: only the lamps of the shot. If it is not beautiful with grey blocks, details will not save it. Commit.
5. **Detail**: what `SHOT.md` calls "Detail that sells it", then materials. Commit.
6. **Motion**: `./tia clip sNN --preset look`, step through it. Then `--preset draft`.
7. **Critic**: three stills at `--preset final`, opened at full size, against the eight points of "The bar" in `docs/LOOK.md`: write yes or no for each. Write down at least five faults as a stranger would, repair the worst, look again. Twice.
8. `./tia check`, `./tia check --shot sNN`, `./tia scope <CARD>`, `.venv/bin/ruff check .`; report; pull request.
9. `./tia share <CARD> <sheet> <three stills> <draft clip>`: the owner looks at them in the private repository. Put the links into the pull request and into your answer.

Commit and push after every step that works: a machine can stop, a branch stays. To go on later, start again with the same prompt; the agent finds the branch.

## Report (`tasks/reports/<card>.md`, English, one page)

What was built · the eight points of "The bar" with yes or no · each point of "Done when" with the second that proves it · seconds per picture for look, draft and final, and the machine (cores, memory) · what is still weak, worst first ·
requests written. No pictures.

## Requests (`tasks/requests/<card>-<topic>.md`)

For a file that is not yours: what you need, why, your workaround. Ten lines. The owner of the file deletes the request when it is done.
