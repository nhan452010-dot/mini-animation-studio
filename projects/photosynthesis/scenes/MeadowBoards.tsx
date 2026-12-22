import React from "react";
import { AbsoluteFill } from "remotion";
import { StudioCanvas } from "../../../core/render/components/StudioCanvas";
import { CameraRig } from "../../../styles/celestial/src/camera/CameraRig";
import { Lumi } from "../../../styles/celestial/src/character/Lumi";
import { POSES, type Pose } from "../../../styles/celestial/src/character/poses";
import { CinematicPost } from "../../../styles/celestial/src/post/CinematicPost";
import { GoldenMeadowSet, MEADOW_KNOLL } from "../../../styles/celestial/src/scenes/goldenMeadow";
import { makeMeadowHeight } from "../../../styles/celestial/src/scenes/meadow";
import { Leaf } from "../../../styles/celestial/src/science/Leaf";
import { ChemText } from "../../../styles/celestial/src/typography/ChemText";
import { FONT_DISPLAY, FONT_SANS } from "../../../styles/celestial/src/typography/fonts";
import { noFlow } from "./LeafStudy";

const terrain = makeMeadowHeight(3, MEADOW_KNOLL);
const [x, z] = MEADOW_KNOLL;
const y = terrain(x, z);
// A single blocked pose for the board. Locomotion and contact animation await review.
const touch: Pose = { ...POSES.idle, shoulderR: [-1.66, 0, -0.13], elbowR: -0.34, head: [0.18, 0, 0.06] };

const Meadow: React.FC<{ wide: boolean }> = ({ wide }) => (
  <StudioCanvas gl={{ antialias: false }}>
    <CameraRig
      position={wide ? [0.35, y + 1.45, 8.5] : [x + 0.23, y + 0.7, z + 4.3]}
      target={wide ? [1.4, y + 0.42, z] : [x + 0.23, y + 0.66, z]} fov={38}
    />
    <GoldenMeadowSet
      height={terrain} grassFocus={[0.9, -2]} grassFalloff={14}
      grassWedge={{ origin: [0.9, 10], near: 1, far: 170, yawDeg: 0, halfAngleDeg: 19 }}
      shadowFocus={[x, y, z]} overrides={{ sunAzimuth: -7, sunElevation: 10, ambientIntensity: 1.9 }}
    >
      <Lumi position={[x, y - 0.01, z]} pose={touch} yaw={1.13} wind={0.55} time={3.8} />
      <group position={[x + 0.456, y, z + 0.25]}>
        <mesh position={[0, 0.24, 0]}>
          <cylinderGeometry args={[0.007, 0.012, 0.5, 10]} />
          <meshLambertMaterial color="#719844" />
        </mesh>
        <Leaf position={[0, 0.46, 0]} rotation={[0, 0, 0.47]} length={0.54} width={0.245} flow={noFlow} time={0} />
        <Leaf position={[0, 0.32, 0]} rotation={[-0.2, 0.3, -1.16]} length={0.29} width={0.13} flow={noFlow} time={0} />
        <mesh position={[-0.229, 0.72, 0.061]}>
          <sphereGeometry args={[0.012, 16, 12]} />
          <meshBasicMaterial color={[12, 7, 1]} />
        </mesh>
      </group>
    </GoldenMeadowSet>
    <CinematicPost grain={0} bloomIntensity={0.72} bloomThreshold={0.85} splitStrength={0.3}
      dof={{ focusDistance: wide ? 13 : 4.2, focusRange: wide ? 8 : 2, bokehScale: 2.2 }} />
  </StudioCanvas>
);

export const DawnBoard: React.FC = () => (
  <AbsoluteFill>
    <Meadow wide={false} />
    <div style={{ position: "absolute", top: 230, width: "100%", font: '600 156px ' + FONT_DISPLAY, color: "#24314a", textAlign: "center" }}>
      Quang hợp
    </div>
  </AbsoluteFill>
);

export const ReturnBoard: React.FC = () => (
  <AbsoluteFill>
    <Meadow wide />
    <AbsoluteFill style={{ background: "linear-gradient(transparent 51%, rgba(9,24,36,.86) 68%, rgba(9,24,36,.78) 82%, transparent)", color: "#fff8e4", textAlign: "center", fontFamily: FONT_SANS, paddingTop: 1620 }}>
      <div style={{ fontSize: 38, fontWeight: 600, letterSpacing: 7, color: "#ffda93" }}>PHƯƠNG TRÌNH RÚT GỌN</div>
      <div style={{ marginTop: 95, fontSize: 72, fontWeight: 500, display: "flex", alignItems: "center", justifyContent: "center", gap: 32 }}>
        <ChemText text="6CO2 + 6H2O" />
        <span style={{ position: "relative", width: 172, color: "#ffda93" }}>
          <span style={{ position: "absolute", top: -40, left: -24, width: 220, whiteSpace: "nowrap", fontSize: 38 }}>Ánh sáng</span>
          <svg width="165" height="46" viewBox="0 0 165 46"><path d="M3 23H160 M140 4L160 23L140 42" stroke="currentColor" fill="none" strokeWidth="5" /></svg>
        </span>
        <ChemText text="C6H12O6 + 6O2" />
      </div>
      <div style={{ marginTop: 40, fontSize: 50 }}>Năng lượng của nắng được lưu trong đường.</div>
    </AbsoluteFill>
  </AbsoluteFill>
);
