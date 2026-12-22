import * as THREE from "three";
import { mulberry32 } from "./rng";

/**
 * Sculpted cumulus volumes: a cloud is described by a hierarchy of billows (spheres), and baked once into a
 * small 3D texture holding its signed distance and its optical depth toward the sun. Unlike a noise layer,
 * the silhouette is designed: the same seed always gives the same cloud at the place the shot needs it.
 */
export type CumulusSpec = {
  /** Centre of the cloud base. */
  base: [number, number, number];
  /** Half-width of the body (metres). */
  radius: number;
  /** Base-to-crown height (metres). */
  height: number;
  /** "tower": a column with bulging shoulders and a domed crown. "bank": a wide, flat-based heap. */
  shape?: "tower" | "bank";
  /** Horizontal stretch along x for banks. */
  stretch?: number;
  seed: number;
};

export type Billow = { x: number; y: number; z: number; r: number; level: 0 | 1 };

/** Largest outward displacement the shader adds to the baked surface, as a fraction of `radius`. */
export const BILLOW_RELIEF = 0.2;

/** The billows of a cloud in local space (origin at the base centre). */
export const cumulusBillows = (spec: CumulusSpec): Billow[] => {
  const rnd = mulberry32(spec.seed * 7919 + 11);
  const { radius: R, height: H } = spec;
  const out: Billow[] = [];
  if (spec.shape === "bank") {
    const n = 9;
    const stretch = spec.stretch ?? 1.7;
    for (let i = 0; i < n; i++) {
      const u = (i / (n - 1)) * 2 - 1;
      const swell = Math.sqrt(1 - 0.78 * u * u);
      const r = Math.min(R, H) * (0.44 + 0.2 * rnd()) * swell;
      out.push({
        x: u * R * stretch * 0.72 + (rnd() - 0.5) * R * 0.2,
        y: r * 0.45 + H * 0.42 * rnd() * swell,
        z: (rnd() - 0.5) * R * 0.8,
        r,
        level: 0,
      });
    }
  } else {
    const n = Math.max(6, Math.round((H / R) * 2.4));
    const lean = rnd() * Math.PI * 2;
    for (let i = 0; i < n; i++) {
      const t = (i + 0.35) / n;
      const shoulder = 0.12 * Math.sin(t * 8.5 + spec.seed * 1.7);
      const r = R * (0.68 - 0.3 * t + shoulder * (1 - t)) * (0.9 + 0.2 * rnd());
      const a = lean + i * 2.4 + rnd();
      const off = R * 0.34 * (1 - 0.5 * t) * rnd();
      out.push({ x: Math.cos(a) * off, y: Math.min(H - r, t * H * 0.94), z: Math.sin(a) * off, r, level: 0 });
    }
  }
  // secondary billows bud from the upper and outer surface of each primary one
  for (const p of [...out]) {
    const buds = spec.shape === "bank" ? 9 : 10;
    for (let k = 0; k < buds; k++) {
      const a = rnd() * Math.PI * 2;
      const up = -0.25 + 1.2 * rnd();
      const h = Math.sqrt(Math.max(0, 1 - Math.min(1, up * up)));
      const r = p.r * (0.28 + 0.3 * rnd() * rnd());
      const reach = p.r * 0.86;
      out.push({ x: p.x + Math.cos(a) * h * reach, y: p.y + Math.min(1, up) * reach, z: p.z + Math.sin(a) * h * reach, r, level: 1 });
    }
  }
  return out;
};

const smin = (a: number, b: number, k: number) => {
  const h = Math.max(k - Math.abs(a - b), 0) / k;
  return Math.min(a, b) - h * h * k * 0.25;
};

/** Signed distance (metres, negative inside) of the billow union at a local point. */
export const cumulusDistance = (billows: Billow[], radius: number, x: number, y: number, z: number) => {
  let d = 1e6;
  for (const b of billows) {
    const dx = x - b.x, dy = y - b.y, dz = z - b.z;
    d = smin(d, Math.sqrt(dx * dx + dy * dy + dz * dz) - b.r, radius * (b.level === 0 ? 0.14 : 0.05));
  }
  return d;
};

