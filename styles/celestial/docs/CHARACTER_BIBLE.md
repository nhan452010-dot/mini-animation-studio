# CELESTIAL — Character Bible: LUMI

Status: **Phase 01 proposal, experimental, pending owner approval.** The model is a procedural prototype,
not a final character asset. Code: [`src/character/Lumi.tsx`](../src/character/Lumi.tsx),
[`geometry.ts`](../src/character/geometry.ts), [`poses.ts`](../src/character/poses.ts).
Boards: `Style-Celestial-Board-LumiTurnaround`, `Style-Celestial-Board-LumiPoseSheet`.

## 1. Role

LUMI is a small, silent guide who discovers the world with the viewer. LUMI never speaks and never explains:
it looks, reaches, flies and sits, and the editorial layer carries the words. LUMI gives every wide shot a
human scale and an emotional point of view.

Personality: curious, gentle, brave in small ways. Moves lightly; pauses to look at light.

## 2. Design

| Element | Design | Why |
|---|---|---|
| Silhouette | Pointed indigo hood whose tip curls back like a comma | Readable at 40 px tall; distinct from existing sky-game characters (no mask, no cape pattern) |
| Face | Round cream face, two dark oval eyes with a catchlight, no mouth | Expressive through head and body angle; avoids uncanny detail |
| Body | ≈ 1.0 m tall without the hood tip, ≈ 3.3 heads (hips 0.37 m, thigh 0.155, shin 0.15, upper arm 0.14, forearm 0.125) | Child-like but not a baby; legible poses |
| Clothing | Cream tunic with an amber sash, short indigo capelet, indigo leggings, brown boots | Warm/cool split mirrors the lighting rule |
| Wings | Nine amber petal-shaped cloth panels fanned from the back; tips glow softly | Botanical flight motif (life, growth), not a cape |
| Emblem | Small four-point star-seed on the capelet, emissive | "Knowledge as light"; glows brighter at discoveries |
| Companion | Optional orbiting mote of light (`showMote`) | Points the viewer's eye; can lead toward a subject |

## 3. Palettes

Four palettes (`LUMI_PALETTES`), one rig. Colours are sRGB hex.

| Palette | Hood | Tunic | Sash | Petals (base → tip) | Emblem | Use |
|---|---|---|---|---|---|---|
| dawn (default) | #2F3F78 | #F1E7D3 | #D9963F | #C46F32 → #FFCF85 | #FFE6A8 | Golden Dawn, Celestial Blue, Forest |
| astral | #3A2F6E | #E7E4F0 | #8C7FC4 | #6F86D0 → #DCE6FF | #CFF4FF | Astral Night |
| sanctuary | #E6D8BC | #F7F1E3 | #C89B4A | #D6AE5C → #FFF0C8 | #FFE9B0 | Ivory Sanctuary |
| crimson | #4A2448 | #F0E0CC | #E07A3C | #D9573F → #FFC27A | #FFD9A0 | Crimson Horizon |

## 4. Rig and poses

Procedural skeleton (hips, spine, neck, head, shoulders, elbows, wrists, thighs, knees, ankles, petal lift,
hood tail). Poses are plain data (`Pose`), so they blend and animate deterministically.

Pose sheet (10 poses + 2 palette variants, rendered): idle, walking, running, sitting, looking up,
discovering, flying, gliding, landing, reaching toward light; astral and sanctuary variants.
Walk and run are generated cycles (`walkPose(phase)`, `runPose(phase)`).

Secondary motion: petals and hood tip follow the wind with lag (motion tokens `fabric`), emblem glow and mote
orbit are frame-derived.

## 5. Consistency rules

- One rig and one scale for every shot. Never scale LUMI per shot to "fit"; move the camera instead.
- LUMI faces toward the light or the subject of the explanation, never toward the camera for long.
- In 9:16 wide shots LUMI occupies 3–12 % of frame height; in medium shots up to 35 %.
- Bank in flight through `pose.rootRoll`; the component has no roll prop by design.
- The emblem is LUMI's main light source. Petal-tip glow stays subtle in dawn and sanctuary (0.30–0.35) and
  is stronger in astral and crimson (0.6–0.9), where the scene is darker.

## 6. Known issues (honest)

| Issue | Seen in | Plan |
|---|---|---|
| Petals read like insect wings from straight front or back views | turnaround back view, SF06/SF08 flight | Phase 02: redesign wing layout (fewer, broader, overlapping panels; cloth simulation-like curvature) |
| The tunic is a rigid skirt: in the sitting pose it bunches into a sack shape | pose sheet "Ngồi" | Phase 02: skinned or deformable tunic |
| Hands are simple mitts | close-ups | acceptable at current framing; Phase 02 if close-ups are needed |
| Materials are matte physical with sheen; close up, the hood reads slightly smooth/clay-like | turnaround head detail | add fabric weave normal detail in Phase 02 |

These are design and asset tasks for Phase 02. Nothing here is final until the owner approves Phase 01.
