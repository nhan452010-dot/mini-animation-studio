# CELESTIAL — Phase 01 Report: Art Direction & Visual Development

Status: **submitted for owner review. Phase 01 is not approved yet. Phase 02 has not started.**
Date: 2026-12-22 · Branch: `claude/project-thread-k7kfs9` · Self-assessed Visual QA: **79/100** (needs ≥ 85)

## Summary

Phase 01 delivers an original celestial-fantasy Style Pack, registered in the studio: design tokens for six
worlds, eight lighting presets, ten material families, a Vietnamese type system and a motion language; LUMI
with turnaround and pose sheet; twelve 9:16 hero frames with AI-generation prompts; three prototypes with
motion tests; four reference boards; and documentation. Everything is a real render of procedural code; no
AI or external images were used because none were available.

The honest self-score is 79/100, in the "revision required" band. No critical failure was found. The gaps
and a concrete revision plan are in [VISUAL_QA.md](VISUAL_QA.md) §4.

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
| 10 | Motion language + studies | done (5 studies) | ART_BIBLE §8; VISUAL_QA §3 |
| 11 | Prototypes A, B, C | done | below |
| 12 | Docs: ART_BIBLE, CHARACTER_BIBLE, VISUAL_QA, PHASE_01_REPORT, DESIGN_TOKENS, ASSET_MANIFEST | done | `docs/`, `tokens/` |
| 13 | Honest QA | done | [VISUAL_QA.md](VISUAL_QA.md) |
| 14 | Final review, commit, STOP | done; stopping here | this file |

Also delivered (studio V2.0 integration): CELESTIAL registered as a Style Pack (`style.json`, `index.ts`,
`styles/index.ts`), 51 resources declared as `experimental`, compositions grouped under "Styles" in the studio.

## Prototypes

### A — Golden Meadow (`Style-Celestial-ProtoA-GoldenMeadow`, also SF01)

- Tests: terrain, 420k-blade wind-blown grass, low sun, aerial perspective, LUMI cloth, camera drift.
- Motion test: 120 frames, 720×1280, 322.7 s, technical QA PASS.
- Versus concept: backlit translucent grass and warm haze land the "hopeful dawn" brief. Haze is heavy at
  the top of frame, distant ridges are faint, and LUMI is small.
- Limitation: the slowest prototype per frame because of grass density.
- Phase 02: grass LOD by distance, ridge silhouettes with more value contrast, a meadow walk test.

### B — Cloud Kingdom (`Style-Celestial-ProtoB-CloudKingdom`)

- Tests: raymarched volumetric cloud sea plus near lobe clouds (hybrid), floating islands, flight.
- Motion test: 120 frames, 127.1 s, PASS.
- Versus concept: scale and depth work; the far cloud sea is convincing. Near lobe clouds look flat at close
  range and the near sea lacks billow detail. The same island and cloud kit later built SF02, SF03, SF06, SF08.
- Phase 02: higher-detail near cloud volume (or baked cloud impostors), island close-up detail.

### C — Celestial Science (`Style-Celestial-ProtoC-CelestialScience`, also SF09)

- Tests: β-D-glucopyranose from RDKit coordinates as luminous glass, build-up animation, anchored labels,
  editorial block with a real-subscript equation.
- Motion test: 120 frames, 72.9 s (re-rendered after raising label sizes to the 38–42 px minimum), PASS.
- Versus concept: accurate, legible and on-style; atoms read slightly glossy.
- Phase 02: matte-glass atom variant, reusable reaction/transform timeline (bond break/form).

## Render performance (measured on 4 vCPU, no GPU)

| Output | Time |
|---|---|
| Full-size hero stills (1440×2560) | 0.8 s (SF12, 2D) to 22.4 s (SF08); most 3.4–13 s |
| Reference boards (1440×2560) | 0.8–12 s |
| Motion tests 720×1280, 90–150 frames | 7.6 s (SF12) to 322.7 s (Proto A) |

A 60 s video at full size is feasible but slow on this machine for heavy shots (≈ 11 h for SF08-type
frames). A GPU render host or per-shot LOD is recommended before production.

## What changed this session (since the 2026-12-21 pause)

- Codex had not done Phase 01; work resumed from the paused branch and merged the latest `main` (QA, CI,
  typography, assets).
- Hero frames SF02–SF08, SF10–SF12 built; SF01/SF09 are the prototype scenes.
- New reusable pieces: waterfall + mist, light trail, astral water, crystals, sanctuary kit, archipelago
  scene, chloroplast, leaf, anchored labels (with plates), editorial block (with scrim), lobe clouds that can
  follow scene light, volumetric "towers" profile.
- Technical QA caught a local flicker in SF07; fixed at the root (see VISUAL_QA §3).
- Token statuses corrected: earlier "validated in …" labels did not match the values actually used in shots.
  Presets now state what was rendered and list the per-shot overrides.

## Limitations (honest)

- No AI image generation: concepts exist as renders plus written prompts only.
- Close-range material detail (rock faces, canopies) and the near cloud sea are below a premium cinematic bar.
- LUMI's wings and sitting cloth need design work (CHARACTER_BIBLE §6).
- Motion coverage is five short studies; no locomotion-in-scene or transition study yet.
- Lighting presets are not yet "one preset fits all shots": every hero frame uses overrides (recorded in tokens).
- `overcastAtmospheric` has only been rendered on the lighting board.

## Recommendations

1. **Revision round inside Phase 01** (VISUAL_QA §4) to reach ≥ 85, then re-score with new renders.
2. After approval, Phase 02: production animation engine for CELESTIAL (timeline, shot presets, transitions),
   final LUMI asset, LOD and render-cost work, and a first 15–30 s test video.

## Decision needed from the owner

Approve Phase 01 as it stands, or run the proposed revision round first. Phase 02 will not start without
explicit approval.
