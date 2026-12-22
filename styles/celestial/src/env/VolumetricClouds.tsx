import React, { useMemo } from "react";
import * as THREE from "three";
import { useCelestial } from "../world";
import { CELESTIAL_FRAGMENT_HEADER } from "../lib/atmosphere";
import { getCloudDetailVolume, getCloudShapeVolume } from "../lib/noiseVolume";

/**
 * Raymarched cloud layer (Cloud approach B).
 * A slab [bottom, top] over a square XZ area, rendered as a back-faced box so it works with the camera
 * outside or inside the layer. Density = Perlin-Worley shape × height profile, remapped by coverage and
 * eroded by Worley detail. Lighting = Beer–Lambert sun march + dual-lobe Henyey–Greenstein phase
 * (silver lining) + cheap multiple-scattering term + height-graded ambient. Aerial perspective uses the
 * shared CELESTIAL fog at the transmittance-weighted mean depth.
 *
 * Limitation: no scene-depth test inside the slab – opaque objects must sit above/below the layer
 * (or outside the box) to be composited correctly. Documented in the Prototype B report.
 */
export type VolumetricCloudsProps = {
  bottom: number;
  top: number;
  center?: [number, number];
  /** Half-size of the slab on X/Z (metres). */
  extent?: number;
  coverage?: number;
  /** Extinction per metre at density 1. */
  density?: number;
  shapeScale?: number;
  shapeScaleY?: number;
  detailScale?: number;
  detailStrength?: number;
  wind?: [number, number];
  steps?: number;
  lightSteps?: number;
  lightStep?: number;
  minStep?: number;
  stepGrowth?: number;
  maxDistance?: number;
  /** Colour of self-shadowed cloud (bottom). */
  shadowColor?: string;
  /** Ambient (sky-lit) colour of cloud tops. */
  ambientTop?: string;
  ambient?: number;
  /** 0 = isotropic, 1 = full forward-scattering silver lining. */
  silver?: number;
  powder?: number;
  /** Cheap multiple-scattering term (lifts self-shadowed cores). */
  multiScatter?: number;
  brightness?: number;
  fog?: number;
  edgeFade?: number;
  seed?: number;
  renderOrder?: number;
  /** "sea": flat base, billowy tops (default). "towers": density holds with height → towering cumulus. */
  profile?: "sea" | "towers";
  /** Keeps a clear flight corridor along z: no density within halfWidth of x. */
  corridor?: { x: number; halfWidth: number };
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
uniform sampler3D uShape;
uniform sampler3D uDetail;
uniform vec3 uBoxMin; uniform vec3 uBoxMax;
uniform float uCoverage; uniform float uDensity; uniform float uShapeScale; uniform float uShapeScaleY;
uniform float uDetailScale; uniform float uDetailStrength; uniform vec2 uWind;
uniform int uSteps; uniform int uLightSteps; uniform float uLightStep; uniform float uMinStep; uniform float uStepGrowth; uniform float uMaxDist;
uniform vec3 uShadowCol; uniform vec3 uAmbTop; uniform float uAmbient; uniform float uSilver; uniform float uPowder;
uniform float uBrightness; uniform float uFogMix; uniform float uEdgeFade; uniform float uMs;
uniform float uProfile; uniform vec3 uCorridor;
varying vec3 vWorld;

vec2 boxHit(vec3 ro, vec3 rd) {
  vec3 inv = 1.0 / rd;
  vec3 t0 = (uBoxMin - ro) * inv;
  vec3 t1 = (uBoxMax - ro) * inv;
  vec3 tmin = min(t0, t1);
  vec3 tmax = max(t0, t1);
  return vec2(max(max(tmin.x, tmin.y), tmin.z), min(min(tmax.x, tmax.y), tmax.z));
}
float hg(float c, float g) {
  float g2 = g * g;
  return (1.0 - g2) / (12.566371 * pow(max(1.0 + g2 - 2.0 * g * c, 1e-4), 1.5));
}
float heightShape(float h) {
  // sea: flat-ish base, rounded billowy tops · towers: density holds high, rounded crown
  float sea = smoothstep(0.0, 0.1, h) * (1.0 - smoothstep(0.12, 1.0, h));
  float towers = smoothstep(0.0, 0.05, h) * (1.0 - smoothstep(0.55, 1.0, h));
  return mix(sea, towers, uProfile);
}
float cloudDensity(vec3 p, bool detail) {
  vec3 q = p;
  q.xz += uWind * uTime;
  float h = clamp((p.y - uBoxMin.y) / (uBoxMax.y - uBoxMin.y), 0.0, 1.0);
  float base = texture(uShape, vec3(q.x / uShapeScale, q.y / uShapeScaleY, q.z / uShapeScale)).r;
  float macro = texture(uShape, vec3(q.x / (uShapeScale * 5.3) + 0.37, 0.21, q.z / (uShapeScale * 5.3) + 0.11)).r;
  float cov = clamp(uCoverage + (macro - 0.5) * 0.7, 0.02, 1.0);
  float d = base * heightShape(h);
  d = (d - (1.0 - cov)) / cov;
  vec2 e = min(p.xz - uBoxMin.xz, uBoxMax.xz - p.xz);
  d *= smoothstep(0.0, uEdgeFade, min(e.x, e.y));
  if (uCorridor.z > 0.5) d *= smoothstep(uCorridor.y * 0.55, uCorridor.y, abs(p.x - uCorridor.x));
  if (d <= 0.0) return 0.0;
  if (detail) {
    float det = texture(uDetail, q / uDetailScale).r;
    float er = mix(det, 1.0 - det, smoothstep(0.1, 0.7, h)) * uDetailStrength;
    d = (d - er) / max(1.0 - er, 1e-3);
  }
  return clamp(d, 0.0, 1.0);
}
float lightOpticalDepth(vec3 p) {
  float od = 0.0;
  float stepL = uLightStep;
  vec3 pos = p;
  for (int i = 0; i < 8; i++) {
    if (i >= uLightSteps) break;
    pos += uSunDir * stepL;
    if (pos.y > uBoxMax.y) break;
    od += cloudDensity(pos, false) * stepL;
    stepL *= 1.9;
  }
  return od * uDensity;
}
void main() {
  vec3 ro = cameraPosition;
  vec3 rd = normalize(vWorld - ro);
  vec2 hit = boxHit(ro, rd);
  float t0 = max(hit.x, 0.0);
  float t1 = min(hit.y, uMaxDist);
  if (t1 <= t0) discard;
  float cosT = dot(rd, uSunDir);
  float phase = mix(hg(cosT, 0.62), hg(cosT, -0.18), 0.3) * 12.566371;
  phase = mix(1.0, phase, uSilver);
  vec3 sunL = uSunColor * uSunIntensity * 0.31830988;
  float T = 1.0;
  vec3 acc = vec3(0.0);
  float tw = 0.0;
  float wsum = 0.0;
  float t = t0 + max(uMinStep, t0 * uStepGrowth) * hash12(gl_FragCoord.xy);
  for (int i = 0; i < 160; i++) {
    if (i >= uSteps || t > t1 || T < 0.015) break;
    vec3 p = ro + rd * t;
    float dt = max(uMinStep, t * uStepGrowth);
    float dc = cloudDensity(p, false);
    if (dc > 0.0) {
      float d = cloudDensity(p, true) * uDensity;
      if (d > 0.0) {
        float od = lightOpticalDepth(p);
        float beer = exp(-od);
        float ms = exp(-od * 0.22) * uMs;
        float powder = mix(1.0, 1.0 - exp(-od * 2.0 - d * 6.0), uPowder * (0.5 - 0.5 * cosT));
        float h = clamp((p.y - uBoxMin.y) / (uBoxMax.y - uBoxMin.y), 0.0, 1.0);
        vec3 amb = mix(uShadowCol, uAmbTop, smoothstep(0.0, 0.9, h)) * uAmbient * uAmbientIntensity * 0.31830988;
        vec3 S = sunL * (beer * phase + ms) * powder + amb;
        float Tr = exp(-d * dt);
        float w = T * (1.0 - Tr);
        acc += S * w;
        tw += t * w;
        wsum += w;
        T *= Tr;
      }
      t += dt;
    } else {
      t += dt * 1.7;
    }
  }
  if (wsum < 1e-4) discard;
  float alpha = 1.0 - T;
  float tAvg = tw / wsum;
  vec3 col = acc * uBrightness;
  float f = celestialFogAmount(ro, ro + rd * tAvg) * uFogMix;
  col = mix(col, celestialFogColor(rd, tAvg) * alpha, f);
  gl_FragColor = vec4(col, alpha);
}
`;

export const VolumetricClouds: React.FC<VolumetricCloudsProps> = ({
  bottom,
  top,
  center = [0, 0],
  extent = 3000,
  coverage = 0.55,
  density = 0.06,
  shapeScale = 900,
  shapeScaleY = 260,
  detailScale = 140,
  detailStrength = 0.35,
  wind = [4, 1.5],
  steps = 96,
  lightSteps = 5,
  lightStep = 10,
  minStep = 3,
  stepGrowth = 0.03,
  maxDistance = 9000,
  shadowColor = "#7f86b4",
  ambientTop = "#dce6f5",
  ambient = 1,
  silver = 0.8,
  powder = 0.6,
  multiScatter = 0.22,
  brightness = 1,
  fog = 1,
  edgeFade = 600,
  seed = 1,
  renderOrder = 1,
  profile = "sea",
  corridor,
}) => {
  const { atmo } = useCelestial();
  const shape = useMemo(() => getCloudShapeVolume(64, seed), [seed]);
  const detail = useMemo(() => getCloudDetailVolume(32, seed + 1), [seed]);
  const material = useMemo(() => {
    const m = new THREE.ShaderMaterial({
      uniforms: {
        ...atmo,
        uShape: { value: shape },
        uDetail: { value: detail },
        uBoxMin: { value: new THREE.Vector3() },
        uBoxMax: { value: new THREE.Vector3() },
        uCoverage: { value: 0 },
        uDensity: { value: 0 },
        uShapeScale: { value: 0 },
        uShapeScaleY: { value: 0 },
        uDetailScale: { value: 0 },
        uDetailStrength: { value: 0 },
        uWind: { value: new THREE.Vector2() },
        uSteps: { value: 0 },
        uLightSteps: { value: 0 },
        uLightStep: { value: 0 },
        uMinStep: { value: 0 },
        uStepGrowth: { value: 0 },
        uMaxDist: { value: 0 },
        uShadowCol: { value: new THREE.Color() },
        uAmbTop: { value: new THREE.Color() },
        uAmbient: { value: 0 },
        uSilver: { value: 0 },
        uPowder: { value: 0 },
        uBrightness: { value: 0 },
        uFogMix: { value: 0 },
        uEdgeFade: { value: 0 },
        uMs: { value: 0 },
        uProfile: { value: 0 },
        uCorridor: { value: new THREE.Vector3() },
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
    return m;
  }, [atmo, shape, detail]);

  // Keep uniforms in sync with props (cheap, every render; deterministic).
  const u = material.uniforms;
  u.uBoxMin.value.set(center[0] - extent, bottom, center[1] - extent);
  u.uBoxMax.value.set(center[0] + extent, top, center[1] + extent);
  u.uCoverage.value = coverage;
  u.uDensity.value = density;
  u.uShapeScale.value = shapeScale;
  u.uShapeScaleY.value = shapeScaleY;
  u.uDetailScale.value = detailScale;
  u.uDetailStrength.value = detailStrength;
  u.uWind.value.set(wind[0], wind[1]);
  u.uSteps.value = steps;
  u.uLightSteps.value = lightSteps;
  u.uLightStep.value = lightStep;
  u.uMinStep.value = minStep;
  u.uStepGrowth.value = stepGrowth;
  u.uMaxDist.value = maxDistance;
  u.uShadowCol.value.set(shadowColor);
  u.uAmbTop.value.set(ambientTop);
  u.uAmbient.value = ambient;
  u.uSilver.value = silver;
  u.uPowder.value = powder;
  u.uBrightness.value = brightness;
  u.uFogMix.value = fog;
  u.uEdgeFade.value = edgeFade;
  u.uMs.value = multiScatter;
  u.uProfile.value = profile === "towers" ? 1 : 0;
  u.uCorridor.value.set(corridor?.x ?? 0, corridor?.halfWidth ?? 0, corridor ? 1 : 0);

  const geometry = useMemo(() => new THREE.BoxGeometry(1, 1, 1), []);
  return (
    <mesh
      geometry={geometry}
      material={material}
      position={[center[0], (bottom + top) / 2, center[1]]}
      scale={[extent * 2, top - bottom, extent * 2]}
      frustumCulled={false}
      renderOrder={renderOrder}
    />
  );
};
