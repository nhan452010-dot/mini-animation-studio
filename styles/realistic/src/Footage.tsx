import React from "react";
import { AbsoluteFill, Easing, interpolate, OffthreadVideo, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import tokens from "../tokens/DESIGN_TOKENS.json";

export interface FootageProps {
  /** File inside public/, e.g. "footage/lakeside.mp4", or a full URL. null: a notice that says how to render it. */
  src: string | null;
  /** Seconds of the footage to skip. */
  from?: number;
  /** Slow move into the picture: scale at the start and at the end of the shot. */
  zoom?: readonly [number, number];
  /** Point the zoom keeps still, as fractions of the picture. */
  focus?: readonly [number, number];
}

/**
 * A clip rendered with blender/render.py, filling the frame. Its sound is never used: narration, music and
 * ambience belong to the audio mix of the video (core/audio).
 */
export const Footage: React.FC<FootageProps> = ({ src, from = 0, zoom = [1, 1], focus = [0.5, 0.5] }) => {
  const frame = useCurrentFrame();
  const { durationInFrames, fps, width } = useVideoConfig();
  if (src === null) {
    return (
      <AbsoluteFill style={{ background: tokens.color.paper, color: tokens.color.text, justifyContent: "center", padding: width * 0.1, fontSize: width * 0.036, lineHeight: 1.5 }}>
        <div>
          This picture is rendered with Blender first. See styles/realistic/docs/HOW_TO.md, then pass the file as the property “footage”.
        </div>
      </AbsoluteFill>
    );
  }
  const scale = interpolate(frame, [0, Math.max(1, durationInFrames - 1)], [...zoom], { easing: Easing.inOut(Easing.sin), extrapolateRight: "clamp" });
  const url = /^(https?:)?\/\//.test(src) ? src : staticFile(src);
  return (
    <AbsoluteFill style={{ overflow: "hidden", background: "black" }}>
      <OffthreadVideo
        src={url}
        muted
        trimBefore={Math.round(from * fps)}
        style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${scale})`, transformOrigin: `${focus[0] * 100}% ${focus[1] * 100}%` }}
      />
    </AbsoluteFill>
  );
};
