import React, { useMemo } from "react";
import * as THREE from "three";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { StudioCanvas } from "../../../../core/render/components/StudioCanvas";
import { CelestialWorld } from "../../src/world";
import { SkyDome } from "../../src/env/SkyDome";
import { Motes } from "../../src/env/Motes";
import { CinematicPost } from "../../src/post/CinematicPost";
import { CameraRig, Vec3 } from "../../src/camera/CameraRig";
import { Chloroplast, chloroplastLayout } from "../../src/science/Chloroplast";
import { AnchoredLabels, projectToScreen } from "../../src/typography/AnchoredLabels";
import { EditorialBlock } from "../../src/typography/EditorialBlock";
import { FONT_SANS } from "../../src/typography/fonts";

/**
 * SF10 — Microscopic Universe. A cut-away chloroplast floats in a dark teal cytoplasm like a nebula:
 * double envelope, grana stacks joined by stroma lamellae, starch grains, ribosome dust. Anchored
 * Vietnamese callouts, a model-true scale bar, and the editorial block in the bottom safe area.
 */
const AXES: [number, number, number] = [3, 1.15, 1.55];
const POS: Vec3 = [0, 1.05, 0];
const SCALE = 0.6;
const CAM_TARGET: Vec3 = [0, 0.15, 0];
const FOV = 32;
const ease = Easing.bezier(0.22, 1, 0.36, 1);

export const SF10MicroscopicUniverse: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const time = frame / fps;
  const u = width / 1440;
  const rot: [number, number, number] = [0.62, -0.18 + time * 0.035, 1.12];
  const cam: Vec3 = [0, 0.2, interpolate(frame, [0, 89], [9.4, 8.9])];
  const camera = { position: cam, target: CAM_TARGET, fov: FOV };
  const fade = (from: number, dur = 18) => interpolate(frame, [from, from + dur], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: ease });

  const layout = useMemo(() => chloroplastLayout(AXES, 4), []);
  const toWorld = (p: [number, number, number]): [number, number, number] => {
    const v = new THREE.Vector3(...p).applyEuler(new THREE.Euler(...rot)).multiplyScalar(SCALE).add(new THREE.Vector3(...POS));
    return [v.x, v.y, v.z];
  };
  // pick a granum near the visible centre and the larger starch grain for callouts
  const granum = layout.grana.reduce((best, g) => (Math.abs(g.c[0] - 0.6) + Math.abs(g.c[2] + 0.6) < Math.abs(best.c[0] - 0.6) + Math.abs(best.c[2] + 0.6) ? g : best), layout.grana[0]);
  const labels = [
    { id: "env", world: toWorld([AXES[0] * 0.12, -AXES[1] * 0.99, 0]), text: "Màng kép", side: 1 as const, rise: -70, reach: 50, reveal: fade(30) },
    { id: "grana", world: toWorld([granum.c[0], granum.c[1] + 0.25, granum.c[2]]), text: "Grana: chồng túi\nthylakoid", side: -1 as const, rise: -30, reach: 290, reveal: fade(38) },
    { id: "stroma", world: toWorld([-0.35, 0.62, -0.5]), text: "Chất nền\n(stroma)", side: -1 as const, rise: 60, reveal: fade(46) },
    { id: "starch", world: toWorld([layout.starch[1].c[0], layout.starch[1].c[1] + 0.16, layout.starch[1].c[2] + 0.2]), text: "Hạt tinh bột", side: -1 as const, rise: -40, reveal: fade(54) },
  ];

  // model-true scale bar: 2 µm at the organelle's depth (model unit = 1 µm before SCALE)
  const sa = projectToScreen(POS, camera, width, height);
  const sb = projectToScreen([POS[0] + 2 * SCALE, POS[1], POS[2]], camera, width, height);
  const barPx = Math.hypot(sb.x - sa.x, sb.y - sa.y);

  return (
    <AbsoluteFill style={{ backgroundColor: "#04121A" }}>
      <StudioCanvas gl={{ antialias: false }} camera={{ fov: FOV, near: 0.05, far: 4000 }}>
        <CameraRig position={cam} target={CAM_TARGET} fov={FOV} near={0.05} far={4000} />
        <CelestialWorld
          world="astralNight"
          lighting="scientificMacro"
          overrides={{
            sky: { zenith: "#03111A", upper: "#072430", horizon: "#0E3A3E", sunGlow: "#1F6A5E", sunCore: "#9FE6C8" },
            sunElevation: 40,
            sunAzimuth: -140,
            sunColor: "#D8FFE8",
            ambientSky: "#3A8A7A",
            ambientGround: "#0A2A2A",
            fogNear: "#06222A",
            fogFar: "#0B3036",
            fogSun: "#14504A",
            fogDensity: 0.02,
            fogHeightFalloff: 0.0001,
            fogBaseHeight: -200,
            fogFarDistance: 40,
            rimColor: "#BFF4D8",
            rimStrength: 1.0,
          }}
          shadows={false}
        >
          <SkyDome radius={3000} sunSize={0.4} sunIntensity={0.4} glowStrength={0.5} horizonBand={0.2} stars={0.2} milkyWay={0.0} />
          <Chloroplast axes={AXES} position={POS} rotation={rot} scale={SCALE} reveal={fade(0, 40)} />
          {/* a second organelle deep in the cytoplasm for scale and depth */}
          <Chloroplast axes={AXES} position={[-3.2, 4.6, -12]} rotation={[0.3, 1.2, -0.5]} scale={0.7} seed={9} />
          <Motes count={260} box={[-5, -6, -8, 5, 6, 3]} size={[0.012, 0.035]} color="#A8F0D0" color2="#E6FFF2" intensity={2.4} rise={0.04} sway={0.25} seed={14} />
        </CelestialWorld>
        <CinematicPost
          bloomIntensity={0.9}
          bloomThreshold={0.66}
          bloomRadius={0.8}
          shadowTint="#0E3A44"
          highlightTint="#E6FFD8"
          splitStrength={0.25}
          shadowLift={0.03}
          dof={{ focusDistance: 9, focusRange: 4, bokehScale: 1.6 }}
        />
      </StudioCanvas>
      <AnchoredLabels labels={labels} camera={camera} width={width} height={height} color="#CFF7DC" textColor="#EAF7EE" plate="rgba(4,24,28,0.62)" />
      <div style={{ position: "absolute", left: 96 * u, top: 1600 * u, opacity: fade(60), display: "flex", flexDirection: "column", alignItems: "flex-start" }}>
        <div style={{ width: barPx, height: 4 * u, background: "#EAF7EE", borderRadius: 2 * u }} />
        <div style={{ fontFamily: FONT_SANS, fontWeight: 500, fontSize: 38 * u, color: "#EAF7EE", marginTop: 8 * u }}>2 µm</div>
      </div>
      <EditorialBlock
        width={width}
        kicker="SINH HỌC TẾ BÀO · QUANG HỢP"
        title="Lục lạp"
        caption="Bào quan diễn ra quang hợp: pha sáng ở màng thylakoid, chu trình Calvin trong chất nền."
        note="Mô hình minh hoạ, đã giản lược số lượng và tỉ lệ các cấu trúc."
        accent="#9FD8BC"
        reveal={{ kicker: fade(14), title: fade(20, 22), caption: fade(32), note: fade(64) }}
      />
    </AbsoluteFill>
  );
};
