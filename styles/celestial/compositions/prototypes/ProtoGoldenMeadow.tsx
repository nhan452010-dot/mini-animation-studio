import React, { useMemo } from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig, Easing } from "remotion";
import { StudioCanvas } from "../../../../core/render/components/StudioCanvas";
import { CelestialWorld } from "../../src/world";
import { SkyDome } from "../../src/env/SkyDome";
import { Terrain } from "../../src/env/Terrain";
import { Grass } from "../../src/env/Grass";
import { Mountains } from "../../src/env/Mountains";
import { Stones } from "../../src/env/Stones";
import { Motes } from "../../src/env/Motes";
import { CloudField, scatterClusters } from "../../src/env/Clouds";
import { CinematicPost } from "../../src/post/CinematicPost";
import { CameraRig, mixVec3, Vec3 } from "../../src/camera/CameraRig";
import { makeMeadowHeight } from "../../src/scenes/meadow";
import { Lumi } from "../../src/character/Lumi";
import { POSES, blendPose } from "../../src/character/poses";

export type ProtoGoldenMeadowProps = { withCharacter?: boolean; dof?: boolean; grass?: boolean; csOffset?: [number, number] };

export const ProtoGoldenMeadow: React.FC<ProtoGoldenMeadowProps> = ({ withCharacter = true, dof = true, grass = true, csOffset = [-23, 31] }) => {
  const { width, height, durationInFrames } = useVideoConfig();
  const frame = useCurrentFrame();
  const heightFn = useMemo(() => makeMeadowHeight(3, [0.9, -4.5]), []);
  const t = interpolate(frame, [0, durationInFrames - 1], [0, 1], { easing: Easing.bezier(0.45, 0, 0.2, 1) });
  const camStart: Vec3 = [-0.6, heightFn(-0.6, 6.5) + 1.55, 6.5];
  const camEnd: Vec3 = [0.2, heightFn(0.2, 3.5) + 1.45, 3.5];
  const cam = mixVec3(camStart, camEnd, t);
  const target: Vec3 = [2.6 - 0.6 * t, heightFn(0.6, -7) + 3.4, -40];
  const stones = useMemo(
    () => [
      { position: [-9.5, heightFn(-9.5, -24) + 0.6, -24] as [number, number, number], scale: [0.9, 2.6, 0.8] as [number, number, number], rotation: 0.3, seed: 41 },
      { position: [-7.6, heightFn(-7.6, -26.5) + 0.4, -26.5] as [number, number, number], scale: [0.6, 1.6, 0.6] as [number, number, number], rotation: 1.2, seed: 42 },
      { position: [-11.2, heightFn(-11.2, -27) + 0.3, -27] as [number, number, number], scale: [0.7, 1.1, 0.7] as [number, number, number], rotation: 2.2, seed: 43 },
      { position: [14, heightFn(14, -48) + 0.6, -48] as [number, number, number], scale: [1.4, 3.4, 1.2] as [number, number, number], rotation: 0.8, seed: 44 },
    ],
    [heightFn],
  );
  const clouds = useMemo(
    () => [
      ...scatterClusters({ seed: 7, count: 7, area: [-500, -950, 500, -650], y: [70, 140], size: [45, 90], flatten: 0.45, lobes: [14, 24] }),
      ...scatterClusters({ seed: 9, count: 5, area: [-260, -520, 260, -380], y: [55, 95], size: [22, 40], flatten: 0.5, lobes: [10, 16] }),
    ],
    [],
  );
  return (
    <AbsoluteFill>
      <StudioCanvas gl={{ antialias: false, powerPreference: "high-performance" }} camera={{ fov: 38, near: 0.05, far: 6000 }}>
        <CameraRig position={cam} target={target} fov={38} />
        <CelestialWorld world="goldenDawn" overrides={{ sunElevation: 8.5, sunAzimuth: -6.5, cloudShadow: { strength: 0.5, scale: 0.045, coverage: 0.05, drift: [0.8, 0.25], offset: csOffset } }} shadowFocus={[0.9, 0, -4.5]} shadowExtent={4}>
          <SkyDome cirrus={0.15} sunSize={1.6} sunIntensity={10} glowStrength={1.1} horizonBand={0.7} cumulus={1} cumulusCoverage={0.42} cumulusScale={0.75} cumulusSeed={4} />
          <Terrain height={heightFn} size={[700, 700]} center={[0, -300]} segments={[420, 420]} colors={["#6f8a48", "#8ea456", "#b5b86a"]} />
          {grass && <Grass
            height={heightFn}
            region={[-45, -170, 45, 9]}
            count={420000}
            wedge={{ origin: [-0.6, 13], yawDeg: 2, halfAngleDeg: 21, near: 6, far: 175 }}
            focus={[cam[0], cam[2]]}
            densityFalloff={22}
            bladeHeight={[0.12, 0.34]}
            bladeWidth={0.022}
            colors={["#34502a", "#5f8040", "#a6b862"]}
            translucency={0.42}
            translucencyColor="#e8cf7c"
            hueJitter={0.3}
          />}
          <Stones stones={stones} />
          <Mountains radius={[520, 1500]} arc={[-80, 80]} amplitude={210} scale={0.0026} segments={[480, 120]} colors={["#4d5d86", "#7f86a6"]} rim={1.2} />
          <Mountains radius={[300, 520]} arc={[-70, 70]} amplitude={70} scale={0.006} seed={33} segments={[360, 60]} colors={["#56664f", "#6f7a6a"]} rim={1} />
          {withCharacter && <Lumi
            pose={blendPose(POSES.idle, POSES.turnToLight, interpolate(frame, [30, 95], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.bezier(0.45, 0, 0.2, 1) }))}
            position={[0.9, heightFn(0.9, -4.5) - 0.02, -4.5]}
            yaw={Math.PI + 0.25}
            time={frame / 30}
            wind={0.6}
            showMote
          />}
          <Motes count={260} box={[-8, 0.3, -16, 8, 4, 4]} size={[0.025, 0.07]} intensity={5} />
        </CelestialWorld>
        <CinematicPost bloomIntensity={0.7} bloomThreshold={0.85} shadowTint="#6f78a6" highlightTint="#ffd79a" splitStrength={0.3} dof={dof ? { focusDistance: 10, focusRange: 7, bokehScale: 2.2 } : undefined} saturation={1.08} bloomRadius={0.6} />
      </StudioCanvas>
    </AbsoluteFill>
  );
};
