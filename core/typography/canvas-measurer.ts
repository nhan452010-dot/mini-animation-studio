/** Browser text measurement on a canvas, with the fonts the page has loaded. */
import type { FontStyle, TextMeasurer, VerticalMetrics } from "./types";
import { VIETNAMESE_EXTREMES } from "./vietnamese";

/**
 * Widths are measured once at this size and scaled: with geometricPrecision (set on the canvas and
 * on every rendered text element) advances are linear in the font size.
 */
const REFERENCE_PX = 200;

let shared: TextMeasurer | null = null;

/** The page-wide measurer. Create it only after fonts are loaded (inside <FontGate>). */
export function canvasMeasurer(): TextMeasurer {
  if (shared) return shared;
  const ctx = document.createElement("canvas").getContext("2d");
  if (!ctx) throw new Error("Canvas 2D is unavailable; text cannot be measured.");
  const widths = new Map<string, number>();
  const inks = new Map<string, { up: number; down: number }>();
  const metrics = new Map<string, VerticalMetrics>();
  const key = (s: FontStyle) => `${s.fontStyle ?? "normal"} ${s.fontWeight} ${s.letterSpacing ?? 0} ${s.fontFamily}`;
  const apply = (s: FontStyle) => {
    ctx.font = `${s.fontStyle ?? "normal"} ${s.fontWeight} ${REFERENCE_PX}px ${s.fontFamily}`;
    ctx.letterSpacing = `${(s.letterSpacing ?? 0) * REFERENCE_PX}px`;
    ctx.fontKerning = "normal";
    ctx.textRendering = "geometricPrecision";
  };
  shared = {
    width(text, style) {
      const k = `${key(style)}\n${text}`;
      let w = widths.get(k);
      if (w === undefined) {
        apply(style);
        w = ctx.measureText(text).width / REFERENCE_PX;
        widths.set(k, w);
      }
      return w;
    },
    ink(text, style) {
      const k = `${key(style)}\n${text}`;
      let v = inks.get(k);
      if (!v) {
        apply(style);
        const t = ctx.measureText(text);
        v = { up: Math.max(0, t.actualBoundingBoxAscent / REFERENCE_PX), down: Math.max(0, t.actualBoundingBoxDescent / REFERENCE_PX) };
        inks.set(k, v);
      }
      return v;
    },
    metrics(style) {
      const k = key(style);
      let m = metrics.get(k);
      if (!m) {
        apply(style);
        const t = ctx.measureText(VIETNAMESE_EXTREMES);
        m = {
          ascent: t.fontBoundingBoxAscent / REFERENCE_PX,
          descent: t.fontBoundingBoxDescent / REFERENCE_PX,
          inkAscent: t.actualBoundingBoxAscent / REFERENCE_PX,
          inkDescent: t.actualBoundingBoxDescent / REFERENCE_PX,
        };
        metrics.set(k, m);
      }
      return m;
    },
  };
  return shared;
}
