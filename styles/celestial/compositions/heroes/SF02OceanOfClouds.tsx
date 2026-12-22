import React, { useMemo } from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { StudioCanvas } from "../../../../core/render/components/StudioCanvas";
import { CelestialWorld } from "../../src/world";
import { SkyDome } from "../../src/env/SkyDome";
import { VolumetricClouds } from "../../src/env/VolumetricClouds";
import { FloatingIsland, makeIslandShape } from "../../src/env/FloatingIsland";
import { Motes } from "../../src/env/Motes";
import { CinematicPost } from "../../src/post/CinematicPost";
import { CameraRig, Vec3 } from "../../src/camera/CameraRig";
import { Lumi } from "../../src/character/Lumi";
import { POSES } from "../../src/character/poses";
import type { HeroQualityProps } from "./SF03FloatingIslands";

/**
 * SF02 — Ocean of Clouds (Crimson Horizon world). Low over a sunset cloud sea: billows lit crimson-gold
 * on their sun side and falling to violet; LUMI sits on a small floating rock, a lone rim-lit figure
 * against the sun; distant islands are atmospheric silhouettes.
 */
const SEA_TOP = 118;
const SEA_BOTTOM = 36;

export const SF02OceanOfClouds: React.FC<HeroQualityProps> = ({ quality = "final" }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const time = frame / fps;
  const t = interpolate(frame, [0, durationInFrames - 1], [0, 1], { easing: Easing.bezier(0.4, 0, 0.3, 1) });
  const preview = quality === "preview";
  const cam: Vec3 = [-1.0 + t * 0.5, 126.6 - t * 0.2, 2 - t * 2];
  const target: Vec3 = [0.2, 125.4, -60];

  const rock = { position: [-1.3, 123.3, -11.5] as [number, number, number], radius: 1.3, topHeight: 0.16, seed: 61, rotation: 0.4 };
  const shape = useMemo(() => makeIslandShape(rock), []);
  const seat: Vec3 = [rock.position[0] - 0.2, shape.topY(rock.position[0] - 0.2, rock.position[2] + 0.3), rock.position[2] + 0.3];

  const far = useMemo(
    () => [
      { position: [-270, 222, -2000] as [number, number, number], radius: 120, depth: 150, seed: 75, rotation: 1.9 },
      { position: [235, 152, -1800] as [number, number, number], radius: 50, depth: 64, seed: 73, rotation: 1.4 },
      { position: [-118, 176, -900] as [number, number, number], radius: 24, depth: 34, seed: 79, rotation: 2.2 },
    ],
    [],
  );

  return (
    <AbsoluteFill>
      <StudioCanvas gl={{ antialias: false }} camera={{ fov: 42, near: 0.1, far: 20000 }}>
        <CameraRig position={cam} target={target} fov={42} roll={-2.5} near={0.1} far={20000} />
        <CelestialWorld
          world="crimsonHorizon"
          overrides={{
            sunElevation: 3.5,
            sunAzimuth: 6,
            sunIntensity: 3.2,
            ambientIntensity: 1.25,
            fogDensity: 0.0011,
            fogHeightFalloff: 0.006,
            fogBaseHeight: SEA_TOP,
            fogFarDistance: 2600,
            rimStrength: 1.4,
          }}
          shadowFocus={seat}
          shadowExtent={4}
        >
          <SkyDome radius={15000} cirrus={0.55} sunSize={1.6} sunIntensity={10} glowStrength={1.3} horizonBand={0.7} cumulus={0.25} cumulusCoverage={0.16} cumulusScale={1.2} cumulusSeed={5} />
          <VolumetricClouds
            bottom={SEA_BOTTOM}
            top={SEA_TOP}
            center={[0, -1600]}
            extent={6000}
            coverage={0.56}
            density={0.13}
            shapeScale={260}
            shapeScaleY={140}
            detailScale={80}
            detailStrength={0.34}
            wind={[1.5, 4.0]}
            steps={preview ? 64 : 120}
            lightSteps={preview ? 4 : 6}
            lightStep={6}
            minStep={1.5}
            stepGrowth={preview ? 0.035 : 0.02}
            shadowColor="#5E3A72"
            ambientTop="#F2B49C"
            ambient={0.75}
            brightness={0.95}
            silver={1.1}
            powder={0.6}
            edgeFade={1800}
            seed={3}
          />
          {far.map((f, i) => (
            <FloatingIsland key={i} {...f} shadows={false} soilColor="#8A5A68" rockColors={["#4A3050", "#8A5A68", "#D29A7C"]} topColors={["#5C5A3A", "#8A7A48"]} />
          ))}
          <FloatingIsland {...rock} depth={2.6} rockBump={0.14} rim={0.4} spires={2} satellites={2} rockColors={["#4C3452", "#8E6070", "#D8A080"]} topColors={["#4E5A34", "#7A7A44"]} grassCount={preview ? 0 : 9000} grassHeight={[0.04, 0.11]} grassColors={["#241E1C", "#4A3A2A", "#8A6440"]} />
          <Lumi pose={POSES.sit} position={seat} yaw={Math.PI - 0.55} time={time} wind={1.4} showMote />
          <Motes count={110} box={[-10, 119, -30, 10, 130, -4]} size={[0.03, 0.08]} intensity={3.5} color="#FFC890" />
        </CelestialWorld>
        <CinematicPost
          bloomIntensity={0.95}
          bloomThreshold={0.78}
          bloomRadius={0.85}
          shadowTint="#6A4A9A"
          highlightTint="#FFC890"
          splitStrength={0.32}
          saturation={1.04}
          vignette={0.42}
          dof={{ focusDistance: 13, focusRange: 50, bokehScale: 0.9 }}
        />
      </StudioCanvas>
    </AbsoluteFill>
  );
};
