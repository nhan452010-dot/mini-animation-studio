# CELESTIAL — Phase 01 Report: Art Direction & Visual Development

Status: **revision round finished, resubmitted for owner review. Phase 01 is not approved yet. Phase 02 has not
started.**
Date: 2026-12-22 · Branch: `claude/project-thread-k7kfs9` · Self-assessed Visual QA: **86/100** (first
submission 79; approval needs ≥ 85)

## Summary

Phase 01 delivers an original celestial-fantasy Style Pack, registered in the studio: design tokens for six
worlds, eight lighting presets, ten material families, a Vietnamese type system and a motion language; LUMI
with turnaround and pose sheet; twelve 9:16 hero frames with AI-generation prompts; three prototypes; two motion
studies; six reference boards; thirteen motion clips; and documentation. Everything is a real render of procedural code; no
AI or external images were used because none were available.

The owner asked for a revision round after the first submission (79/100). The round is finished and the honest
self-score is now 86/100, one point above the approval threshold. No critical failure was found. Scores,
evidence and the remaining gaps are in [VISUAL_QA.md](VISUAL_QA.md).

## Deliverables

| # | Brief item | Status | Where |
|---|---|---|---|
| 1 | Audit | done | [ART_BIBLE.md](ART_BIBLE.md) §1, [PHASE_01_PLAN.md](PHASE_01_PLAN.md) |
| 2 | Research: retain / adapt / avoid | done | ART_BIBLE §2 |
| 3 | Visual DNA | done | ART_BIBLE §3 |
| 4 | Six worlds | done | ART_BIBLE §4, tokens `worlds`, board `Style-Celestial-Board-Worlds` |
| 5 | LUMI turnaround + 10-pose sheet | done | [CHARACTER_BIBLE.md](CHARACTER_BIBLE.md), boards `…-LumiTurnaround`, `…-LumiPoseSheet` |
| 6 | 12 hero frames SF01–SF12 + AI prompts | done (renders, not AI art) | `compositions/heroes/`, [HERO_FRAME_PROMPTS.md](HERO_FRAME_PROMPTS.md) |
| 7 | Lighting system, 8 setups, target vs validated | done | ART_BIBLE §5, tokens `lighting` (`artisticTarget`, `usedIn`), board `…-Lighting` |
| 8 | 10 material families + board | done | ART_BIBLE §6, tokens `materials`, board `…-Materials` |
| 9 | Vietnamese typography system | done | ART_BIBLE §7, tokens `typography`, board `…-Typography` |
| 10 | Motion language + studies | done (13 clips) | ART_BIBLE §8; VISUAL_QA §3 |
| 11 | Prototypes A, B, C | done | below |
| 12 | Docs: ART_BIBLE, CHARACTER_BIBLE, VISUAL_QA, PHASE_01_REPORT, DESIGN_TOKENS, ASSET_MANIFEST | done | `docs/`, `tokens/` |
| 13 | Honest QA | done | [VISUAL_QA.md](VISUAL_QA.md) |
| 14 | Final review, commit, STOP | done; stopping here | this file |

Also delivered (studio V2.0 integration): CELESTIAL registered as a Style Pack (`style.json`, `index.ts`,
`styles/index.ts`), 57 resources declared as `experimental`, compositions grouped under "Styles" in the studio.

## Revision round: what changed

| Planned fix (first VISUAL_QA §4) | Result |
|---|---|
| LUMI wings and sitting tunic | nine separate petals replaced by one scalloped mantle that never cuts the arms; skirt drapes when seated; the hood was also rebuilt to close under the chin, and hands got thumbs |
| SF08 cloud towers | new `CumulusClouds`: billow volumes baked once with sun depth, raymarched with self-shadowing and silver lining; also used in SF03, SF06, Prototype B, the boards and the passage |
| Close-range rock, canopies | weathered strata and grain on cliffs, leaf-cluster canopies, furrowed bark, ferns |
| Walk and transition studies | study D (LUMI walks a footpath, feet locked to the ground) and study E (one unbroken flight through a cloud from Golden Dawn to Astral Night) |
| SF05 and SF01 light | SF05 side light, block masonry; SF01 lower haze, clearer ridges |

Found and fixed along the way: squiggly sky clouds, kinked leaf veins, callouts printed over the science models,
moiré and shadow acne in SF05, half-disc stars, and geometry that was rebuilt on every frame (a Codex review
finding). The full list with causes is in VISUAL_QA §3.

## Prototypes and motion studies

