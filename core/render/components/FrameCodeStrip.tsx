import React from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { DEFAULT_FRAME_CODE_REGION, FRAME_CODE_CELLS, encodeFrameCode, type FrameCodeRegion } from "../frame-code";

/** Draws the frame code for the current frame (see core/render/frame-code.ts). */
export const FrameCodeStrip: React.FC<{ region?: FrameCodeRegion }> = ({ region = DEFAULT_FRAME_CODE_REGION }) => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const cells = encodeFrameCode(frame);
  const cellW = (region.width * width) / FRAME_CODE_CELLS;
  return (
    <div
      style={{
        position: "absolute",
        left: region.x * width,
        top: region.y * height,
        width: region.width * width,
        height: region.height * height,
        display: "flex",
      }}
    >
      {cells.map((on, i) => (
        <div key={i} style={{ width: cellW, height: "100%", background: on ? "#ffffff" : "#000000" }} />
      ))}
    </div>
  );
};
