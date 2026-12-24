/**
 * Tiling 3D noise for clouds and smoke, computed once per browser tab from a seed.
 * R: billowy shape (value noise eaten away by cells). G: finer cells for the edges.
 */
import { Data3DTexture, LinearFilter, RepeatWrapping, RGFormat, UnsignedByteType } from 'three';
import { createRandom, type Seed } from '../animation/random';

/** Two bytes per voxel, x fastest. `size` must be divisible by 16. */
export const cloudNoiseData = (size = 48, seed: Seed = 'clouds'): Uint8Array<ArrayBuffer> => {
  if (size % 16 !== 0) throw new Error(`Cloud noise size must be divisible by 16, got ${size}.`);
  const random = createRandom(seed);

  /** Smooth value noise on a wrapping lattice of `cells`. */
  const lattice = (cells: number) => {
    const values = Float32Array.from({ length: cells ** 3 }, () => random.next());
    const at = (x: number, y: number, z: number) => values[(x % cells) + cells * ((y % cells) + cells * (z % cells))];
    const mix = (a: number, b: number, t: number) => a + (b - a) * t;
    return (x: number, y: number, z: number) => {
      const [px, py, pz] = [x * cells, y * cells, z * cells];
      const [ix, iy, iz] = [Math.floor(px), Math.floor(py), Math.floor(pz)];
      const smooth = (t: number) => t * t * (3 - 2 * t);
      const [fx, fy, fz] = [smooth(px - ix), smooth(py - iy), smooth(pz - iz)];
      const row = (j: number, k: number) => mix(at(ix, iy + j, iz + k), at(ix + 1, iy + j, iz + k), fx);
      return mix(mix(row(0, 0), row(1, 0), fy), mix(row(0, 1), row(1, 1), fy), fz);
    };
  };

  /** One minus the distance to the nearest of one random point per cell, wrapping. */
  const billows = (cells: number) => {
    const points = Float32Array.from({ length: cells ** 3 * 3 }, () => random.next());
    const wrap = (i: number) => (i + cells) % cells;
    return (x: number, y: number, z: number) => {
      const [px, py, pz] = [x * cells, y * cells, z * cells];
      const [ix, iy, iz] = [Math.floor(px), Math.floor(py), Math.floor(pz)];
      let nearest = 9;
      for (let k = iz - 1; k <= iz + 1; k++)
        for (let j = iy - 1; j <= iy + 1; j++)
          for (let i = ix - 1; i <= ix + 1; i++) {
            const o = 3 * (wrap(i) + cells * (wrap(j) + cells * wrap(k)));
            const [dx, dy, dz] = [i + points[o] - px, j + points[o + 1] - py, k + points[o + 2] - pz];
            nearest = Math.min(nearest, dx * dx + dy * dy + dz * dz);
          }
      return Math.max(0, 1 - Math.sqrt(nearest));
    };
  };

  const [soft1, soft2] = [lattice(4), lattice(8)];
  const [cells1, cells2, cells3] = [billows(4), billows(8), billows(16)];
  const shape = new Float32Array(size ** 3);
  const detail = new Float32Array(size ** 3);
  let o = 0;
  for (let k = 0; k < size; k++)
    for (let j = 0; j < size; j++)
      for (let i = 0; i < size; i++, o++) {
        const [x, y, z] = [i / size, j / size, k / size];
        const [c2, c3] = [cells2(x, y, z), cells3(x, y, z)];
        shape[o] = 0.35 * soft1(x, y, z) + 0.15 * soft2(x, y, z) + 0.35 * cells1(x, y, z) + 0.15 * c2;
        detail[o] = 0.6 * c2 + 0.4 * c3;
      }

  const bytes = new Uint8Array(size ** 3 * 2);
  [shape, detail].forEach((values, channel) => {
    let [min, max] = [Infinity, -Infinity];
    for (const v of values) [min, max] = [Math.min(min, v), Math.max(max, v)];
    values.forEach((v, i) => (bytes[i * 2 + channel] = Math.round(((v - min) / (max - min)) * 255)));
  });
  return bytes;
};

const cache = new Map<string, Data3DTexture>();

/** The noise as a repeating texture. Shared by everything in the tab; do not dispose of it. */
export const createCloudNoise = (size = 48, seed: Seed = 'clouds'): Data3DTexture => {
  const key = `${size}:${seed}`;
  const known = cache.get(key);
  if (known) return known;
  const texture = new Data3DTexture(cloudNoiseData(size, seed), size, size, size);
  texture.format = RGFormat;
  texture.type = UnsignedByteType;
  texture.minFilter = texture.magFilter = LinearFilter;
  texture.wrapS = texture.wrapT = texture.wrapR = RepeatWrapping;
  texture.unpackAlignment = 1;
  texture.needsUpdate = true;
  cache.set(key, texture);
  return texture;
};
