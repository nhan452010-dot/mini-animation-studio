import React, { useMemo } from "react";
import * as THREE from "three";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { StudioCanvas } from "../../../../core/render/components/StudioCanvas";
import { CelestialWorld } from "../../src/world";
import { SkyDome } from "../../src/env/SkyDome";
import { Motes } from "../../src/env/Motes";
import { CinematicPost } from "../../src/post/CinematicPost";
import { CameraRig, Vec3 } from "../../src/camera/CameraRig";
import { Leaf, makeLeaf } from "../../src/science/Leaf";
import { AnchoredLabels } from "../../src/typography/AnchoredLabels";
import { EditorialBlock } from "../../src/typography/EditorialBlock";

/**
 * SF11 — Living Energy. Macro of a sun-backed leaf: the blade glows with transmitted light, the
 * venation reads pale, and sparks of light run from the blade through the veins to the petiole — a
 * symbolic picture of sugar (sucrose) leaving the leaf through the phloem. Forest bokeh behind.
 */
const LEAF_POS: Vec3 = [0.05, 0.55, 0];
const LEAF_ROT: [number, number, number] = [-0.35, 0.25, -0.42];
const LEN = 2.6;
const FOV = 34;
const CAM_TARGET: Vec3 = [0.2, 0.75, 0];
const ease = Easing.bezier(0.22, 1, 0.36, 1);

export const SF11LivingEnergy: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const time = frame / fps;
  const cam: Vec3 = [0.35, 0.2, interpolate(frame, [0, 89], [5.6, 5.25])];
  const camera = { position: cam, target: CAM_TARGET, fov: FOV };
  const fade = (from: number, dur = 18) => interpolate(frame, [from, from + dur], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: ease });

  const leaf = useMemo(() => makeLeaf(LEN, LEN * 0.46, 9, 0.18, 0.08, 3), []);
  const toWorld = (p: THREE.Vector3): [number, number, number] => {
    const v = p.clone().applyEuler(new THREE.Euler(...LEAF_ROT)).add(new THREE.Vector3(...LEAF_POS));
    return [v.x, v.y, v.z];
  };
  const labels = [
    { id: "mid", world: toWorld(leaf.surface(0, 0.16)), text: "Gân chính", side: -1 as const, rise: -40, reach: 260, reveal: fade(34) },
    { id: "phloem", world: toWorld(leaf.veins[2].pts[16]), text: "Mạch rây: chở\nđường đi nuôi cây", side: -1 as const, rise: 60, reach: 170, reveal: fade(44) },
    { id: "blade", world: toWorld(leaf.surface(-0.55, 0.62)), text: "Phiến lá: lục lạp\ntạo đường từ ánh sáng", side: -1 as const, rise: 80, reveal: fade(54) },
  ];

  return (
    <AbsoluteFill style={{ backgroundColor: "#0C1A12" }}>
      <StudioCanvas gl={{ antialias: false }} camera={{ fov: FOV, near: 0.02, far: 4000 }}>
        <CameraRig position={cam} target={CAM_TARGET} fov={FOV} near={0.02} far={4000} />
        <CelestialWorld
          world="enchantedForest"
          overrides={{
            sunElevation: 34,
            sunAzimuth: 12,
            sunIntensity: 3.2,
            sunColor: "#FFE9B8",
            ambientIntensity: 0.9,
            sky: { zenith: "#0E2418", upper: "#1E3A22", horizon: "#4A6A30", sunGlow: "#E8D890", sunCore: "#FFF6D8" },
            fogNear: "#16301E",
            fogFar: "#28482A",
            fogSun: "#C8C070",
            fogDensity: 0.01,
            fogHeightFalloff: 0.0001,
            fogBaseHeight: -200,
            fogFarDistance: 60,
            rimStrength: 0.8,
          }}
          shadows={false}
        >
          <SkyDome radius={3000} sunSize={2.2} sunIntensity={3} glowStrength={1.2} horizonBand={0.3} cirrus={0} cumulus={0} />
          <Leaf position={LEAF_POS} rotation={LEAF_ROT} length={LEN} width={LEN * 0.46} time={time} colors={{ blade: "#2E6A30", transmit: "#8CC83A", vein: "#E6EE9A", edge: "#6A8A2A" }} flow={{ count: 160, speed: 0.12, color: "#FFE7A0", size: 0.028 }} />
          {/* out-of-focus forest highlights (bokeh) behind the leaf */}
          <Motes count={70} box={[-9, -8, -30, 9, 10, -14]} size={[0.6, 1.6]} color="#E9E08A" color2="#9CCB6A" intensity={1.4} rise={0.03} sway={0.2} seed={31} />
          <Motes count={60} box={[-2, -1.5, -1, 2.5, 3, 1.2]} size={[0.012, 0.03]} color="#FFF0B8" color2="#FFFFFF" intensity={3} rise={0.05} sway={0.1} seed={32} />
        </CelestialWorld>
        <CinematicPost
          bloomIntensity={0.95}
          bloomThreshold={0.7}
          bloomRadius={0.85}
          shadowTint="#2A4A3A"
          highlightTint="#FFE8A8"
          splitStrength={0.28}
          shadowLift={0.03}
          saturation={1.06}
          vignette={0.45}
          dof={{ focusDistance: 5.3, focusRange: 2.2, bokehScale: 2.2 }}
        />
      </StudioCanvas>
      <AnchoredLabels labels={labels} camera={camera} width={width} height={height} color="#FFF1C8" textColor="#FFF6E2" plate="rgba(14,34,18,0.55)" />
      <EditorialBlock
        width={width}
        kicker="SINH HỌC THỰC VẬT · DÒNG NĂNG LƯỢNG"
        title="Năng lượng sống"
        caption="Đường tạo ra ở lá được chuyển thành saccarozơ, theo mạch rây trong gân lá đi nuôi khắp cây."
        note="Mô hình minh hoạ: các đốm sáng tượng trưng cho dòng vận chuyển, không theo tốc độ thật."
        accent="#D8D08A"
        scrim="rgba(6,20,10,0.62)"
        reveal={{ kicker: fade(14), title: fade(20, 22), caption: fade(30), note: fade(62) }}
      />
    </AbsoluteFill>
  );
};