### A — Golden Meadow (`Style-Celestial-ProtoA-GoldenMeadow`, also SF01)

- Tests: terrain, 420k-blade wind-blown grass, low sun, aerial perspective, LUMI cloth, camera drift.
- Motion test: 120 frames, 720×1280, 240.4 s, technical QA PASS.
- Versus concept: backlit translucent grass and warm light land the "hopeful dawn" brief. Grass fills half the
  frame and LUMI is small.
- Phase 02: grass LOD by distance.

### B — Cloud Kingdom (`Style-Celestial-ProtoB-CloudKingdom`)

- Tests: raymarched cloud sea, floating islands, flight, and three answers for near clouds. Sculpted cumulus
  volumes won; lobe clusters looked like smooth mounds close up and stay available only for comparison.
- Motion test: 120 frames, 231.7 s, PASS.
- Versus concept: scale, depth and near billows now work. The cloud sea right under the camera is still soft.
- Phase 02: cheaper cloud raymarching for long shots.

### C — Celestial Science (`Style-Celestial-ProtoC-CelestialScience`, also SF09)

- Tests: β-D-glucopyranose from RDKit coordinates as luminous glass, build-up animation, anchored labels,
  editorial block with a real-subscript equation.
- Motion test: 120 frames, 53.2 s, PASS.
- Versus concept: accurate, legible and on-style; atoms read slightly glossy.
- Phase 02: matte-glass atom variant, reusable reaction/transform timeline (bond break/form).

### D — LUMI walk (`Style-Celestial-Motion-LumiWalk`)

- Tests: foot-locked walk (travel is derived from the stride, so feet do not slide), glance and blink layered on
  top, tracking camera, footpath. 120 frames, 240.7 s, PASS.
- Phase 02: run cycle with the same foot lock, start/stop and turn.

### E — World passage (`Style-Celestial-Motion-WorldPassage`)

- Tests: transition without a visible cut. One guiding light and one forward flight enter a cloud in Golden Dawn
  and leave it in Astral Night; the world changes under full cover. 180 frames, 249.0 s, PASS.
- Phase 02: the same passage between the other worlds.

## Render performance (measured on 4 vCPU, no GPU)

| Output | Time |
|---|---|
| Full-size hero stills (1440×2560) | 1.2 s (SF12, 2D) to 14.1 s (SF06); most 4–12 s |
| Reference boards (1440×2560) | 1–14 s |
| Motion clips 720×1280, 90–180 frames | 7.1 s to 249.0 s (table in VISUAL_QA §3) |

A 60 s video at full size is feasible but slow on this machine: at the full-size still times, 1 800 frames take
roughly 2–7 hours depending on the shots. A GPU render host or per-shot LOD is recommended before production.

## How the work was done

- First submission: Codex had not done Phase 01; work resumed from the paused branch and merged the latest `main`
  (QA, CI, typography, assets). PR #12.
- Revision round: approved by the owner on 2026-12-22, scoped to VISUAL_QA §4 of the first submission.
- New reusable pieces of the round: `cumulus-clouds`, `ferns`, petal mantle, foot-locked locomotion, cloud
  passage transition, `golden-meadow-set`, `astral-ocean-set`. The pack now declares 57 resources.

## Limitations (honest)

- No AI image generation: concepts exist as renders plus written prompts only.
- The score is a self-assessment, only one point above the threshold.
- LUMI has no finger poses or facial animation beyond the blink, and no cloth weave in extreme close-up.
- No in-scene run; outside the passage study, camera moves are slow drifts; cloth is procedural, not simulated.
- The cloud sea directly under the camera is soft; SF03 light is slightly flat and paler than SF06.
- Lighting presets are not yet "one preset fits all shots": every hero frame uses overrides (recorded in tokens).
- `overcastAtmospheric` has only been rendered on the lighting board.
- Thin grass blades show stair-stepped edges in the half-size clips (SF05, LUMI walk).
- Heavy shots are slow on a machine without a GPU. In grass scenes one software-GL thread runs at 100 % while the
  other cores wait, so more render workers do not help; drawing fewer, larger grass instances is worth testing first.

## Recommendations

1. **Approve Phase 01** if the look in the hero frames and clips is the look the owner wants; the remaining gaps
   are production work rather than direction.
2. Then Phase 02: final LUMI asset (finger and face poses, cloth detail, run), shot and camera presets,
   transitions between all worlds, render-cost work, and a first 15–30 s test video.

## Decision needed from the owner

Approve Phase 01, or name what still has to change. Phase 02 will not start without explicit approval.
