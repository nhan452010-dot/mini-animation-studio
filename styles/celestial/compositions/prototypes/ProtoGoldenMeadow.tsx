import React, { useMemo } from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig, Easing } from "remotion";
import { StudioCanvas } from "../../../../core/render/components/StudioCanvas";
import { CinematicPost } from "../../src/post/CinematicPost";
import { CameraRig, mixVec3, Vec3 } from "../../src/camera/CameraRig";
import { GoldenMeadowSet, MEADOW_KNOLL } from "../../src/scenes/goldenMeadow";
import { makeMeadowHeight } from "../../src/scenes/meadow";
import { Lumi } from "../../src/character/Lumi";
import { POSES, blendPose } from "../../src/character/poses";

export type ProtoGoldenMeadowProps = { withCharacter?: boolean; dof?: boolean; grass?: boolean; csOffset?: [number, number] };

/** Grass density centre: the end of the camera path (see GrassProps.focus). */
const GRASS_FOCUS: [number, number] = [0.2, 3.5];

export const ProtoGoldenMeadow: React.FC<ProtoGoldenMeadowProps> = ({ withCharacter = true, dof = true, grass = true, csOffset = [-23, 31] }) => {
  const { width, height, durationInFrames } = useVideoConfig();
  const frame = useCurrentFrame();
  const heightFn = useMemo(() => makeMeadowHeight(3, MEADOW_KNOLL), []);
  const t = interpolate(frame, [0, durationInFrames - 1], [0, 1], { easing: Easing.bezier(0.45, 0, 0.2, 1) });
  const camStart: Vec3 = [-0.6, heightFn(-0.6, 6.5) + 1.55, 6.5];
  const camEnd: Vec3 = [0.2, heightFn(0.2, 3.5) + 1.45, 3.5];
  const cam = mixVec3(camStart, camEnd, t);
  const target: Vec3 = [2.6 - 0.6 * t, heightFn(0.6, -7) + 3.4, -40];
  return (
    <AbsoluteFill>
      <StudioCanvas gl={{ antialias: false, powerPreference: "high-performance" }} camera={{ fov: 38, near: 0.05, far: 6000 }}>
        <CameraRig position={cam} target={target} fov={38} />
        <GoldenMeadowSet height={heightFn} grassFocus={GRASS_FOCUS} grass={grass} cloudShadowOffset={csOffset}>
          {withCharacter && <Lumi
            pose={blendPose(POSES.idle, POSES.turnToLight, interpolate(frame, [30, 95], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.bezier(0.45, 0, 0.2, 1) }))}
            position={[0.9, heightFn(0.9, -4.5) - 0.02, -4.5]}
            yaw={Math.PI + 0.25}
            time={frame / 30}
            wind={0.6}
            showMote
          />}
        </GoldenMeadowSet>
        <CinematicPost bloomIntensity={0.7} bloomThreshold={0.85} shadowTint="#6f78a6" highlightTint="#ffd79a" splitStrength={0.3} dof={dof ? { focusDistance: 10, focusRange: 7, bokehScale: 2.2 } : undefined} saturation={1.08} bloomRadius={0.6} />
      </StudioCanvas>
    </AbsoluteFill>
  );
};
