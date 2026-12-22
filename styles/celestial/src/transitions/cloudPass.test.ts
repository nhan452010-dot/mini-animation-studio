import { describe, expect, it } from "vitest";
import { cloudPassCut, cloudPassState, projectToFrame } from "./cloudPass";

const timing = { enter: 50, full: 76, open: 86, clear: 116 };

describe("cloud pass", () => {
  it("covers the frame completely on both sides of the cut", () => {
    const cut = cloudPassCut(timing);
    for (const f of [cut - 2, cut - 1, cut, cut + 1]) expect(cloudPassState(f, timing).cover).toBe(1);
  });

  it("is clear before and after, and always flies forward", () => {
    expect(cloudPassState(timing.enter, timing).cover).toBe(0);
    expect(cloudPassState(timing.clear, timing).cover).toBe(0);
    for (let f = 1; f < 160; f++) {
      const a = cloudPassState(f - 1, timing);
      const b = cloudPassState(f, timing);
      expect(b.travel).toBeGreaterThan(a.travel);
      expect(b.tone).toBeGreaterThanOrEqual(a.tone);
      expect(Math.abs(b.cover - a.cover)).toBeLessThan(0.09);
    }
  });

  it("projects the camera target to the frame centre", () => {
    const p = projectToFrame([1, 5, -20], [0, 2, 0], [1, 5, -20], 40, 9 / 16);
    expect(p.x).toBeCloseTo(0.5, 5);
    expect(p.y).toBeCloseTo(0.5, 5);
  });
});
