import React, { useMemo } from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { StudioCanvas } from "../../../../core/render/components/StudioCanvas";
import { CelestialWorld } from "../../src/world";
import { SkyDome } from "../../src/env/SkyDome";
import { Terrain } from "../../src/env/Terrain";
import { Grass } from "../../src/env/Grass";
import { VolumetricClouds } from "../../src/env/VolumetricClouds";
import { Motes } from "../../src/env/Motes";
import { Sanctuary, sanctuaryFloorY } from "../../src/env/Sanctuary";
import { CinematicPost } from "../../src/post/CinematicPost";
import { CameraRig, Vec3 } from "../../src/camera/CameraRig";
import { Lumi } from "../../src/character/Lumi";
import { POSES } from "../../src/character/poses";
import { createNoise, smoothstep } from "../../src/lib/noise";
import type { HeroQualityProps } from "./SF03FloatingIslands";

/**
 * SF05 — Ancient Sanctuary (Ivory Sanctuary world). Low three-quarter approach up the terraces: back-lit
 * fluted columns throw long shadows down the steps, the ring gate frames the floating seed of light, and
 * LUMI pauses on the stairs looking up. The plateau falls away to a cloud sea.
 */
const SANCT_R = 14;
/** Grass density centre: a fixed point on the camera path (see GrassProps.focus). */
const GRASS_FOCUS: [number, number] = [4.9, 24.8];

export const SF05AncientSanctuary: React.FC<HeroQualityProps> = ({ quality = "final" }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const time = frame / fps;
  const t = interpolate(frame, [0, durationInFrames - 1], [0, 1], { easing: Easing.bezier(0.4, 0, 0.3, 1) });
  const preview = quality === "preview";

  const height = useMemo(() => {
    const n = createNoise(13);
    return (x: number, z: number) => {
      const r = Math.hypot(x, z);
      const flat = 0.25 * n.fbm2(x * 0.04, z * 0.04, 3);
      const drop = smoothstep(46, 70, r + n.fbm2(x * 0.02, z * 0.02, 3) * 10) * 140;
      return (r < SANCT_R + 0.5 ? -0.05 : flat * smoothstep(SANCT_R, SANCT_R + 4, r)) - drop;
    };
  }, []);
  const exclude = useMemo(() => (x: number, z: number) => Math.hypot(x, z) < SANCT_R + 0.6, []);

  const lumiR = 11.1;
  const lumiA = 1.5; // radians, xz-plane: in front of the stairs, slightly to camera-right
  const lumiPos: Vec3 = [Math.cos(lumiA) * lumiR, sanctuaryFloorY(lumiR), Math.sin(lumiA) * lumiR];
  const cam: Vec3 = [5.4 - t * 0.9, 2.6 + t * 0.2, 25.5 - t * 1.4];
  const target: Vec3 = [0.0, 4.4 + t * 0.15, -4];

  return (
    <AbsoluteFill>
      <StudioCanvas gl={{ antialias: false }} camera={{ fov: 42, near: 0.05, far: 20000 }}>
        <CameraRig position={cam} target={target} fov={42} near={0.05} far={20000} />
        <CelestialWorld
          world="ivorySanctuary"
          overrides={{
            sunElevation: 24,
            sunAzimuth: 112,
            sunIntensity: 4.2,
            ambientIntensity: 0.55,
            fogDensity: 0.003,
            fogHeightFalloff: 0.02,
            fogBaseHeight: -40,
            fogFarDistance: 900,
            rimStrength: 0.9,
            sky: { zenith: "#8FAED0", upper: "#BFD2E4", horizon: "#F1EBDD" },
            fogFar: "#D9DEE4",
          }}
          shadowFocus={[0, 2, 2]}
          shadowExtent={22}
          shadowMapSize={4096}
          shadowNormalBias={0.08}
        >
          <SkyDome radius={15000} cirrus={0.5} sunSize={1.2} sunIntensity={8} glowStrength={0.7} horizonBand={0.3} />
          <VolumetricClouds
            bottom={-150}
            top={-70}
            center={[0, -1200]}
            extent={5000}
            coverage={0.52}
            density={0.13}
            shapeScale={280}
            shapeScaleY={150}
            detailScale={90}
            detailStrength={0.3}
            wind={[2, 1]}
            steps={preview ? 48 : 80}
            lightSteps={4}
            lightStep={6}
            minStep={3}
            stepGrowth={0.03}
            shadowColor="#8A8FA6"
            ambientTop="#F4EFE6"
            ambient={0.85}
            brightness={0.95}
            edgeFade={1500}
          />
          <Terrain height={height} size={[240, 240]} center={[0, -40]} segments={[240, 240]} colors={["#4A5030", "#686C3E", "#8E8A52"]} />
          <Grass
            height={height}
            region={[-40, -20, 40, 40]}
            count={preview ? 60000 : 320000}
            focus={GRASS_FOCUS}
            densityFalloff={9}
            bladeHeight={[0.12, 0.34]}
            bladeWidth={0.024}
            colors={["#4E5634", "#7E8248", "#C8C080"]}
            exclude={exclude}
            seed={9}
            translucency={0.3}
          />
          <Sanctuary radius={SANCT_R} />
          <Lumi pose={POSES.lookUp} position={lumiPos} yaw={Math.atan2(-lumiPos[0], -lumiPos[2]) + 0.25} time={time} wind={0.6} showMote />
          <Motes count={120} box={[-6, 2, -6, 6, 8, 8]} size={[0.03, 0.07]} intensity={4} color="#FFE9B8" />
        </CelestialWorld>
        <CinematicPost
          bloomIntensity={0.85}
          bloomThreshold={0.82}
          bloomRadius={0.8}
          shadowTint="#8A90B0"
          highlightTint="#FFE6BC"
          splitStrength={0.26}
          saturation={1.04}
          contrast={1.14}
          exposure={0.95}
          vignette={0.4}
          dof={{ focusDistance: 14, focusRange: 24, bokehScale: 0.8 }}
        />
      </StudioCanvas>
    </AbsoluteFill>
  );
};
