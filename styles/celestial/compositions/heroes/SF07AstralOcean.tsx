import React, { useMemo } from "react";
import * as THREE from "three";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { StudioCanvas } from "../../../../core/render/components/StudioCanvas";
import { CelestialWorld } from "../../src/world";
import { SkyDome } from "../../src/env/SkyDome";
import { AstralWater } from "../../src/env/AstralWater";
import { Crystals, CrystalSpec } from "../../src/env/Crystals";
import { Motes } from "../../src/env/Motes";
import { CinematicPost } from "../../src/post/CinematicPost";
import { CameraRig, Vec3 } from "../../src/camera/CameraRig";
import { Lumi } from "../../src/character/Lumi";
import { POSES } from "../../src/character/poses";
import { mulberry32 } from "../../src/lib/rng";
import type { HeroQualityProps } from "./SF03FloatingIslands";

/**
 * SF07 — Astral Ocean (Astral Night world). Very low horizon: the Milky Way and a vast pale ring structure
 * fill the sky and mirror in still water. LUMI stands on the surface; glowing ripple rings spread from her
 * feet; luminous crystal clusters rise from the water toward the horizon.
 */
const ringVert = /* glsl */ `
varying vec2 vUv; varying vec3 vW;
void main() { vUv = uv; vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }
`;
const ringFrag = /* glsl */ `
uniform vec3 uA; uniform vec3 uB; uniform float uI; uniform float uTime;
varying vec2 vUv; varying vec3 vW;
void main() {
  float along = vUv.x; // 0..1 around the ring
  float pulse = 0.75 + 0.25 * sin(along * 6.2831 * 3.0 - uTime * 0.6);
  // Soft glowing band instead of a hard tube: a gaussian profile across the tube (drawn additively) so the
  // ring never collapses into a sub-pixel hard line that aliases as the camera moves (or in the reflection).
  float v = vUv.y * 2.0 - 1.0;
  float across = exp(-v * v * 5.0);
  vec3 col = mix(uA, uB, 0.5 + 0.5 * sin(along * 6.2831 + 1.3)) * across * pulse * uI;
  gl_FragColor = vec4(col, 1.0);
}
`;

const SkyRing: React.FC<{ center: Vec3; radius: number; tube: number; tilt: [number, number, number]; a: string; b: string; intensity: number; time: number }> = ({ center, radius, tube, tilt, a, b, intensity, time }) => {
  const mat = useMemo(
    () => new THREE.ShaderMaterial({ uniforms: { uA: { value: new THREE.Color(a) }, uB: { value: new THREE.Color(b) }, uI: { value: intensity }, uTime: { value: 0 } }, vertexShader: ringVert, fragmentShader: ringFrag, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true }),
    [a, b, intensity],
  );
  mat.uniforms.uTime.value = time;
  return (
    <mesh position={center} rotation={tilt} material={mat}>
      <torusGeometry args={[radius, tube, 12, 360]} />
    </mesh>
  );
};

export const SF07AstralOcean: React.FC<HeroQualityProps> = () => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const time = frame / fps;
  const t = interpolate(frame, [0, durationInFrames - 1], [0, 1], { easing: Easing.bezier(0.4, 0, 0.3, 1) });
  const lumiPos: Vec3 = [0.2, 0, -9];
  const cam: Vec3 = [1.4 - t * 0.3, 0.8, 0.6 - t * 1.0];
  const target: Vec3 = [0, 6.0 + t * 0.6, -40];

  const crystals = useMemo<CrystalSpec[]>(() => {
    const rnd = mulberry32(57);
    const out: CrystalSpec[] = [];
    for (let i = 0; i < 9; i++) {
      const side = i % 2 === 0 ? -1 : 1;
      const z = -40 - i * 32 - rnd() * 20;
      const x = side * (10 + rnd() * 10 + i * 4);
      out.push({ position: [x, -0.2, z], height: 6 + rnd() * 10, radius: 0.8 + rnd() * 0.9, tilt: [(rnd() - 0.5) * 0.25, (rnd() - 0.5) * 0.25], seed: 200 + i });
    }
    return out;
  }, []);

  return (
    <AbsoluteFill style={{ backgroundColor: "#05071A" }}>
      <StudioCanvas gl={{ antialias: false }} camera={{ fov: 44, near: 0.05, far: 20000 }}>
        <CameraRig position={cam} target={target} fov={44} near={0.05} far={20000} />
        <CelestialWorld
          world="astralNight"
          overrides={{
            sunElevation: 30,
            sunAzimuth: 160,
            sunIntensity: 1.3,
            sunColor: "#C8D2FF",
            ambientIntensity: 1.25,
            fogDensity: 0.0016,
            fogHeightFalloff: 0.02,
            fogBaseHeight: 0,
            fogFarDistance: 1500,
            rimStrength: 1.2,
            rimColor: "#9FE6E0",
          }}
          shadowFocus={lumiPos}
          shadowExtent={3}
        >
          <SkyDome radius={15000} stars={1} milkyWay={1} sunSize={0.9} sunIntensity={4} glowStrength={0.6} horizonBand={0.5} cirrus={0.08} />
          <SkyRing center={[-120, 420, -1400]} radius={360} tube={6} tilt={[1.18, 0.12, 0.35]} a="#E8ECFF" b="#F0D9A0" intensity={2.0} time={time} />
          <SkyRing center={[-120, 420, -1400]} radius={300} tube={2.6} tilt={[1.18, 0.12, 0.35]} a="#7FD6D0" b="#8C7FC4" intensity={1.8} time={time + 2} />
          <AstralWater ripple={[lumiPos[0], lumiPos[2]]} resolution={1} />
          <Crystals crystals={crystals} />
          <Lumi pose={POSES.lookUp} position={lumiPos} yaw={0.55} time={time} wind={0.4} showMote />
          <Motes count={220} box={[-14, 0.2, -40, 14, 9, -2]} size={[0.03, 0.08]} intensity={4} color="#BFF4EE" />
        </CelestialWorld>
        <CinematicPost
          bloomIntensity={1.1}
          bloomThreshold={0.7}
          bloomRadius={0.85}
          shadowTint="#2A2E7A"
          highlightTint="#E8ECFF"
          splitStrength={0.3}
          shadowLift={0.05}
          saturation={1.05}
          vignette={0.45}
        />
      </StudioCanvas>
    </AbsoluteFill>
  );
};
