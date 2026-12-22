import React from "react";
import { useCurrentFrame } from "remotion";
import { Easing, hashRange, loopPhase, progress, smoothstep } from "../../../core/animation";
import { TextBlock } from "../../../core/typography";
import { useScene } from "../../../core/workflow";
import { BOX, DOME, domePath, onDome, SKY_BLUE, Stage, useColors, useType } from "./shared";

/** Fixed positions of scattering air molecules, spread evenly over the half disc. */
const MOLECULES = Array.from({ length: 90 }, (_, i) => {
  const angle = hashRange(6, 174, "sky-angle", i);
  const r = DOME.r * Math.sqrt(hashRange(0.12, 0.92, "sky-radius", i));
  return { ...onDome(angle, r), size: hashRange(5, 11, "sky-size", i), turn: hashRange(0, 1, "sky-turn", i), delay: hashRange(0, 40, "sky-delay", i) };
});
const RAYS = Array.from({ length: 9 }, (_, i) => 14 + i * 19);
const RAY_PERIOD = 60;
/** Scattered light that reaches the eye is blue; lighter than the dome so that it stays visible. */
const RAY_COLOR = "#a8d2ff";
/** Molecules never rest: each circles its position with this radius (px) and period (frames). */
const DRIFT = 9;
const DRIFT_PERIOD = 90;

export const Everywhere: React.FC = () => {
  const frame = useCurrentFrame();
  const c = useColors();
  const { heading } = useType();
  const { timing } = useScene();
  // The Sun moves on from where the opening left it; the sky stays blue in every direction.
  const sun = onDome(70 + 50 * progress(frame, 0, timing.durationInFrames));
  const fill = progress(frame, 14, 70, { easing: Easing.sine.inOut });
  const eye = { x: DOME.cx, y: DOME.cy - 26 };
  return (
    <Stage
      drawing={
        <>
          <path d={`${domePath} Z`} fill={SKY_BLUE} opacity={0.42 * fill} />
          {MOLECULES.map((m, i) => {
            const a = 2 * Math.PI * (frame / DRIFT_PERIOD + m.turn);
            return <circle key={i} cx={m.x + DRIFT * Math.cos(a)} cy={m.y + DRIFT * Math.sin(a)} r={m.size} fill={SKY_BLUE} opacity={progress(frame, 8 + m.delay, 16)} />;
          })}
          {RAYS.map((deg, i) => {
            // A short dash travels from the dome to the eye, over and over; the ends fade.
            const t = loopPhase(frame + i * 23, RAY_PERIOD);
            const from = onDome(deg, DOME.r * (0.96 - 0.78 * t));
            const to = onDome(deg, DOME.r * (0.96 - 0.78 * Math.max(0, t - 0.12)));
            const shift = eye.y - DOME.cy;
            return (
              <line key={deg} x1={from.x} y1={from.y + shift} x2={to.x} y2={to.y + shift} stroke={RAY_COLOR} strokeWidth={11} strokeLinecap="round"
                opacity={progress(frame, 44, 24) * smoothstep(0, 0.2, t) * (1 - smoothstep(0.8, 1, t))} />
            );
          })}
          <path d={domePath} fill="none" stroke={c.accent} strokeWidth={6} strokeLinecap="round" />
          <line x1={BOX.left} x2={BOX.left + BOX.width} y1={DOME.cy} y2={DOME.cy} stroke={c.accent} strokeWidth={6} />
          <circle cx={sun.x} cy={sun.y} r={64} fill={c.foreground} />
          <circle cx={eye.x} cy={eye.y} r={26} fill={c.foreground} />
        </>
      }
    >
      <TextBlock qaId="heading" text="Nhìn hướng nào cũng thấy màu xanh" style={heading.style} color={c.foreground} align="center" x={BOX.left} y={BOX.top + 120} width={BOX.width} keepTogether={["màu xanh"]} reveal={{ unit: "word", start: 10, duration: 14, each: 3, dy: 0.3 }} />
    </Stage>
  );
};
