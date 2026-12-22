import React from "react";
import { AbsoluteFill, useVideoConfig } from "remotion";
import { StudioCanvas } from "../../../../core/render/components/StudioCanvas";
import { CelestialWorld } from "../../src/world";
import { Lumi, LUMI_PALETTES } from "../../src/character/Lumi";
import { POSES } from "../../src/character/poses";
import { CinematicPost } from "../../src/post/CinematicPost";
import { FONT_DISPLAY, FONT_SANS } from "../../src/typography/fonts";

type View = { label: string; vi: string; x: number; y: number; yaw: number; pitch?: number; scale?: number; dy?: number };

const ROW1 = 0.62;
const ROW2 = -0.86;
const ROW3 = -2.05;
const VIEWS: View[] = [
  { label: "FRONT", vi: "Chính diện", x: -0.66, y: ROW1, yaw: 0 },
  { label: "BACK", vi: "Sau lưng", x: 0.66, y: ROW1, yaw: Math.PI },
  { label: "SIDE", vi: "Nghiêng", x: -0.66, y: ROW2, yaw: Math.PI / 2 },
  { label: "THREE-QUARTER", vi: "Ba phần tư", x: 0.66, y: ROW2, yaw: Math.PI / 4 },
];

export type LumiTurnaroundProps = { palette?: keyof typeof LUMI_PALETTES };

export const LumiTurnaround: React.FC<LumiTurnaroundProps> = ({ palette = "dawn" }) => {
  const { width, height } = useVideoConfig();
  const viewW = 2.6;
  const zoom = width / viewW;
  const pose = POSES.idle;
  const neutral = { ...POSES.idle, head: [0, 0, 0] as [number, number, number], shoulderL: [0, 0, 0.32] as [number, number, number], shoulderR: [0, 0, -0.32] as [number, number, number] };
  const label = (v: View, pill = false) => {
    const px = width / 2 + v.x * zoom;
    const py = height / 2 - (v.y - 0.05) * zoom;
    return (
      <div key={v.label} style={{ position: "absolute", left: px - 200, width: 400, top: py, textAlign: "center", fontFamily: FONT_SANS, ...(pill ? { background: "rgba(246,239,226,0.82)", borderRadius: 18, padding: "6px 0" } : {}) }}>
        <div style={{ fontSize: width * 0.018, letterSpacing: "0.3em", color: "#8a7f6c", fontWeight: 600 }}>{v.label}</div>
        <div style={{ fontSize: width * 0.024, color: "#3a3550", fontWeight: 500, marginTop: 4 }}>{v.vi}</div>
      </div>
    );
  };
  return (
    <AbsoluteFill style={{ background: "radial-gradient(120% 80% at 50% 40%, #f6efe2 0%, #e9e0cf 60%, #d9cfbd 100%)" }}>
      <StudioCanvas orthographic gl={{ alpha: true, antialias: true }} camera={{ position: [0, 0, 10], zoom, near: 0.1, far: 50 }}>
        <CelestialWorld world="ivorySanctuary" overrides={{ sunElevation: 38, sunAzimuth: 145, sunIntensity: 2.6, ambientIntensity: 1.6, rimStrength: 0.0 }} shadows={false}>
          {VIEWS.map((v) => (
            <Lumi key={v.label} pose={v.label === "FRONT" || v.label === "BACK" ? neutral : pose} palette={palette} position={[v.x, v.y, 0]} yaw={v.yaw} atmosphere={0} castShadow={false} wind={0} />
          ))}
          {/* top view: figure rotated so its crown faces the camera */}
          <group position={[-0.66, ROW3 + 0.42, 0]} rotation={[Math.PI / 2, 0, 0]}>
            <Lumi pose={neutral} palette={palette} position={[0, -0.6, 0]} atmosphere={0} castShadow={false} wind={0} />
          </group>
          {/* head detail */}
          <Lumi pose={neutral} palette={palette} position={[0.66, ROW3 + 0.2 - 0.62 * 1.7, 0]} yaw={0.35} scale={1.7} atmosphere={0} castShadow={false} wind={0} />
        </CelestialWorld>
        <CinematicPost bloomIntensity={0.35} bloomThreshold={0.95} vignette={0.15} grain={0.02} splitStrength={0.1} toneMapping="agx" exposure={1.05} />
      </StudioCanvas>
      <AbsoluteFill style={{ pointerEvents: "none" }}>
        <div style={{ position: "absolute", top: height * 0.035, width: "100%", textAlign: "center", fontFamily: FONT_DISPLAY, color: "#2b2846" }}>
          <div style={{ fontSize: width * 0.075, fontWeight: 600, lineHeight: 1 }}>LUMI</div>
          <div style={{ fontFamily: FONT_SANS, fontSize: width * 0.022, letterSpacing: "0.28em", color: "#8a7f6c", marginTop: 10 }}>CHARACTER TURNAROUND · BẢNG XOAY NHÂN VẬT</div>
        </div>
        {VIEWS.map((v) => label(v))}
        {label({ label: "TOP", vi: "Từ trên xuống", x: -0.66, y: ROW3, yaw: 0 })}
        {label({ label: "HEAD DETAIL", vi: "Chi tiết đầu", x: 0.66, y: ROW3 - 0.06, yaw: 0 }, true)}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
