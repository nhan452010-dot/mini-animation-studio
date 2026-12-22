import React, { useMemo } from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { StudioCanvas } from "../../../../core/render/components/StudioCanvas";
import { CelestialWorld } from "../../src/world";
import { SkyDome } from "../../src/env/SkyDome";
import { VolumetricClouds } from "../../src/env/VolumetricClouds";
import { CloudCluster, CloudField, scatterClusters } from "../../src/env/Clouds";
import { CumulusClouds } from "../../src/env/CumulusClouds";
import type { CumulusSpec } from "../../src/lib/cumulusVolume";
import { FloatingIsland } from "../../src/env/FloatingIsland";
import { Motes } from "../../src/env/Motes";
import { CinematicPost } from "../../src/post/CinematicPost";
import { CameraRig, Vec3 } from "../../src/camera/CameraRig";
import { Lumi } from "../../src/character/Lumi";
import { POSES } from "../../src/character/poses";

/**
 * Prototype B — Cloud Kingdom.
 * Tests: raymarched cloud sea, floating-island geometry, back-lit silver lining, LUMI gliding, and three
 * answers for the clouds near the camera. "sculpted" (baked cumulus volumes over the sea) is the one
 * adopted; "lobes" and "hybrid" (instanced lobe clusters) stay selectable for comparison.
 */
export type ProtoCloudKingdomProps = {
  cloudMode?: "sculpted" | "volume" | "lobes" | "hybrid" | "none";
  quality?: "preview" | "final";
  withCharacter?: boolean;
};

const SEA_TOP = 118;
const SEA_BOTTOM = 40;

