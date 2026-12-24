/**
 * Hanging cloth: a net of points held together by distance constraints, moved by gravity and wind.
 * It has no closed form, so it runs on `createFixedStepSimulation`: the state at a time depends only on
 * the options, never on which frame was asked for first.
 */
import { createNoise } from '../animation/noise';
import type { Seed } from '../animation/random';
import { createFixedStepSimulation } from '../animation/simulation';
import type { Vec3 } from '../animation/math/vec';

export interface ClothOptions {
  /** Size in world units; hangs down from `origin` (its top left corner) along -Y, wide along +X. */
  width: number;
  height: number;
  origin?: Vec3;
  /** Squares across and down. */
  columns?: number;
  rows?: number;
  /** Which points of the net are held: column and row, both from 0. Default: the whole top edge. */
  pinned?: (column: number, row: number) => boolean;
  wind?: Vec3;
  /** How uneven the wind is, 0 to 1. */
  turbulence?: number;
  gravity?: number;
  /** Share of the speed lost per second, 0 to 1. */
  damping?: number;
  /** Passes per step; more is stiffer. */
  iterations?: number;
  /** Things the cloth cannot enter. */
  spheres?: readonly { center: Vec3; radius: number }[];
  /** Seconds that are simulated before time 0, so that the cloth starts settled. */
  settle?: number;
  seed?: Seed;
}

export interface Cloth {
  readonly columns: number;
  readonly rows: number;
  /** xyz of every point, row by row. Do not change the returned array. */
  positionsAt(time: number): Float32Array;
}

interface State {
  now: Float32Array;
  before: Float32Array;
}

const STEP = 1 / 120;

export const createCloth = (o: ClothOptions): Cloth => {
  const { width, height, origin = [0, 0, 0], columns = 24, rows = 24, wind = [0, 0, 0], turbulence = 0.6 } = o;
  const { gravity = 9.81, damping = 0.35, iterations = 12, spheres = [], settle = 2, seed = 'cloth' } = o;
  const pinned = o.pinned ?? ((_column, row) => row === 0);
  const across = columns + 1;
  const count = across * (rows + 1);
  const noise = createNoise(seed);
  const rest = new Float32Array(count * 3);
  const held = new Uint8Array(count);
  for (let r = 0; r <= rows; r++)
    for (let c = 0; c <= columns; c++) {
      const i = r * across + c;
      // A trace of unevenness in depth, or a perfectly flat cloth would never start to fold.
      const uneven = 0.004 * width * noise.noise2(c * 0.37, r * 0.29);
      rest.set([origin[0] + (width * c) / columns, origin[1] - (height * r) / rows, origin[2] + (pinned(c, r) ? 0 : uneven)], i * 3);
      held[i] = pinned(c, r) ? 1 : 0;
    }

  // Threads (straight), shear (diagonal) and bending (every second point).
  const links: [a: number, b: number, length: number, stiffness: number][] = [];
  const [w, h] = [width / columns, height / rows];
  const link = (c: number, r: number, dc: number, dr: number, stiffness: number) => {
    if (c + dc > columns || c + dc < 0 || r + dr > rows) return;
    links.push([r * across + c, (r + dr) * across + c + dc, Math.hypot(dc * w, dr * h), stiffness]);
  };
  for (let r = 0; r <= rows; r++)
    for (let c = 0; c <= columns; c++) {
      link(c, r, 1, 0, 1);
      link(c, r, 0, 1, 1);
      link(c, r, 1, 1, 0.4);
      link(c, r, -1, 1, 0.4);
      link(c, r, 2, 0, 0.08);
      link(c, r, 0, 2, 0.08);
    }

  const keep = (1 - damping) ** STEP;
  const step = (state: State, dt: number, time: number): State => {
    const { now, before } = state;
    const next = new Float32Array(now.length);
    for (let r = 0; r <= rows; r++)
      for (let c = 0; c <= columns; c++) {
        const i = r * across + c;
        const o3 = i * 3;
        if (held[i]) {
          next.set(rest.subarray(o3, o3 + 3), o3);
          continue;
        }
        const [x, y, z] = [now[o3], now[o3 + 1], now[o3 + 2]];
        const gust = 1 + turbulence * 1.6 * noise.noise3(x * 0.6 - time * 0.9, y * 0.6, time * 0.5);
        const swirl = turbulence * noise.noise3(x * 1.1, y * 1.1 + 40, time * 1.3);
        // Wind presses on the face it meets: a cloth that lies along the wind feels less of it.
        const [l, m] = [i - (c > 0 ? 1 : 0), i + (c < columns ? 1 : 0)].map((k) => k * 3);
        const [u, d] = [i - (r > 0 ? across : 0), i + (r < rows ? across : 0)].map((k) => k * 3);
        const [ax, ay, az] = [now[m] - now[l], now[m + 1] - now[l + 1], now[m + 2] - now[l + 2]];
        const [bx, by, bz] = [now[d] - now[u], now[d + 1] - now[u + 1], now[d + 2] - now[u + 2]];
        let [nx, ny, nz] = [ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx];
        const size = Math.hypot(nx, ny, nz) || 1;
        [nx, ny, nz] = [nx / size, ny / size, nz / size];
        const strength = Math.hypot(wind[0], wind[1], wind[2]);
        const press = (wind[0] * nx + wind[1] * ny + wind[2] * nz) * gust + strength * swirl * 0.5;
        const v: Vec3 = [nx * press * 3, ny * press * 3 - gravity, nz * press * 3];
        next[o3] = x + (x - before[o3]) * keep + v[0] * dt * dt;
        next[o3 + 1] = y + (y - before[o3 + 1]) * keep + v[1] * dt * dt;
        next[o3 + 2] = z + (z - before[o3 + 2]) * keep + v[2] * dt * dt;
      }
    for (let pass = 0; pass < iterations; pass++) {
      for (const [a, b, length, stiffness] of links) {
        const [i, j] = [a * 3, b * 3];
        const [dx, dy, dz] = [next[j] - next[i], next[j + 1] - next[i + 1], next[j + 2] - next[i + 2]];
        const distance = Math.sqrt(dx * dx + dy * dy + dz * dz) || 1e-9;
        const free = 2 - held[a] - held[b];
        if (free === 0) continue;
        const pull = (stiffness * (distance - length)) / distance / free;
        if (!held[a]) {
          next[i] += dx * pull;
          next[i + 1] += dy * pull;
          next[i + 2] += dz * pull;
        }
        if (!held[b]) {
          next[j] -= dx * pull;
          next[j + 1] -= dy * pull;
          next[j + 2] -= dz * pull;
        }
      }
      for (const { center, radius } of spheres)
        for (let i = 0; i < count; i++) {
          if (held[i]) continue;
          const o3 = i * 3;
          const [dx, dy, dz] = [next[o3] - center[0], next[o3 + 1] - center[1], next[o3 + 2] - center[2]];
          const distance = Math.sqrt(dx * dx + dy * dy + dz * dz) || 1e-9;
          if (distance >= radius) continue;
          const out = radius / distance;
          next[o3] = center[0] + dx * out;
          next[o3 + 1] = center[1] + dy * out;
          next[o3 + 2] = center[2] + dz * out;
        }
    }
    return { now: next, before: now };
  };

  const simulation = createFixedStepSimulation<State>({ initial: { now: rest, before: rest }, step, dt: STEP, checkpointEvery: 30 });
  return { columns, rows, positionsAt: (time) => simulation.stateAt(time + settle).now };
};
