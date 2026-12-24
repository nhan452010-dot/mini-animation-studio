# REALISTIC changelog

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
