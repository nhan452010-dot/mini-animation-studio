/**
 * Style-independent wind fields: a steady direction, travelling gusts and
 * divergence-free turbulence. Sampled by (position, time in seconds), so any
 * frame can be evaluated independently.
 */
import { createNoise, curl3, loopingNoise1 } from './noise';
import type { Seed } from './random';
import { type Vec3, add3, dot3, normalize3, scale3 } from './math/vec';

export interface WindFieldOptions {
  seed?: Seed;
  /** Main wind direction (normalized internally). Default +X. */
  direction?: Vec3;
  /** Base speed in units per second. */
  strength?: number;
  /** Extra speed added by gusts at their peak (fraction of strength, default 0.6). */
  gustStrength?: number;
  /** Gust frequency in Hz (default 0.25). */
  gustFrequency?: number;
  /** Speed at which gust fronts travel along the wind direction (default = strength * 2). */
  gustTravelSpeed?: number;
  /** Turbulence speed (units/second) added from curl noise (default 0.3 * strength). */
  turbulence?: number;
  /** Spatial frequency of turbulence (1/units, default 0.5). */
  turbulenceScale?: number;
  /** How fast the turbulence pattern evolves (default 0.3). */
  turbulenceEvolution?: number;
  /** When set, gusts and turbulence evolution loop every `loopSeconds`. */
  loopSeconds?: number;
}

export interface WindField {
  /** Wind velocity at a point and time. */
  sample(position: Vec3, time: number): Vec3;
  /** Gust envelope in [0, 1] at a point and time (useful to drive sway or audio). */
  gust(position: Vec3, time: number): number;
  readonly direction: Vec3;
}

export const createWindField = (opts: WindFieldOptions = {}): WindField => {
  const {
    seed = 0,
    direction = [1, 0, 0],
    strength = 1,
    gustStrength = 0.6,
    gustFrequency = 0.25,
    turbulence = 0.3 * (opts.strength ?? 1),
    turbulenceScale = 0.5,
    turbulenceEvolution = 0.3,
    loopSeconds,
  } = opts;
  const travel = opts.gustTravelSpeed ?? Math.max(1e-3, strength * 2);
  const dir = normalize3(direction);
  const noise = createNoise(seed);

  const gust = (p: Vec3, t: number): number => {
    // Gust fronts travel downwind: sample a 1D signal at (t - distanceAlongWind / speed).
    const local = t - dot3(p, dir) / travel;
    const raw = loopSeconds
      ? loopingNoise1(noise, local, loopSeconds, gustFrequency * loopSeconds * 0.3, 7.7)
      : noise.noise2(local * gustFrequency, 7.7);
    const g = Math.max(0, raw);
    return Math.min(1, g * 1.6);
  };

  const sample = (p: Vec3, t: number): Vec3 => {
    const steady = scale3(dir, strength * (1 + gustStrength * gust(p, t)));
    if (turbulence === 0) return steady;
    const evo = loopSeconds
      ? Math.sin((t / loopSeconds) * Math.PI * 2) * turbulenceEvolution * loopSeconds * 0.15
      : t * turbulenceEvolution;
    const c = curl3(
      noise,
      p[0] * turbulenceScale + 101.3,
      p[1] * turbulenceScale - 47.1,
      p[2] * turbulenceScale + evo,
    );
    return add3(steady, scale3(c, turbulence));
  };

  return { sample, gust, direction: dir };
};

/**
 * Bending displacement for a flexible stem/blade/strand of height `height`, at
 * normalized height h (0 root .. 1 tip), from a wind velocity. Quadratic profile,
 * capped so a strong wind cannot bend it further than `maxBend` (fraction of height).
 */
export const windBend = (wind: Vec3, h: number, height = 1, stiffness = 1, maxBend = 0.6): Vec3 => {
  const k = Math.max(1e-6, stiffness);
  const disp = scale3(wind, (height * h * h) / k);
  const mag = Math.hypot(disp[0], disp[1], disp[2]);
  const cap = maxBend * height * h * h;
  return mag <= cap || mag === 0 ? disp : scale3(disp, cap / mag);
};
