# core/typography — Vietnamese text, formulas and subtitles

Style-independent typography for the Core Engine (Layer A). It measures text with the real font, decides
every line break itself, and positions each word explicitly, so text that was measured to fit does fit in
the render. Final type styling belongs to Style Packs; everything here takes fonts, sizes and colours as input.

**Status:** validated on neutral demos (`Core-Typography-*`): unit tests, `npm run typography:verify` (also in
CI) and inspected renders in `docs/evidence/typography/`. Not used in a delivered video yet.

## Quick start

```tsx
import { FontGate, TextBlock, SubtitleTrack, AnimatedNumber, resolvePreset, buildCues, SUBTITLE_RULES } from "../core/typography";
import { neutralFonts } from "../core/typography/fonts/neutral";

<FontGate fonts={[neutralFonts]}>            {/* required: holds the frame until fonts are loaded */}
  <TextBlock text="Khí \ce{CO2} trong không khí" style={title.style} minFontSize={title.minFontSize}
    color="#fff" x={100} y={300} width={1240} height={400} maxLines={2} align="center"
    keepTogether={["không khí"]} reveal={{ unit: "word", start: 0, duration: 14, each: 3, dy: 0.4 }} />
  <SubtitleTrack cues={cues} preset={subtitle} safeArea={marginSafeArea(1440, 2560, 0.1)} color="#fff"
    outline={{ color: "#000", width: 0.06 }} />
</FontGate>
```

In a JSX attribute string write `\ce{…}` with one backslash; in a JS string or template write `\\ce{…}`.

## Modules

| Module | What it provides |
|---|---|
| `font-loading`, `fonts/neutral` | `FontSet`, `FontGate`; a face that fails to load stops the render |
| `node/font-coverage` | `missingCharacters(faces, text)`: reads the font files, for tests of a Style Pack's fonts |
| `vietnamese` | NFC normalization, graphemes, the 146 letters, function words, number + unit rules |
| `markup` | `\ce{…}` chemistry, `\m{…}` maths, Unicode sub/superscripts, `markupToPlain` |
| `layout` | `layoutText`, `fitText`, `fitTextGroup`: wrapping, balancing, shrink-to-fit, overflow report |
| `placement`, `presets` | Anchoring in a safe area; presets sized by the canvas' short edge, zod-validated |
| `numbers`, `components/AnimatedNumber` | `1.234,5`, `2,5 triệu`, scientific notation; counting without jitter |
| `reveal` | Block, line, word or grapheme reveals and exits: fade, offset, scale, blur, mask |
| `subtitles/` | Word timings → cues, SRT/VTT import and export, timing checks, frame lookup |

## Markup

| Source | Result |
|---|---|
| `\ce{2H2 + O2 ->[t°] 2H2O}` | coefficients, counts, arrow with a condition; `->[over][under]`, `<=>`, `<-`, `<->` |
| `\ce{SO4^2-}` `\ce{Na+}` `\ce{[Cu(NH3)4]^2+}` | charges |
| `\ce{^{14}_{6}C}` `\ce{CuSO4.5H2O}` `\ce{CH#CH}` | isotopes, hydrates, bonds |
| `\ce{CO2 ^}` `\ce{BaSO4 v}` | gas ↑, precipitate ↓ |
| `\m{E = mc^2}` `\m{x_i^2}` `\m{10^{-19}}` | scripts; `\alpha`…`\Omega`, `\times`, `\approx`, `\leq`, … (`MATH_SYMBOLS`) |

## Line breaking

Vietnamese puts spaces between syllables, so a break can cut a compound word. The balanced mode (default)
avoids ending a line on a function word (`của`, `những`, …), never separates a number from its unit when
it can avoid it, and keeps the phrases passed in `keepTogether`. The engine has no dictionary: **pass the
compound words and names of the script in `keepTogether`** (also for subtitles). `fitText` shrinks further
rather than split such a phrase.

When marks of neighbouring lines would touch ("Ậ" above "Ế"), the whole block gets more line spacing.

## Subtitles

```ts
const words = estimateWordTimings(script);             // no audio yet: an estimate
// const words = [{ text, start, end }, …];            // real narration: TTS alignment or speech recognition
const cues = buildCues(words, { ...SUBTITLE_RULES.vertical, keepTogether });
checkCues(cues, SUBTITLE_RULES.vertical);              // [] or a list of problems
toSrt(cues);                                           // formulas become CO₂, C₆H₁₂O₆
```

`SUBTITLE_RULES.horizontal` uses the line length, line count and adult reading speed of the
[Netflix Vietnamese Timed Text Style Guide](https://partnerhelp.netflixstudios.com/hc/en-us/articles/220447048-Vietnamese-Timed-Text-Style-Guide)
(42 characters, 2 lines, 17 characters/s; read 2026-12-21). The 26 characters of `vertical`, and all
durations and gaps, are studio defaults. A track keeps one font size for all cues and
reports a cue that cannot fit on the first frame. `wordColors` highlights the spoken word.

## Known limitations

- Word timings are estimated (3.8 syllables/s) until real narration exists; no audio alignment yet (Workstream G).
- Maths covers scripts and symbols only: no fractions, roots over an expression, matrices or italic variables.
- Noto Sans Math has one weight, so ≈ ≥ ⇌ look lighter than bold text around them.
- None of the installed font subsets contains "‰". Check a script with `missingCharacters`; the browser would otherwise
  silently use a system font.
- OpenType features (old-style or tabular figures) are not applied; `AnimatedNumber` uses equal digit cells instead.
- Text is HTML, not WebGL: it draws above or below a Three.js canvas, not inside the 3D scene.
- Verified with one browser build (Chrome Headless Shell on Linux) and one font family.
