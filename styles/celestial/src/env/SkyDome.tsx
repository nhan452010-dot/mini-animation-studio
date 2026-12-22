import React, { useLayoutEffect, useMemo } from "react";
import * as THREE from "three";
import { useCelestial } from "../world";
import { NOISE_GLSL } from "../shaders/noise.glsl";

export type SkyDomeProps = {
  radius?: number;
  sunSize?: number; // angular radius in degrees
  sunIntensity?: number;
  glowStrength?: number;
  cirrus?: number; // 0..1 painterly high cloud streaks
  stars?: number; // 0..1 star field
  horizonBand?: number; // extra luminous band at the horizon
  milkyWay?: number; // 0..1 diffuse galactic band (night)
  /** Painterly cumulus layer projected on a virtual cloud plane (Cloud approach C). */
  cumulus?: number;
  cumulusCoverage?: number; // 0 (clear) .. 1 (overcast)
  cumulusScale?: number;
  cumulusLit?: string;
  cumulusShadow?: string;
  cumulusSeed?: number;
  cumulusDrift?: number;
};

const vert = /* glsl */ `
varying vec3 vDir;
void main() {
  vDir = normalize(position);
  vec4 p = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  gl_Position = p.xyww; // always at far plane
}
`;

const frag = /* glsl */ `
${NOISE_GLSL}
uniform vec3 uZenith; uniform vec3 uUpper; uniform vec3 uHorizon; uniform vec3 uGround;
uniform vec3 uSunGlow; uniform vec3 uSunCore; uniform vec3 uSunDir;
uniform float uSunCos; uniform float uSunIntensity; uniform float uGlow;
uniform float uCirrus; uniform float uStars; uniform float uBand; uniform float uMilky; uniform float uTime;
uniform float uCumulus; uniform float uCov; uniform float uCScale; uniform vec3 uCLit; uniform vec3 uCShadow; uniform float uCSeed; uniform float uCDrift;
float cumulusDensity(vec2 q) {
  vec2 w = vec2(fbm3(vec3(q * 0.7, uCSeed)), fbm3(vec3(q * 0.7 + 5.2, uCSeed + 1.3)));
  float n = fbm5(vec3(q + w * 0.9, uCSeed * 0.37));
  float cov = mix(0.45, -0.25, uCov);
  return smoothstep(cov, cov + 0.32, n);
}
varying vec3 vDir;
void main() {
  vec3 d = normalize(vDir);
  float h = d.y;
  float hp = max(h, 0.0);
  vec3 col = mix(uHorizon, uUpper, smoothstep(0.0, 0.22, pow(hp, 0.8)));
  col = mix(col, uZenith, smoothstep(0.12, 0.85, hp));
  float sd = dot(d, uSunDir);
  float sdp = max(sd, 0.0);
  // luminous horizon band, stronger toward the sun
  float band = exp(-abs(h) * 22.0) * (0.25 + 0.75 * pow(sdp, 3.0));
  col += uSunGlow * band * uBand;
  // wide atmospheric glow + tighter halo around the sun
  float glow = pow(sdp, 18.0) * 0.3 + pow(sdp, 110.0) * 0.75 + pow(sdp, 1200.0) * 3.0;
  col += uSunGlow * glow * uGlow;
  // painterly cirrus streaks (stretched fbm on a virtual dome plane)
  if (uCirrus > 0.0 && h > 0.0) {
    vec2 uv = d.xz / (h + 0.18);
    float n = fbm5(vec3(uv.x * 0.55, uv.y * 2.2, uTime * 0.01));
    float n2 = fbm3(vec3(uv * 1.7 + 3.1, 1.7));
    float c = smoothstep(0.05, 0.55, n + 0.25 * n2) * smoothstep(0.0, 0.12, h) * (1.0 - smoothstep(0.5, 0.95, h));
    c *= smoothstep(0.25, 0.7, fbm3(vec3(uv * 0.35, 4.0)) + 0.5);
    vec3 lit = mix(uUpper * 1.25 + 0.06, uSunGlow * 1.3, pow(sdp, 3.0));
    col = mix(col, lit, c * uCirrus * 0.6);
  }
  if (uCumulus > 0.0 && h > 0.0) {
    // project onto a cloud plane; perspective foreshortening packs clouds toward the horizon
    vec2 q = d.xz / (h + 0.035) * uCScale + vec2(uTime * uCDrift, 0.0);
    float dens = cumulusDensity(q);
    if (dens > 0.001) {
      vec2 toSun = normalize(uSunDir.xz + 1e-4) * 0.18;
      float dSun = cumulusDensity(q + toSun);
      float lightAmt = clamp(0.55 + (dens - dSun) * 1.6, 0.0, 1.0);
      float body = smoothstep(0.0, 1.0, dens);
      vec3 cc = mix(uCShadow, uCLit, lightAmt);
      // silver lining on thin edges toward the sun
      cc += uSunGlow * pow(sdp, 6.0) * (1.0 - body) * 1.4;
      cc += uSunGlow * pow(sdp, 30.0) * 0.6;
      // distance haze: clouds near the horizon melt into the horizon colour
      float haze = 1.0 - smoothstep(0.0, 0.22, h);
      cc = mix(cc, mix(uHorizon, uSunGlow, pow(sdp, 4.0)), haze * 0.75);
      col = mix(col, cc, body * uCumulus * smoothstep(0.0, 0.03, h));
    }
  }
  // stars
  if (uStars > 0.0 && h > -0.05) {
    vec3 sp = d * 220.0;
    vec3 cell = floor(sp);
    float rnd = hash13(cell);
    // kept clear of the cell walls, so no star is cut into a half disc
    vec3 starPos = cell + 0.3 + 0.4 * vec3(hash13(cell + 1.3), hash13(cell + 7.1), hash13(cell + 3.7));
    float dist = length(sp - starPos);
    float bright = step(0.86, rnd) * pow(hash13(cell + 11.0), 3.0);
    float tw = 0.65 + 0.35 * sin(uTime * (1.0 + 3.0 * hash13(cell + 5.0)) + rnd * 40.0);
    float star = bright * tw * smoothstep(0.3, 0.0, dist) * 3.0;
    vec3 sc = mix(vec3(0.75, 0.82, 1.0), vec3(1.0, 0.9, 0.75), hash13(cell + 2.0));
    col += sc * star * uStars * smoothstep(-0.05, 0.25, h);
  }
  if (uMilky > 0.0) {
    // diffuse galactic band tilted across the sky
    vec3 axis = normalize(vec3(0.35, 0.25, 0.9));
    float g = exp(-pow(dot(d, axis) * 4.2, 2.0));
    float dust = fbm5(d * 6.0) * 0.5 + 0.5;
    col += vec3(0.55, 0.5, 0.85) * g * dust * 0.35 * uMilky * smoothstep(0.0, 0.3, h);
  }
  // sun disc (HDR so bloom picks it up)
  float disc = smoothstep(uSunCos - 0.00012, uSunCos + 0.00012, sd);
  col = mix(col, uSunCore * uSunIntensity, disc);
  // below horizon → ground haze colour
  col = mix(uGround, col, smoothstep(-0.12, 0.0, h));
  gl_FragColor = vec4(col, 1.0);
  #include <colorspace_fragment>
}
`;

