# REALISTIC changelog

## 0.4.2

What two assistants who made the same shot each had to write for themselves (`docs/CLIPS.md`, last section):

- `tears.well_up`, `moves.hold_up` (a fruit in both hands), `moves.on_heart(turned=...)`, lines of different size in `signs.lettering`.
- `perform(blinks=None)`: the eyes stay open at the moment a joke needs them. `check.py` names hands below the subtitles.

## 0.4.1

Found while rendering the clip "Cấm cười" (`blender/cam-cuoi`) at full size:

- No slit of the empty scene between a bright slipper and its shadow when only the people are drawn again (`Scene._changed`).
- Light on skin has no green and pink dots any more on small hands and feet with few samples (`scene.even_skin`).
- Known: the lashes of a shut eye sink 1.5 mm into the skin, so in full sun a small laughing face looks blank. `blender/cam-cuoi/lids.py`
  draws the shut lid and the brows over finished pictures; a mend inside the library is still to be made.

## 0.4.0

What was good in the clip "Treo gì bán nấy", ready to be used again (`docs/CLIPS.md`, sample scene `sale`):

- 18 gestures (`people/moves.py`) that fit every body, 12 moods for comedy, `Person.perform` and `Person.eyes`.
- Framings, camera moves and light for faces (`shots.py`); price cards and phones with Vietnamese writing (`signs.py`).
- `market.stage` (the market with room for a story), `skiff`; boats: `move_to`, `glide`, `knock`, `without`, `put`.
- `render.py --preset look|draft|final`, `--jobs`, `--minutes`. `check.py` finds hands that miss or sink in, dark or hidden faces and boats
  that collide, and cuts out all faces and hands at full size; the rest is in `docs/CHECKLIST.md`.
- Water hyacinth keeps out of the hulls. Tâm's shirt no longer sinks in between his ribs.
- Two processes that start together no longer read each other's half-written files.

## 0.3.1

Found while making the first clip with the market and its people (`blender/treo-gi-ban-nay`):

- Rowers keep both hands on the crossbars of the oars, also when they turn to look at somebody (`Boat.row`).
- The upper arm turns along when a forearm is twisted far, so elbows of raised arms keep their thickness (`Motion.ease_elbows`).
- `Motion.late`: functions that place hands after everything else has moved.
- Noise for large meshes such as water is compiled, and lamps that light nothing are not denoised: scenes on the river render faster.

## 0.3.0

- The floating market of Cai Rang (`docs/FLOATING_MARKET.md`): five boats that ride the waves, 16 kinds of goods, sales poles, gear,
  river houses, palms and water hyacinth (`realkit/delta/`), `Scene.boat`, `Scene.hyacinth`, `Scene.person(on=boat)`, and the whole
  market in two calls. Rebuilt from the setting whose look the owner found close to the real place on 2026-12-22.
- Eight more people, palm-leaf hat, cap and checked scarf (khan ran), printed fabrics; people squat, row and hold things.
- Sample scene `market` with five cameras; sheets `river-houses`, `boats`, `goods`, `headwear`; self-test `blender/test_delta.py`.
- Scenes with many people: lighter clothes and skin for `detail=0`, no extra pass for heads that are small in the picture and plain
  skin without coloured dots on them. Haze no longer leaves specks on glass and thin edges.

## 0.2.0

- People who act (`docs/PEOPLE.md`): six invented characters with skeleton, simulated clothes, hair, 14 moods, 11 hand shapes,
  recorded and built-up movement, and lip sync from the studio's word timings for Vietnamese.
- `Scene.person`, `Scene.lamp` (soft film light) and motion blur of people; in front of a fixed camera only the part of the picture
  around people is rendered for every frame, heads with more samples. `render.py --clip` removes single-frame flicker (`steady.py`).
- Sample scene `greeting`; picture sheets `people`, `portraits`, `faces`, `hands`; self-test `blender/test_people.py`.

## 0.1.0

- First version of the style: Blender library `realkit` (buildings, trees, ground, water, skies, fire, smoke, props), clip renderer,
  contact sheets and ambience sounds, taken from the dragon film (`blender/dragon-raid`) and the floating market setting.
- Remotion side: `footage`, `film-title`, `film-subtitles`, sound identity, sample composition `Style-Realistic-Lakeside`.
- Leaves are modelled as folded ovals on side twigs instead of single diamonds, so trees and bushes hold up closer to the camera.
- Every resource is `experimental`: the owner has not reviewed the library yet.
