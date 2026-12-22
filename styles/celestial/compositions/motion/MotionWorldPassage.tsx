import React, { useMemo } from "react";
import { AbsoluteFill, Easing, interpolate, interpolateColors, useCurrentFrame, useVideoConfig } from "remotion";
import { StudioCanvas } from "../../../../core/render/components/StudioCanvas";
import { CinematicPost } from "../../src/post/CinematicPost";
import { CameraRig, mixVec3, Vec3 } from "../../src/camera/CameraRig";
import { CumulusClouds } from "../../src/env/CumulusClouds";
import type { CumulusSpec } from "../../src/lib/cumulusVolume";
import { LightTrail } from "../../src/env/LightTrail";
import { GoldenMeadowSet, MEADOW_KNOLL } from "../../src/scenes/goldenMeadow";
import { makeMeadowHeight } from "../../src/scenes/meadow";
import { AstralOceanSet } from "../../src/scenes/astralOcean";
import { Lumi } from "../../src/character/Lumi";
import { POSES, blendPose } from "../../src/character/poses";
import { CloudVeil } from "../../src/transitions/CloudVeil";
import { cloudPassCut, cloudPassState, CloudPassTiming, projectToFrame } from "../../src/transitions/cloudPass";

/**
 * Motion study E: passage between two worlds. LUMI releases a point of light in the Golden Meadow, the camera
 * climbs after it into a cloud, the cloud turns from dawn to night around it, and it leads the camera down to
 * the Astral Ocean. One continuous guiding light and one unbroken forward flight carry the cut.
 */
const TIMING: CloudPassTiming = { enter: 50, full: 76, open: 86, clear: 114 };
const CUT = cloudPassCut(TIMING);
const FOV_A = 40;
const FOV_B = 44;
/** Reaching up and out, so the raised hand clears the hood when seen from behind. */
const RELEASE = { ...POSES.reach, shoulderL: [-2.7, 0, 0.62] as Vec3, head: [-0.42, 0.28, -0.05] as Vec3 };
const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

type Shot = { cam: Vec3; target: Vec3; light: Vec3 };

// --- World A: Golden Meadow -------------------------------------------------------------------------------
const meadowHeight = makeMeadowHeight(3, MEADOW_KNOLL);
const LUMI_A: Vec3 = [0.9, meadowHeight(0.9, -4.5) - 0.02, -4.5];
const CLOUD_A: Vec3 = [1.6, 40, -44];

const lightA = (frame: number): Vec3 => {
  const e = interpolate(frame, [14, CUT + 6], [0, 1], { ...clamp, easing: Easing.bezier(0.5, 0, 0.75, 0.6) });
  const hand: Vec3 = [LUMI_A[0] - 0.25, LUMI_A[1] + 1.06, LUMI_A[2] - 0.12];
  const p = mixVec3(hand, CLOUD_A, e);
  const spin = frame * 0.17;
  const r = 0.75 * Math.min(1, e * 6) * (1 - e * 0.6);
  return [p[0] + Math.sin(spin) * r, p[1] + Math.sin(frame * 0.09) * 0.05, p[2] + Math.cos(spin) * r];
};

const shotA = (frame: number): Shot => {
  const rise = interpolate(frame, [18, CUT + 10], [0, 1], { ...clamp, easing: Easing.bezier(0.6, 0, 0.8, 0.7) });
  const look = interpolate(frame, [16, 66], [0, 1], { ...clamp, easing: Easing.bezier(0.45, 0, 0.3, 1) });
  const drift = frame * 0.004;
  const start: Vec3 = [0.35 + drift, LUMI_A[1] + 0.95, 0.4 - drift * 2];
  const cam = mixVec3(start, [CLOUD_A[0] - 0.3, CLOUD_A[1] - 11, CLOUD_A[2] + 13], rise);
  const light = lightA(frame);
  const target = mixVec3([LUMI_A[0] - 0.1, LUMI_A[1] + 1.25, LUMI_A[2]], light, look);
  return { cam, target, light };
};

