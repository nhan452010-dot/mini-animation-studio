import React from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { StudioCanvas } from "../../../../core/render/components/StudioCanvas";
import { CelestialWorld } from "../../src/world";
import { SkyDome } from "../../src/env/SkyDome";
import { Motes } from "../../src/env/Motes";
import { CinematicPost } from "../../src/post/CinematicPost";
import { CameraRig, Vec3 } from "../../src/camera/CameraRig";
import { Lumi } from "../../src/character/Lumi";
import { POSES } from "../../src/character/poses";
import { ArchipelagoScene, SEA_TOP } from "../../src/scenes/archipelago";
import type { CumulusSpec } from "../../src/lib/cumulusVolume";

/**
 * SF03 — Floating Islands. Vertical layering for 9:16: a high island top-left, the hero island with its
 * grove and waterfall mid-frame, the cloud sea below; LUMI glides in the lower-left third for scale.
 */
export type HeroQualityProps = { quality?: "preview" | "final" };

const add = (a: Vec3, b: Vec3, k = 1): Vec3 => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k];
const norm = (a: Vec3): Vec3 => {
  const l = Math.hypot(a[0], a[1], a[2]);
  return [a[0] / l, a[1] / l, a[2] / l];
};

/** Cumulus banks rising from the sea around and below the hero island. */
const BANKS: CumulusSpec[] = [
  { base: [-46, SEA_TOP - 34, -150], radius: 30, height: 34, shape: "bank", stretch: 1.7, seed: 41 },
  { base: [62, SEA_TOP - 30, -190], radius: 34, height: 40, shape: "bank", stretch: 1.6, seed: 42 },
  { base: [-120, SEA_TOP - 34, -330], radius: 52, height: 62, shape: "bank", stretch: 1.8, seed: 43 },
  { base: [20, SEA_TOP - 40, -420], radius: 60, height: 66, shape: "bank", stretch: 1.9, seed: 44 },
  { base: [170, SEA_TOP - 34, -480], radius: 58, height: 76, shape: "bank", stretch: 1.7, seed: 45 },
  { base: [-250, SEA_TOP - 30, -700], radius: 90, height: 112, shape: "bank", stretch: 1.8, seed: 46 },
  { base: [70, SEA_TOP - 30, -900], radius: 110, height: 120, shape: "bank", stretch: 2, seed: 47 },
];

export const SF03FloatingIslands: React.FC<HeroQualityProps> = ({ quality = "final" }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const time = frame / fps;
  const t = interpolate(frame, [0, durationInFrames - 1], [0, 1], { easing: Easing.bezier(0.4, 0, 0.3, 1) });
  const cam: Vec3 = [30 - t * 3, 176 + t * 1.5, 40 - t * 6];
  const target: Vec3 = [4, 199, -300];
  const f = norm([target[0] - cam[0], target[1] - cam[1], target[2] - cam[2]]);
  const r = norm([-f[2], 0, f[0]]);
  // heading: 3/4 across the frame toward the right so LUMI's profile reads (not a pure rear view)
  const heading = norm([0.8 * f[0] - 0.6 * r[0], 0, 0.8 * f[2] - 0.6 * r[2]]);
  const base = add(add(add(cam, f, 12), r, 1.5), [0, 1, 0], -3.7);
  const lumiPos = add(base, heading, time * 1.6);
  lumiPos[1] += Math.sin(time * 1.5) * 0.12;
  const bank = Math.sin(time * 0.8 + 0.4) * 0.05;

  return (
    <AbsoluteFill>
      <StudioCanvas gl={{ antialias: false }} camera={{ fov: 42, near: 0.1, far: 20000 }}>
        <CameraRig position={cam} target={target} fov={42} roll={bank * 12} near={0.1} far={20000} />
        <CelestialWorld
          world="celestialBlue"
          overrides={{
            sunElevation: 18,
            sunAzimuth: -100,
            sunIntensity: 3.0,
            sunColor: "#FFE4BA",
            ambientIntensity: 1.45,
            fogDensity: 0.0011,
            fogHeightFalloff: 0.006,
            fogBaseHeight: SEA_TOP,
            fogFarDistance: 1800,
            rimStrength: 0.95,
            rimColor: "#FFE6C4",
            // softer, less saturated blue than the world token so the island, not the sky, holds the eye
            sky: { zenith: "#3A68A6", upper: "#7AA6D2", horizon: "#D2E7EE" },
          }}
          shadowFocus={[0, 190, -260]}
          shadowExtent={70}
        >
          <SkyDome radius={15000} cirrus={0.18} sunSize={1.3} sunIntensity={9} glowStrength={1.0} horizonBand={0.55} cumulus={0.45} cumulusCoverage={0.2} cumulusScale={1.3} cumulusSeed={7} />
          <ArchipelagoScene quality={quality} banks={BANKS} />
          <Lumi pose={POSES.glide} position={lumiPos} yaw={Math.atan2(heading[0], heading[2])} time={time} wind={1.2} showMote />
          <Motes count={90} box={[lumiPos[0] - 10, lumiPos[1] - 4, lumiPos[2] - 10, lumiPos[0] + 10, lumiPos[1] + 6, lumiPos[2] + 10]} size={[0.03, 0.08]} intensity={4} />
        </CelestialWorld>
        <CinematicPost
          bloomIntensity={0.7}
          bloomThreshold={0.82}
          bloomRadius={0.75}
          shadowTint="#7c8cc4"
          highlightTint="#ffe1b4"
          splitStrength={0.28}
          saturation={1.05}
          dof={{ focusDistance: 12, focusRange: 40, bokehScale: 0.8 }}
        />
      </StudioCanvas>
    </AbsoluteFill>
  );
};
