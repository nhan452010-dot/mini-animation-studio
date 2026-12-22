import { createNoise, smoothstep } from "../lib/noise";
import type { HeightFn } from "../env/Terrain";

/** Golden Meadow terrain: soft rolling ground, a knoll for the hero, rising hills toward the horizon. */
export const makeMeadowHeight = (seed = 3, knoll: [number, number] = [0, -7]): HeightFn => {
  const n = createNoise(seed);
  return (x, z) => {
    const base = 1.2 * n.fbm2(x * 0.018, z * 0.018, 4) + 0.25 * n.fbm2(x * 0.07, z * 0.07, 3);
    const far = Math.max(0, -z - 30);
    const hills = smoothstep(20, 140, far) * (6 + 18 * (n.fbm2(x * 0.006 + 5, z * 0.006, 4) * 0.5 + 0.5));
    const dk = Math.hypot(x - knoll[0], (z - knoll[1]) * 1.3);
    const k = 0.9 * Math.exp(-(dk * dk) / 60);
    return base + hills + k;
  };
};
