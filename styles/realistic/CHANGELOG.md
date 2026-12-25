# REALISTIC changelog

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
