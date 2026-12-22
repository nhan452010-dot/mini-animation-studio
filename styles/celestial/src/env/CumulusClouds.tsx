import React, { useMemo } from "react";
import * as THREE from "three";
import { useCelestial } from "../world";
import { CELESTIAL_FRAGMENT_HEADER } from "../lib/atmosphere";
import { getCloudDetailVolume } from "../lib/noiseVolume";
import { bakeCumulus, BILLOW_RELIEF, CumulusSpec } from "../lib/cumulusVolume";

/**
 * Sculpted volumetric cumulus (Cloud approach C): each cloud is a baked billow volume (see cumulusVolume.ts)
 * raymarched by sphere tracing, with cauliflower relief added from the shared Worley volume. Soft edges and
 * internal shadowing are real, and the silhouette is placed by hand, so it suits hero clouds that frame a
 * shot or that the camera flies into. For a cloud sea use VolumetricClouds; for distant fields, CloudField.
 *
 * Limitation: like VolumetricClouds, opaque objects inside a cloud's bounds are not depth-composited.
 */
export type CumulusCloudsProps = {
  clouds: CumulusSpec[];
  /** Ambient colour on surfaces facing down and in crevices. */
  shadowColor?: string;
  /** Ambient colour on surfaces facing the sky. */
  ambientTop?: string;
  ambient?: number;
  /** Strength of direct sunlight on the cloud. */
  sun?: number;
  /** 0 = even scattering, 1 = full forward-scattered silver lining. */
  silver?: number;
  /** Depth of the billow relief, 0–1. */
  relief?: number;
  /** Extinction: optical depth across one cloud radius. Low values give a hazier, more transparent edge. */
  thickness?: number;
  /** World-space y range over which the cloud fades in (bases dissolving into a cloud sea). */
  baseFade?: [number, number];
  /** Drift velocity (m/s). */
  drift?: [number, number, number];
  steps?: number;
  brightness?: number;
  fog?: number;
  seed?: number;
  renderOrder?: number;
};

const vert = /* glsl */ `
varying vec3 vWorld;
void main() {
  vec4 wp = modelMatrix * vec4(position, 1.0);
  vWorld = wp.xyz;
  gl_Position = projectionMatrix * viewMatrix * wp;
}
`;

const frag = /* glsl */ `
precision highp sampler3D;
${CELESTIAL_FRAGMENT_HEADER}
uniform sampler3D uVolume; uniform sampler3D uDetail;
uniform vec3 uBoxMin; uniform vec3 uBoxMax; uniform vec3 uOrigin; uniform float uRadius;
uniform vec3 uShadowCol; uniform vec3 uAmbTop; uniform float uAmbient; uniform float uSun; uniform float uSilver;
uniform float uRelief; uniform float uThickness; uniform vec2 uBaseFade; uniform int uSteps;
uniform float uBrightness; uniform float uFogMix; uniform float uSeed;
varying vec3 vWorld;

float hg(float c, float g) {
  float g2 = g * g;
  return (1.0 - g2) / pow(max(1.0 + g2 - 2.0 * g * c, 1e-4), 1.5);
}
// turns the relief lookup off the volume's axes, so its texel grid never lines up with the frame
const mat3 RELIEF_ROT = mat3(0.36, 0.48, -0.8, -0.8, 0.6, 0.0, 0.48, 0.64, 0.6);
// x: signed distance in radii (negative inside), y: optical depth toward the sun, z: relief (0 crevice, 1 crest)
vec3 cloudField(vec3 p) {
  vec2 v = texture(uVolume, (p - uBoxMin) / (uBoxMax - uBoxMin)).rg;
  vec3 q = (p - uOrigin) / uRadius + uSeed;
  q.y -= uTime * 0.006; // billows boil slowly upward
  q = RELIEF_ROT * q;
  float big = texture(uDetail, q * 0.42).r;
  float small = texture(uDetail, q * 1.25 + 0.31).r;
  float relief = big * 0.62 + small * 0.38;
  return vec3(v.x - (relief - 0.54) * 2.9 * uRelief * ${BILLOW_RELIEF.toFixed(2)}, v.y, relief);
}
void main() {
  vec3 ro = cameraPosition;
  vec3 rd = normalize(vWorld - ro);
  vec3 inv = 1.0 / rd;
  vec3 a = (uBoxMin - ro) * inv;
  vec3 b = (uBoxMax - ro) * inv;
  vec3 lo = min(a, b);
  vec3 hi = max(a, b);
  float t0 = max(max(max(lo.x, lo.y), lo.z), 0.0);
  float t1 = min(min(hi.x, hi.y), hi.z);
  if (t1 <= t0) discard;

  float cosT = dot(rd, uSunDir);
  float phase = mix(1.0, mix(hg(cosT, 0.6), hg(cosT, -0.2), 0.35), uSilver);
  vec3 sunL = uSunColor * uSunIntensity * 0.31830988 * uSun;
  float jitter = hash12(gl_FragCoord.xy);
  float fine = 0.035 * uRadius;
  float h = 0.09 * uRadius;
  float t = t0 + fine * jitter;
  float T = 1.0;
  vec3 acc = vec3(0.0);
  float tw = 0.0;
  float wsum = 0.0;
  for (int i = 0; i < 160; i++) {
    if (i >= uSteps || t > t1 || T < 0.02) break;
    vec3 p = ro + rd * t;
    vec3 f = cloudField(p);
    if (f.x > 0.0) {
      t += max(f.x * uRadius * 0.7, fine * 0.6);
      continue;
    }
    float d = smoothstep(0.0, 0.055, -f.x) * uThickness / uRadius;
    // the distance field's slope along a direction is the cosine to the surface normal
    float facing = clamp((cloudField(p + uSunDir * h).x - f.x) * uRadius / h, -1.0, 1.0);
    float up = clamp((cloudField(p + vec3(0.0, h, 0.0)).x - f.x) * uRadius / h, -1.0, 1.0);
    float od = f.y * uThickness;
    float beer = exp(-od * 0.55);
    float scatter = exp(-od * 0.12);
    float crevice = mix(0.62, 1.0, smoothstep(0.3, 0.75, f.z));
    float wrap = clamp(facing * 0.6 + 0.45, 0.0, 1.0);
    vec3 light = sunL * (beer * phase * wrap + scatter * (0.12 + 0.16 * wrap));
    vec3 amb = mix(uShadowCol, uAmbTop, smoothstep(-0.7, 0.9, up)) * uAmbient * uAmbientIntensity * 0.31830988;
    vec3 S = light * mix(1.0, crevice, 0.5) + amb * crevice;
    float Tr = exp(-d * fine);
    float w = T * (1.0 - Tr);
    acc += S * w;
    tw += t * w;
    wsum += w;
    T *= Tr;
    t += fine;
  }
  if (wsum < 1e-3) discard;
  float alpha = 1.0 - T;
  // the march stops at 2 % transmittance: treat what is left as opaque so no background speckles through
  alpha = smoothstep(0.0, 0.97, alpha) * step(1e-3, alpha);
  float tAvg = tw / wsum;
  if (uBaseFade.y > uBaseFade.x) {
    vec3 p = ro + rd * tAvg;
    float ragged = (texture(uDetail, (p - uOrigin) / uRadius * 0.9).r - 0.5) * (uBaseFade.y - uBaseFade.x);
    alpha *= smoothstep(uBaseFade.x, uBaseFade.y, p.y + ragged * 0.7);
  }
  vec3 col = acc / max(1.0 - T, 1e-3) * alpha * uBrightness;
  float fogAmt = celestialFogAmount(ro, ro + rd * tAvg) * uFogMix;
  col = mix(col, celestialFogColor(rd, tAvg) * alpha, fogAmt);
  gl_FragColor = vec4(col, alpha);
}
`;

