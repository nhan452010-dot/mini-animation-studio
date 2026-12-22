import React, { useMemo } from "react";
import { AbsoluteFill, useVideoConfig } from "remotion";
import { StudioCanvas } from "../../../../core/render/components/StudioCanvas";
import * as THREE from "three";
import { CelestialWorld } from "../../src/world";
import { Lumi, LUMI_PALETTES } from "../../src/character/Lumi";
import { POSES, Pose, runPose, walkPose } from "../../src/character/poses";
import { CinematicPost } from "../../src/post/CinematicPost";
import { Stones } from "../../src/env/Stones";
import { FONT_DISPLAY, FONT_SANS } from "../../src/typography/fonts";

type Cell = { en: string; vi: string; pose: Pose; lift?: number; yaw?: number; palette?: keyof typeof LUMI_PALETTES; dx?: number; seat?: boolean };

const CELLS: Cell[] = [
  { en: "IDLE", vi: "Đứng nghỉ", pose: POSES.idle, yaw: 0.45 },
  { en: "WALKING", vi: "Đi bộ", pose: walkPose(0.25), yaw: 1.2 },
  { en: "RUNNING", vi: "Chạy", pose: runPose(0.3), yaw: 1.25 },
  { en: "SITTING", vi: "Ngồi", pose: POSES.sit, yaw: 0.8, lift: 0.2, seat: true },
  { en: "LOOKING UP", vi: "Ngước nhìn", pose: POSES.lookUp, yaw: 0.5 },
  { en: "DISCOVERING", vi: "Khám phá", pose: POSES.discover, yaw: 0.9 },
  { en: "FLYING", vi: "Bay", pose: POSES.fly, lift: -0.12, yaw: 1.3, dx: 0.16 },
  { en: "GLIDING", vi: "Lướt gió", pose: POSES.glide, lift: -0.1, yaw: 2.4 },
  { en: "LANDING", vi: "Đáp xuống", pose: POSES.land, yaw: 0.6 },
  { en: "REACHING", vi: "Vươn tới ánh sáng", pose: POSES.reach, yaw: 0.5 },
  { en: "ASTRAL VARIANT", vi: "Biến thể Đêm tinh tú", pose: POSES.idle, yaw: 0.45, palette: "astral" },
  { en: "SANCTUARY VARIANT", vi: "Biến thể Thánh đường", pose: POSES.idle, yaw: 0.45, palette: "sanctuary" },
];

const COLS = 3;
const CELL_W = 1.2;
const CELL_H = 1.43;
const CAM_Y = 2.2;
const COS_T = Math.cos(Math.atan2(CAM_Y, 10));

export const LumiPoseSheet: React.FC = () => {
  const { width, height } = useVideoConfig();
  const viewW = COLS * CELL_W;
  const zoom = width / viewW;
  const viewH = height / zoom;
  // screen-space row baselines (ortho camera tilted by atan(CAM_Y/10))
  const firstGround = viewH / 2 - 0.62 - 1.06;
  const cellPos = (i: number) => {
    const c = i % COLS;
    const r = Math.floor(i / COLS);
    const screenY = firstGround - r * CELL_H;
    return { x: (c - (COLS - 1) / 2) * CELL_W, y: screenY / COS_T, screenY };
  };
  const ground = useMemo(() => new THREE.CircleGeometry(0.42, 48).rotateX(-Math.PI / 2), []);
  return (
    <AbsoluteFill style={{ background: "radial-gradient(120% 80% at 50% 40%, #f6efe2 0%, #ebe2d1 60%, #dcd2c0 100%)" }}>
      <StudioCanvas orthographic gl={{ alpha: true, antialias: true }} camera={{ position: [0, CAM_Y, 10], zoom, near: 0.1, far: 50 }}>
        <CelestialWorld world="ivorySanctuary" overrides={{ sunElevation: 42, sunAzimuth: 150, sunIntensity: 2.4, ambientIntensity: 1.55, rimStrength: 0 }} shadowFocus={[0, -0.6, 0]} shadowExtent={3.8} shadowMapSize={4096}>
          {CELLS.map((cell, i) => {
            const p = cellPos(i);
            return (
              <group key={cell.en} position={[p.x, p.y, 0]}>
                <mesh geometry={ground} receiveShadow position={[0, 0.001, 0]}>
                  <shadowMaterial opacity={0.18} color="#3a3550" />
                </mesh>
                {cell.seat && <Stones stones={[{ position: [0, 0.09, -0.06], scale: [0.26, 0.17, 0.22], seed: 4 }]} color="#CDBFA6" rim={0} />}
                <Lumi pose={cell.pose} palette={cell.palette ?? "dawn"} position={[cell.dx ?? 0, cell.lift ?? 0, 0]} yaw={cell.yaw ?? 0.5} atmosphere={0} wind={0.2} time={0.4} />
              </group>
            );
          })}
        </CelestialWorld>
        <CinematicPost bloomIntensity={0.35} bloomThreshold={0.95} vignette={0.15} grain={0.02} splitStrength={0.1} toneMapping="agx" exposure={1.05} />
      </StudioCanvas>
      <AbsoluteFill style={{ pointerEvents: "none" }}>
        <div style={{ position: "absolute", top: height * 0.03, width: "100%", textAlign: "center", fontFamily: FONT_DISPLAY, color: "#2b2846" }}>
          <div style={{ fontSize: width * 0.07, fontWeight: 600, lineHeight: 1 }}>LUMI — Pose Sheet</div>
          <div style={{ fontFamily: FONT_SANS, fontSize: width * 0.02, letterSpacing: "0.28em", color: "#8a7f6c", marginTop: 10 }}>BẢNG TƯ THẾ · CÙNG MỘT RIG, CÙNG TỶ LỆ</div>
        </div>
        {CELLS.map((cell, i) => {
          const p = cellPos(i);
          const px = width / 2 + p.x * zoom;
          const py = height / 2 - (p.screenY - 0.1) * zoom;
          return (
            <div key={cell.en} style={{ position: "absolute", left: px - 210, width: 420, top: py, textAlign: "center", fontFamily: FONT_SANS }}>
              <div style={{ fontSize: width * 0.016, letterSpacing: "0.26em", color: "#8a7f6c", fontWeight: 600 }}>{cell.en}</div>
              <div style={{ fontSize: width * 0.022, color: "#3a3550", fontWeight: 500, marginTop: 2 }}>{cell.vi}</div>
            </div>
          );
        })}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
