# CELESTIAL — Visual QA (Phase 01)

Status: self-assessment by the Phase 01 author after the revision round, 2026-12-22.
**The owner has final authority.** Everything scored here was rendered and inspected in this round; file names
point to the renders.

## Result

| | |
|---|---|
| **Score** | **86 / 100** (first submission: 79) |
| Band | 85–89: approved with minor improvements. **Only one point above the threshold** |
| Critical failures | none found |
| Technical QA | all 13 motion clips PASS `npm run qa` (format, black, frozen, global/local/colour flicker, discontinuity) |

How the score was set: each category keeps its first-round score unless a weakness listed there was fixed and the
fix is visible in a new render. Categories with no clear new evidence were not raised. The author scored its own
work, so read 86 as "about 84 to 88". The most debatable points are listed under §1.

## 1. Rubric

| Category | Max | First | Now | Evidence (renders) | What still holds it back |
|---|---:|---:|---:|---|---|
| Art Direction Consistency | 15 | 13 | **13** | 12 hero frames, 13 clips and 6 boards share one atmosphere model, grade, light logic and LUMI (contact sheet) | SF06 is the most saturated frame of the set and SF03, in the same world, is much paler; SF12 is 2D by design |
| Original Visual Identity | 10 | 8 | **8** | LUMI's petal mantle replaces the insect-like petals; ring, sanctuary and editorial science vocabulary; no copied asset (ASSET_MANIFEST) | Cloud seas, floating islands and a small caped flyer stay close to the reference genre |
| Cinematic Composition | 15 | 12 | **13** | SF08 has a clear flight silhouette against lit towers; SF06 has foreground billows; SF05 is asymmetrical with a side-lit ring | SF01 gives half the frame to grass; most shots place LUMI small and off to one side |
| Lighting and Color | 15 | 12 | **13** | SF08 no longer washed out; SF05 modelled by side light with cast shadows; SF02 rock reads as a silhouette | SF03 light is soft and slightly flat; `overcastAtmospheric` used only on the board |
| Environmental Depth | 10 | 8 | **9** | Sculpted cumulus near and far in SF03, SF06, SF08 and Prototype B; far ridges separate in SF01 | The cloud sea right under the camera is still soft (SF02, SF08) |
| Geometry and Materials | 10 | 7 | **8** | Weathered strata (SF03, SF06), block masonry (SF05), leaf-cluster canopies and bark (SF04), smooth tapered leaf veins (SF11) | SF04 trunk detail lost in mist; SF05 blocks regular; SF07 rings are simple lines; LUMI's cloth has no weave in extreme close-up |
| Character Consistency | 5 | 4 | **5** | One rig and scale everywhere; sitting tunic drapes; mantle continuous from every side; the hood closes under the chin and the face sits inside it; hands have thumbs (turnaround, pose sheet) | No finger or facial animation beyond the blink |
| Motion Quality | 10 | 7 | **8** | 13 clips against 5; foot-locked walk with a tracking camera; an unbroken world-to-world passage with a rising, falling camera | No in-scene run; outside the passage, camera moves are slow drifts; cloth is procedural, not simulated |
| Mobile Readability | 5 | 4 | **5** | Callouts in SF09, SF10 and SF11 moved off the subject; video text ≥ 38 px @1440 (34 px caps kicker is the one exception); bottom 440 px clear; checked at 720×1280 | Board metadata text is small (boards only) |
| Technical Feasibility | 5 | 4 | **4** | Every frame renders on a 4-vCPU machine with no GPU; stills 1–14 s at full size; CI-tested Style Pack | Heavy shots cost about 1.5–2.5 s per frame at half size: a 60 s video takes an hour or more as a preview and several hours at full size |
| **Total** | **100** | **79** | **86** | | |

Most debatable points: Composition 13 (a stricter reviewer could stay at 12 because LUMI is small in most frames),
Mobile Readability 5, and Motion Quality 8 (a stricter reviewer may want a run and a livelier camera first).

## 2. Critical-failure checklist

| Failure condition | Status | Evidence |
|---|---|---|
| Inconsistent art direction | not found | contact sheet; worlds and lighting boards |
| Copyrighted assets reproduced | not found | ASSET_MANIFEST.json: no external images, textures, models or audio |
| Plastic-looking materials | not found (molecule atoms slightly glossy, noted) | material board |
| Environments without intentional composition | not found | hero frames |
| Inconsistent character proportions | not found | turnaround, pose sheet; one rig and scale |
| Unreadable typography | not found | typography board; SF09–SF12 |
| Significant rendering artifacts | none in the final renders; several were found and fixed (§3) | full-size stills, sampled clip frames |
| Severe flicker or discontinuities | none | `npm run qa` PASS on all 13 clips |
| Misleading scientific content | not found | on-screen disclaimers in SF10/SF11; facts listed in HERO_FRAME_PROMPTS.md |
| Claims not backed by renders | none: every claim cites a render | this file |
| Sparse low-poly look | not found | hero frames |

## 3. Technical QA (automated, `core/qa`)

Command: `npm run qa -- <video> --expect 720x1280@30 --style celestial`. Render times are for 720×1280 on
4 vCPU without a GPU, concurrency 2; stills were sometimes rendered at the same time, so they are upper bounds.

