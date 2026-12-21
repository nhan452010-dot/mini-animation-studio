/**
 * Scalar helpers shared by the animation and camera libraries.
 * Every function is pure and allocation-free.
 */

export const TAU = Math.PI * 2;
export const DEG2RAD = Math.PI / 180;
export const RAD2DEG = 180 / Math.PI;
export const EPSILON = 1e-9;

export const clamp = (x: number, min = 0, max = 1): number =>
  x < min ? min : x > max ? max : x;

export const clamp01 = (x: number): number => (x < 0 ? 0 : x > 1 ? 1 : x);

export const lerp = (a: number, b: number, t: number): number => a + (b - a) * t;

/** Inverse of lerp. Returns 0 when a === b. */
export const invLerp = (a: number, b: number, x: number): number =>
  a === b ? 0 : (x - a) / (b - a);

/** Maps x from [inMin, inMax] to [outMin, outMax]. Optionally clamps the result. */
export const remap = (
  x: number,
  inMin: number,
  inMax: number,
  outMin: number,
  outMax: number,
  clampResult = false,
): number => {
  let t = invLerp(inMin, inMax, x);
  if (clampResult) t = clamp01(t);
  return lerp(outMin, outMax, t);
};

export const smoothstep = (edge0: number, edge1: number, x: number): number => {
  const t = clamp01(invLerp(edge0, edge1, x));
  return t * t * (3 - 2 * t);
};

export const smootherstep = (edge0: number, edge1: number, x: number): number => {
  const t = clamp01(invLerp(edge0, edge1, x));
  return t * t * t * (t * (t * 6 - 15) + 10);
};

/** Euclidean modulo: result always has the sign of m. */
export const mod = (x: number, m: number): number => ((x % m) + m) % m;

export const fract = (x: number): number => x - Math.floor(x);

export const degToRad = (deg: number): number => deg * DEG2RAD;
export const radToDeg = (rad: number): number => rad * RAD2DEG;

/** Shortest signed difference between two angles in radians, in (-PI, PI]. */
export const angleDelta = (from: number, to: number): number => {
  const d = mod(to - from + Math.PI, TAU) - Math.PI;
  return d === -Math.PI ? Math.PI : d;
};

/** Interpolates angles (radians) along the shortest arc. */
export const lerpAngle = (a: number, b: number, t: number): number => a + angleDelta(a, b) * t;

export const approxEqual = (a: number, b: number, eps = 1e-6): boolean => Math.abs(a - b) <= eps;
