/**
 * Typography presets: size-independent text styles that a Style Pack or project defines and the
 * engine resolves for a canvas. NEUTRAL_PRESETS are for technical tests, not an artistic choice.
 */
import { z } from "zod";
import type { Canvas } from "./placement";
import type { TextStyle } from "./types";

export const TypographyPresetSchema = z.strictObject({
  fontFamily: z.string().min(1),
  fontWeight: z.number().int().min(100).max(900),
  fontStyle: z.enum(["normal", "italic"]).default("normal"),
  /** Fraction of the canvas' short edge, so one preset works in 9:16, 1:1 and 16:9. */
  size: z.number().positive().max(1),
  /** Smallest size shrink-to-fit may use, same unit. */
  minSize: z.number().positive().max(1).optional(),
  lineHeight: z.number().min(0.8).max(3).default(1.35),
  /** Tracking in em. */
  letterSpacing: z.number().min(-0.2).max(1).default(0),
  uppercase: z.boolean().default(false),
});
export type TypographyPreset = z.input<typeof TypographyPresetSchema>;

export interface ResolvedPreset {
  style: TextStyle;
  minFontSize: number;
}

export function resolvePreset(preset: TypographyPreset, canvas: Canvas): ResolvedPreset {
  const { size, minSize, ...font } = TypographyPresetSchema.parse(preset);
  if (minSize !== undefined && minSize > size) throw new Error(`Typography preset: minSize ${minSize} is larger than size ${size}.`);
  const edge = Math.min(canvas.width, canvas.height);
  return { style: { ...font, fontSize: size * edge }, minFontSize: (minSize ?? size * 0.7) * edge };
}

/** Matches the families registered by neutralFonts (fonts/neutral.ts). */
export const NEUTRAL_FAMILY = '"Be Vietnam Pro", "Noto Sans", "Noto Sans Math"';

const neutral = (p: Omit<TypographyPreset, "fontFamily">): TypographyPreset => ({ fontFamily: NEUTRAL_FAMILY, ...p });

export const NEUTRAL_PRESETS = {
  title: neutral({ fontWeight: 700, size: 0.09, minSize: 0.05, lineHeight: 1.3 }),
  heading: neutral({ fontWeight: 600, size: 0.058, lineHeight: 1.35 }),
  body: neutral({ fontWeight: 400, size: 0.036, lineHeight: 1.45 }),
  label: neutral({ fontWeight: 500, size: 0.028, lineHeight: 1.4 }),
  subtitle: neutral({ fontWeight: 600, size: 0.05, minSize: 0.038, lineHeight: 1.38 }),
  number: neutral({ fontWeight: 700, size: 0.13, lineHeight: 1.25 }),
} satisfies Record<string, TypographyPreset>;
