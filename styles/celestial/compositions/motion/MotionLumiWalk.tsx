import React, { useMemo } from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { StudioCanvas } from "../../../../core/render/components/StudioCanvas";
import { CinematicPost } from "../../src/post/CinematicPost";
import { CameraRig, Vec3 } from "../../src/camera/CameraRig";
import { GoldenMeadowSet, MEADOW_KNOLL } from "../../src/scenes/goldenMeadow";
import { makeMeadowHeight } from "../../src/scenes/meadow";
import { Grass } from "../../src/env/Grass";
import { Lumi } from "../../src/character/Lumi";
import { walkPose } from "../../src/character/poses";
import { walkCycleLength } from "../../src/character/locomotion";

/**
 * Motion study D: LUMI walks a footpath over the knoll at golden hour while the camera tracks back with her.
 * Tests in-scene locomotion: foot contact without sliding, counter-swing, secondary cloth and tail motion,
 * and a glance toward the viewer as acting on top of the cycle.
 */
const STRIDE = 1;
const CYCLE_SECONDS = 0.94;
const HEADING = 0.88; // yaw: toward camera-right and slightly toward the lens
const DIR: [number, number] = [Math.sin(HEADING), Math.cos(HEADING)];
const START: [number, number] = [-0.25, -5.6];
const PATH_HALF_WIDTH = 0.34;

/** Distance (m) from the footpath's gently curved centre line. */
const pathDistance = (x: number, z: number) => {
  const dx = x - START[0];
  const dz = z - START[1];
  const along = dx * DIR[0] + dz * DIR[1];
  const across = dx * DIR[1] - dz * DIR[0];
  // straight where she walks, bending away behind and ahead of her
  const bend = 0.012 * Math.max(0, -along - 0.5) ** 2 - 0.02 * Math.max(0, along - 3) ** 2;
  return Math.abs(across - bend) + 0.07 * Math.sin(along * 3.1) + 0.05 * Math.sin(along * 7.3 + 1);
};

const PATH_REGION: [number, number, number, number] = [-14, -24, 12, 2];
const TURF_COLORS: [string, string, string] = ["#4A4A2C", "#87894C", "#BDB878"];
const TURF_BLADE: [number, number] = [0.025, 0.075];
const TURF_FOCUS: [number, number] = [START[0] + DIR[0] * 1.2, START[1] + DIR[1] * 1.2];

export const MotionLumiWalk: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const time = frame / fps;
  const height = useMemo(() => makeMeadowHeight(3, MEADOW_KNOLL), []);
  const exclude = useMemo(() => (x: number, z: number) => pathDistance(x, z) < PATH_HALF_WIDTH, []);
  const offPath = useMemo(() => (x: number, z: number) => pathDistance(x, z) >= PATH_HALF_WIDTH + 0.06, []);
  const grassFocus = useMemo<[number, number]>(() => [1.0, -1.5], []);
  const grassWedge = useMemo(() => ({ origin: [0.8, 3.5] as [number, number], yawDeg: 0, halfAngleDeg: 30, near: 1.5, far: 170 }), []);

  const phase = time / CYCLE_SECONDS + 0.1;
  const travel = phase * walkCycleLength(STRIDE);
  const lumi: Vec3 = [START[0] + DIR[0] * travel, 0, START[1] + DIR[1] * travel];
  lumi[1] = height(lumi[0], lumi[2]);

  // she glances toward the lens with a small lift of the chin, then looks ahead again
  const look = interpolate(frame, [34, 56, 82, 104], [0, 1, 1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.bezier(0.45, 0, 0.25, 1) });
  const base = walkPose(phase, STRIDE);
  const pose = {
    ...base,
    spine: [base.spine[0] - 0.03 * look, base.spine[1] - 0.08 * look, base.spine[2]] as Vec3,
    neck: [base.neck[0] - 0.06 * look, base.neck[1] - 0.18 * look, 0] as Vec3,
    head: [base.head[0] - 0.12 * look, 0.05 - 0.34 * look, 0.07 * look] as Vec3,
    // blink on the way into and out of the head turn
    eyes: 1 - 0.92 * Math.max(0, 1 - Math.abs(frame - 40) / 3, 1 - Math.abs(frame - 90) / 3),
  };

  // camera tracks back with her and drifts around her by a few degrees
  const t = frame / (durationInFrames - 1);
  const orbit = 0.1 - 0.2 * t;
  const dist = 4.3;
  const cam: Vec3 = [lumi[0] + 0.12 + Math.sin(orbit) * dist, lumi[1] + 0.82, lumi[2] + Math.cos(orbit) * dist];
  const target: Vec3 = [lumi[0] + 0.12, lumi[1] + 0.78, lumi[2]];

  return (
    <AbsoluteFill>
      <StudioCanvas gl={{ antialias: false, powerPreference: "high-performance" }} camera={{ fov: 38, near: 0.05, far: 6000 }}>
        <CameraRig position={cam} target={target} fov={38} />
        <GoldenMeadowSet
          height={height}
          grassFocus={grassFocus}
          grassWedge={grassWedge}
          grassCount={420000}
          grassFalloff={9}
          grassExclude={exclude}
          shadowFocus={lumi}
          shadowExtent={2.4}
          overrides={{ sunElevation: 13, sunAzimuth: -14, ambientIntensity: 1.9 }}
          motes={{ count: 160, box: [-4, 0.4, -14, 6, 3.6, 0] }}
        >
          {/* the footpath: trodden turf, short and a little drier than the meadow */}
          <Grass
            height={height}
            region={PATH_REGION}
            count={620000}
            exclude={offPath}
            focus={TURF_FOCUS}
            densityFalloff={7}
            bladeHeight={TURF_BLADE}
            bladeWidth={0.013}
            colors={TURF_COLORS}
            translucency={0.3}
            translucencyColor="#e8cf7c"
            hueJitter={0.4}
            windBase={0.02}
            gust={0.05}
            seed={12}
          />
          <Lumi pose={pose} position={lumi} yaw={HEADING} time={time} wind={0.55} />
        </GoldenMeadowSet>
        <CinematicPost bloomIntensity={0.7} bloomThreshold={0.85} shadowTint="#6f78a6" highlightTint="#ffd79a" splitStrength={0.3} dof={{ focusDistance: dist, focusRange: 4.5, bokehScale: 2.2 }} saturation={1.08} bloomRadius={0.6} />
      </StudioCanvas>
    </AbsoluteFill>
  );
};
