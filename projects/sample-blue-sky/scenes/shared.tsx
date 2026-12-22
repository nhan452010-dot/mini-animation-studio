import React, { useMemo } from "react";
import { AbsoluteFill, useVideoConfig } from "remotion";
import { useStyle } from "../../../core/style-registry";
import type { NeutralTokens } from "../../../core/style-registry/__fixtures__/packs";
import { NEUTRAL_PRESETS, resolvePreset } from "../../../core/typography";

/** Approximate spectral colours. They are data about light, not style. */
export const LIGHT = [
  { name: "Đỏ", nm: 700, color: "#e5484d" },
  { name: "Cam", nm: 620, color: "#f0883e" },
  { name: "Vàng", nm: 580, color: "#f2d24b" },
  { name: "Lục", nm: 530, color: "#4cc38a" },
  { name: "Lam", nm: 470, color: "#4a9eff" },
  { name: "Tím", nm: 400, color: "#8e6cf0" },
] as const;
export const SKY_BLUE = LIGHT[4].color;

/** Safe area of the default canvas: 10 % on every side. Subtitles use its lowest 340 px. */
export const BOX = { left: 144, top: 256, width: 1152, bottom: 1960 };
/** The sky dome that opens and closes the video. */
export const DOME = { cx: 720, cy: 1840, r: 560 };

export const useColors = () => useStyle<NeutralTokens>().tokens.color;

export const useType = () => {
  const { width, height } = useVideoConfig();
  return useMemo(() => {
    const p = (k: keyof typeof NEUTRAL_PRESETS) => resolvePreset(NEUTRAL_PRESETS[k], { width, height });
    return { title: p("title"), heading: p("heading"), body: p("body"), label: p("label"), number: p("number"), subtitle: p("subtitle") };
  }, [width, height]);
};

/** Background plus a full-canvas drawing area in composition pixels. */
export const Stage: React.FC<{ drawing: React.ReactNode; children?: React.ReactNode }> = ({ drawing, children }) => {
  const { background } = useColors();
  const { width, height } = useVideoConfig();
  return (
    <AbsoluteFill style={{ backgroundColor: background }}>
      <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} style={{ position: "absolute" }}>
        {drawing}
      </svg>
      {children}
    </AbsoluteFill>
  );
};

export const domePath = `M ${DOME.cx - DOME.r} ${DOME.cy} A ${DOME.r} ${DOME.r} 0 0 1 ${DOME.cx + DOME.r} ${DOME.cy}`;
export const onDome = (degrees: number, r = DOME.r) => {
  const a = (degrees * Math.PI) / 180;
  return { x: DOME.cx - Math.cos(a) * r, y: DOME.cy - Math.sin(a) * r };
};
