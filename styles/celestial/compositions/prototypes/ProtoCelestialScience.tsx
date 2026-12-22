import React from "react";
import * as THREE from "three";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { StudioCanvas } from "../../../../core/render/components/StudioCanvas";
import { CelestialWorld } from "../../src/world";
import { SkyDome } from "../../src/env/SkyDome";
import { Motes } from "../../src/env/Motes";
import { CinematicPost } from "../../src/post/CinematicPost";
import { CameraRig, Vec3 } from "../../src/camera/CameraRig";
import { Molecule, MoleculeData } from "../../src/science/Molecule";
import { AnchoredLabels } from "../../src/typography/AnchoredLabels";
import { ChemText } from "../../src/typography/ChemText";
import { FONT_DISPLAY, FONT_SANS } from "../../src/typography/fonts";
import glucoseJson from "../../data/molecules/glucose.json";

/**
 * Prototype C — Celestial Science.
 * Tests: luminous-glass transparency on an RDKit-accurate molecule (β-D-glucopyranose, 4C1 chair),
 * particles, 3D-anchored Vietnamese labels, and an editorial equation card with real subscripts.
 */
const glucose = glucoseJson as unknown as MoleculeData;

const CAM_POS: Vec3 = [0, 0.4, 16];
const CAM_TARGET: Vec3 = [0, -0.9, 0];
const FOV = 30;
const MOL_POS: Vec3 = [0, 0.95, 0];
const MOL_SCALE = 0.43;

// Atom indices from the SMILES order in data/molecules/glucose.json: 3 = ring O5, 4 = anomeric C1, 5 = O1 (β-OH).
const LABELS = [
  { atom: 3, text: "Oxy trong vòng (O5)", side: 1, rise: 330, reach: 60, from: 62 },
  { atom: 5, text: "Nhóm –OH\nở C1 (vị trí β)", side: -1, rise: 120, reach: 150, from: 70 },
] as const;

const ease = Easing.bezier(0.22, 1, 0.36, 1);