// --- World B: Astral Ocean --------------------------------------------------------------------------------
const LUMI_B: Vec3 = [0.2, 0, -9];

const lightB = (frame: number): Vec3 => {
  const e = interpolate(frame, [CUT - 6, 146], [0, 1], { ...clamp, easing: Easing.bezier(0.2, 0.55, 0.3, 1) });
  const from: Vec3 = [1.6, 12.5, 2];
  const rest: Vec3 = [LUMI_B[0] + 0.55, 1.42, LUMI_B[2] + 0.35];
  const p = mixVec3(from, rest, e);
  const spin = frame * 0.17;
  const r = 0.75 * (1 - e) + 0.05;
  return [p[0] + Math.sin(spin) * r, p[1] + Math.sin(frame * 0.09) * 0.05, p[2] + Math.cos(spin) * r];
};

const shotB = (frame: number): Shot => {
  const e = interpolate(frame, [CUT - 6, 152], [0, 1], { ...clamp, easing: Easing.bezier(0.16, 0.5, 0.25, 1) });
  // a slow push keeps the camera alive after the descent settles
  const push = Math.max(0, frame - CUT) * 0.006;
  const cam = mixVec3([2.6, 17, 13], [1.3, 0.85, 0.8], e);
  cam[2] -= push;
  const lift = interpolate(frame, [118, 176], [0, 1], { ...clamp, easing: Easing.bezier(0.45, 0, 0.25, 1) });
  const light = lightB(frame);
  // follow the light down, then let the gaze rise to the ring in the sky
  const target = mixVec3(mixVec3(light, [LUMI_B[0], 1.3, LUMI_B[2]], Math.min(1, e * 1.05)), [0, 3.05, -20], lift);
  return { cam, target, light };
};

const trailPoints = (fn: (frame: number) => Vec3, frame: number, first: number, frames: number) => {
  const N = 36;
  // the tail grows out of the release point: it is always the oldest sample, so it always fades to nothing
  const span = Math.min(frames, Math.max(0.01, frame - first));
  return Array.from({ length: N }, (_, i) => fn(frame - span + (span * i) / (N - 1)));
};

/** The guiding light itself: a small bright core that blooms in post. */
const LightCore: React.FC<{ position: Vec3; radius: number; color: [number, number, number] }> = ({ position, radius, color }) => (
  <mesh position={position}>
    <sphereGeometry args={[radius, 24, 16]} />
    <meshBasicMaterial color={color} toneMapped={false} />
  </mesh>
);

/** The cloud the camera flies into, with two companions that give it scale. */
const PASSAGE_CLOUDS: CumulusSpec[] = [
  { base: [CLOUD_A[0], CLOUD_A[1] - 9, CLOUD_A[2] - 6], radius: 13, height: 15, shape: "bank", stretch: 1.6, seed: 61 },
  { base: [CLOUD_A[0] - 34, CLOUD_A[1] + 2, CLOUD_A[2] - 30], radius: 11, height: 11, shape: "bank", stretch: 1.8, seed: 62 },
  { base: [CLOUD_A[0] + 30, CLOUD_A[1] + 8, CLOUD_A[2] - 38], radius: 12, height: 12, shape: "bank", stretch: 1.7, seed: 63 },
];

