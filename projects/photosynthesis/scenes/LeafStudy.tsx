import React from "react";
import * as THREE from "three";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { ShotCamera, useShotState } from "../../../core/camera/react/ShotCamera";
import { StudioCanvas } from "../../../core/render/components/StudioCanvas";
import { LightTrail } from "../../../styles/celestial/src/env/LightTrail";
import { Motes } from "../../../styles/celestial/src/env/Motes";
import { SkyDome } from "../../../styles/celestial/src/env/SkyDome";
import { CinematicPost } from "../../../styles/celestial/src/post/CinematicPost";
import { Leaf, makeLeaf } from "../../../styles/celestial/src/science/Leaf";
import { CelestialWorld } from "../../../styles/celestial/src/world";
import { ease, landing, leafCamera } from "./leafCamera";

const rotation: [number, number, number] = [-0.2, 0.05, 0.35];
const patch = makeLeaf(2.6, 1.2, 9, 0.18, 0.08, 3).surface(0.32, 0.52);
const base = new THREE.Vector3(...landing).sub(patch.applyEuler(new THREE.Euler(...rotation)));
const colors = { blade: "#2E6A30", transmit: "#8CC83A", vein: "#E6EE9A", edge: "#6A8A2A" };

// The pack's vein particles represent exported sugar. This study follows incoming light instead.
export const noFlow = { count: 0, speed: 0, size: 0, color: "#ffffff" };
function glint(frame: number): [number, number, number] {
  const t = ease(Math.min(1, Math.max(0, (frame + 22) / 116)));
  return [
    landing[0] - 0.7 * (1 - t) + Math.sin(t * Math.PI) * 0.22,
    landing[1] + 1.45 * (1 - t),
    landing[2] + 0.032 + 0.94 * (1 - t),
  ];
}

export const LeafStudy: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const eye = useShotState(leafCamera).position;
  const points = Array.from({ length: 20 }, (_, i) => glint(frame - 19 + i));
  return (
    <StudioCanvas gl={{ antialias: true }}>
      <ShotCamera shot={leafCamera} />
      <CelestialWorld world="enchantedForest" shadows={false} overrides={{
        sunElevation: 34, sunAzimuth: 12, sunIntensity: 3.2, sunColor: "#FFE9B8",
        sky: { zenith: "#0E2418", upper: "#1E3A22", horizon: "#4A6A30", sunGlow: "#E8D890", sunCore: "#FFF6D8" },
      }}>
        <SkyDome radius={3000} sunSize={2.2} sunIntensity={3} glowStrength={1.2} horizonBand={0.3} cirrus={0} cumulus={0} />
        <Motes count={100} box={[-14, -8, -24, 14, 10, -12]} size={[0.6, 1.4]} color="#E9E08A" color2="#9CCB6A" intensity={1.4} seed={31} />
        <Motes count={60} box={[-2, -1, -1, 2, 3, 0.7]} size={[0.008, 0.024]} color="#FFF0B8" intensity={3} rise={0.08} seed={32} />
        <Leaf position={base.toArray()} rotation={rotation} length={2.6} width={1.2} time={frame / fps} flow={noFlow} colors={colors} />
        <LightTrail points={points} eye={[...eye]} width={0.034} color="#FFCB58" intensity={3} />
        <mesh position={glint(frame)}>
          <sphereGeometry args={[0.021, 24, 16]} />
          <meshBasicMaterial color={[9, 5, 1]} />
        </mesh>
      </CelestialWorld>
      <CinematicPost grain={0} bloomIntensity={1.1} bloomThreshold={0.8} shadowTint="#2A4A3A" highlightTint="#FFE8A8" splitStrength={0.28} />
    </StudioCanvas>
  );
};