export const ProtoCelestialScience: React.FC = () => {
  const { width, height, fps } = useVideoConfig();
  const frame = useCurrentFrame();
  const time = frame / fps;
  const u = width / 1440; // layout unit (tokens are authored at 1440 px wide)

  const reveal = interpolate(frame, [4, 58], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.bezier(0.4, 0, 0.2, 1) });
  const rot: [number, number, number] = [0.35 + Math.sin(time * 0.4) * 0.06, -0.6 + time * 0.16, 0.08];
  const camZ = interpolate(frame, [0, 119], [16.6, 15.4]);
  const cam: Vec3 = [CAM_POS[0], CAM_POS[1], camZ];

  // World positions of the labelled atoms (same transform chain as <Molecule>).
  const molMatrix = new THREE.Matrix4().compose(
    new THREE.Vector3(...MOL_POS),
    new THREE.Quaternion().setFromEuler(new THREE.Euler(...rot)),
    new THREE.Vector3(MOL_SCALE, MOL_SCALE, MOL_SCALE),
  );
  const atomWorld = (i: number): Vec3 => {
    const a = glucose.atoms[i];
    const v = new THREE.Vector3(a.x, a.y, a.z).applyMatrix4(molMatrix);
    return [v.x, v.y, v.z];
  };

  const fade = (from: number, dur = 18) => interpolate(frame, [from, from + dur], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: ease });
  const kicker = fade(18);
  const title = fade(26, 22);
  const caption = fade(38);
  const terms = ["6CO2", "+", "6H2O", "→", "C6H12O6", "+", "6O2"];
  const eqCard = fade(56, 16);

  return (
    <AbsoluteFill style={{ backgroundColor: "#070B24" }}>
      <StudioCanvas gl={{ antialias: false }} camera={{ fov: FOV, near: 0.1, far: 4000 }}>
        <CameraRig position={cam} target={CAM_TARGET} fov={FOV} near={0.1} far={4000} />
        <CelestialWorld
          world="astralNight"
          lighting="scientificMacro"
          overrides={{
            sky: { zenith: "#060A22", upper: "#111843", horizon: "#272A66", sunGlow: "#4B5CB4", sunCore: "#B7C8FF" },
            fogNear: "#151A48",
            fogFar: "#232662",
            fogSun: "#3A4699",
            fogDensity: 0.006,
            fogHeightFalloff: 0.0001,
            fogBaseHeight: -200,
            fogFarDistance: 60,
          }}
          shadows={false}
        >
          <SkyDome radius={3000} sunSize={0.6} sunIntensity={0.6} glowStrength={0.6} horizonBand={0.25} stars={0.35} milkyWay={0.45} />
          <Molecule data={glucose} scale={MOL_SCALE} position={MOL_POS} rotation={rot} reveal={reveal} opacity={0.8} coreGlow={1.5} />
          {/* drifting "photon" motes (warm) and fine cool dust, deterministic */}
          <Motes count={36} box={[-3, -1.5, -2, 3, 3.5, 2]} size={[0.04, 0.1]} color="#FFD9A0" color2="#FFF2D6" intensity={4} rise={0.18} sway={0.3} seed={5} />
          <Motes count={240} box={[-9, -8, -12, 9, 8, -2]} size={[0.03, 0.08]} color="#9FB8FF" color2="#D8E4FF" intensity={2.2} rise={0.06} sway={0.4} seed={9} />
        </CelestialWorld>
        <CinematicPost
          bloomIntensity={0.9}
          bloomThreshold={0.62}
          bloomRadius={0.8}
          shadowTint="#5a66b0"
          highlightTint="#ffe3c0"
          splitStrength={0.25}
          shadowLift={0.03}
          saturation={0.88}
          dof={{ focusDistance: 15.5, focusRange: 7, bokehScale: 2.0 }}
        />
      </StudioCanvas>

      {/* 3D-anchored labels */}
      <AnchoredLabels
        labels={LABELS.map((l) => ({ id: `atom-${l.atom}`, world: atomWorld(l.atom), text: l.text, side: l.side, rise: l.rise, reach: l.reach, reveal: fade(l.from, 14) }))}
        camera={{ position: cam, target: CAM_TARGET, fov: FOV }}
        width={width}
        height={height}
      />

      {/* Editorial block inside the bottom safe area (tokens: sides 96, bottom 440 @1440) */}
      <div style={{ position: "absolute", left: 96 * u, right: 96 * u, bottom: 440 * u, color: "#F4ECDD" }}>
        <div style={{ fontFamily: FONT_SANS, fontWeight: 600, fontSize: 34 * u, letterSpacing: 0.32 * 34 * u, color: "#C9B98F", opacity: kicker, transform: `translateY(${(1 - kicker) * 16 * u}px)` }}>
          SINH HỌC · QUANG HỢP
        </div>
        <div style={{ fontFamily: FONT_DISPLAY, fontWeight: 600, fontSize: 118 * u, lineHeight: 1.05, marginTop: 18 * u, opacity: title, transform: `translateY(${(1 - title) * 28 * u}px)`, filter: `blur(${(1 - title) * 6 * u}px)` }}>
          Phân tử glucose
        </div>
        <div style={{ fontFamily: FONT_SANS, fontWeight: 400, fontSize: 42 * u, lineHeight: 1.42, marginTop: 22 * u, color: "#D9D6E8", opacity: caption }}>
          <ChemText text="C6H12O6" /> · β-D-glucopyranose, cấu dạng ghế — nguồn năng lượng mà cây xanh tạo ra từ ánh sáng.
        </div>
        <div
          style={{
            marginTop: 40 * u,
            padding: `${26 * u}px ${34 * u}px`,
            borderRadius: 28 * u,
            background: "linear-gradient(135deg, rgba(34,40,96,0.78), rgba(18,22,64,0.70))",
            border: `${1.5 * u}px solid rgba(246,231,200,0.28)`,
            boxShadow: `0 ${10 * u}px ${40 * u}px rgba(4,6,24,0.45)`,
            opacity: eqCard,
            transform: `translateY(${(1 - eqCard) * 20 * u}px)`,
          }}
        >
          <div style={{ fontFamily: FONT_SANS, fontWeight: 500, fontSize: 34 * u, letterSpacing: 0.2 * 34 * u, color: "#B9B4D6" }}>PHƯƠNG TRÌNH TỔNG QUÁT</div>
          <div style={{ fontFamily: FONT_SANS, fontWeight: 600, fontSize: 50 * u, marginTop: 14 * u, display: "flex", flexWrap: "nowrap", gap: 14 * u, alignItems: "center", paddingTop: 34 * u, whiteSpace: "nowrap" }}>
            {terms.map((t, i) => {
              const o = fade(62 + i * 5, 12);
              const isArrow = t === "→";
              return (
                <span key={i} style={{ opacity: o, transform: `translateY(${(1 - o) * 12 * u}px)`, position: "relative", display: "inline-flex", color: isArrow ? "#FFD79A" : "#F7F0E2" }}>
                  {/* reaction conditions sit above the arrow, the arrow on the axis of the formulas */}
                  {isArrow && <span style={{ position: "absolute", left: 0, right: 0, bottom: "100%", textAlign: "center", fontSize: 38 * u, fontWeight: 500, color: "#E9C98E", letterSpacing: 0.3 * u, whiteSpace: "nowrap" }}>ánh sáng, diệp lục</span>}
                  {isArrow ? (
                    <svg width={344 * u} height={30 * u} viewBox="0 0 344 30" style={{ overflow: "visible" }}>
                      <path d="M4 15 H336 M322 4 L340 15 L322 26" fill="none" stroke="#FFD79A" strokeWidth={4} strokeLinecap="round" strokeLinejoin="round" />
                    </svg>
                  ) : (
                    <ChemText text={t} />
                  )}
                </span>
              );
            })}
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};
