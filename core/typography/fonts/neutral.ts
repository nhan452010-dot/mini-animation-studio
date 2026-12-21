/**
 * Neutral font set for technical compositions: Be Vietnam Pro for text, Noto Sans for Greek and
 * Noto Sans Math for symbols (all SIL OFL 1.1, via @fontsource). Be Vietnam Pro has no Greek,
 * arrows or relation signs, so the two fallbacks are required for scientific text. None of the installed subsets has "‰".
 *
 * Style Packs define their own FontSet the same way; check it with missingCharacters()
 * (node/font-coverage.ts).
 */
import { UNICODE_RANGES as R, type FontFaceSpec, type FontSet } from "../font-loading";
import be400Latin from "@fontsource/be-vietnam-pro/files/be-vietnam-pro-latin-400-normal.woff2";
import be400LatinExt from "@fontsource/be-vietnam-pro/files/be-vietnam-pro-latin-ext-400-normal.woff2";
import be400Vietnamese from "@fontsource/be-vietnam-pro/files/be-vietnam-pro-vietnamese-400-normal.woff2";
import be500Latin from "@fontsource/be-vietnam-pro/files/be-vietnam-pro-latin-500-normal.woff2";
import be500LatinExt from "@fontsource/be-vietnam-pro/files/be-vietnam-pro-latin-ext-500-normal.woff2";
import be500Vietnamese from "@fontsource/be-vietnam-pro/files/be-vietnam-pro-vietnamese-500-normal.woff2";
import be600Latin from "@fontsource/be-vietnam-pro/files/be-vietnam-pro-latin-600-normal.woff2";
import be600LatinExt from "@fontsource/be-vietnam-pro/files/be-vietnam-pro-latin-ext-600-normal.woff2";
import be600Vietnamese from "@fontsource/be-vietnam-pro/files/be-vietnam-pro-vietnamese-600-normal.woff2";
import be700Latin from "@fontsource/be-vietnam-pro/files/be-vietnam-pro-latin-700-normal.woff2";
import be700LatinExt from "@fontsource/be-vietnam-pro/files/be-vietnam-pro-latin-ext-700-normal.woff2";
import be700Vietnamese from "@fontsource/be-vietnam-pro/files/be-vietnam-pro-vietnamese-700-normal.woff2";
import greek400 from "@fontsource/noto-sans/files/noto-sans-greek-400-normal.woff2";
import greek500 from "@fontsource/noto-sans/files/noto-sans-greek-500-normal.woff2";
import greek600 from "@fontsource/noto-sans/files/noto-sans-greek-600-normal.woff2";
import greek700 from "@fontsource/noto-sans/files/noto-sans-greek-700-normal.woff2";
import math from "@fontsource/noto-sans-math/files/noto-sans-math-latin-400-normal.woff2";

const faces: FontFaceSpec[] = [
  { family: "Be Vietnam Pro", url: be400Latin, weight: "400", unicodeRange: R.latin },
  { family: "Be Vietnam Pro", url: be400LatinExt, weight: "400", unicodeRange: R.latinExt },
  { family: "Be Vietnam Pro", url: be400Vietnamese, weight: "400", unicodeRange: R.vietnamese },
  { family: "Be Vietnam Pro", url: be500Latin, weight: "500", unicodeRange: R.latin },
  { family: "Be Vietnam Pro", url: be500LatinExt, weight: "500", unicodeRange: R.latinExt },
  { family: "Be Vietnam Pro", url: be500Vietnamese, weight: "500", unicodeRange: R.vietnamese },
  { family: "Be Vietnam Pro", url: be600Latin, weight: "600", unicodeRange: R.latin },
  { family: "Be Vietnam Pro", url: be600LatinExt, weight: "600", unicodeRange: R.latinExt },
  { family: "Be Vietnam Pro", url: be600Vietnamese, weight: "600", unicodeRange: R.vietnamese },
  { family: "Be Vietnam Pro", url: be700Latin, weight: "700", unicodeRange: R.latin },
  { family: "Be Vietnam Pro", url: be700LatinExt, weight: "700", unicodeRange: R.latinExt },
  { family: "Be Vietnam Pro", url: be700Vietnamese, weight: "700", unicodeRange: R.vietnamese },
  { family: "Noto Sans", url: greek400, weight: "400", unicodeRange: R.greek },
  { family: "Noto Sans", url: greek500, weight: "500", unicodeRange: R.greek },
  { family: "Noto Sans", url: greek600, weight: "600", unicodeRange: R.greek },
  { family: "Noto Sans", url: greek700, weight: "700", unicodeRange: R.greek },
  // One weight only. @fontsource declares a Latin range for this file, which would hide its symbols.
  { family: "Noto Sans Math", url: math, weight: "100 900" },
];

export const neutralFonts: FontSet = { id: "core-neutral", faces };
