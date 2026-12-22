/**
 * CELESTIAL aerial perspective.
 * - Exponential height fog integrated analytically along the view ray (Inigo Quilez, "better fog").
 * - Fog colour shifts from near → far tint with distance and toward the sun-glow colour when looking sunward.
 * - Rim light: warm edge light that is strongest when the surface is back-lit (key part of the Visual DNA).
 */
export const ATMOSPHERE_UNIFORMS_GLSL = /* glsl */ `
uniform vec3 uSunDir;
uniform vec3 uSunColor;
uniform vec3 uFogNear;
uniform vec3 uFogFar;
uniform vec3 uFogSun;
uniform float uFogDensity;
uniform float uFogHeightFalloff;
uniform float uFogBaseHeight;
uniform float uFogFarDistance;
uniform float uFogStrength;
uniform vec3 uRimColor;
uniform float uRimStrength;
uniform float uTime;
uniform float uSunIntensity;
uniform vec3 uAmbientSky;
uniform vec3 uAmbientGround;
uniform float uAmbientIntensity;
uniform float uCloudShadow;
uniform float uCloudShadowScale;
uniform float uCloudShadowCoverage;
uniform vec2 uCloudShadowDrift;
uniform vec2 uCloudShadowOffset;
`;

export const ATMOSPHERE_FUNCS_GLSL = /* glsl */ `
vec3 celestialFogColor(vec3 viewDir, float dist) {
  float sunAmt = pow(max(dot(viewDir, uSunDir), 0.0), 20.0);
  float farMix = smoothstep(0.0, uFogFarDistance, dist);
  vec3 base = mix(uFogNear, uFogFar, farMix);
  return mix(base, uFogSun, sunAmt * (0.35 + 0.65 * farMix));
}
float celestialFogAmount(vec3 camPos, vec3 worldPos) {
  vec3 d = worldPos - camPos;
  float dist = length(d);
  vec3 rd = d / max(dist, 1e-4);
  float b = uFogHeightFalloff;
  float a = uFogDensity;
  float camH = camPos.y - uFogBaseHeight;
  float fogAmount;
  if (abs(rd.y) < 1e-3) {
    fogAmount = a * exp(-camH * b) * dist;
  } else {
    fogAmount = (a / b) * exp(-camH * b) * (1.0 - exp(-rd.y * dist * b)) / rd.y;
  }
  return clamp(1.0 - exp(-fogAmount), 0.0, 1.0) * uFogStrength;
}
vec3 applyCelestialAtmosphere(vec3 col, vec3 worldPos) {
  vec3 d = worldPos - cameraPosition;
  float dist = length(d);
  vec3 vd = d / max(dist, 1e-4);
  float f = celestialFogAmount(cameraPosition, worldPos);
  return mix(col, celestialFogColor(vd, dist), f);
}
/** Matches three.js physically-based light scaling (irradiance / PI) for custom shaders. */
vec3 celestialLight(vec3 albedo, vec3 N, float wrap, float shadow) {
  float ndl = dot(N, uSunDir);
  float w = clamp((ndl + wrap) / (1.0 + wrap), 0.0, 1.0);
  vec3 sun = uSunColor * uSunIntensity * w * shadow;
  vec3 amb = mix(uAmbientGround, uAmbientSky, N.y * 0.5 + 0.5) * uAmbientIntensity;
  return albedo * (sun + amb) * 0.31830988618;
}
/**
 * Soft drifting cloud shadows on the ground plane (painterly light patches across meadows).
 * Planar (top-down) noise pattern drifting with the wind. Returns a light multiplier in [1 - strength, 1].
 */
float celestialCloudShadow(vec3 worldPos) {
  if (uCloudShadow <= 0.0) return 1.0;
  vec2 p = worldPos.xz + uCloudShadowOffset + uCloudShadowDrift * uTime;
  p *= uCloudShadowScale;
  float n = snoise(vec3(p, 0.0)) * 0.65 + snoise(vec3(p * 2.3 + 11.0, 0.0)) * 0.25 + snoise(vec3(p * 5.1 + 3.0, 0.0)) * 0.1;
  float cover = smoothstep(uCloudShadowCoverage - 0.18, uCloudShadowCoverage + 0.18, n);
  return 1.0 - cover * uCloudShadow;
}
vec3 celestialRim(vec3 worldNormal, vec3 worldPos) {
  vec3 V = normalize(cameraPosition - worldPos);
  float ndv = clamp(dot(worldNormal, V), 0.0, 1.0);
  float rim = pow(1.0 - ndv, 3.0);
  float backlit = pow(clamp(dot(-V, uSunDir) * 0.5 + 0.5, 0.0, 1.0), 2.5);
  float facing = clamp(dot(worldNormal, uSunDir) * 0.5 + 0.6, 0.0, 1.0);
  return uRimColor * rim * (0.15 + 0.85 * backlit) * facing * uRimStrength;
}
`;