const WorldA: React.FC<{ frame: number; time: number }> = ({ frame, time }) => {
  const { cam, target, light } = shotA(frame);
  const grassFocus = useMemo<[number, number]>(() => [0.6, -1.5], []);
  const raise = interpolate(frame, [0, 16], [0.75, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
  const lower = interpolate(frame, [30, 62], [0, 1], { ...clamp, easing: Easing.bezier(0.45, 0, 0.25, 1) });
  const pose = blendPose(blendPose(POSES.lookUp, RELEASE, raise), POSES.lookUp, lower * 0.6);
  return (
    <StudioCanvas gl={{ antialias: false, powerPreference: "high-performance" }} camera={{ fov: FOV_A, near: 0.05, far: 6000 }}>
      <CameraRig position={cam} target={target} fov={FOV_A} />
      <GoldenMeadowSet
        height={meadowHeight}
        grassFocus={grassFocus}
        grassCount={300000}
        grassFalloff={14}
        shadowFocus={LUMI_A}
        shadowExtent={3}
        overrides={{ sunElevation: 12, sunAzimuth: -12 }}
      >
        <CumulusClouds clouds={PASSAGE_CLOUDS} shadowColor="#A198C4" ambientTop="#EFE9F2" ambient={1.2} sun={1.1} silver={0.85} thickness={16} drift={[0.3, 0, 0]} steps={90} />
        <Lumi pose={pose} position={LUMI_A} yaw={Math.PI - 0.55} time={time} wind={0.6} />
        {frame >= 14 && <LightTrail points={trailPoints(lightA, frame, 14, 20)} eye={cam} width={0.16 + frame * 0.004} color="#FFCE82" intensity={1.5} />}
        <LightCore position={light} radius={0.045 + Math.max(0, frame - 14) * 0.0022} color={[9, 6.6, 3.6]} />
      </GoldenMeadowSet>
      <CinematicPost bloomIntensity={0.8} bloomThreshold={0.85} shadowTint="#6f78a6" highlightTint="#ffd79a" splitStrength={0.3} saturation={1.08} bloomRadius={0.7} />
    </StudioCanvas>
  );
};

const WorldB: React.FC<{ frame: number; time: number }> = ({ frame, time }) => {
  const { cam, target, light } = shotB(frame);
  return (
    <StudioCanvas gl={{ antialias: false }} camera={{ fov: FOV_B, near: 0.05, far: 20000 }}>
      <CameraRig position={cam} target={target} fov={FOV_B} near={0.05} far={20000} />
      <AstralOceanSet time={time} focus={LUMI_B}>
        <Lumi pose={blendPose(POSES.idle, POSES.lookUp, interpolate(frame, [100, 150], [1, 0.75], clamp))} position={LUMI_B} yaw={0.5} time={time} wind={0.4} palette="astral" />
        <LightTrail points={trailPoints(lightB, frame, CUT - 6, 18)} eye={cam} width={0.2} color="#BFE6FF" intensity={1.5} />
        <LightCore position={light} radius={0.055} color={[6.4, 8, 9]} />
      </AstralOceanSet>
      <CinematicPost bloomIntensity={1.1} bloomThreshold={0.7} bloomRadius={0.85} shadowTint="#2A2E7A" highlightTint="#E8ECFF" splitStrength={0.3} shadowLift={0.05} saturation={1.05} vignette={0.45} />
    </StudioCanvas>
  );
};

export const MotionWorldPassage: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const time = frame / fps;
  const veil = cloudPassState(frame, TIMING);

  // the light keeps its screen position through the cloud: world A's projection hands over to world B's
  const a = shotA(Math.min(frame, CUT));
  const b = shotB(Math.max(frame, CUT));
  const pa = projectToFrame(a.light, a.cam, a.target, FOV_A, width / height);
  const pb = projectToFrame(b.light, b.cam, b.target, FOV_B, width / height);
  const hand = interpolate(frame, [TIMING.full - 4, TIMING.open + 4], [0, 1], { ...clamp, easing: Easing.inOut(Easing.cubic) });
  const strength = interpolate(frame, [TIMING.enter + 8, TIMING.full, TIMING.open, TIMING.clear - 6], [0, 0.95, 0.95, 0], clamp);

  return (
    <AbsoluteFill style={{ backgroundColor: "#0B1030" }}>
      {frame < CUT ? <WorldA frame={frame} time={time} /> : <WorldB frame={frame} time={time} />}
      <CloudVeil
        {...veil}
        from={{ lit: "#FFF6E6", shadow: "#CDB9C6" }}
        to={{ lit: "#8E9BDC", shadow: "#20265F" }}
        light={{ x: pa.x + (pb.x - pa.x) * hand, y: pa.y + (pb.y - pa.y) * hand, radius: 0.2, strength, color: interpolateColors(hand, [0, 1], ["#FFE3B0", "#CFE8FF"]) }}
      />
    </AbsoluteFill>
  );
};
