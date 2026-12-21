import React, { useMemo } from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import type { SafeArea } from "../../render/formats";
import { canvasMeasurer } from "../canvas-measurer";
import { useFontsReady } from "../font-loading";
import { fitTextGroup, overflows } from "../layout";
import { placeBox, safeBox, type Anchor } from "../placement";
import type { ResolvedPreset } from "../presets";
import { unitStyle, type TextReveal } from "../reveal";
import { checkCues, cueAtFrame, wordState, type WordState } from "../subtitles/check";
import type { Cue } from "../subtitles/types";
import { overflowMessage, type OverflowPolicy } from "./TextBlock";
import { TextLines, type TextLinesProps } from "./TextLines";

export interface SubtitleTrackProps {
  cues: Cue[];
  preset: ResolvedPreset;
  safeArea: SafeArea;
  anchor?: Anchor;
  /** px, right/down; clamped to the safe area. */
  offset?: { x?: number; y?: number };
  maxLines?: number;
  /** Text width limit in px. Default: the safe width, minus the plate padding. */
  maxWidth?: number;
  color: string;
  /** Word highlighting from cue.words. Use opaque colours with an outline: it shows through translucent ones. */
  wordColors?: Record<WordState, string>;
  outline?: TextLinesProps["outline"];
  shadow?: string;
  /** Background behind the text block. Sizes in em. */
  plate?: { color: string; padX?: number; padY?: number; radius?: number };
  /** Fade/rise frames at each cue's start and end. 0 = hard cut. */
  transition?: { frames: number; dy?: number };
  keepTogether?: readonly string[];
  onOverflow?: OverflowPolicy;
  qaId?: string;
}

/**
 * Shows the cue of the current frame. All cues share one font size (the largest at which every cue
 * fits), so the text never jumps in size; an impossible cue is reported on the first frame.
 */
export const SubtitleTrack: React.FC<SubtitleTrackProps> = ({
  cues, preset, safeArea, anchor = "bottom", offset, maxLines = 2, maxWidth, color, wordColors, outline, shadow, plate,
  transition = { frames: 3 }, keepTogether, onOverflow = "error", qaId = "subtitle",
}) => {
  useFontsReady("SubtitleTrack");
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const measurer = canvasMeasurer();
  const { style, minFontSize } = preset;
  const padX = (plate?.padX ?? 0.5) * style.fontSize;
  const padY = (plate?.padY ?? 0.22) * style.fontSize;
  const room = safeBox({ width, height }, safeArea).width - (plate ? 2 * padX : 0);
  const textWidth = Math.min(maxWidth ?? Infinity, room);

  const inputs = JSON.stringify([cues, style, minFontSize, textWidth, maxLines, keepTogether]);
  const layouts = useMemo(() => {
    const broken = checkCues(cues, { maxLines, maxCharsPerLine: Infinity, maxCharsPerSecond: Infinity, minDuration: 0, maxDuration: Infinity, minGap: 0 }).filter((i) => i.severity === "error");
    if (broken.length) throw new Error(`Subtitle track is invalid:\n${broken.map((i) => i.message).join("\n")}`);
    const options = { maxWidth: textWidth, maxLines, minFontSize, bottomHeavy: true, keepTogether };
    const result = fitTextGroup(cues.map((c) => c.text), style, measurer, options);
    const bad = result.findIndex(overflows);
    if (bad >= 0 && onOverflow === "error") throw new Error(`Subtitle cue ${bad + 1}: ${overflowMessage(cues[bad].text, result[bad], { width: textWidth, maxLines })}`);
    return result;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [inputs]);

  const active = cueAtFrame(cues, frame, fps);
  if (!active) return null;
  const { cue, index, from, to } = active;
  const layout = layouts[index];
  const size = plate ? { width: layout.width + 2 * padX, height: layout.height + 2 * padY } : { width: layout.width, height: layout.height };
  const box = placeBox({ width, height }, safeArea, size, anchor, offset);

  // Short cues get a shorter transition rather than never reaching full opacity.
  const frames = Math.min(transition.frames, Math.floor((to - from) / 3));
  const base = { unit: "block" as const, duration: frames, dy: transition.dy ?? 0 };
  // The first visible frame is already one step in, and the last one is not yet empty.
  const reveal: TextReveal | undefined = frames > 0 ? { ...base, start: from - 1 } : undefined;
  const exit: TextReveal | undefined = frames > 0 ? { ...base, start: to - frames, dy: 0 } : undefined;
  const shown = unitStyle(frame, 0, 1, layout.fontSize, reveal, exit);

  const { words } = cue;
  const fill: TextLinesProps["color"] = wordColors && words ? (w) => wordColors[wordState(words, w.source, frame, fps)] : color;
  const align = anchor.endsWith("left") ? "left" : anchor.endsWith("right") ? "right" : "center";
  return (
    <div data-qa-id={qaId} style={{ position: "absolute", left: box.x, top: box.y, width: box.width, height: box.height }}>
      <div style={{ position: "absolute", inset: 0, ...shown }}>
        {plate ? <div style={{ position: "absolute", inset: 0, background: plate.color, borderRadius: (plate.radius ?? 0.3) * layout.fontSize }} /> : null}
        <div style={{ position: "absolute", left: plate ? padX : 0, top: plate ? padY : 0 }}>
          <TextLines layout={layout} style={style} measurer={measurer} width={layout.width} align={align} color={fill} outline={outline} shadow={shadow} />
        </div>
      </div>
    </div>
  );
};
