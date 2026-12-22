import * as THREE from "three";
import { mulberry32 } from "./rng";

/**
 * Deterministic, tileable 3D noise volumes for raymarched clouds (baked once per page, cached by key).
 * - shape: Perlin-Worley (Schneider 2015 style) – billowy cumulus base shape.
 * - detail: inverted Worley fBm – erodes edges into wispy cauliflower detail.
 * Generated on the CPU so renders are bit-identical across frames and machines.
 */

const cache = new Map<string, THREE.Data3DTexture>();

const wrap = (i: number, p: number) => ((i % p) + p) % p;

const makeGradients = (period: number, rnd: () => number) => {
  const g = new Float32Array(period * period * period * 3);
  for (let i = 0; i < period * period * period; i++) {
    // uniform direction on sphere
    const u = rnd() * 2 - 1;
    const a = rnd() * Math.PI * 2;
    const s = Math.sqrt(1 - u * u);
    g[i * 3] = s * Math.cos(a);
    g[i * 3 + 1] = s * Math.sin(a);
    g[i * 3 + 2] = u;
  }
  return g;
};

const fade = (t: number) => t * t * t * (t * (t * 6 - 15) + 10);

/** Periodic gradient noise, period in lattice cells. Returns roughly [-1, 1]. */
const periodicPerlin = (x: number, y: number, z: number, period: number, grads: Float32Array) => {
  const xi = Math.floor(x), yi = Math.floor(y), zi = Math.floor(z);
  const xf = x - xi, yf = y - yi, zf = z - zi;
  const u = fade(xf), v = fade(yf), w = fade(zf);
  let acc = 0;
  for (let dz = 0; dz < 2; dz++)
    for (let dy = 0; dy < 2; dy++)
      for (let dx = 0; dx < 2; dx++) {
        const gi = (wrap(xi + dx, period) + wrap(yi + dy, period) * period + wrap(zi + dz, period) * period * period) * 3;
        const dot = grads[gi] * (xf - dx) + grads[gi + 1] * (yf - dy) + grads[gi + 2] * (zf - dz);
        const wx = dx ? u : 1 - u, wy = dy ? v : 1 - v, wz = dz ? w : 1 - w;
        acc += dot * wx * wy * wz;
      }
  return acc * 1.6;
};

const makeFeaturePoints = (cells: number, rnd: () => number) => {
  const p = new Float32Array(cells * cells * cells * 3);
  for (let i = 0; i < p.length; i++) p[i] = rnd();
  return p;
};

/** Periodic Worley F1 distance (in cell units, ~[0, 1]). */
const periodicWorley = (x: number, y: number, z: number, cells: number, pts: Float32Array) => {
  const xi = Math.floor(x), yi = Math.floor(y), zi = Math.floor(z);
  let best = 9;
  for (let dz = -1; dz <= 1; dz++)
    for (let dy = -1; dy <= 1; dy++)
      for (let dx = -1; dx <= 1; dx++) {
        const cx = xi + dx, cy = yi + dy, cz = zi + dz;
        const pi = (wrap(cx, cells) + wrap(cy, cells) * cells + wrap(cz, cells) * cells * cells) * 3;
        const ddx = cx + pts[pi] - x, ddy = cy + pts[pi + 1] - y, ddz = cz + pts[pi + 2] - z;
        const d = ddx * ddx + ddy * ddy + ddz * ddz;
        if (d < best) best = d;
      }
  return Math.sqrt(best);
};

const toTexture = (data: Uint8Array, n: number) => {
  const tex = new THREE.Data3DTexture(data, n, n, n);
  tex.format = THREE.RedFormat;
  tex.type = THREE.UnsignedByteType;
  tex.minFilter = THREE.LinearFilter;
  tex.magFilter = THREE.LinearFilter;
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.wrapR = THREE.RepeatWrapping;
  tex.unpackAlignment = 1;
  tex.needsUpdate = true;
  return tex;
};

const remap = (v: number, a: number, b: number, c: number, d: number) => c + ((v - a) / (b - a)) * (d - c);
const clamp01 = (v: number) => (v < 0 ? 0 : v > 1 ? 1 : v);

export const getCloudShapeVolume = (size = 64, seed = 1) => {
  const key = `shape-${size}-${seed}`;
  const hit = cache.get(key);
  if (hit) return hit;
  const rnd = mulberry32(seed * 7919 + 17);
  const perPeriods = [4, 8, 16];
  const perGrads = perPeriods.map((p) => makeGradients(p, rnd));
  const worCells = [4, 8, 16];
  const worPts = worCells.map((c) => makeFeaturePoints(c, rnd));
  const data = new Uint8Array(size * size * size);
  for (let z = 0; z < size; z++)
    for (let y = 0; y < size; y++)
      for (let x = 0; x < size; x++) {
        const fx = x / size, fy = y / size, fz = z / size;
        let per = 0;
        let amp = 1, norm = 0;
        for (let o = 0; o < perPeriods.length; o++) {
          const p = perPeriods[o];
          per += periodicPerlin(fx * p, fy * p, fz * p, p, perGrads[o]) * amp;
          norm += amp;
          amp *= 0.5;
        }
        per = clamp01(per / norm * 0.5 + 0.5);
        const w0 = 1 - periodicWorley(fx * worCells[0], fy * worCells[0], fz * worCells[0], worCells[0], worPts[0]);
        const w1 = 1 - periodicWorley(fx * worCells[1], fy * worCells[1], fz * worCells[1], worCells[1], worPts[1]);
        const w2 = 1 - periodicWorley(fx * worCells[2], fy * worCells[2], fz * worCells[2], worCells[2], worPts[2]);
        const wfbm = clamp01(w0 * 0.625 + w1 * 0.25 + w2 * 0.125);
        // Perlin-Worley: billowy Worley-shaped Perlin
        const pw = clamp01(remap(per, wfbm - 1, 1, 0, 1));
        data[x + y * size + z * size * size] = Math.round(clamp01(pw * 0.75 + wfbm * 0.25) * 255);
      }
  const tex = toTexture(data, size);
  cache.set(key, tex);
  return tex;
};

export const getCloudDetailVolume = (size = 32, seed = 2) => {
  const key = `detail-${size}-${seed}`;
  const hit = cache.get(key);
  if (hit) return hit;
  const rnd = mulberry32(seed * 104729 + 3);
  const cells = [4, 8, 16];
  const pts = cells.map((c) => makeFeaturePoints(c, rnd));
  const data = new Uint8Array(size * size * size);
  for (let z = 0; z < size; z++)
    for (let y = 0; y < size; y++)
      for (let x = 0; x < size; x++) {
        const fx = x / size, fy = y / size, fz = z / size;
        const w0 = 1 - periodicWorley(fx * cells[0], fy * cells[0], fz * cells[0], cells[0], pts[0]);
        const w1 = 1 - periodicWorley(fx * cells[1], fy * cells[1], fz * cells[1], cells[1], pts[1]);
        const w2 = 1 - periodicWorley(fx * cells[2], fy * cells[2], fz * cells[2], cells[2], pts[2]);
        data[x + y * size + z * size * size] = Math.round(clamp01(w0 * 0.625 + w1 * 0.25 + w2 * 0.125) * 255);
      }
  const tex = toTexture(data, size);
  cache.set(key, tex);
  return tex;
};