const UNIT_BOX = new THREE.BoxGeometry(1, 1, 1);

export const CumulusClouds: React.FC<CumulusCloudsProps> = ({
  clouds,
  shadowColor = "#7f7fb0",
  ambientTop = "#dfe6f5",
  ambient = 1,
  sun = 1,
  silver = 0.8,
  relief = 1,
  thickness = 16,
  baseFade,
  drift = [0, 0, 0],
  steps = 90,
  brightness = 1,
  fog = 1,
  seed = 3,
  renderOrder = 2,
}) => {
  const { atmo, time, sunDir } = useCelestial();
  const detail = useMemo(() => getCloudDetailVolume(32, seed), [seed]);
  const items = useMemo(
    () =>
      clouds.map((spec) => {
        const volume = bakeCumulus(spec, sunDir);
        const material = new THREE.ShaderMaterial({
          uniforms: {
            ...atmo,
            uVolume: { value: volume.texture },
            uDetail: { value: detail },
            uBoxMin: { value: new THREE.Vector3() },
            uBoxMax: { value: new THREE.Vector3() },
            uOrigin: { value: new THREE.Vector3() },
            uRadius: { value: spec.radius },
            uSeed: { value: (spec.seed * 0.173) % 1 },
            uShadowCol: { value: new THREE.Color() },
            uAmbTop: { value: new THREE.Color() },
            uAmbient: { value: 1 },
            uSun: { value: 1 },
            uSilver: { value: 1 },
            uRelief: { value: 1 },
            uThickness: { value: 1 },
            uBaseFade: { value: new THREE.Vector2() },
            uSteps: { value: 64 },
            uBrightness: { value: 1 },
            uFogMix: { value: 1 },
          },
          vertexShader: vert,
          fragmentShader: frag,
          side: THREE.BackSide,
          transparent: true,
          depthWrite: false,
          blending: THREE.CustomBlending,
          blendSrc: THREE.OneFactor,
          blendDst: THREE.OneMinusSrcAlphaFactor,
          blendSrcAlpha: THREE.OneFactor,
          blendDstAlpha: THREE.OneMinusSrcAlphaFactor,
        });
        return { spec, volume, material };
      }),
    [clouds, atmo, detail, sunDir],
  );

  return (
    <>
      {items.map(({ spec, volume, material }, i) => {
        const o = spec.base.map((v, k) => v + drift[k] * time);
        const lo = volume.min.map((v, k) => v + o[k]);
        const hi = volume.max.map((v, k) => v + o[k]);
        const u = material.uniforms;
        u.uOrigin.value.set(o[0], o[1], o[2]);
        u.uBoxMin.value.set(lo[0], lo[1], lo[2]);
        u.uBoxMax.value.set(hi[0], hi[1], hi[2]);
        u.uShadowCol.value.set(shadowColor);
        u.uAmbTop.value.set(ambientTop);
        u.uAmbient.value = ambient;
        u.uSun.value = sun;
        u.uSilver.value = silver;
        u.uRelief.value = relief;
        u.uThickness.value = thickness;
        u.uBaseFade.value.set(baseFade?.[0] ?? 0, baseFade?.[1] ?? 0);
        u.uSteps.value = steps;
        u.uBrightness.value = brightness;
        u.uFogMix.value = fog;
        return (
          <mesh
            key={i}
            geometry={UNIT_BOX}
            material={material}
            position={[(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2]}
            scale={[hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]]}
            frustumCulled={false}
            renderOrder={renderOrder}
          />
        );
      })}
    </>
  );
};
