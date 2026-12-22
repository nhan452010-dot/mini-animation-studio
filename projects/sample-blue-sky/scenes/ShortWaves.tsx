import React from "react";
import { useCurrentFrame } from "remotion";
import { Easing, progress } from "../../../core/animation";
import { AnimatedNumber, TextBlock } from "../../../core/typography";
import { LightWave } from "./LightWave";
import { BOX, LIGHT, Stage, useColors, useType } from "./shared";

const RED = LIGHT[0];
const BLUE = LIGHT[4];
/** Rayleigh scattering grows with 1/wavelength^4. */
const RATIO = (RED.nm / BLUE.nm) ** 4;

const BASE = 1720;
const UNIT = 165;
const BAR = 300;
const COLUMNS = [
  { light: RED, x: BOX.left + 130, amount: 1, start: 18 },
  { light: BLUE, x: BOX.left + BOX.width - 130 - BAR, amount: RATIO, start: 34 },
] as const;
const GROW = 44;

export const ShortWaves: React.FC = () => {
  const frame = useCurrentFrame();
  const c = useColors();
  const { heading, label, body, number } = useType();
  const grow = COLUMNS.map((b) => b.amount * progress(frame, b.start, GROW, { easing: Easing.cubic.inOut }));
  return (
    <Stage
      drawing={
        <>
          <line x1={BOX.left} x2={BOX.left + BOX.width} y1={BASE} y2={BASE} stroke={c.accent} strokeWidth={6} />
          {COLUMNS.map((b, i) => (
            <g key={b.light.nm}>
              <rect x={b.x} y={BASE - grow[i]! * UNIT} width={BAR} height={grow[i]! * UNIT} fill={b.light.color} />
              <LightWave x0={b.x - 60} x1={b.x + BAR + 60} y={BASE + 74} length={b.light.nm * 0.3} amplitude={24} phase={frame / 45} color={b.light.color} width={8} />
            </g>
          ))}
        </>
      }
    >
      <TextBlock qaId="heading" text="Lượng ánh sáng bị tán xạ" style={heading.style} color={c.foreground} x={BOX.left} y={BOX.top} width={BOX.width} reveal={{ unit: "word", start: 4, duration: 14, each: 3, dy: 0.3 }} />
      <TextBlock qaId="formula" text="\m{(700/470)^4 ≈ 4,9} lần" style={body.style} color={c.foreground} x={BOX.left} y={BOX.top + 130} width={BOX.width} reveal={{ unit: "block", start: 60, duration: 14, dy: 0.3 }} />
      {COLUMNS.map((b, i) => (
        <React.Fragment key={b.light.nm}>
          <div style={{ position: "absolute", left: b.x - 60, width: BAR + 120, top: BASE - grow[i]! * UNIT - 250, display: "flex", justifyContent: "center", opacity: progress(frame, b.start, 10) }}>
            <AnimatedNumber qaId={`value-${b.light.nm}`} from={0} to={b.amount} start={b.start} duration={GROW} easing={Easing.cubic.inOut} format={{ decimals: i ? 1 : 0, locale: "vi" }} style={number.style} color={c.foreground} align="center" />
          </div>
          <TextBlock qaId={`label-${b.light.nm}`} text={`${b.light.nm} nm`} style={label.style} color={c.foreground} align="center" x={b.x} y={BASE + 124} width={BAR} reveal={{ unit: "block", start: b.start, duration: 12 }} />
        </React.Fragment>
      ))}
    </Stage>
  );
};
