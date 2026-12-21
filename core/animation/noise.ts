/**
 * Seeded procedural noise: simplex 2D/3D (after Stefan Gustavson's public-domain
 * reference), fractal Brownian motion, ridged noise, curl noise and loopable noise.
 * Output range of the base noise is approximately [-1, 1].
 */
import { createRandom, type Seed } from './random';
import { TAU } from './math/scalar';
import type { Vec2, Vec3 } from './math/vec';

const GRAD3: readonly (readonly [number, number, number])[] = [
  [1, 1, 0], [-1, 1, 0], [1, -1, 0], [-1, -1, 0],
  [1, 0, 1], [-1, 0, 1], [1, 0, -1], [-1, 0, -1],
  [0, 1, 1], [0, -1, 1], [0, 1, -1], [0, -1, -1],
];

const F2 = 0.5 * (Math.sqrt(3) - 1);
const G2 = (3 - Math.sqrt(3)) / 6;
const F3 = 1 / 3;
const G3 = 1 / 6;

export interface Noise {
  readonly seed: Seed;
  noise2(x: number, y: number): number;
  noise3(x: number, y: number, z: number): number;
}

const cache = new Map<string, Noise>();

/** Creates (or reuses) a seeded simplex noise generator. */
export const createNoise = (seed: Seed = 0): Noise => {
  const key = `${typeof seed}:${seed}`;
  const hit = cache.get(key);
  if (hit) return hit;

  const rng = createRandom(seed);
  const p = new Uint8Array(256);
  for (let i = 0; i < 256; i++) p[i] = i;
  for (let i = 255; i > 0; i--) {
    const j = Math.floor(rng.next() * (i + 1));
    const t = p[i]; p[i] = p[j]; p[j] = t;
  }
  const perm = new Uint8Array(512);
  const permMod12 = new Uint8Array(512);
  for (let i = 0; i < 512; i++) {
    perm[i] = p[i & 255];
    permMod12[i] = perm[i] % 12;
  }

  const noise2 = (xin: number, yin: number): number => {
    const s = (xin + yin) * F2;
    const i = Math.floor(xin + s);
    const j = Math.floor(yin + s);
    const t = (i + j) * G2;
    const x0 = xin - (i - t);
    const y0 = yin - (j - t);
    const i1 = x0 > y0 ? 1 : 0;
    const j1 = x0 > y0 ? 0 : 1;
    const x1 = x0 - i1 + G2, y1 = y0 - j1 + G2;
    const x2 = x0 - 1 + 2 * G2, y2 = y0 - 1 + 2 * G2;
    const ii = i & 255, jj = j & 255;
    let n = 0;
    let t0 = 0.5 - x0 * x0 - y0 * y0;
    if (t0 > 0) {
      const g = GRAD3[permMod12[ii + perm[jj]]];
      t0 *= t0;
      n += t0 * t0 * (g[0] * x0 + g[1] * y0);
    }
    let t1 = 0.5 - x1 * x1 - y1 * y1;
    if (t1 > 0) {
      const g = GRAD3[permMod12[ii + i1 + perm[jj + j1]]];
      t1 *= t1;
      n += t1 * t1 * (g[0] * x1 + g[1] * y1);
    }
    let t2 = 0.5 - x2 * x2 - y2 * y2;
    if (t2 > 0) {
      const g = GRAD3[permMod12[ii + 1 + perm[jj + 1]]];
      t2 *= t2;
      n += t2 * t2 * (g[0] * x2 + g[1] * y2);
    }
    return 70 * n;
  };

  const noise3 = (xin: number, yin: number, zin: number): number => {
    const s = (xin + yin + zin) * F3;
    const i = Math.floor(xin + s), j = Math.floor(yin + s), k = Math.floor(zin + s);
    const t = (i + j + k) * G3;
    const x0 = xin - (i - t), y0 = yin - (j - t), z0 = zin - (k - t);
    let i1: number, j1: number, k1: number, i2: number, j2: number, k2: number;
    if (x0 >= y0) {
      if (y0 >= z0) { i1 = 1; j1 = 0; k1 = 0; i2 = 1; j2 = 1; k2 = 0; }
      else if (x0 >= z0) { i1 = 1; j1 = 0; k1 = 0; i2 = 1; j2 = 0; k2 = 1; }
      else { i1 = 0; j1 = 0; k1 = 1; i2 = 1; j2 = 0; k2 = 1; }
    } else {
      if (y0 < z0) { i1 = 0; j1 = 0; k1 = 1; i2 = 0; j2 = 1; k2 = 1; }
      else if (x0 < z0) { i1 = 0; j1 = 1; k1 = 0; i2 = 0; j2 = 1; k2 = 1; }
      else { i1 = 0; j1 = 1; k1 = 0; i2 = 1; j2 = 1; k2 = 0; }
    }
    const x1 = x0 - i1 + G3, y1 = y0 - j1 + G3, z1 = z0 - k1 + G3;
    const x2 = x0 - i2 + 2 * G3, y2 = y0 - j2 + 2 * G3, z2 = z0 - k2 + 2 * G3;
    const x3 = x0 - 1 + 3 * G3, y3 = y0 - 1 + 3 * G3, z3 = z0 - 1 + 3 * G3;
    const ii = i & 255, jj = j & 255, kk = k & 255;
    const corner = (gi: number, x: number, y: number, z: number): number => {
      let tt = 0.6 - x * x - y * y - z * z;
      if (tt < 0) return 0;
      const g = GRAD3[gi];
      tt *= tt;
      return tt * tt * (g[0] * x + g[1] * y + g[2] * z);
    };
    const n =
      corner(permMod12[ii + perm[jj + perm[kk]]], x0, y0, z0) +
      corner(permMod12[ii + i1 + perm[jj + j1 + perm[kk + k1]]], x1, y1, z1) +
      corner(permMod12[ii + i2 + perm[jj + j2 + perm[kk + k2]]], x2, y2, z2) +
      corner(permMod12[ii + 1 + perm[jj + 1 + perm[kk + 1]]], x3, y3, z3);
    return 32 * n;
  };

  const n: Noise = { seed, noise2, noise3 };
  if (cache.size > 64) cache.clear();
  cache.set(key, n);
  return n;
};

