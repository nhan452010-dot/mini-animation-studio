# CELESTIAL — Hero frames SF01–SF12 and AI-generation prompts

Status: Phase 01 proposal, pending owner approval · 2026-12-22

## Read this first

- **Every image listed here is a real Three.js / Remotion render** of a composition in this repository.
  No image-generation tool was available in Phase 01, so none of these frames is AI art and none should be
  presented as such.
- The **AI prompts** are written for later concept exploration (Midjourney, SDXL, Flux, Firefly or similar).
  They describe the intended frame, which is sometimes more ambitious than the render. Where a render falls
  short of its concept, the gap is listed under "Render vs concept".
- Prompts never name an existing game, studio or artist. LUMI is described by its own design so that a
  generator does not drift toward an existing character.
- Render command (full size): `node styles/celestial/scripts/render.mjs still <id> <frame> out/heroes --scale=1`.
  Curated copies: `docs/evidence/celestial/heroes/` (repository) and
  `/mnt/project-files/celestial-phase01/evidence/heroes/` (project files).

Shared suffix for every prompt (append it):

> vertical 9:16 composition, 1440×2560, cinematic soft painterly 3D, luminous atmospheric perspective, gentle
> bloom, filmic tone mapping, delicate film grain, original world, no text, no logos, no watermark

Shared negative prompt:

> photorealistic skin, plastic look, glossy toy material, low-poly, flat shading, harsh black shadows, neon
> oversaturation, cluttered frame, extra limbs, distorted hands, text artifacts, watermark, logo, existing game
> characters, copyrighted characters, anime fan art

LUMI, in one line (use whenever LUMI appears):

> LUMI, a small original child-like traveller with a deep-indigo pointed hood whose tip curls back like a comma,
> a round cream face with two dark oval eyes and no mouth, a cream tunic with an amber sash, a short indigo
> capelet with a tiny glowing four-point star-seed emblem, and an amber cloth mantle shaped like five broad
> overlapping petals that hangs down the back and fans open in flight

---

## SF01 — Golden Meadow / Đồng cỏ bình minh

| | |
|---|---|
| World | Golden Dawn (W01), preset `goldenSunrise` |
| Render | `Style-Celestial-SF01-GoldenMeadow` frame 119 (alias of Prototype A) |
| Intent | Hope and first discovery: the opening image of a video. |
| Composition | LUMI small on the right third, back three-quarter, looking toward a low sun on the left; grass foreground occupies the bottom 40 %. |
| Lighting | Sun 9° elevation, warm key from behind-left, lavender shade, sun-tinted haze. |

**Prompt:** A vast rolling meadow of tall golden grass at sunrise, a low warm sun on the left horizon, ivory
cumulus clouds drifting over distant blue ridges, LUMI standing knee-deep in the grass on the right third,
seen from behind, hood tip lifted by the wind, backlit grass tips glowing translucent amber, lavender shadows,
soft aerial haze, sense of hope and beginning.

**Render vs concept:** backlit grass, hood and mantle land the brief. The grass is still busy at full size; the
ridges now separate from the sky but stay simple shapes.

## SF02 — Ocean of Clouds / Biển mây hoàng hôn

| | |
|---|---|
| World | Crimson Horizon (W05), preset `sunset` |
| Render | `Style-Celestial-SF02-OceanOfClouds` frame 45 |
| Intent | Climax and solitude: a lone figure above an endless cloud sea. |
| Composition | LUMI sitting on a small mossy rock spire in the lower third; sun just above the cloud horizon; floating islands as silhouettes at different depths. |
| Lighting | Sun 3.5°, grazing red-orange; violet cloud shadows; rose sky. |

**Prompt:** An endless sea of soft volumetric clouds at sunset, the sun touching the cloud horizon, rose and
apricot sky fading to violet above, LUMI sitting alone on the top of a small floating rock pillar covered in
russet moss, distant floating islands as soft violet silhouettes, long warm light grazing the cloud tops,
quiet and grand.

**Render vs concept:** cloud sea near the camera is soft and lacks billow detail; the near rock reads as a
dark, folded silhouette without fine surface detail.

## SF03 — Floating Islands / Quần đảo bay

| | |
|---|---|
| World | Celestial Blue (W02), preset `softDaylight` |
| Render | `Style-Celestial-SF03-FloatingIslands` frame 45 |
| Intent | Exploration and scale. |
| Composition | A hero island with trees and a waterfall upper centre; LUMI gliding toward it in the lower right; smaller islands frame the sides; cloud sea below. |
| Lighting | Sun 18°, side-lit from the left so the rock strata read; bright blue sky. |