| Clip | Frames | Render time | Result |
|---|---:|---:|---|
| Prototype A: Golden Meadow | 120 | 240.4 s | PASS |
| Prototype B: Cloud Kingdom | 120 | 231.7 s | PASS |
| Prototype C: Celestial Science | 120 | 53.2 s | PASS |
| Study D: LUMI walk | 120 | 240.7 s | PASS |
| Study E: World passage | 180 | 249.0 s | PASS |
| SF03: Floating Islands | 90 | 179.4 s | PASS |
| SF04: Enchanted Forest | 90 | 220.8 s | PASS |
| SF05: Ancient Sanctuary | 90 | 135.1 s | PASS |
| SF06: Celestial Waterfall | 90 | 227.6 s | PASS |
| SF07: Astral Ocean | 90 | 48.1 s | PASS |
| SF08: Flight Through Light | 90 | 135.8 s | PASS |
| SF11: Living Energy | 90 | 43.3 s | PASS |
| SF12: Editorial Motion | 150 | 7.1 s | PASS |

Prototype A, the LUMI walk, SF04 and SF05 were rendered again after the geometry cache fix below. The other clips are
from just before it; the fix does not change their picture (new SF03 and SF06 stills match the old ones at 50 dB PSNR).

Defects found by inspection in this round, and their fixes:

| Defect | Cause | Fix |
|---|---|---|
| Near clouds looked like smooth paper mounds (Prototype B) | lobe clusters are too simple close up | baked cumulus volumes (`CumulusClouds`) |
| Small white squiggles in the blue skies | painterly sky cumulus breaks up at low coverage | removed from every shot except SF01 |
| Dark, evenly spaced lines on the cliffs | bedding relief too sharp and regular | wider ledges, varied bed thickness, beds that weather out |
| Glowing "lava" veins on the SF02 rock | rim light plus bump against a grazing sun | lower `rim` and `rockBump` in that shot |
| Bond stubs sticking out of tiny atoms during the molecule build-up | bonds grew at full thickness from the first frame | bonds start later and thicken as they grow |
| Half-covered highlight unreadable for a few frames (SF12) | dark text before the gold swipe arrived | the swipe carries its own dark text |
| Kinked leaf veins (SF11) | a random bend drawn for every point of a vein | one bend per vein, tapered tubes |
| LUMI's chin bulged out below the hood opening, which read as goggles | face larger than the hood | closed hood, smaller face set inside the opening |
| Callouts printed over atoms and grana (SF09, SF10) | fixed leader length | `reach`, new placement, explicit line breaks |
| Reaction arrow below the formula line (SF09) | baseline alignment | arrow on the formula axis, conditions above it |
| About 0.3 % of the grass blades replaced on every frame (SF01, SF04, SF05); too few to notice in the clips | the density centre followed the camera, which re-seeded part of the field | fixed density centre per shot; clips and stills rendered again |
| Grass, trees, rock and terrain rebuilt on every frame (first seen in the ferns by the Codex review of PR #15) | array props are new objects on every render, which broke the caches | `useStable` keeps one reference; the LUMI walk clip went from 349 s to 241 s |
| Moiré and shadow acne (SF05); stars cut into half discs | sub-pixel joints, shadow bias; star cells | joint fade, normal bias; stars kept inside cells |

First-round defect, still fixed: local flicker on the SF07 water, caused by a 2-triangle water plane 4 km wide
whose interpolated coordinates jittered under near-plane clipping. The plane is now subdivided 256×256.

## 4. What would raise the score further (not required for approval)

| Improvement | Category |
|---|---|
| Cloth weave on LUMI, finger poses, small facial cues | Materials, Motion |
| In-scene run and one or two bolder camera moves (orbit, crane, reveal) | Motion |
| Bring SF03 and SF06 to one saturation level; stronger key light in SF03 | Consistency, Lighting |
| Billow detail in the cloud sea right under the camera | Depth |
| Render cost: grass and cloud LOD, or a GPU render host | Feasibility |

These fit Phase 02 (final character asset, shot presets, render cost) or a further Phase 01 pass, as the owner
prefers.

## 5. Per-frame notes

| Frame | Verdict | Note |
|---|---|---|
| SF01 Golden Meadow | strong | backlit grass, hood and mantle; grass fills half the frame |
| SF02 Ocean of Clouds | strong | best mood of the set; near cloud sea soft |
| SF03 Floating Islands | good | layered depth, natural cliff; light slightly flat |
| SF04 Enchanted Forest | strong | shafts, mist, ferns; trunk detail lost in haze |
| SF05 Ancient Sanctuary | good | side light and masonry; blocks regular |
| SF06 Celestial Waterfall | strong | cliff, water and billows; most saturated blue |
| SF07 Astral Ocean | strong | reflection and crystals; rings simple |
| SF08 Flight Through Light | strong | silver-lined towers, clear flight silhouette |
| SF09 Celestial Molecule | strong | RDKit geometry, callouts clear of the atoms |
| SF10 Microscopic Universe | good | structure and scale bar correct; simplified on purpose |
| SF11 Living Energy | strong | transmitted light, smooth veins |
| SF12 Editorial Motion | strong | type system, verified facts, clean motion |
