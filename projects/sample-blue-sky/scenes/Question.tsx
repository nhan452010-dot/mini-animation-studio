import React from "react";
import { useCurrentFrame } from "remotion";
import { Easing, progress } from "../../../core/animation";
import { TextBlock } from "../../../core/typography";
import { useScene } from "../../../core/workflow";
import { BOX, DOME, domePath, onDome, Stage, useColors, useType } from "./shared";

export const Question: React.FC = () => {
  const frame = useCurrentFrame();
  const c = useColors();
  const { title } = useType();
  const { timing } = useScene();
  // Drawing starts before the cut so that the first frame, often used as the thumbnail, is not empty.
  const draw = progress(frame, -16, 40, { easing: Easing.cubic.inOut });
  const sun = onDome(18 + 52 * progress(frame, 0, timing.durationInFrames));
  return (
    <Stage
      drawing={
        <>
          <path d={domePath} fill="none" stroke={c.accent} strokeWidth={6} strokeLinecap="round" pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - draw} />
          <line x1={BOX.left} x2={BOX.left + BOX.width * draw} y1={DOME.cy} y2={DOME.cy} stroke={c.accent} strokeWidth={6} />
          <circle cx={sun.x} cy={sun.y} r={64} fill={c.foreground} />
          <circle cx={DOME.cx} cy={DOME.cy - 26} r={26} fill={c.accent} opacity={draw} />
        </>
      }
    >
      <TextBlock
        qaId="title" text="Vì sao bầu trời có màu xanh?" style={title.style} minFontSize={title.minFontSize} color={c.foreground} align="center"
        keepTogether={["bầu trời", "màu xanh"]} x={BOX.left} y={BOX.top + 120} width={BOX.width} maxLines={2}
        reveal={{ unit: "word", start: -4, duration: 16, each: 4, dy: 0.35 }}
      />
    </Stage>
  );
};
