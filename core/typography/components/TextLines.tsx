import React from "react";
import { useCurrentFrame } from "remotion";
import type { ArrowPiece, LaidLine, LaidWord, TextLayout, TextPiece } from "../layout";
import { unitStyle, type TextReveal } from "../reveal";
import type { TextMeasurer, TextStyle } from "../types";
import { graphemes } from "../vietnamese";

export type TextAlign = "left" | "center" | "right";

export interface TextLinesProps {
  layout: TextLayout;
  style: TextStyle;
  measurer: TextMeasurer;
  /** Width the lines are aligned in, px. */
  width: number;
  align?: TextAlign;
  /** Colour of the whole text, or of single words (highlighting, subtitles). */
  color: string | ((word: LaidWord) => string);
  reveal?: TextReveal;
  exit?: TextReveal;
  /** Outline drawn behind the fill. width in em. */
  outline?: { color: string; width: number };
  /** CSS text-shadow, applied to text; offsets in px. */
  shadow?: string;
}

const ArrowShape: React.FC<{ piece: ArrowPiece; em: number; color: string }> = ({ piece, em, color }) => {
  const pad = 0.14 * em; // side bearing
  const x0 = pad;
  const x1 = piece.width - pad;
  const head = 0.17 * em;
  const h = 0.6 * em;
  const y = h / 2;
  const line = (yy: number, start: boolean, end: boolean, half: "both" | "up" | "down" = "both") => {
    const tip = (x: number, dir: 1 | -1) =>
      (half !== "down" ? `M${x - dir * head} ${yy - head}L${x} ${yy}` : `M${x} ${yy}`) + (half !== "up" ? `L${x - dir * head} ${yy + head}` : "");
    return `M${x0} ${yy}L${x1} ${yy}${end ? tip(x1, 1) : ""}${start ? tip(x0, -1) : ""}`;
  };
  const gap = 0.09 * em;
  const d =
    piece.arrow === "right" ? line(y, false, true)
    : piece.arrow === "left" ? line(y, true, false)
    : piece.arrow === "both" ? line(y, true, true)
    : line(y - gap, false, true, "up") + line(y + gap, true, false, "down");
  return (
    <svg width={piece.width} height={h} style={{ display: "block", overflow: "visible" }}>
      <path d={d} fill="none" stroke={color} strokeWidth={0.065 * em} strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
};

/** Paints a TextLayout. Every glyph run is positioned explicitly; the browser wraps nothing. */
export const TextLines: React.FC<TextLinesProps> = ({ layout, style, measurer, width, align = "left", color, reveal, exit, outline, shadow }) => {
  const frame = useCurrentFrame();
  const fs = layout.fontSize;
  const unit = reveal?.unit ?? exit?.unit;
  if (reveal && exit && reveal.unit !== exit.unit) throw new Error("Text reveal and exit must animate the same unit.");
  const metrics = measurer.metrics(style);
  const allGraphemes = unit === "grapheme" ? layout.lines.flatMap((l) => l.words.flatMap((w) => w.pieces)).reduce((n, p) => n + (p.kind === "text" ? graphemes(p.text).length : 1), 0) : 0;
  let glyphIndex = 0;

  /** Wraps one animated unit; `box` is relative to its parent. */
  const animated = (key: React.Key, index: number, count: number, box: { x: number; y: number; w: number; h: number }, children: React.ReactNode) => {
    const s = unitStyle(frame, index, count, fs, reveal, exit);
    const inner = (
      <div key={key} style={{ position: "absolute", left: box.x, top: box.y, width: box.w, height: box.h, ...s, transformOrigin: "50% 70%" }}>
        {children}
      </div>
    );
    if (!(reveal?.mask || exit?.mask)) return inner;
    // Room for stacked diacritics above and tails below, so the mask never cuts "Ế" or "g".
    const up = Math.max(0, metrics.inkAscent * fs - (box.h - (metrics.ascent + metrics.descent) * fs) / 2 - metrics.ascent * fs);
    const pad = Math.ceil(up + fs * 0.06);
    return (
      <div key={key} style={{ position: "absolute", left: 0, top: 0, width: "100%", height: "100%", clipPath: `inset(${box.y - pad}px -100vw calc(100% - ${box.y + box.h + pad}px) -100vw)` }}>
        {inner}
      </div>
    );
  };

  /**
   * One text run. The outer box is the painted extent of these glyphs; layout containment keeps the
   * font's taller line box out of overflow measurements (core/qa). The inner line box equals the
   * font box, so its baseline sits `ascent` below its top.
   */
  const glyphs = (key: React.Key, text: string, p: TextPiece, x: number, textWidth: number, baseline: number, fill: string) => {
    const ink = measurer.ink(text, style);
    return (
      <div
        key={key}
        style={{ position: "absolute", left: x, top: baseline - p.rise - ink.up * p.fontSize, width: textWidth, height: (ink.up + ink.down) * p.fontSize, contain: "layout" }}
      >
        <span
          data-text-width={textWidth}
          style={{
            position: "absolute",
            left: 0,
            top: (ink.up - metrics.ascent) * p.fontSize,
            lineHeight: `${(metrics.ascent + metrics.descent) * p.fontSize}px`,
            fontSize: p.fontSize,
            whiteSpace: "pre",
            color: fill,
            ...(outline ? { WebkitTextStroke: `${outline.width * 2 * fs}px ${outline.color}`, paintOrder: "stroke fill", strokeLinejoin: "round" as const } : null),
          }}
        >
          {text}
        </span>
      </div>
    );
  };

  /** Contents of one word; origin at (0, 0) = word left edge, line top. */
  const wordContent = (word: LaidWord, line: LaidLine) => {
    const fill = typeof color === "function" ? color(word) : color;
    const baseline = line.baseline - line.top;
    return word.pieces.flatMap((p, i): React.ReactNode[] => {
      if (p.kind === "arrow") {
        const el = (
          <div key={i} style={{ position: "absolute", left: p.x, top: baseline - p.rise - 0.3 * fs }}>
            <ArrowShape piece={p} em={fs} color={fill} />
          </div>
        );
        return unit === "grapheme" ? [animated(i, glyphIndex++, allGraphemes, { x: 0, y: 0, w: word.width, h: line.height }, el)] : [el];
      }
      if (unit !== "grapheme") return [glyphs(i, p.text, p, p.x, p.width, baseline, fill)];
      // Position each glyph by the width of the text before it, which keeps kerning.
      let before = "";
      return graphemes(p.text).map((g, k) => {
        const x = p.x + measurer.width(before, style) * p.fontSize;
        const w = measurer.width(g, style) * p.fontSize;
        before += g;
        return animated(`${i}-${k}`, glyphIndex++, allGraphemes, { x, y: 0, w, h: line.height }, glyphs(k, g, p, 0, w, baseline, fill));
      });
    });
  };

  const lines = layout.lines.map((line, li) => {
    const left = align === "left" ? 0 : align === "right" ? width - line.width : (width - line.width) / 2;
    const words = line.words.map((word) => {
      const content = wordContent(word, line);
      return unit === "word" ? (
        animated(word.index, word.index, layout.wordCount, { x: word.x, y: 0, w: word.width, h: line.height }, content)
      ) : (
        <div key={word.index} style={{ position: "absolute", left: word.x, top: 0, width: word.width, height: line.height }}>{content}</div>
      );
    });
    const box = { x: left, y: line.top, w: line.width, h: line.height };
    if (unit === "line") return animated(li, li, layout.lines.length, box, words);
    return <div key={li} style={{ position: "absolute", left: box.x, top: box.y, width: box.w, height: box.h }}>{words}</div>;
  });

  return (
    <div
      style={{
        position: "relative",
        width,
        height: layout.height,
        fontFamily: style.fontFamily,
        fontWeight: style.fontWeight,
        fontStyle: style.fontStyle,
        letterSpacing: style.letterSpacing ? `${style.letterSpacing}em` : undefined,
        fontKerning: "normal",
        textRendering: "geometricPrecision",
        textShadow: shadow,
      }}
    >
      {unit === "block" ? animated("block", 0, 1, { x: 0, y: 0, w: width, h: layout.height }, lines) : lines}
    </div>
  );
};
