/**
 * Closed-form deterministic particle systems.
 *
 * Each particle "slot" i respawns every `lifetime` seconds. Its state at time t is
 * computed analytically from (seed, i, cycle) — no per-frame integration — so any
 * frame can be rendered in isolation, in any order, on any worker, and produce the
 * same image. Motion model: initial velocity + gravity + linear drag (exact solution),
 * plus optional curl-noise turbulence displacement.
 */
import { createNoise, curl3 } from './noise';
import { hashRandom, type Seed } from './random';
import { type Vec3, add3, normalize3, scale3, cross3, length3 } from './math/vec';
import { mod } from './math/scalar';

export type EmitterShape =
  | { type: 'point'; position?: Vec3 }
  | { type: 'box'; center?: Vec3; size: Vec3 }
  | { type: 'sphere'; center?: Vec3; radius: number; surface?: boolean }
  | { type: 'disc'; center?: Vec3; radius: number }; // disc lies in the XZ plane

export interface ParticleSystemConfig {
  seed?: Seed;
  /** Number of particle slots. */
  count: number;
  /** Lifetime range in seconds. */
  lifetime: readonly [number, number];
  emitter?: EmitterShape;
  /** Mean emission direction (default +Y). */
  direction?: Vec3;
  /** Cone half-angle in radians around `direction` (default 0.3). */
  spread?: number;
  /** Initial speed range (units/second). */
  speed?: readonly [number, number];
  /** Constant acceleration (units/second^2). */
  gravity?: Vec3;
  /** Linear drag coefficient (1/second). */
  drag?: number;
  /** Curl-noise displacement amplitude (units). */
  turbulence?: number;
  /** Spatial frequency of turbulence (default 0.8). */
  turbulenceScale?: number;
  /** Size range at birth. */
  size?: readonly [number, number];
  /**
   * 'continuous' (default): slots are staggered so emission is steady from t = 0.
   * 'burst': every slot spawns at t = 0 and lives once.
   */
  mode?: 'continuous' | 'burst';
  /**
   * When true (continuous mode), the system is already "warm" at t = 0 instead of
   * starting empty.
   */
  prewarm?: boolean;
}

export interface ParticleState {
  index: number;
  alive: boolean;
  position: Vec3;
  velocity: Vec3;
  /** Seconds since this particle's birth. */
  age: number;
  /** Normalized age 0..1. */
  life: number;
  lifetime: number;
  size: number;
  /** Stable per-particle random value in [0, 1) (e.g. for color variation). */
  random: number;
  /** Respawn cycle number. */
  cycle: number;
}

const sampleEmitter = (shape: EmitterShape, r: (k: number) => number): Vec3 => {
  switch (shape.type) {
    case 'point':
      return shape.position ?? [0, 0, 0];
    case 'box': {
      const c = shape.center ?? [0, 0, 0];
      return [c[0] + (r(10) - 0.5) * shape.size[0], c[1] + (r(11) - 0.5) * shape.size[1], c[2] + (r(12) - 0.5) * shape.size[2]];
    }
    case 'sphere': {
      const c = shape.center ?? [0, 0, 0];
      const z = 2 * r(10) - 1;
      const a = 2 * Math.PI * r(11);
      const s = Math.sqrt(1 - z * z);
      const rad = shape.surface ? shape.radius : shape.radius * Math.cbrt(r(12));
      return [c[0] + s * Math.cos(a) * rad, c[1] + z * rad, c[2] + s * Math.sin(a) * rad];
    }
    case 'disc': {
      const c = shape.center ?? [0, 0, 0];
      const rad = shape.radius * Math.sqrt(r(10));
      const a = 2 * Math.PI * r(11);
      return [c[0] + Math.cos(a) * rad, c[1], c[2] + Math.sin(a) * rad];
    }
  }
};

/** Random direction inside a cone of half-angle `spread` around `dir`. */
const coneDirection = (dir: Vec3, spread: number, u: number, v: number): Vec3 => {
  const d = normalize3(dir);
  const cosT = 1 - u * (1 - Math.cos(spread));
  const sinT = Math.sqrt(Math.max(0, 1 - cosT * cosT));
  const phi = 2 * Math.PI * v;
  let a = cross3(d, [0, 1, 0]);
  if (length3(a) < 1e-6) a = cross3(d, [1, 0, 0]);
  a = normalize3(a);
  const b = cross3(d, a);
  return normalize3(add3(add3(scale3(d, cosT), scale3(a, sinT * Math.cos(phi))), scale3(b, sinT * Math.sin(phi))));
};

