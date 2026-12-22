import React from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { Easing, lerp, progress } from "../../../core/animation";
import { TextBlock } from "../../../core/typography";
import { useScene } from "../../../core/workflow";
import { LightWave } from "./LightWave";
import { BOX, LIGHT, Stage, useColors, useType } from "./shared";

const SPLIT = { x: 420, y: 1080 };
const WAVES_FROM = 620;
const ROW = 210;
/** Pixels per nanometre: the drawn wavelengths keep their true ratio. */
const PX_PER_NM = 0.3;

/** White light: a steady beam with brighter pulses that run along it at constant speed. */
const PULSE = { every: 180, length: 96, speed: 14 };
const Beam: React.FC<{ x0: number; x1: number; frame: number; color: string; opacity?: number }> = ({ x0, x1, frame, color, opacity = 1 }) =>
  x1 <= x0 ? null : (
    <g opacity={opacity} stroke={color}>
      <line x1={x0} x2={x1} y1={SPLIT.y} y2={SPLIT.y} strokeWidth={22} opacity={0.55} />
      <line x1={x0} x2={x1} y1={SPLIT.y} y2={SPLIT.y} strokeWidth={30} strokeDasharray={`${PULSE.length} ${PULSE.every - PULSE.length}`} strokeDashoffset={x0 - frame * PULSE.speed} />
    </g>
  );

export const WhiteLight: React.FC = () => {
  const frame = useCurrentFrame();
  const { width } = useVideoConfig();
  const c = useColors();
  const { heading, label } = useType();
  // White light stays whole while the text calls it white, and splits on "nhưng thật ra".
  const split = useScene().line("white-light").at("nhưng thật ra") - 6;
  const beam = progress(frame, 6, 30, { easing: Easing.cubic.out });
  const whole = 1 - progress(frame, split, 14);
  const rowY = (i: number) => SPLIT.y + (i - (LIGHT.length - 1) / 2) * ROW;
  return (
    <Stage
      drawing={
        <>
          <Beam x0={0} x1={lerp(0, SPLIT.x, Math.min(1, (beam * width) / SPLIT.x))} frame={frame} color={c.foreground} />
          {whole > 0 ? <Beam x0={SPLIT.x} x1={Math.max(SPLIT.x, beam * width)} frame={frame} color={c.foreground} opacity={whole} /> : null}
          {LIGHT.map((l, i) => {
            const t = progress(frame, split + i * 3, 34, { easing: Easing.cubic.inOut });
            const fan = Math.min(1, t * 2.5);
            return (
              <g key={l.nm}>
                {t > 0 ? <line x1={SPLIT.x} y1={SPLIT.y} x2={lerp(SPLIT.x, WAVES_FROM, fan)} y2={lerp(SPLIT.y, rowY(i), fan)} stroke={l.color} strokeWidth={9} strokeLinecap="round" /> : null}
                <LightWave x0={WAVES_FROM} x1={lerp(WAVES_FROM, width, Math.max(0, (t - 0.4) / 0.6))} y={rowY(i)} length={l.nm * PX_PER_NM} amplitude={36} phase={frame / 45} color={l.color} />
              </g>
            );
          })}
        </>
      }
    >
      <TextBlock qaId="heading" text="Ánh sáng trắng gồm mọi màu" style={heading.style} color={c.foreground} x={BOX.left} y={BOX.top} width={BOX.width} reveal={{ unit: "word", start: 8, duration: 14, each: 3, dy: 0.3 }} />
      {LIGHT.map((l, i) => (
        <TextBlock
          key={l.nm} qaId={`label-${l.nm}`} text={`${l.name} ${l.nm} nm`} style={label.style} color={c.foreground} align="right"
          x={896} y={rowY(i) - 104} width={400} reveal={{ unit: "block", start: split + 18 + i * 3, duration: 12 }}
        />
      ))}
    </Stage>
  );
};
