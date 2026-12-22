import React from "react";
import { useCurrentFrame } from "remotion";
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

export const WhiteLight: React.FC = () => {
  const frame = useCurrentFrame();
  const c = useColors();
  const { heading, label } = useType();
  // White light stays whole while the text calls it white, and splits on "nhưng thật ra".
  const split = useScene().line("white-light").at("nhưng thật ra") - 6;
  const beam = progress(frame, 6, split - 6, { easing: Easing.sine.inOut });
  const rowY = (i: number) => SPLIT.y + (i - (LIGHT.length - 1) / 2) * ROW;
  return (
    <Stage
      drawing={
        <>
          <line x1={0} y1={SPLIT.y} x2={lerp(0, SPLIT.x, beam)} y2={SPLIT.y} stroke={c.foreground} strokeWidth={22} />
          {LIGHT.map((l, i) => {
            const t = progress(frame, split + i * 3, 34, { easing: Easing.cubic.inOut });
            const fan = Math.min(1, t * 2.5);
            return (
              <g key={l.nm}>
                {t > 0 ? <line x1={SPLIT.x} y1={SPLIT.y} x2={lerp(SPLIT.x, WAVES_FROM, fan)} y2={lerp(SPLIT.y, rowY(i), fan)} stroke={l.color} strokeWidth={9} strokeLinecap="round" /> : null}
                <LightWave x0={WAVES_FROM} x1={lerp(WAVES_FROM, 1440, Math.max(0, (t - 0.4) / 0.6))} y={rowY(i)} length={l.nm * PX_PER_NM} amplitude={36} phase={frame / 45} color={l.color} />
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
