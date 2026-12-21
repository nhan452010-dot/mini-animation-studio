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
varying vec3 vDir;
void main() {
  vec3 d = normalize(vDir);
  float h = d.y;
  float hp = max(h, 0.0);
  vec3 col = mix(uHorizon, uUpper, smoothstep(0.0, 0.32, pow(hp, 0.85)));
  col = mix(col, uZenith, smoothstep(0.18, 0.95, hp));
  float sd = dot(d, uSunDir);
  float sdp = max(sd, 0.0);
  // luminous horizon band, stronger toward the sun
  float band = exp(-abs(h) * 14.0) * (0.35 + 0.65 * pow(sdp, 2.0));
  col += uSunGlow * band * uBand;
  // wide atmospheric glow + tighter halo around the sun
  float glow = pow(sdp, 5.0) * 0.55 + pow(sdp, 40.0) * 0.9 + pow(sdp, 400.0) * 2.0;
  col += uSunGlow * glow * uGlow;
  // painterly cirrus streaks (stretched fbm on a virtual dome plane)
  if (uCirrus > 0.0 && h > 0.0) {
    vec2 uv = d.xz / (h + 0.18);
    float n = fbm5(vec3(uv.x * 0.55, uv.y * 2.2, uTime * 0.01));
    float n2 = fbm3(vec3(uv * 1.7 + 3.1, 1.7));
    float c = smoothstep(0.05, 0.55, n + 0.25 * n2) * smoothstep(0.0, 0.12, h) * (1.0 - smoothstep(0.5, 0.95, h));
    vec3 lit = mix(mix(uUpper, uHorizon, 0.5) * 1.05, uSunGlow * 1.25, pow(sdp, 3.0));
    col = mix(col, lit, c * uCirrus);
  }
  // stars
  if (uStars > 0.0 && h > -0.05) {
    vec3 sp = d * 220.0;
    vec3 cell = floor(sp);
    float rnd = hash13(cell);
    vec3 starPos = cell + vec3(hash13(cell + 1.3), hash13(cell + 7.1), hash13(cell + 3.7));
    float dist = length(sp - starPos);
    float bright = step(0.86, rnd) * pow(hash13(cell + 11.0), 3.0);
    float tw = 0.65 + 0.35 * sin(uTime * (1.0 + 3.0 * hash13(cell + 5.0)) + rnd * 40.0);
    float star = bright * tw * smoothstep(0.42, 0.0, dist) * 3.0;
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
}) => {
  const { atmo, world, time, overrides } = useCelestial();
  const sky = { ...world.sky, ...(overrides.sky ?? {}) };
  const uniforms = useMemo(
    () => ({
      uZenith: { value: new THREE.Color() },
      uUpper: { value: new THREE.Color() },
      uHorizon: { value: new THREE.Color() },
      uGround: { value: new THREE.Color() },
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
    }),
    [atmo],
  );
  useLayoutEffect(() => {
    uniforms.uZenith.value.set(sky.zenith);
    uniforms.uUpper.value.set(sky.upper);
    uniforms.uHorizon.value.set(sky.horizon);
    uniforms.uGround.value.copy(atmo.uFogFar.value);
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
