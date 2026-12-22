import React, { useMemo } from "react";
import { useVideoConfig } from "remotion";
import { StudioCanvas } from "../../../../core/render/components/StudioCanvas";
import { CelestialWorld } from "../../src/world";
import { SkyDome } from "../../src/env/SkyDome";
import { Terrain } from "../../src/env/Terrain";
import { Stones } from "../../src/env/Stones";
import { CumulusClouds } from "../../src/env/CumulusClouds";
import type { CumulusSpec } from "../../src/lib/cumulusVolume";
import { CinematicPost } from "../../src/post/CinematicPost";
import { CameraRig } from "../../src/camera/CameraRig";
import { Lumi } from "../../src/character/Lumi";
import { POSES } from "../../src/character/poses";
import { createNoise } from "../../src/lib/noise";
import { getLighting, LightingKey, WorldKey } from "../../src/tokens";
import { BoardFrame } from "./BoardFrame";

const BOARD_CLOUD: CumulusSpec[] = [{ base: [-5.4, 3.4, -16], radius: 2.4, height: 2.6, shape: "bank", stretch: 1.7, seed: 24 }];

/**
 * Lighting board: the 8 CELESTIAL lighting presets rendered *unmodified* (token values only, no per-shot
 * overrides) on one identical test set — LUMI, a soft stone, a lobe cloud, ground and sky — so the presets
 * can be compared directly. Each cell lists the token parameters and where the preset is used in a shot.
 */
type Cell = { key: LightingKey; world: WorldKey; vi: string; usedIn: string };

const CELLS: Cell[] = [
  { key: "goldenSunrise", world: "goldenDawn", vi: "Bình minh vàng", usedIn: "Proto A · SF01 · SF08" },
  { key: "softDaylight", world: "celestialBlue", vi: "Nắng dịu ban ngày", usedIn: "Proto B · SF03 · SF06" },
  { key: "overcastAtmospheric", world: "celestialBlue", vi: "Trời âm u", usedIn: "chỉ trên bảng này" },
  { key: "forestFiltered", world: "enchantedForest", vi: "Nắng lọc qua tán rừng", usedIn: "SF04 · SF11" },
  { key: "sunset", world: "crimsonHorizon", vi: "Hoàng hôn", usedIn: "SF02" },
  { key: "moonlight", world: "astralNight", vi: "Ánh trăng", usedIn: "SF07" },
  { key: "celestialIllumination", world: "ivorySanctuary", vi: "Chiếu sáng thiên giới", usedIn: "SF05" },
  { key: "scientificMacro", world: "astralNight", vi: "Cận cảnh khoa học", usedIn: "Proto C · SF09 · SF10" },
];

const CellScene: React.FC<{ cell: Cell; w: number; h: number }> = ({ cell, w, h }) => {
  const height = useMemo(() => {
    const n = createNoise(4);
    return (x: number, z: number) => 0.15 * n.fbm2(x * 0.15, z * 0.15, 3) - Math.max(0, -z - 12) * 0.02;
  }, []);
  const L = getLighting(cell.key);
  return (
    <StudioCanvas width={w} height={h} gl={{ antialias: false }} camera={{ fov: 30, near: 0.05, far: 6000 }}>
      <CameraRig position={[2.6, 1.35, 4.6]} target={[0, 0.75, 0]} fov={30} near={0.05} far={6000} />
      <CelestialWorld world={cell.world} lighting={cell.key} overrides={{ fogDensity: 0.01, fogHeightFalloff: 0.05 }} shadowFocus={[0, 0.5, 0]} shadowExtent={4}>
        <SkyDome radius={4000} cirrus={0.3} stars={cell.world === "astralNight" ? 0.8 : 0} milkyWay={cell.world === "astralNight" ? 0.4 : 0} />
        <Terrain height={height} size={[80, 80]} center={[0, -20]} segments={[80, 80]} colors={["#6E6A5C", "#8F8A76", "#B4AD94"]} />
        <Stones stones={[{ position: [-1.25, 0.05, -0.6], scale: [0.55, 0.42, 0.5], seed: 3 }]} />
        <CumulusClouds clouds={BOARD_CLOUD} shadowColor={L.ambient.ground} ambientTop={L.ambient.sky} silver={0.6} thickness={18} />
        <Lumi pose={POSES.idle} position={[0.3, height(0.3, 0), 0]} yaw={0.6} time={1.2} wind={0.4} />
      </CelestialWorld>
      <CinematicPost bloomIntensity={L.bloom?.intensity ?? 0.8} bloomThreshold={L.bloom?.threshold ?? 0.75} bloomRadius={L.bloom?.radius ?? 0.75} exposure={(L as { exposure?: number }).exposure ?? 1} />
    </StudioCanvas>
  );
};

export const LightingBoard: React.FC = () => {
  const { width } = useVideoConfig();
  const u = width / 1440;
  const cw = 600 * u;
  const ch = 360 * u;
  return (
    <BoardFrame width={width} title="Ánh sáng" subtitle="LIGHTING BOARD · 8 PRESET · GIÁ TRỊ TOKEN GỐC" footer="Cùng một bộ cảnh thử (nền trung tính) cho mọi preset">
      <div style={{ position: "absolute", left: 80 * u, top: 240 * u, display: "grid", gridTemplateColumns: `${cw}px ${cw}px`, columnGap: 80 * u, rowGap: 34 * u }}>
        {CELLS.map((c) => {
          const L = getLighting(c.key);
          return (
            <div key={c.key}>
              <div style={{ width: cw, height: ch, borderRadius: 18 * u, overflow: "hidden", boxShadow: `0 ${6 * u}px ${24 * u}px rgba(31,37,64,0.18)` }}>
                <CellScene cell={c} w={cw} h={ch} />
              </div>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", marginTop: 12 * u }}>
                <span style={{ fontWeight: 600, fontSize: 34 * u }}>{c.vi}</span>
                <span style={{ fontSize: 22 * u, color: "#6B7390" }}>{c.key}</span>
              </div>
              <div style={{ fontSize: 23 * u, color: "#3A4060", marginTop: 4 * u, lineHeight: 1.35 }}>
                Mặt trời {L.sun.elevationDeg}° / {L.sun.azimuthDeg}° · I {L.sun.intensity} · môi trường {L.ambient.intensity}
                <span style={{ display: "inline-block", width: 18 * u, height: 18 * u, borderRadius: 9 * u, background: L.sun.color, marginLeft: 10 * u, verticalAlign: "middle", border: "1px solid rgba(0,0,0,0.15)" }} />
              </div>
              <div style={{ fontSize: 22 * u, color: "#8A6A2A", marginTop: 2 * u }}>Dùng trong: {c.usedIn}</div>
            </div>
          );
        })}
      </div>
    </BoardFrame>
  );
};