export type CumulusVolume = {
  /** R: signed distance / radius. G: optical depth toward the sun, in units where 1 = one radius of cloud. */
  texture: THREE.Data3DTexture;
  /** Local-space bounds, including room for the shader's surface relief. */
  min: [number, number, number];
  max: [number, number, number];
};

const cache = new Map<string, CumulusVolume>();

export const bakeCumulus = (spec: CumulusSpec, sunDir: THREE.Vector3, resolution = 40): CumulusVolume => {
  const s = [sunDir.x, sunDir.y, sunDir.z].map((v) => v.toFixed(3)).join(",");
  const key = `${spec.shape ?? "tower"}|${spec.radius}|${spec.height}|${spec.stretch ?? ""}|${spec.seed}|${s}|${resolution}`;
  const hit = cache.get(key);
  if (hit) return hit;

  const billows = cumulusBillows(spec);
  const pad = spec.radius * (BILLOW_RELIEF + 0.06);
  const min: [number, number, number] = [1e9, 1e9, 1e9];
  const max: [number, number, number] = [-1e9, -1e9, -1e9];
  for (const b of billows) {
    [b.x, b.y, b.z].forEach((v, i) => {
      min[i] = Math.min(min[i], v - b.r - pad);
      max[i] = Math.max(max[i], v + b.r + pad);
    });
  }
  const size = [0, 1, 2].map((i) => max[i] - min[i]);
  const voxel = Math.min(size[0], size[2]) / resolution;
  const [nx, ny, nz] = size.map((v) => Math.min(112, Math.max(16, Math.round(v / voxel))));
  const dist = new Float32Array(nx * ny * nz);
  for (let k = 0; k < nz; k++)
    for (let j = 0; j < ny; j++)
      for (let i = 0; i < nx; i++) {
        const x = min[0] + ((i + 0.5) / nx) * size[0];
        const y = min[1] + ((j + 0.5) / ny) * size[1];
        const z = min[2] + ((k + 0.5) / nz) * size[2];
        dist[i + j * nx + k * nx * ny] = cumulusDistance(billows, spec.radius, x, y, z) / spec.radius;
      }

  // march each voxel toward the sun through the baked distance field
  const data = new Uint16Array(nx * ny * nz * 2);
  const stepR = 0.09;
  const di = (sunDir.x * stepR * spec.radius * nx) / size[0];
  const dj = (sunDir.y * stepR * spec.radius * ny) / size[1];
  const dk = (sunDir.z * stepR * spec.radius * nz) / size[2];
  for (let k = 0; k < nz; k++)
    for (let j = 0; j < ny; j++)
      for (let i = 0; i < nx; i++) {
        const id = i + j * nx + k * nx * ny;
        let od = 0;
        for (let n = 1; n < 48; n++) {
          const a = Math.round(i + di * n), b = Math.round(j + dj * n), c = Math.round(k + dk * n);
          if (a < 0 || b < 0 || c < 0 || a >= nx || b >= ny || c >= nz) break;
          od += Math.min(1, Math.max(0, -dist[a + b * nx + c * nx * ny] / 0.08)) * stepR;
        }
        data[id * 2] = THREE.DataUtils.toHalfFloat(dist[id]);
        data[id * 2 + 1] = THREE.DataUtils.toHalfFloat(od);
      }

  const texture = new THREE.Data3DTexture(data, nx, ny, nz);
  texture.format = THREE.RGFormat;
  texture.type = THREE.HalfFloatType;
  texture.minFilter = THREE.LinearFilter;
  texture.magFilter = THREE.LinearFilter;
  texture.unpackAlignment = 1;
  texture.needsUpdate = true;
  const volume = { texture, min, max };
  cache.set(key, volume);
  return volume;
};
