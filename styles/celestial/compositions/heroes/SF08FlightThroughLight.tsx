import React, { useMemo } from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { StudioCanvas } from "../../../../core/render/components/StudioCanvas";
import { CelestialWorld } from "../../src/world";
import { SkyDome } from "../../src/env/SkyDome";
import { VolumetricClouds } from "../../src/env/VolumetricClouds";
import { CumulusClouds } from "../../src/env/CumulusClouds";
import type { CumulusSpec } from "../../src/lib/cumulusVolume";
import { LightShafts } from "../../src/env/Trees";
import { LightTrail } from "../../src/env/LightTrail";
import { Motes } from "../../src/env/Motes";
import { CinematicPost } from "../../src/post/CinematicPost";
import { CameraRig, Vec3 } from "../../src/camera/CameraRig";
import { Lumi } from "../../src/character/Lumi";
import { POSES } from "../../src/character/poses";
import type { HeroQualityProps } from "./SF03FloatingIslands";

/**
 * SF08 — Flight Through Light (Golden Dawn world). LUMI glides out of the sun through a canyon of towering
 * back-lit cumulus; god-rays pour between the towers and a luminous trail follows her. Front three-quarter
 * camera tracking backward, so her face and open wing-petals read.
 */
const SEA_TOP = 112;
const TOWER_BASE = 70;

/**
 * Towering cumulus framing the flight corridor: a near-left tower cut by the frame edge, a layered right-hand
 * wall behind LUMI, and a slot between them where the low sun sits. [x, z, half-width, height, seed].
 */
const TOWERS: [number, number, number, number, number][] = [
  [-112, -640, 100, 330, 31],
  [-150, -1150, 150, 420, 32],
  [-40, -1950, 170, 330, 33],
  [255, -640, 105, 350, 34],
  [385, -1150, 150, 450, 35],
  [520, -1900, 190, 420, 36],
  [-330, -2600, 230, 430, 37],
  [800, -2700, 240, 430, 38],
];
const towers: CumulusSpec[] = TOWERS.map(([x, z, radius, height, seed]) => ({ base: [x, TOWER_BASE, z], radius, height, seed }));

const lumiAt = (time: number): Vec3 => [Math.sin(time * 0.55) * 1.2, 168 + Math.sin(time * 1.3) * 0.35 + time * 0.25, -40 + time * 7.5];

export const SF08FlightThroughLight: React.FC<HeroQualityProps> = ({ quality = "final" }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const time = frame / fps;
  const preview = quality === "preview";
  const lumi = lumiAt(time);
  const cam: Vec3 = [lumi[0] - 2.2, lumi[1] - 0.2, lumi[2] + 6.2 + time * 0.2];
  const target: Vec3 = [lumi[0] + 1.6, lumi[1] + 2.6, lumi[2] - 14];
  const vel: Vec3 = [Math.cos(time * 0.55) * 0.66, 0.25, 7.5];
  // turned a little past the flight line, so the curled hood and both sides of the mantle read from the front
  const yaw = Math.atan2(vel[0], vel[2]);
  const bank = -Math.cos(time * 0.55) * 0.12;

  const trail = useMemo(() => {
    const pts: [number, number, number][] = [];
    const N = 40;
    for (let i = 0; i < N; i++) {
      const tt = time - 2.2 + (2.2 * i) / (N - 1);
      const p = lumiAt(tt);
      // the ribbon leaves from the back of the cape, slightly below the centre of mass
      pts.push([p[0], p[1] + 0.55 + Math.sin(tt * 6) * 0.05, p[2] - 0.25]);
    }
    return pts;
  }, [time]);

  const shafts = useMemo(
    () => [
      { origin: [4, 250, -420] as [number, number, number], width: 34, length: 460, intensity: 1.0 },
      { origin: [-30, 260, -520] as [number, number, number], width: 26, length: 520, intensity: 0.7 },
      { origin: [36, 240, -360] as [number, number, number], width: 18, length: 400, intensity: 0.6 },
    ],
    [],
  );

  return (
    <AbsoluteFill>
      <StudioCanvas gl={{ antialias: false }} camera={{ fov: 46, near: 0.1, far: 20000 }}>
        <CameraRig position={cam} target={target} fov={46} roll={bank * 10} near={0.1} far={20000} />
        <CelestialWorld
          world="goldenDawn"
          overrides={{
            sunElevation: 11,
            sunAzimuth: 9,
            sunIntensity: 3.2,
            ambientIntensity: 1.2,
            fogDensity: 0.0003,
            fogHeightFalloff: 0.006,
            fogBaseHeight: SEA_TOP,
            fogFarDistance: 3600,
            rimStrength: 1.3,
          }}
          shadowFocus={lumi}
          shadowExtent={3}
        >
          <SkyDome radius={15000} cirrus={0.45} sunSize={1.5} sunIntensity={10} glowStrength={0.9} horizonBand={0.6} cumulus={0.2} cumulusCoverage={0.18} cumulusScale={1.2} cumulusSeed={9} />
          <VolumetricClouds
            bottom={40}
            top={SEA_TOP}
            center={[0, -1500]}
            extent={6000}
            coverage={0.52}
            density={0.13}
            shapeScale={280}
            shapeScaleY={150}
            detailScale={90}
            detailStrength={0.32}
            wind={[0.5, 4.0]}
            steps={preview ? 64 : 110}
            lightSteps={preview ? 4 : 5}
            lightStep={6}
            minStep={2.5}
            stepGrowth={preview ? 0.035 : 0.022}
            shadowColor="#7A6496"
            ambientTop="#EFCBA6"
            ambient={0.8}
            brightness={0.92}
            silver={1}
            powder={0.55}
            edgeFade={1500}
            seed={5}
          />
          <CumulusClouds
            clouds={towers}
            shadowColor="#5C4F96"
            ambientTop="#D9B6B4"
            ambient={0.85}
            sun={1.1}
            silver={0.9}
            thickness={26}
            baseFade={[SEA_TOP - 4, SEA_TOP + 72]}
            drift={[0, 0, 1.2]}
            steps={preview ? 60 : 100}
          />
          <LightShafts shafts={shafts} color="#FFE2A8" intensity={0.09} />
          <LightTrail points={trail} eye={cam} width={0.42} color="#FFC878" intensity={1.7} />
          <Lumi pose={{ ...POSES.glide, rootRoll: POSES.glide.rootRoll + bank }} position={lumi} yaw={yaw + 0.3} time={time} wind={1.6} showMote />
          <Motes count={160} box={[lumi[0] - 12, lumi[1] - 5, lumi[2] - 30, lumi[0] + 12, lumi[1] + 8, lumi[2] + 6]} size={[0.03, 0.08]} intensity={4} color="#FFE0A8" />
        </CelestialWorld>
        <CinematicPost
          bloomIntensity={0.8}
          bloomThreshold={0.85}
          bloomRadius={0.85}
          shadowTint="#8C7AA8"
          highlightTint="#FFD9A0"
          splitStrength={0.3}
          saturation={1.22}
          contrast={1.12}
          exposure={0.8}
          vignette={0.45}
        />
      </StudioCanvas>
    </AbsoluteFill>
  );
};
