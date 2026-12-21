import React, { useMemo } from "react";
import { useFontsReady } from "../font-loading";
import { canvasMeasurer } from "../canvas-measurer";
import { fitText, layoutText, overflows, type LayoutOptions, type TextLayout } from "../layout";
import type { TextStyle } from "../types";
import { TextLines, type TextLinesProps } from "./TextLines";

export type OverflowPolicy = "error" | "allow";

export interface TextBlockProps extends Omit<LayoutOptions, "maxWidth" | "maxHeight">, Omit<TextLinesProps, "layout" | "measurer" | "width"> {
  /** Text with optional \ce{…} and \m{…} markup. */
  text: string;
  style: TextStyle;
  /** Box in px. Without height the block is as tall as its text. */
  width: number;
  height?: number;
  x?: number;
  y?: number;
  valign?: "top" | "middle" | "bottom";
  /** Shrinks the text down to this size when it does not fit. */
  minFontSize?: number;
  /** error (default): stop the render with a clear message rather than ship clipped text. */
  onOverflow?: OverflowPolicy;
  /** Marks the box for core/qa layout checks. */
  qaId?: string;
}

export const overflowMessage = (text: string, l: TextLayout, box: { width: number; height?: number; maxLines?: number }): string => {
  const reasons = [
    l.overflow.width ? `needs ${Math.ceil(l.width)} px width, has ${Math.round(box.width)}` : null,
    l.overflow.height ? `needs ${Math.ceil(l.height)} px height, has ${Math.round(box.height ?? 0)}` : null,
    l.overflow.lines ? `needs ${l.lines.length} lines, allowed ${box.maxLines}` : null,
  ].filter(Boolean);
  return `Text does not fit at ${l.fontSize}px (${reasons.join("; ")}): "${text}". Shorten it, enlarge the box or lower minFontSize.`;
};

/** A measured text box: wraps, balances, optionally shrinks, aligns and animates its text. */
export const TextBlock: React.FC<TextBlockProps> = ({
  text, style, width, height, x, y, valign = "top", minFontSize, onOverflow = "error", qaId,
  wrap, maxLines, bottomHeavy, keepTogether, ...paint
}) => {
  useFontsReady("TextBlock");
  const measurer = canvasMeasurer();
  const inputs = JSON.stringify([text, style, width, height, minFontSize, wrap, maxLines, bottomHeavy, keepTogether]);
  const layout = useMemo(() => {
    const options = { maxWidth: width, maxHeight: height, wrap, maxLines, bottomHeavy, keepTogether };
    return minFontSize === undefined ? layoutText(text, style, measurer, options) : fitText(text, style, measurer, { ...options, minFontSize });
    // `inputs` compares objects and arrays by value; callers pass literals every frame.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [inputs]);
  if (onOverflow === "error" && overflows(layout)) throw new Error(overflowMessage(text, layout, { width, height, maxLines }));
  const boxHeight = height ?? layout.height;
  const free = boxHeight - layout.height;
  const top = valign === "top" ? 0 : valign === "bottom" ? free : free / 2;
  const positioned = x !== undefined || y !== undefined;
  return (
    <div data-qa-id={qaId} style={{ position: positioned ? "absolute" : "relative", left: x, top: y, width, height: boxHeight }}>
      <div style={{ position: "absolute", left: 0, top }}>
        <TextLines {...paint} layout={layout} style={style} measurer={measurer} width={width} />
      </div>
    </div>
  );
};
