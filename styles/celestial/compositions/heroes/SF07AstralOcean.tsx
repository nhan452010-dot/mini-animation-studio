import React from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { StudioCanvas } from "../../../../core/render/components/StudioCanvas";
import { AstralOceanSet } from "../../src/scenes/astralOcean";
import { CinematicPost } from "../../src/post/CinematicPost";
import { CameraRig, Vec3 } from "../../src/camera/CameraRig";
import { Lumi } from "../../src/character/Lumi";
import { POSES } from "../../src/character/poses";
import type { HeroQualityProps } from "./SF03FloatingIslands";

/**
 * SF07 — Astral Ocean (Astral Night world). Very low horizon: the Milky Way and a vast pale ring structure
 * fill the sky and mirror in still water. LUMI stands on the surface; glowing ripple rings spread from her
 * feet; luminous crystal clusters rise from the water toward the horizon.
 */
export const SF07AstralOcean: React.FC<HeroQualityProps> = () => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const time = frame / fps;
  const t = interpolate(frame, [0, durationInFrames - 1], [0, 1], { easing: Easing.bezier(0.4, 0, 0.3, 1) });
  const lumiPos: Vec3 = [0.2, 0, -9];
  const cam: Vec3 = [1.4 - t * 0.3, 0.8, 0.6 - t * 1.0];
  const target: Vec3 = [0, 6.0 + t * 0.6, -40];

  return (
    <AbsoluteFill style={{ backgroundColor: "#05071A" }}>
      <StudioCanvas gl={{ antialias: false }} camera={{ fov: 44, near: 0.05, far: 20000 }}>
        <CameraRig position={cam} target={target} fov={44} near={0.05} far={20000} />
        <AstralOceanSet time={time} focus={lumiPos}>
          <Lumi pose={POSES.lookUp} position={lumiPos} yaw={0.55} time={time} wind={0.4} showMote />
        </AstralOceanSet>
        <CinematicPost
          bloomIntensity={1.1}
          bloomThreshold={0.7}
          bloomRadius={0.85}
          shadowTint="#2A2E7A"
          highlightTint="#E8ECFF"
          splitStrength={0.3}
          shadowLift={0.05}
          saturation={1.05}
          vignette={0.45}
        />
      </StudioCanvas>
    </AbsoluteFill>
  );
};
