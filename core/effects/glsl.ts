/**
 * Style-independent GLSL building blocks. Every function is a pure function of its arguments:
 * nothing here reads a clock, so a frame looks the same whenever it is drawn.
 *
 * The chunks have no include guards on purpose: `postprocessing` renames the functions of each effect
 * before it merges several effects into one shader, and a guard would drop the second copy.
 */

/** Hashes without sine, so that they give the same values on every GPU (Dave Hoskins, MIT). */
export const HASH_GLSL = /* glsl */ `
float fxHash12(vec2 p) {
  vec3 p3 = fract(vec3(p.xyx) * 0.1031);
  p3 += dot(p3, p3.yzx + 33.33);
  return fract((p3.x + p3.y) * p3.z);
}
float fxHash13(vec3 p) {
  vec3 p3 = fract(p * 0.1031);
  p3 += dot(p3, p3.zyx + 31.32);
  return fract((p3.x + p3.y) * p3.z);
}
`;

/** Interleaved gradient noise (Jorge Jimenez): spreads ray-march banding evenly over neighbouring pixels. */
export const DITHER_GLSL = /* glsl */ `
float fxDither(vec2 pixel) {
  return fract(52.9829189 * fract(dot(pixel, vec2(0.06711056, 0.00583715))));
}
`;

/** Value noise in [0, 1] and a four-octave sum. Needs HASH_GLSL. Cheap: 8 hashes per octave. */
export const NOISE_GLSL = /* glsl */ `
float fxNoise(vec3 p) {
  vec3 i = floor(p);
  vec3 f = fract(p);
  f = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
  return mix(
    mix(mix(fxHash13(i), fxHash13(i + vec3(1.0, 0.0, 0.0)), f.x),
        mix(fxHash13(i + vec3(0.0, 1.0, 0.0)), fxHash13(i + vec3(1.0, 1.0, 0.0)), f.x), f.y),
    mix(mix(fxHash13(i + vec3(0.0, 0.0, 1.0)), fxHash13(i + vec3(1.0, 0.0, 1.0)), f.x),
        mix(fxHash13(i + vec3(0.0, 1.0, 1.0)), fxHash13(i + vec3(1.0, 1.0, 1.0)), f.x), f.y),
    f.z);
}
float fxFbm(vec3 p) {
  float sum = 0.0;
  float amplitude = 0.5;
  for (int i = 0; i < 4; i++) {
    sum += amplitude * fxNoise(p);
    p = p * 2.03 + vec3(17.1, 9.2, 3.7);
    amplitude *= 0.5;
  }
  return sum / 0.9375;
}
`;

/**
 * World position and view ray of a pixel, for full-screen effects. The uniforms are filled in by
 * `CameraEffect` (post.ts).
 */
export const CAMERA_GLSL = /* glsl */ `
uniform mat4 fxClipToWorld;
uniform vec3 fxCameraPosition;
uniform vec2 fxNearFar;
// Distance from the camera plane, for a perspective camera.
float fxDistance(float depth) {
  return fxNearFar.x * fxNearFar.y / (fxNearFar.y - (fxNearFar.y - fxNearFar.x) * depth);
}
vec3 fxWorldPosition(vec2 screen, float depth) {
  vec4 world = fxClipToWorld * vec4(vec3(screen, depth) * 2.0 - 1.0, 1.0);
  return world.xyz / world.w;
}
vec3 fxViewRay(vec2 screen) {
  return normalize(fxWorldPosition(screen, 0.5) - fxCameraPosition);
}
`;