**Prompt:** A majestic floating island with a grove of rounded trees on top and a thin waterfall pouring off
its edge into a sea of white clouds far below, layered rock strata and hanging rock spires under the island,
smaller floating islands at different distances, LUMI gliding toward it with petal mantle spread, crisp blue
sky with small cumulus, sunlight from the side.

**Render vs concept:** volumetric cumulus banks now give the sea real billows; keel strata read as weathered
beds; the waterfall is thin at this distance.

## SF04 — Enchanted Forest / Rừng huyền bí

| | |
|---|---|
| World | Enchanted Forest (W03), preset `forestFiltered` |
| Render | `Style-Celestial-SF04-EnchantedForest` frame 45 |
| Intent | Life and mystery. |
| Composition | Eye-level, tall trunks rising out of frame; LUMI small in a clearing, reaching toward a shaft of light. |
| Lighting | High sun filtered by the canopy, god rays through mist, green-gold palette. |

**Prompt:** A deep enchanted forest of tall slender trees with layered leafy canopies, misty air, shafts of
warm sunlight falling through gaps in the canopy onto a soft green grass clearing, LUMI small in the clearing
reaching up toward a light shaft, floating golden motes, quiet wonder, green and gold palette.

**Render vs concept:** leaf clusters, ferns and furrowed bark give the forest detail; the fern patches in the
mid-ground read as low mounds, and trunk detail is mostly lost in the mist.

## SF05 — Ancient Sanctuary / Thánh đường ngà

| | |
|---|---|
| World | Ivory Sanctuary (W06), preset `celestialIllumination` |
| Render | `Style-Celestial-SF05-AncientSanctuary` frame 45 |
| Intent | Clarity and resolution: a place for conclusions. |
| Composition | Circular terraced platform, fluted ivory columns, a ring gate framing a glowing orb above a pedestal; LUMI on the steps looking up. |
| Lighting | Bright high sun, pale blue sky, ivory haze. |

**Prompt:** An original ancient sanctuary of ivory stone on a high plateau above the clouds, circular terraces
leading up to a ring-shaped gate, fluted columns with some broken tops and fallen drums, fine gold inlay, a
small glowing golden orb floating above a pedestal inside the ring, LUMI standing on the steps looking up,
pale sky, calm luminous haze, generous negative space at the top for a title.

**Render vs concept:** side light models the ring, columns and block-built steps. The masonry pattern is
regular, and the foreground grass strip is simple.

## SF06 — Celestial Waterfall / Thác nước thiên giới

| | |
|---|---|
| World | Celestial Blue (W02), preset `softDaylight` |
| Render | `Style-Celestial-SF06-CelestialWaterfall` frame 45 |
| Intent | Motion and energy. |
| Composition | Close to the island lip; waterfall curtain falls from the upper right into mist; LUMI glides past it in the middle left. |
| Lighting | Side sun; forward-scattered light in the water and mist. |

**Prompt:** A waterfall pouring from the edge of a floating island, the water breaking into strands and
drifting mist as it falls toward a cloud sea far below, LUMI gliding past the falling water with petal mantle
open, sunlight glowing through the spray, rounded trees on the island lip, blue sky.

**Render vs concept:** weathered cliff, water curtain, cumulus sea and near billows all read. The mist where the
fall lands is a soft puff rather than spray.

## SF07 — Astral Ocean / Đại dương tinh tú

| | |
|---|---|
| World | Astral Night (W04), preset `moonlight` |
| Render | `Style-Celestial-SF07-AstralOcean` frame 45 |
| Intent | Infinity and contemplation. |
| Composition | LUMI standing on mirror-still water, looking up at two vast luminous rings in a starry sky; crystal clusters on both sides; reflection fills the bottom. |
| Lighting | Cool moon key, cyan rim, emissive crystals and rings. |

**Prompt:** A vast mirror-still ocean at night reflecting a dense star field and the milky way, two enormous
thin luminous rings hanging in the sky, clusters of glowing pale-blue crystals rising from the water, LUMI
standing on the water surface looking up, soft ripple rings spreading from its feet, deep indigo and cyan
palette, silent and infinite.

**Render vs concept:** the sky rings are thin line-art and could carry more structure; water and crystals are
among the strongest elements of the set.

## SF08 — Flight Through Light / Bay xuyên ánh sáng

| | |
|---|---|
| World | Golden Dawn (W01), preset `goldenSunrise` |
| Render | `Style-Celestial-SF08-FlightThroughLight` frame 45 |
| Intent | Freedom and momentum. |
| Composition | Camera tracks beside LUMI, near profile; LUMI glides away from the low sun toward a wall of towering cumulus on the right, trailing light. |
| Lighting | Low warm sun behind LUMI, silver-lined volumetric towers with violet shade, golden cloud sea. |