export interface FbmOptions {
  octaves?: number;
  /** Frequency multiplier per octave (default 2). */
  lacunarity?: number;
  /** Amplitude multiplier per octave (default 0.5). */
  gain?: number;
}

/** Fractal Brownian motion over 3D simplex noise, normalized to about [-1, 1]. */
export const fbm3 = (
  noise: Noise,
  x: number,
  y: number,
  z: number,
  { octaves = 4, lacunarity = 2, gain = 0.5 }: FbmOptions = {},
): number => {
  let sum = 0, amp = 1, freq = 1, norm = 0;
  for (let o = 0; o < octaves; o++) {
    sum += amp * noise.noise3(x * freq + o * 17.31, y * freq - o * 9.73, z * freq + o * 5.17);
    norm += amp;
    amp *= gain;
    freq *= lacunarity;
  }
  return sum / norm;
};

export const fbm2 = (noise: Noise, x: number, y: number, opts: FbmOptions = {}): number => {
  const { octaves = 4, lacunarity = 2, gain = 0.5 } = opts;
  let sum = 0, amp = 1, freq = 1, norm = 0;
  for (let o = 0; o < octaves; o++) {
    sum += amp * noise.noise2(x * freq + o * 17.31, y * freq - o * 9.73);
    norm += amp;
    amp *= gain;
    freq *= lacunarity;
  }
  return sum / norm;
};

/** Ridged multifractal-style noise in [0, 1] (sharp creases, good for ridges and lightning-like shapes). */
export const ridged3 = (noise: Noise, x: number, y: number, z: number, opts: FbmOptions = {}): number => {
  const { octaves = 4, lacunarity = 2, gain = 0.5 } = opts;
  let sum = 0, amp = 1, freq = 1, norm = 0;
  for (let o = 0; o < octaves; o++) {
    const v = 1 - Math.abs(noise.noise3(x * freq + o * 3.1, y * freq + o * 7.7, z * freq));
    sum += amp * v * v;
    norm += amp;
    amp *= gain;
    freq *= lacunarity;
  }
  return sum / norm;
};

/**
 * Divergence-free 2D curl noise (the rotated gradient of a noise potential).
 * `z` lets the field evolve over time. Particles advected by it swirl without clumping.
 */
export const curl2 = (noise: Noise, x: number, y: number, z = 0, eps = 1e-3): Vec2 => {
  const dx = (noise.noise3(x + eps, y, z) - noise.noise3(x - eps, y, z)) / (2 * eps);
  const dy = (noise.noise3(x, y + eps, z) - noise.noise3(x, y - eps, z)) / (2 * eps);
  return [dy, -dx];
};

/** Divergence-free 3D curl noise from three decorrelated potentials (Bridson et al. 2007). */
export const curl3 = (noise: Noise, x: number, y: number, z: number, eps = 1e-3): Vec3 => {
  const p1 = (a: number, b: number, c: number) => noise.noise3(a, b, c);
  const p2 = (a: number, b: number, c: number) => noise.noise3(a + 31.416, b - 47.853, c + 12.793);
  const p3 = (a: number, b: number, c: number) => noise.noise3(a - 21.1, b + 63.7, c - 9.4);
  const d = (f: typeof p1, ax: 0 | 1 | 2): number => {
    const o = [0, 0, 0];
    o[ax] = eps;
    return (f(x + o[0], y + o[1], z + o[2]) - f(x - o[0], y - o[1], z - o[2])) / (2 * eps);
  };
  return [d(p3, 1) - d(p2, 2), d(p1, 2) - d(p3, 0), d(p2, 0) - d(p1, 1)];
};

/**
 * 1D noise that loops seamlessly every `period` units of t (sampled on a circle in 2D noise).
 * `radius` controls how much variation one loop contains.
 */
export const loopingNoise1 = (noise: Noise, t: number, period: number, radius = 1, offset = 0): number => {
  const a = (t / period) * TAU;
  return noise.noise2(Math.cos(a) * radius + offset, Math.sin(a) * radius - offset);
};

/** Noise over a 1D domain x that also loops in time (sampled on a cylinder in 3D noise). */
export const loopingNoise2 = (noise: Noise, x: number, t: number, period: number, radius = 1): number => {
  const a = (t / period) * TAU;
  return noise.noise3(x, Math.cos(a) * radius, Math.sin(a) * radius);
};
