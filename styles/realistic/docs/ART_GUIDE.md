# REALISTIC: art guide

For entertainment clips that should look like filmed footage. Science videos use CELESTIAL. The reference for quality is the
owner-approved dragon film (`blender/dragon-raid`, accepted 2026-12-23); this guide writes down what made it work.

## What the look is made of

- **Real sizes.** One unit is one metre. A door is 2 m, an oak 9 m, the camera stands at eye height (1.6 to 1.8 m) unless the shot
  asks for something else. Wrong scale is the first thing that looks fake.
- **One clear light.** Choose the sky first; it brings its own sun, haze, exposure and cloud shapes. In dark scenes the light
  comes from fire and windows, and everything else stays low.
- **Depth in three steps.** Something near (grass, logs, a branch), the subject, and hills or woods in the haze.
- **Everything moves a little.** Leaves, grass, smoke, water. A still camera with moving air looks filmed; a moving camera in a
  frozen world looks like a game.
- **Restraint in the finish.** Soft bloom, gentle contrast, a little grain. Colours come from the light, not from saturation.
- **People look like real people.** Invented faces, real proportions, no caricature (the owner's choice, 2026-12-24). Acting stays
  small: the eyes go first, one gesture per thought, a blink at the end of a sentence. Recorded gestures at about half their size.
- **Real places are checked against photographs.** Look at several before building, write down what they show and what is still a
  guess ([FLOATING_MARKET.md](FLOATING_MARKET.md)). Wear, patches and mismatched colours carry the place more than landmarks do.
- **Text stays small and quiet.** Lora for the title, Be Vietnam Pro for subtitles, warm white with a dark edge, no boxes.

## What to avoid

- Clean, new, evenly coloured surfaces; straight rows; copies with the same rotation.
- Trees and bushes nearer than about 3 m: leaves are simple shapes.
- Fire without anything burning, smoke without wind, water without a bank.
- Faces that resemble a known person, and people without clothes.
- Violence shown closely, or scenes that could be taken for footage of a real event.

## Review

Look at stills at full size and at the clip in motion, and compare with photos of the real thing. The scoring table is in
`AGENTS.md` (Visual QA). `npm run qa` finds technical defects only.
