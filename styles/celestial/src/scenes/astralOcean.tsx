import React, { useMemo } from "react";
import * as THREE from "three";
import { CelestialWorld, WorldOverrides } from "../world";
import { SkyDome } from "../env/SkyDome";
import { AstralWater } from "../env/AstralWater";
import { Crystals, CrystalSpec } from "../env/Crystals";
import { Motes } from "../env/Motes";
import { mulberry32 } from "../lib/rng";

type Vec3 = [number, number, number];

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

export type AstralOceanSetProps = {
  time: number;
  /** Where LUMI stands (ripples spread from here; shadows focus here). */
  focus: Vec3;
  overrides?: WorldOverrides;
  children?: React.ReactNode;
};

/**
 * Astral Ocean (Astral Night world): still mirror water under the Milky Way, a vast pale double ring in the
 * sky and luminous crystal clusters toward the horizon. Shared by SF07 and the world-transition study.
 */
export const AstralOceanSet: React.FC<AstralOceanSetProps> = ({ time, focus, overrides, children }) => {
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
        ...overrides,
      }}
      shadowFocus={focus}
      shadowExtent={3}
    >
      <SkyDome radius={15000} stars={1} milkyWay={1} sunSize={0.9} sunIntensity={4} glowStrength={0.6} horizonBand={0.5} cirrus={0.08} />
      <SkyRing center={[-120, 420, -1400]} radius={360} tube={6} tilt={[1.18, 0.12, 0.35]} a="#E8ECFF" b="#F0D9A0" intensity={2.0} time={time} />
      <SkyRing center={[-120, 420, -1400]} radius={300} tube={2.6} tilt={[1.18, 0.12, 0.35]} a="#7FD6D0" b="#8C7FC4" intensity={1.8} time={time + 2} />
      <AstralWater ripple={[focus[0], focus[2]]} resolution={1} />
      <Crystals crystals={crystals} />
      {children}
      <Motes count={220} box={[-14, 0.2, -40, 14, 9, -2]} size={[0.03, 0.08]} intensity={4} color="#BFF4EE" />
    </CelestialWorld>
  );
};