export const ProtoCloudKingdom: React.FC<ProtoCloudKingdomProps> = ({ cloudMode = "sculpted", quality = "final", withCharacter = true }) => {
  const { width, height, durationInFrames, fps } = useVideoConfig();
  const frame = useCurrentFrame();
  const time = frame / fps;
  const t = interpolate(frame, [0, durationInFrames - 1], [0, 1], { easing: Easing.bezier(0.4, 0, 0.3, 1) });

  // View axis D (toward the islands) and its lateral L. LUMI glides along D (~4.2 m/s) with a soft bob;
  // the camera follows from behind-left (3/4 rear), so she flies *into* the kingdom.
  const D: Vec3 = [0.91, 0, -0.41];
  const L: Vec3 = [0.41, 0, 0.91];
  // Heading H: 55° off the view axis toward screen-right (L) → 3/4 rear-side view that keeps her profile readable.
  const H: Vec3 = [0.57 * D[0] + 0.82 * L[0], 0, 0.57 * D[2] + 0.82 * L[2]];
  const travel = time * 4.2;
  const lumiPos: Vec3 = [1.4 + H[0] * travel, 176 + Math.sin(time * 1.6) * 0.18 + time * 0.12, 20 + H[2] * travel];
  const back = 6.6 - t * 0.9;
  const side = -1.6 - t * 0.4;
  const cam: Vec3 = [lumiPos[0] - D[0] * back + L[0] * side, lumiPos[1] + 0.9 - t * 0.25, lumiPos[2] - D[2] * back + L[2] * side];
  const target: Vec3 = [lumiPos[0] + D[0] * 14 + L[0] * 1.9, lumiPos[1] + 1.4 + 0.5 * t, lumiPos[2] + D[2] * 14 + L[2] * 1.9];
  const islands = useMemo(() => {
    const along = (d: number, l: number, y: number): [number, number, number] => [1.4 + D[0] * d + L[0] * l, 176 + y, 20 + D[2] * d + L[2] * l];
    return [
      { position: along(260, -20, 52), radius: 15, depth: 22, seed: 3, rotation: 0.4 },
      { position: along(640, 150, 120), radius: 34, depth: 46, seed: 8, rotation: 2.1 },
      { position: along(860, -60, 34), radius: 28, depth: 36, seed: 13, rotation: 1.1 },
      { position: along(1350, 160, 6), radius: 64, depth: 70, seed: 17, rotation: 0.2 },
    ];
  }, []);
  const bank = Math.sin(time * 0.9 + 0.6) * 0.08;

  // Approach A comparison: the same cloud sea built from instanced lobe clusters, scattered in (d, l) view space.
  const lobes = useMemo(() => {
    const toWorld = (c: CloudCluster): CloudCluster => {
      const [d, y, l] = c.center;
      return { ...c, center: [1.4 + D[0] * d + L[0] * l, y, 20 + D[2] * d + L[2] * l] as [number, number, number] };
    };
    return [
      ...scatterClusters({ seed: 21, count: 70, area: [60, -700, 2600, 900], y: [SEA_TOP - 30, SEA_TOP - 6], size: [50, 120], flatten: 0.45, lobes: [12, 20] }),
      ...scatterClusters({ seed: 22, count: 46, area: [10, -120, 260, 160], y: [SEA_TOP - 26, SEA_TOP - 10], size: [10, 26], flatten: 0.5, lobes: [10, 14] }),
    ].map(toWorld);
  }, []);
  // Sculpted cumulus heaps standing out of the sea, placed in (distance, lateral) view space.
  const heaps = useMemo<CumulusSpec[]>(() => {
    const heap = (d: number, l: number, base: number, radius: number, height: number, seed: number): CumulusSpec => ({
      base: [1.4 + D[0] * d + L[0] * l, SEA_TOP + base, 20 + D[2] * d + L[2] * l],
      radius,
      height,
      shape: "bank",
      stretch: 1.2,
      seed,
    });
    return [heap(104, 2, -8, 20, 40, 61), heap(165, 50, -10, 30, 54, 62), heap(300, -8, -18, 46, 80, 63), heap(430, 140, -22, 64, 104, 64), heap(720, 10, -26, 92, 136, 65)];
  }, []);
  const lobesNear = useMemo(() => lobes.filter((c) => Math.hypot(c.center[0] - 1.4, c.center[2] - 20) < 1400), [lobes]);
  const preview = quality === "preview";

  return (
    <AbsoluteFill>
      <StudioCanvas gl={{ antialias: false }} camera={{ fov: 42, near: 0.1, far: 20000 }}>
        <CameraRig position={cam} target={target} fov={42} roll={bank * 20} near={0.1} far={20000} />
        <CelestialWorld
          world="celestialBlue"
          overrides={{
            sunElevation: 9,
            sunAzimuth: 30,
            sunIntensity: 3.0,
            sunColor: "#FFE7C2",
            ambientIntensity: 1.5,
            fogDensity: 0.00085,
            fogHeightFalloff: 0.006,
            fogBaseHeight: SEA_TOP,
            fogFarDistance: 2600,
            rimStrength: 0.9,
            rimColor: "#FFE9C8",
          }}
          shadowFocus={[lumiPos[0], lumiPos[1], lumiPos[2]]}
          shadowExtent={3}
          timeOffset={0}
        >
          <SkyDome radius={15000} cirrus={0.45} sunSize={1.3} sunIntensity={9} glowStrength={1.0} horizonBand={0.55} />
          {(cloudMode === "volume" || cloudMode === "hybrid" || cloudMode === "sculpted") && (
            <VolumetricClouds
              bottom={SEA_BOTTOM}
              top={SEA_TOP}
              center={[0, -1800]}
              extent={6000}
              coverage={0.5}
              density={0.14}
              shapeScale={300}
              shapeScaleY={160}
              detailScale={95}
              detailStrength={0.32}
              wind={[3.5, 1.2]}
              steps={preview ? 64 : 110}
              lightSteps={preview ? 4 : 5}
              lightStep={6}
              minStep={2.5}
              stepGrowth={preview ? 0.035 : 0.022}
              shadowColor="#6f76aa"
              ambientTop="#e4ecf8"
              ambient={0.8}
              brightness={0.85}
              silver={0.85}
              powder={0.55}
              edgeFade={1500}
            />
          )}
          {cloudMode === "sculpted" && (
            <CumulusClouds clouds={heaps} shadowColor="#7F88BC" ambientTop="#E6EDF8" ambient={0.95} sun={1.05} silver={0.7} thickness={18} drift={[3.5, 0, 1.2]} baseFade={[SEA_TOP - 10, SEA_TOP + 6]} steps={preview ? 50 : 90} />
          )}
          {cloudMode === "lobes" && <CloudField clusters={lobes} drift={[3.5, 0, 1.2]} />}
          {cloudMode === "hybrid" && <CloudField clusters={lobesNear} drift={[3.5, 0, 1.2]} />}
          {islands.map((isl, i) => (
            <FloatingIsland key={i} {...isl} grassCount={i === 0 && !preview ? 40000 : 0} grassFocus={i === 0 ? [isl.position[0], isl.position[2]] : undefined} />
          ))}
          {withCharacter && (
            <Lumi pose={POSES.glide} position={lumiPos} yaw={Math.atan2(H[0], H[2])} time={time} wind={1.2} showMote />
          )}
          <Motes count={140} box={[lumiPos[0] - 8, 172, lumiPos[2] - 8, lumiPos[0] + 8, 182, lumiPos[2] + 8]} size={[0.03, 0.08]} intensity={4} />
        </CelestialWorld>
        <CinematicPost
          bloomIntensity={0.75}
          bloomThreshold={0.82}
          bloomRadius={0.75}
          shadowTint="#7c8cc4"
          highlightTint="#ffe1b4"
          splitStrength={0.28}
          saturation={1.05}
          dof={{ focusDistance: 6.6, focusRange: 6, bokehScale: 1.6 }}
        />
      </StudioCanvas>
    </AbsoluteFill>
  );
};