/** Exact position/velocity under constant acceleration g and linear drag k. */
export const ballistic = (p0: Vec3, v0: Vec3, g: Vec3, k: number, t: number): { position: Vec3; velocity: Vec3 } => {
  if (k <= 1e-9) {
    return {
      position: [p0[0] + v0[0] * t + 0.5 * g[0] * t * t, p0[1] + v0[1] * t + 0.5 * g[1] * t * t, p0[2] + v0[2] * t + 0.5 * g[2] * t * t],
      velocity: [v0[0] + g[0] * t, v0[1] + g[1] * t, v0[2] + g[2] * t],
    };
  }
  const e = Math.exp(-k * t);
  const f = (1 - e) / k;
  const comp = (i: 0 | 1 | 2) => {
    const vt = g[i] / k; // terminal velocity
    return { p: p0[i] + vt * t + (v0[i] - vt) * f, v: vt + (v0[i] - vt) * e };
  };
  const x = comp(0), y = comp(1), z = comp(2);
  return { position: [x.p, y.p, z.p], velocity: [x.v, y.v, z.v] };
};

export interface ParticleSystem {
  readonly config: Required<Omit<ParticleSystemConfig, 'seed'>> & { seed: Seed };
  /** State of slot `index` at time `t` (seconds). */
  particle(index: number, t: number): ParticleState;
  /** States of all slots at time `t` (dead ones included with alive = false). */
  at(t: number): ParticleState[];
}

export const createParticleSystem = (cfg: ParticleSystemConfig): ParticleSystem => {
  const config = {
    seed: cfg.seed ?? 0,
    count: cfg.count,
    lifetime: cfg.lifetime,
    emitter: cfg.emitter ?? ({ type: 'point' } as EmitterShape),
    direction: cfg.direction ?? ([0, 1, 0] as Vec3),
    spread: cfg.spread ?? 0.3,
    speed: cfg.speed ?? ([1, 2] as const),
    gravity: cfg.gravity ?? ([0, 0, 0] as Vec3),
    drag: cfg.drag ?? 0,
    turbulence: cfg.turbulence ?? 0,
    turbulenceScale: cfg.turbulenceScale ?? 0.8,
    size: cfg.size ?? ([1, 1] as const),
    mode: cfg.mode ?? 'continuous',
    prewarm: cfg.prewarm ?? false,
  };
  const [lifeMin, lifeMax] = config.lifetime;
  if (!(lifeMin > 0 && lifeMax >= lifeMin)) throw new RangeError('particles: lifetime must be > 0 and ordered');
  const noise = createNoise(config.seed);
  // Slot period: every slot uses the max lifetime as its cycle length so cycles never overlap.
  const period = lifeMax;

  const particle = (index: number, t: number): ParticleState => {
    const phaseOffset = config.mode === 'burst' ? 0 : (index / config.count) * period;
    const local = t - phaseOffset + (config.prewarm && config.mode === 'continuous' ? period : 0);
    const cycle = config.mode === 'burst' ? 0 : Math.floor(local / period);
    const ageInCycle = config.mode === 'burst' ? t : mod(local, period);
    const r = (k: number) => hashRandom(config.seed, index, cycle, k);
    const lifetime = lifeMin + (lifeMax - lifeMin) * r(1);
    const notBorn = local < 0;
    const alive = !notBorn && ageInCycle >= 0 && ageInCycle < lifetime;
    const age = Math.max(0, ageInCycle);
    const p0 = sampleEmitter(config.emitter, r);
    const dir = coneDirection(config.direction, config.spread, r(2), r(3));
    const speed = config.speed[0] + (config.speed[1] - config.speed[0]) * r(4);
    const motion = ballistic(p0, scale3(dir, speed), config.gravity, config.drag, age);
    let position = motion.position;
    if (config.turbulence > 0) {
      const s = config.turbulenceScale;
      const c = curl3(noise, position[0] * s + r(5) * 10, position[1] * s, position[2] * s + age * 0.5);
      // Displacement grows with age so particles leave the emitter cleanly.
      position = add3(position, scale3(c, config.turbulence * Math.min(1, age / Math.max(1e-3, lifetime * 0.5))));
    }
    return {
      index,
      alive,
      position,
      velocity: motion.velocity,
      age,
      life: Math.min(1, age / lifetime),
      lifetime,
      size: config.size[0] + (config.size[1] - config.size[0]) * r(6),
      random: r(7),
      cycle,
    };
  };

  return {
    config,
    particle,
    at: (t) => Array.from({ length: config.count }, (_, i) => particle(i, t)),
  };
};
