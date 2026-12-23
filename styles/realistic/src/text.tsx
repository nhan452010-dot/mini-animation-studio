import React from "react";
import { AbsoluteFill, useVideoConfig } from "remotion";
import { marginSafeArea } from "../../../core/render/formats";
import { resolvePreset, SubtitleTrack, TextBlock, type Cue } from "../../../core/typography";
import tokens from "../tokens/DESIGN_TOKENS.json";

const { typography: T, color, motion } = tokens;
const preset = (name: "title" | "caption" | "subtitle", fontFamily: string) => ({ fontFamily, ...T[name] });

/** Presets of this style, for text that needs its own component. */
export const REALISTIC_PRESETS = {
  title: preset("title", T.families.title),
  caption: preset("caption", T.families.text),
  subtitle: preset("subtitle", T.families.text),
};

export interface FilmTitleProps {
  title: string;
  /** Small line under the title. */
  caption?: string;
  /** First frame and length in frames. */
  from?: number;
  frames: number;
  /** Height of the title's middle, as a fraction of the picture. */
  at?: number;
}

/** Title over live footage: a soft dark veil behind the letters keeps it readable on bright skies. */
export const FilmTitle: React.FC<FilmTitleProps> = ({ title, caption, from = 0, frames, at = 0.24 }) => {
  const { width, height } = useVideoConfig();
  const area = marginSafeArea(width, height, tokens.safeArea);
  const box = { x: area.left, width: width - area.left - area.right };
  const big = resolvePreset(REALISTIC_PRESETS.title, { width, height });
  const small = resolvePreset(REALISTIC_PRESETS.caption, { width, height });
  const lines = big.style.fontSize * big.style.lineHeight * 2;
  const top = at * height - lines / 2;
  const reveal = { unit: "word" as const, start: from, duration: motion.titleIn, each: 4, dy: 0.25, blur: 0.12 };
  const exit = { unit: "word" as const, start: from + frames - motion.titleOut, duration: motion.titleOut, each: 0 };
  return (
    <AbsoluteFill>
      <TextBlock
        text={title} style={big.style} minFontSize={big.minFontSize} maxLines={2} x={box.x} y={top} width={box.width} height={lines} valign="bottom"
        align="center" color={color.text} shadow={color.shadow} reveal={reveal} exit={exit} qaId="title"
      />
      {caption ? (
        <TextBlock
          text={caption} style={small.style} maxLines={2} x={box.x} y={top + lines + small.style.fontSize * 0.6} width={box.width}
          align="center" color={color.text} shadow={color.shadow} reveal={{ ...reveal, unit: "block", start: from + 14 }} exit={{ ...exit, unit: "block" }} qaId="caption"
        />
      ) : null}
    </AbsoluteFill>
  );
};

/** Subtitles of this style: warm white with a dark outline, no box, so the picture stays visible. */
export const FilmSubtitles: React.FC<{ cues: Cue[] }> = ({ cues }) => {
  const { width, height } = useVideoConfig();
  return (
    <SubtitleTrack
      cues={cues}
      preset={resolvePreset(REALISTIC_PRESETS.subtitle, { width, height })}
      safeArea={marginSafeArea(width, height, tokens.safeArea)}
      color={color.text}
      outline={{ color: color.outline, width: 0.14 }}
      shadow={color.shadow}
      transition={{ frames: motion.subtitle }}
    />
  );
};
