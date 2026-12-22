import React from "react";
import { AbsoluteFill } from "remotion";
import { StudioCanvas } from "../../../core/render/components/StudioCanvas";
import glucose from "../../../styles/celestial/data/molecules/glucose.json";
import { CameraRig } from "../../../styles/celestial/src/camera/CameraRig";
import { Motes } from "../../../styles/celestial/src/env/Motes";
import { SkyDome } from "../../../styles/celestial/src/env/SkyDome";
import { CinematicPost } from "../../../styles/celestial/src/post/CinematicPost";
import { Chloroplast } from "../../../styles/celestial/src/science/Chloroplast";
import { Molecule } from "../../../styles/celestial/src/science/Molecule";
import { ChemText } from "../../../styles/celestial/src/typography/ChemText";
import { FONT_DISPLAY, FONT_SANS } from "../../../styles/celestial/src/typography/fonts";
import { CelestialWorld } from "../../../styles/celestial/src/world";

// Static editorial blocking for two separate boards. No reaction animation in Stage 1.
const Macro: React.FC<{ carbon?: boolean; children: React.ReactNode }> = ({ carbon, children }) => (
  <AbsoluteFill style={{ background: "#062527", color: "#fffaed", textAlign: "center", fontFamily: FONT_SANS }}>
    <StudioCanvas gl={{ antialias: true }}>
      <CameraRig position={[0, 0, 10]} target={[0, 0, 0]} fov={32} near={0.05} far={4000} />
      <CelestialWorld world="astralNight" lighting="scientificMacro" shadows={false} overrides={{
        sky: { zenith: "#03111A", upper: "#072430", horizon: carbon ? "#142345" : "#0E3A3E", sunGlow: "#1F6A5E", sunCore: "#9FE6C8" },
        sunElevation: 40, sunAzimuth: -140, sunColor: "#D8FFE8", ambientSky: "#3A8A7A",
        ambientGround: "#0A2A2A", fogNear: "#06222A", fogFar: "#0B3036", fogDensity: 0.012,
        fogHeightFalloff: 0.0001, fogBaseHeight: -200, fogFarDistance: 40, rimColor: "#BFF4D8",
      }}>
        <SkyDome radius={3000} sunSize={0.4} sunIntensity={0.4} glowStrength={0.5} stars={0.25} />
        <Motes count={250} box={[-5, -6, -8, 5, 6, 2]} size={[0.012, 0.035]} color="#A8F0D0" intensity={2.4} seed={14} />
        {carbon ? (
          <Molecule data={glucose} scale={0.243} position={[0, -0.26, 0]} rotation={[0.38, -0.28, 0.08]} opacity={0.85} coreGlow={1.5} />
        ) : (
          <Chloroplast rotation={[0.62, -0.12, 0.68]} scale={0.49} position={[0, 0.23, 0]} />
        )}
      </CelestialWorld>
      <CinematicPost grain={0} bloomIntensity={0.85} bloomThreshold={0.66} shadowTint="#0E3A44" highlightTint="#E6FFD8" />
    </StudioCanvas>
    <AbsoluteFill style={{ alignItems: "center", paddingTop: 230 }}>
      {children}
      <div style={{ position: "absolute", top: 2030, fontSize: 40, color: "#b5d7d5" }}>Mô hình giản lược</div>
    </AbsoluteFill>
  </AbsoluteFill>
);

const kicker: React.CSSProperties = { fontSize: 42, fontWeight: 600, letterSpacing: 9, color: "#ffda93" };
const title: React.CSSProperties = { fontFamily: FONT_DISPLAY, fontSize: 144, fontWeight: 600 };
const conclusion: React.CSSProperties = { position: "absolute", top: 1825, fontSize: 72, fontWeight: 500 };

export const LightBoard: React.FC = () => (
  <Macro>
    <div style={kicker}>PHA SÁNG</div>
    <div style={title}>Lục lạp</div>
    <svg width="1440" height="2560" style={{ position: "absolute", top: 0 }}>
      <defs>
        <linearGradient id="beam" x2="0.6" y2="1">
          <stop stopColor="#ffe69c" stopOpacity="0" /><stop offset="1" stopColor="#ffe69c" stopOpacity="0.85" />
        </linearGradient>
        <radialGradient id="spot"><stop stopColor="#fffad4" /><stop offset="1" stopColor="#ffc05d" stopOpacity="0" /></radialGradient>
      </defs>
      <path d="M-120 60L740 1110L80 40Z" fill="url(#beam)" />
      <circle cx="740" cy="1110" r="90" fill="url(#spot)" />
    </svg>
    <div style={conclusion}><ChemText text="O2" /> sinh ra từ nước</div>
  </Macro>
);

export const CarbonBoard: React.FC = () => (
  <Macro carbon>
    <div style={kicker}>CHU TRÌNH CALVIN</div>
    <div style={{ marginTop: 50, fontSize: 74, fontWeight: 500 }}>
      G3P · 3 carbon từ 3 <ChemText text="CO2" />
    </div>
    <div style={{ display: "flex", gap: 25, marginTop: 45 }}>
      {[1, 2, 3].map(i => <div key={i} style={{ borderRadius: "50%", width: 42, height: 42, background: "#ffda93", boxShadow: "0 0 32px #ffbf6255" }} />)}
    </div>
    <div style={{ marginTop: 80, color: "#b5d7d5", fontSize: 50 }}>Từ 2 G3P, qua nhiều bước</div>
    <div style={{ height: 120, width: 3, marginTop: 24, background: "linear-gradient(#ffda93, transparent)" }} />
    <div style={conclusion}>Glucose · 6 carbon</div>
  </Macro>
);