export const SkyDome: React.FC<SkyDomeProps> = ({
  radius = 4000,
  sunSize = 1.3,
  sunIntensity = 8,
  glowStrength = 1,
  cirrus = 0.35,
  stars = 0,
  horizonBand = 0.6,
  milkyWay = 0,
  cumulus = 0,
  cumulusCoverage = 0.4,
  cumulusScale = 0.9,
  cumulusLit = "#fff3df",
  cumulusShadow = "#a8a6c4",
  cumulusSeed = 3,
  cumulusDrift = 0.004,
}) => {
  const { atmo, world, time, overrides } = useCelestial();
  const sky = { ...world.sky, ...(overrides.sky ?? {}) };
  const uniforms = useMemo(
    () => ({
      uZenith: { value: new THREE.Color() },
      uUpper: { value: new THREE.Color() },
      uHorizon: { value: new THREE.Color() },
      uGround: atmo.uFogFar, // shared reference: always the world's current far-fog colour
      uSunGlow: { value: new THREE.Color() },
      uSunCore: { value: new THREE.Color() },
      uSunDir: atmo.uSunDir,
      uSunCos: { value: 0.9997 },
      uSunIntensity: { value: 8 },
      uGlow: { value: 1 },
      uCirrus: { value: 0.3 },
      uStars: { value: 0 },
      uBand: { value: 0.6 },
      uMilky: { value: 0 },
      uTime: { value: 0 },
      uCumulus: { value: 0 },
      uCov: { value: 0.4 },
      uCScale: { value: 0.9 },
      uCLit: { value: new THREE.Color() },
      uCShadow: { value: new THREE.Color() },
      uCSeed: { value: 3 },
      uCDrift: { value: 0.004 },
    }),
    [atmo],
  );
  useLayoutEffect(() => {
    uniforms.uZenith.value.set(sky.zenith);
    uniforms.uUpper.value.set(sky.upper);
    uniforms.uHorizon.value.set(sky.horizon);
    uniforms.uSunGlow.value.set(sky.sunGlow);
    uniforms.uSunCore.value.set(sky.sunCore);
    uniforms.uSunCos.value = Math.cos(THREE.MathUtils.degToRad(sunSize));
    uniforms.uSunIntensity.value = sunIntensity;
    uniforms.uGlow.value = glowStrength;
    uniforms.uCirrus.value = cirrus;
    uniforms.uStars.value = stars;
    uniforms.uBand.value = horizonBand;
    uniforms.uMilky.value = milkyWay;
    uniforms.uTime.value = time;
    uniforms.uCumulus.value = cumulus;
    uniforms.uCov.value = cumulusCoverage;
    uniforms.uCScale.value = cumulusScale;
    uniforms.uCLit.value.set(cumulusLit);
    uniforms.uCShadow.value.set(cumulusShadow);
    uniforms.uCSeed.value = cumulusSeed;
    uniforms.uCDrift.value = cumulusDrift;
  });
  return (
    <mesh renderOrder={-1000} frustumCulled={false}>
      <sphereGeometry args={[radius, 64, 32]} />
      <shaderMaterial
        args={[{ uniforms, vertexShader: vert, fragmentShader: frag, side: THREE.BackSide, depthWrite: false, depthTest: true }]}
      />
    </mesh>
  );
};
