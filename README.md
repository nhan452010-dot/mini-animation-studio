# Multi-Style Motion Graphics Studio

A reusable motion graphics production studio built on **Remotion + Three.js (React Three Fiber)**.
The first Style Pack is **CELESTIAL** (`styles/celestial/`), an original celestial fantasy identity for Vietnamese educational, scientific and narrative videos.

Default output: 9:16 · 1440×2560 · 30 fps (configurable).

## Quick start

```bash
npm install
npm run studio                 # Remotion Studio
npm run smoke                  # render a WebGL smoke-test still to out/smoke.png
```

On Linux machines without a GPU, render with `--gl=swangle` (ANGLE + SwiftShader); `remotion.config.ts` sets this by default.

## Layout

| Path | Purpose |
|---|---|
| `src/` | Studio root and style-independent code |
| `styles/<style-id>/` | Style Packs (art docs, tokens, components, compositions, renders) |

Work is organised in phases; each phase is reviewed and approved by the project owner before the next one starts.
