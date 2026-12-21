/** Font box and ink extents in em, measured on the primary font. */
export interface VerticalMetrics {
  /** Font ascent/descent (what CSS centres inside the line box). */
  ascent: number;
  descent: number;
  /** Painted extents of the tallest/lowest Vietnamese letters (stacked diacritics, dot below). */
  inkAscent: number;
  inkDescent: number;
}

/** Everything that changes glyph widths. Measurement and rendering must use the same values. */
export interface FontStyle {
  /** CSS font-family list, e.g. `"Be Vietnam Pro", "Noto Sans Math"`. */
  fontFamily: string;
  fontWeight: number;
  fontStyle?: "normal" | "italic";
  /** Tracking in em (scales with the size). */
  letterSpacing?: number;
}

export interface TextStyle extends FontStyle {
  /** Composition pixels. */
  fontSize: number;
  /** Multiple of fontSize. */
  lineHeight: number;
  /** Uppercases plain text with Vietnamese rules; formulas keep their case. */
  uppercase?: boolean;
}

/** Text measurement backend: a canvas in the browser, a fake in unit tests. */
export interface TextMeasurer {
  /** Advance width in em, letter spacing included after every grapheme. */
  width(text: string, style: FontStyle): number;
  /** Painted height above and depth below the baseline of this very text, em (≥ 0). */
  ink(text: string, style: FontStyle): { up: number; down: number };
  metrics(style: FontStyle): VerticalMetrics;
}
