/** Fonts of the REALISTIC style: Lora for titles (SIL OFL 1.1, @fontsource); subtitles use the studio's neutral set. */
import { UNICODE_RANGES as R, type FontSet } from "../../../core/typography/font-loading";
import { neutralFonts } from "../../../core/typography/fonts/neutral";
import latin from "@fontsource/lora/files/lora-latin-600-normal.woff2";
import latinExt from "@fontsource/lora/files/lora-latin-ext-600-normal.woff2";
import vietnamese from "@fontsource/lora/files/lora-vietnamese-600-normal.woff2";

const titleFonts: FontSet = {
  id: "realistic-title",
  faces: [
    { family: "Lora", url: latin, weight: "600", unicodeRange: R.latin },
    { family: "Lora", url: latinExt, weight: "600", unicodeRange: R.latinExt },
    { family: "Lora", url: vietnamese, weight: "600", unicodeRange: R.vietnamese },
  ],
};

/** Pass this to <FontGate> or to defineVideoProject({ fonts }). */
export const realisticFonts: FontSet[] = [neutralFonts, titleFonts];
