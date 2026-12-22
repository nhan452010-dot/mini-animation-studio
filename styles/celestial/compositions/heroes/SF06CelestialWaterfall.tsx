import React from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { StudioCanvas } from "../../../../core/render/components/StudioCanvas";
import { CelestialWorld } from "../../src/world";
import { CumulusClouds } from "../../src/env/CumulusClouds";
import { SkyDome } from "../../src/env/SkyDome";
import { Motes } from "../../src/env/Motes";
import { CinematicPost } from "../../src/post/CinematicPost";
import { CameraRig, Vec3 } from "../../src/camera/CameraRig";
import { Lumi } from "../../src/character/Lumi";
import { POSES } from "../../src/character/poses";
import { ArchipelagoScene, heroLip, SEA_TOP, WATERFALL_THETA } from "../../src/scenes/archipelago";
import type { CumulusSpec } from "../../src/lib/cumulusVolume";
import type { HeroQualityProps } from "./SF03FloatingIslands";

const add = (a: Vec3, b: Vec3, k = 1): Vec3 => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k];
const norm = (a: Vec3): Vec3 => {
  const l = Math.hypot(a[0], a[1], a[2]);
  return [a[0] / l, a[1] / l, a[2] / l];
};

/**
 * SF06 — Celestial Waterfall. Low three-quarter view up the fall: the water leaves the sunlit lip, fans
 * out and dissolves into mist on the cloud sea. LUMI hovers beside the curtain for scale, back-lit.
 */
/** Cumulus banks on the open left of the frame, so the sea has scale beside the cliff. */
const BANKS: CumulusSpec[] = [
  { base: [-62, SEA_TOP - 32, -205], radius: 20, height: 24, shape: "bank", stretch: 1.6, seed: 51 },
  { base: [-128, SEA_TOP - 32, -300], radius: 36, height: 46, shape: "bank", stretch: 1.7, seed: 52 },
  { base: [-215, SEA_TOP - 32, -470], radius: 58, height: 78, shape: "bank", stretch: 1.8, seed: 53 },
  { base: [-120, SEA_TOP - 32, -560], radius: 60, height: 66, shape: "bank", stretch: 1.9, seed: 54 },
  { base: [-330, SEA_TOP - 30, -820], radius: 110, height: 128, shape: "bank", stretch: 1.9, seed: 55 },
];

/** Sunlit billows between the camera and the fall's mist: they carry the lower third of the frame. */
const NEAR_BILLOWS: CumulusSpec[] = [
  { base: [-3, SEA_TOP - 2, -156], radius: 16, height: 30, shape: "bank", stretch: 1.3, seed: 57 },
  { base: [12, SEA_TOP - 5, -178], radius: 17, height: 30, shape: "bank", stretch: 1.3, seed: 58 },
];

export const SF06CelestialWaterfall: React.FC<HeroQualityProps> = ({ quality = "final" }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const time = frame / fps;
  const t = interpolate(frame, [0, durationInFrames - 1], [0, 1], { easing: Easing.bezier(0.4, 0, 0.3, 1) });
  const lip = heroLip(WATERFALL_THETA);
  const out: Vec3 = [Math.cos(WATERFALL_THETA), 0, Math.sin(WATERFALL_THETA)];
  const side: Vec3 = [-out[2], 0, out[0]];
  // camera: three-quarter, partly back-lit view across the fall so the arc and the mist glow read
  const cam: Vec3 = [lip[0] - side[0] * 96 + out[0] * 92, lip[1] - 36 + t * 3, lip[2] - side[2] * 96 + out[2] * 92];
  const target: Vec3 = [lip[0] + out[0] * 6, lip[1] - 26, lip[2] + out[2] * 6];
  const f = norm([target[0] - cam[0], target[1] - cam[1], target[2] - cam[2]]);
  const r = norm([-f[2], 0, f[0]]);
  // LUMI flies in from the lower left toward the curtain (3/4 side view, wings open)
  const heading = norm([0.55 * f[0] + 0.83 * r[0], 0.05, 0.55 * f[2] + 0.83 * r[2]]);
  const base = add(add(add(cam, f, 15), r, -1.6), [0, 1, 0], -2.6);
  const lumiPos = add(base, heading, time * 1.4);
  lumiPos[1] += Math.sin(time * 1.4) * 0.12;
  const yaw = Math.atan2(heading[0], heading[2]);

  return (
    <AbsoluteFill>
      <StudioCanvas gl={{ antialias: false }} camera={{ fov: 44, near: 0.1, far: 20000 }}>
        <CameraRig position={cam} target={target} fov={40} near={0.1} far={20000} />
        <CelestialWorld
          world="celestialBlue"
          overrides={{
            sunElevation: 20,
            sunAzimuth: -100,
            sunIntensity: 3.0,
            sunColor: "#FFE4BA",
            ambientIntensity: 1.45,
            fogDensity: 0.0011,
            fogHeightFalloff: 0.006,
            fogBaseHeight: SEA_TOP,
            fogFarDistance: 1800,
            rimStrength: 1.0,
            rimColor: "#FFE6C4",
          }}
          shadowFocus={[0, 190, -260]}
          shadowExtent={70}
        >
          <SkyDome radius={15000} cirrus={0.4} sunSize={1.3} sunIntensity={9} glowStrength={1.0} horizonBand={0.55} />
          <ArchipelagoScene quality={quality} banks={BANKS} />
          <CumulusClouds clouds={NEAR_BILLOWS} shadowColor="#7F88BC" ambientTop="#E6EDF8" ambient={0.95} sun={1.05} silver={0.6} thickness={14} drift={[1.2, 0, 0.5]} baseFade={[SEA_TOP, SEA_TOP + 12]} steps={90} renderOrder={7} />
          <Lumi pose={POSES.glide} position={lumiPos} yaw={yaw} time={time} wind={1.2} showMote />
          <Motes count={120} box={[lumiPos[0] - 12, lumiPos[1] - 5, lumiPos[2] - 12, lumiPos[0] + 12, lumiPos[1] + 8, lumiPos[2] + 12]} size={[0.03, 0.08]} intensity={4} />
        </CelestialWorld>
        <CinematicPost
          bloomIntensity={0.8}
          bloomThreshold={0.8}
          bloomRadius={0.8}
          shadowTint="#7c8cc4"
          highlightTint="#ffe1b4"
          splitStrength={0.28}
          saturation={1.04}
          dof={{ focusDistance: 15, focusRange: 60, bokehScale: 0.8 }}
        />
      </StudioCanvas>
    </AbsoluteFill>
  );
};
