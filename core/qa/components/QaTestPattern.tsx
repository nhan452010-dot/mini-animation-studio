import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { FrameCodeStrip } from "../../render/components/FrameCodeStrip";
import { marginSafeArea } from "../../render/formats";
import { QaLayoutProbe } from "./QaLayoutProbe";

/**
 * Neutral 2D pattern with continuous motion for QA self-tests. Every defect can be switched on
 * through props, so the same composition yields a clean control video and intentionally defective
 * videos. Frame ranges are inclusive. Purely technical: no artistic style.
 */
export interface QaTestPatternProps extends Record<string, unknown> {
  /** Frames rendered fully black. */
  black?: [number, number] | null;
  /** Frames whose content repeats the first frame of the range (animation stall / static hold). */
  freeze?: [number, number] | null;
  /** Frames with alternating bright/dark exposure. */
  flicker?: [number, number] | null;
  /** Frames where one small block (about 2 % of the frame) blinks. */
  localFlicker?: [number, number] | null;
  /** Frames whose colour alternates at about the same brightness. */
  colorFlicker?: [number, number] | null;
  /** One corrupted frame (inverted, shifted blocks). */
  glitchFrame?: number | null;
  /** Hard cut: from this frame on, the pattern jumps to a different look. */
  cutAt?: number | null;
  /** A fixed-size caption box whose text overflows it. */
  textOverflow?: boolean;
  /** Title pushed outside the safe area. */
  outsideSafeArea?: boolean;
}

const inRange = (f: number, r?: [number, number] | null) => !!r && f >= r[0] && f <= r[1];

export const QaTestPattern: React.FC<QaTestPatternProps> = ({
  black = null,
  freeze = null,
  flicker = null,
  localFlicker = null,
  colorFlicker = null,
  glitchFrame = null,
  cutAt = null,
  textOverflow = false,
  outsideSafeArea = false,
}) => {
  const realFrame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const frame = freeze && inRange(realFrame, freeze) ? freeze[0] : realFrame;
  const t = frame / fps;
  const u = width / 1440;
  const safe = marginSafeArea(width, height, 0.1);
  const afterCut = cutAt !== null && realFrame >= cutAt;
  const hue = afterCut ? 25 : 215;

  if (inRange(realFrame, black)) {
    return (
      <AbsoluteFill style={{ background: "#000" }}>
        <FrameCodeStrip />
      </AbsoluteFill>
    );
  }

  const glitch = glitchFrame === realFrame;
  const flick = inRange(realFrame, flicker) ? (realFrame % 2 === 0 ? 0.55 : 0) : 0;

  return (
    <AbsoluteFill>
      {/* Content layer; the glitch filter must not corrupt the frame code strip below. */}
      <AbsoluteFill style={{ background: `linear-gradient(${160 + t * 20}deg, hsl(${hue},18%,${afterCut ? 34 : 22}%), hsl(${hue + 30},14%,${afterCut ? 58 : 46}%))`, filter: glitch ? "invert(1) hue-rotate(90deg)" : undefined }}>
        {/* Orbiting discs and a rotating bar: motion everywhere in the frame. */}
        {[0, 1, 2, 3, 4].map((i) => {
          const a = t * (0.8 + i * 0.15) + i * 1.3;
          return (
            <div
              key={i}
              style={{
                position: "absolute",
                left: width / 2 + Math.cos(a) * (220 + i * 70) * u - 70 * u,
                top: height * 0.52 + Math.sin(a) * (300 + i * 90) * u - 70 * u,
                width: 140 * u,
                height: 140 * u,
                borderRadius: "50%",
                background: `hsl(${hue + i * 12}, 10%, ${70 - i * 6}%)`,
              }}
            />
          );
        })}
        <div
          style={{
            position: "absolute",
            left: width / 2 - 500 * u,
            top: height * 0.52 - 12 * u,
            width: 1000 * u,
            height: 24 * u,
            background: "rgba(240,240,240,0.8)",
            transform: `rotate(${t * 40}deg)`,
          }}
        />
        {glitch ? (
          <div style={{ position: "absolute", left: 0, top: height * 0.3, width, height: height * 0.12, background: "#00ff66", transform: `translateX(${width * 0.2}px)` }} />
        ) : null}
        <div
          data-qa-id="title"
          style={{
            position: "absolute",
            left: outsideSafeArea ? -60 * u : safe.left,
            top: safe.top,
            width: 900 * u,
            fontFamily: "DejaVu Sans, sans-serif",
            fontSize: 72 * u,
            fontWeight: 700,
            color: "#f4f4f5",
          }}
        >
          Kiểm tra QA
        </div>
        <div
          data-qa-id="caption"
          style={{
            position: "absolute",
            left: safe.left,
            top: height - safe.bottom - 200 * u,
            width: 700 * u,
            height: 150 * u,
            fontFamily: "DejaVu Sans, sans-serif",
            fontSize: 48 * u,
            lineHeight: 1.2,
            color: "#e4e4e7",
            overflow: "visible",
          }}
        >
          {textOverflow
            ? "Phụ đề quá dài: dòng chữ này cố tình vượt khỏi khung để kiểm tra công cụ phát hiện tràn chữ"
            : "Phụ đề vừa khung"}
        </div>
        {inRange(realFrame, localFlicker) && realFrame % 2 === 0 ? (
          <div style={{ position: "absolute", left: width * 0.62, top: height * 0.24, width: width * 0.16, height: height * 0.12, background: "#f4f4f5" }} />
        ) : null}
        {/* BT.709 luma 112 and 107 of 255: the brightness check alone does not see this strobe. */}
        {inRange(realFrame, colorFlicker) ? <AbsoluteFill style={{ background: realFrame % 2 === 0 ? "rgb(230,80,80)" : "rgb(40,132,60)", opacity: 0.6 }} /> : null}
        {flick > 0 ? <AbsoluteFill style={{ background: `rgba(255,255,255,${flick})` }} /> : null}
      </AbsoluteFill>
      <QaLayoutProbe />
      <FrameCodeStrip />
    </AbsoluteFill>
  );
};