**Prompt:** LUMI gliding across frame away from a low golden sun, past towering back-lit cumulus clouds with
bright silver edges and violet shaded sides, arms open and petal mantle spread, a thin ribbon of light trailing
behind, a golden cloud sea below, warm haze, sense of speed and freedom, side tracking view.

**Render vs concept:** the towers are sculpted volumes with real shading and silver lining, and the flight
silhouette reads. The cloud sea in the foreground is softer than the towers.

## SF09 — Celestial Molecule / Phân tử glucose

| | |
|---|---|
| World | Astral Night palette, preset `scientificMacro` |
| Render | `Style-Celestial-SF09-CelestialMolecule` frame 100 (alias of Prototype C) |
| Intent | Science made luminous, accurate first. |
| Composition | β-D-glucopyranose in chair conformation (RDKit coordinates) upper half; two anchored labels; editorial block with the photosynthesis equation in the lower safe area. |
| Lighting | Neutral-cool macro key, inner glow in the atoms. |

**Prompt:** A single glucose molecule in its chair conformation floating in a deep blue starfield, atoms as
softly glowing glass spheres (carbon dark grey, oxygen coral red, hydrogen white) joined by translucent bonds,
gentle inner light, scientific accuracy, elegant editorial space below for a title and an equation.

**Render vs concept:** atoms can read slightly glossy; geometry is chemically correct (RDKit ETKDG + MMFF).

## SF10 — Microscopic Universe / Vũ trụ vi mô

| | |
|---|---|
| World | Enchanted Forest palette on a deep green ground, preset `scientificMacro` |
| Render | `Style-Celestial-SF10-MicroscopicUniverse` frame 80 |
| Intent | Scale shift into the cell. |
| Composition | Cut-away chloroplast diagonal through the frame: double membrane, grana stacks, stroma lamellae, starch grains; four labels; a model-true 2 µm scale bar. |
| Lighting | Translucent membranes with fresnel rim; soft green glow. |

**Prompt:** A cut-away view of a single plant chloroplast floating in a dark green void, translucent double
outer membrane, stacks of green thylakoid discs (grana) connected by thin lamellae, a few pale starch
grains, tiny ribosome dots, soft bioluminescent rim light, scientific illustration quality, calm and precise.

**Render vs concept:** structure counts are simplified (stated on screen); labels and scale bar are correct
for the model.

## SF11 — Living Energy / Năng lượng sống

| | |
|---|---|
| World | Enchanted Forest (W03), preset `forestFiltered` |
| Render | `Style-Celestial-SF11-LivingEnergy` frame 80 |
| Intent | Energy flow in a living leaf. |
| Composition | One back-lit leaf fills the upper two thirds diagonally; glowing points travel along the veins toward the midrib; three plated labels; editorial block over a soft scrim. |
| Lighting | Sun behind the leaf (transmitted light), bokeh forest highlights. |

**Prompt:** A single fresh green leaf backlit by the sun, light shining through the leaf blade revealing a
fine network of veins and cells, tiny glowing golden points flowing along the veins toward the midrib and
stem, soft green-gold bokeh of a forest behind, macro photography feeling but painterly, alive and warm.

**Render vs concept:** secondary veins now run as smooth, tapering curves; the areole network between them is
procedural and slightly regular. Transmitted light reads convincingly.

## SF12 — Editorial Motion Graphics / Đồ hoạ biên tập

| | |
|---|---|
| World | Astral Night palette, typography-first |
| Render | `Style-Celestial-SF12-EditorialMotion` frame 130 (150-frame motion piece) |
| Intent | Show the editorial layer on its own: numbers, facts, Vietnamese type. |
| Composition | Title top; counting hero number 299.792 km/s; Sun → Earth light path with a travelling photon; two fact rows; highlight line; subtitle above the safe area. |
| Lighting | Painted gradient sky, soft nebula, star dust. |

**Prompt:** An elegant vertical editorial infographic on a deep indigo-to-violet night gradient with faint
nebula and stars, a large light-weight serif title at the top, a big thin numeral in the middle, a minimal
line diagram of light travelling from a glowing sun to a small blue planet, clean sans-serif captions, gold
highlight accents, generous spacing, premium science magazine style.

**Render vs concept:** matches the concept; facts are verified (299 792 458 m/s exact by SI definition,
mean Sun–Earth distance ≈ 149.6 million km → ≈ 8 min 19 s, Earth–Moon ≈ 384 400 km → ≈ 1.3 s,
Earth circumference ≈ 40 075 km → ≈ 7.5 laps per second).
