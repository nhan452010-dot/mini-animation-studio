import React from "react";
import { useCurrentFrame } from "remotion";
import { Easing, type EasingFn } from "../../animation/easing";
import { progress } from "../../animation/time";
import { canvasMeasurer } from "../canvas-measurer";
import { useFontsReady } from "../font-loading";
import { layoutNumber } from "../number-layout";
import { formatNumber, type NumberFormat } from "../numbers";
import type { TextStyle } from "../types";
import type { TextAlign } from "./TextLines";

export interface AnimatedNumberProps {
  from: number;
  to: number;
  /** Frames. */
  start: number;
  duration: number;
  easing?: EasingFn;
  /** Plain or compact notation; use <TextBlock> with \m{…} for scientific notation. */
  format?: Omit<NumberFormat, "notation"> & { notation?: "plain" | "compact" };
  style: TextStyle;
  color: string;
  /** Which side stays fixed while digits are added. Default right, as in tables. */
  align?: TextAlign;
  x?: number;
  y?: number;
  qaId?: string;
}

/**
 * A counting number. Digits sit in cells of equal width, so the number does not jitter even with
 * fonts that have no tabular figures, and the box reserves room for the widest value.
 */
export const AnimatedNumber: React.FC<AnimatedNumberProps> = ({ from, to, start, duration, easing = Easing.cubic.out, format, style, color, align = "right", x, y, qaId }) => {
  useFontsReady("AnimatedNumber");
  const frame = useCurrentFrame();
  const measurer = canvasMeasurer();
  const fs = style.fontSize;
  const t = progress(frame, start, duration, { easing });
  // The end values are exact; floating-point interpolation could miss them.
  const value = t === 0 ? from : t === 1 ? to : from + (to - from) * t;
  const now = layoutNumber(formatNumber(value, format), style, measurer);
  const width = Math.max(now.width, ...[from, to].map((v) => layoutNumber(formatNumber(v, format), style, measurer).width)) * fs;
  const left = align === "left" ? 0 : align === "right" ? width - now.width * fs : (width - now.width * fs) / 2;
  const height = style.lineHeight * fs;
  return (
    <div
      data-qa-id={qaId}
      style={{
        position: x !== undefined || y !== undefined ? "absolute" : "relative",
        left: x, top: y, width, height,
        fontFamily: style.fontFamily, fontWeight: style.fontWeight, fontStyle: style.fontStyle, fontSize: fs, lineHeight: `${height}px`,
        letterSpacing: style.letterSpacing ? `${style.letterSpacing}em` : undefined,
        textRendering: "geometricPrecision", color,
      }}
    >
      {now.cells.map((c, i) => (
        <span key={i} style={{ position: "absolute", top: 0, left: left + c.x * fs, whiteSpace: "pre" }}>{c.text}</span>
      ))}
    </div>
  );
};
