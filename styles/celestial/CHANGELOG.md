# CELESTIAL changelog

## 0.2.0 — Phase 01 revision round (approved by the owner on 2026-12-22)

- LUMI: the hood now closes under the chin with the face set inside its opening (the chin used to bulge out below
  the ring), gathered cloth at the tail, hands with thumbs. A petal mantle
  replaces the nine separate petals; capelet with shoulders and arm collision; skirt that drapes when sitting;
  foot-locked walk cycle.
- Clouds: `cumulus-clouds`, sculpted volumetric cumulus with baked sun depth, used in SF03, SF06, SF08,
  Prototype B (new default `cloudMode="sculpted"`) and the passage study. The painterly sky cumulus is now used
  only in SF01, because at low coverage it broke into small squiggles.
- Science: `leaf` secondary veins are smooth and taper (they were kinked by a per-point random bend);
  `anchored-labels` gained `reach` and explicit line breaks, and SF09–SF11 callouts now sit off the subject.
- Detail: weathered rock strata, terrace masonry, leaf-cluster canopies, furrowed bark, `ferns`.
- Light: SF05 side light, SF08 without the wash, light on LUMI in SF04.
- Render cost: grass, trees, islands, terrain and mountains keep their geometry across frames (`useStable`), and the
  grass density centre is fixed per shot in SF01, SF04 and SF05.
- Scenes: `golden-meadow-set` and `astral-ocean-set` extracted for reuse.
- Motion: `cloud-passage` transition, studies `Motion-LumiWalk` and `Motion-WorldPassage`.
- Every resource is still `experimental`.

## 0.1.0 — Phase 01 proposal (pending owner approval)

- First registered version of the pack: design tokens (6 worlds, 8 lighting presets, 10 material families,
  typography, motion), world/atmosphere system, post stack, environment kit, LUMI character, science models,
  editorial typography components.
- Demonstrations: Prototypes A/B/C (motion tests), hero frames SF01–SF12, LUMI turnaround and pose sheet,
  lighting board.
- Every resource is `experimental`. Nothing is approved or final until the owner approves Phase 01.
