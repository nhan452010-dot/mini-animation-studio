import { describe, expect, it } from "vitest";
import { LUMI_LEG, ankleFromAngles, walkCycleLength, walkFoot, walkLegs } from "./locomotion";
import { walkPose } from "./poses";

const N = 240;

describe("LUMI walk", () => {
  for (const stride of [0.7, 1, 1.12]) {
    it(`keeps the planted foot fixed on the ground (stride ${stride})`, () => {
      const length = walkCycleLength(stride);
      for (const [offset, side] of [
        [0, "left"],
        [0.5, "right"],
      ] as const) {
        let anchor: number | null = null;
        let worst = 0;
        for (let i = 0; i < N * 2; i++) {
          const phase = i / N;
          const planted = walkFoot(phase + offset, stride).planted;
          const leg = walkLegs(phase, stride)[side];
          const world = phase * length + ankleFromAngles(leg.thigh, leg.knee).z;
          if (!planted) anchor = null;
          else if (anchor === null) anchor = world;
          else worst = Math.max(worst, Math.abs(world - anchor));
        }
        expect(worst).toBeLessThan(0.002);
      }
    });
  }

  it("always has a foot on the ground and never sinks below it", () => {
    for (let i = 0; i < N; i++) {
      const { rootY, left, right } = walkLegs(i / N);
      const heights = [left, right].map((l) => LUMI_LEG.hipHeight + rootY + ankleFromAngles(l.thigh, l.knee).y);
      expect(Math.min(...heights)).toBeGreaterThan(LUMI_LEG.ankleHeight - 0.002);
      expect(walkFoot(i / N).planted || walkFoot(i / N + 0.5).planted).toBe(true);
    }
  });

  it("loops without a jump and bends knees only backward", () => {
    const a = walkPose(0);
    const b = walkPose(1);
    expect(b.thighL[0]).toBeCloseTo(a.thighL[0], 6);
    expect(b.kneeR).toBeCloseTo(a.kneeR, 6);
    let prev = walkPose(0);
    for (let i = 1; i <= N; i++) {
      const cur = walkPose(i / N);
      expect(cur.kneeL).toBeGreaterThanOrEqual(0);
      expect(Math.abs(cur.thighL[0] - prev.thighL[0])).toBeLessThan(0.05);
      expect(Math.abs(cur.kneeL - prev.kneeL)).toBeLessThan(0.08);
      prev = cur;
    }
  });
});
