import { describe, expect, it } from "vitest";
import * as THREE from "three";
import { bakeCumulus, cumulusBillows, cumulusDistance, CumulusSpec } from "./cumulusVolume";

const tower: CumulusSpec = { base: [0, 0, 0], radius: 100, height: 330, seed: 31 };
const bank: CumulusSpec = { base: [0, 0, 0], radius: 12, height: 9, shape: "bank", seed: 5 };

describe("cumulus volume", () => {
  it("gives the same billows for the same seed and different ones for another", () => {
    expect(cumulusBillows(tower)).toEqual(cumulusBillows({ ...tower }));
    expect(cumulusBillows(tower)).not.toEqual(cumulusBillows({ ...tower, seed: 32 }));
  });

  it("keeps the tower solid along its axis and close to the requested height", () => {
    const billows = cumulusBillows(tower);
    for (let y = 40; y < 280; y += 10) expect(cumulusDistance(billows, tower.radius, 0, y, 0)).toBeLessThan(0);
    const top = Math.max(...billows.map((b) => b.y + b.r));
    expect(top).toBeGreaterThan(tower.height * 0.9);
    expect(top).toBeLessThan(tower.height * 1.25);
  });

  it("bakes bounds that contain every billow, with the sunlit side less shadowed", () => {
    const sun = new THREE.Vector3(0.6, 0.5, 0.2).normalize();
    for (const spec of [tower, bank]) {
      const v = bakeCumulus(spec, sun, 24);
      for (const b of cumulusBillows(spec)) {
        expect(b.x - b.r).toBeGreaterThan(v.min[0]);
        expect(b.y + b.r).toBeLessThan(v.max[1]);
      }
      const { width: nx, height: ny, depth: nz, data } = v.texture.image as unknown as { width: number; height: number; depth: number; data: Uint16Array };
      const od = (i: number, j: number, k: number) => THREE.DataUtils.fromHalfFloat(data[(i + j * nx + k * nx * ny) * 2 + 1]);
      const j = Math.floor(ny * 0.45), k = Math.floor(nz / 2);
      expect(od(Math.floor(nx * 0.15), j, k)).toBeGreaterThan(od(Math.floor(nx * 0.85), j, k));
    }
  });
});
