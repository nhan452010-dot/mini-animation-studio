import { describe, expect, it } from "vitest";
import { checkCameraPath, type CameraSample } from "./camera-check";
import { mergeThresholds, QaContextSchema } from "./config";

const sample = (frame: number, x = 0, fov = 35): CameraSample => ({
  frame, position: [x, 0, 0], quaternion: [0, 0, 0, 1], fov,
});
const { thresholds } = mergeThresholds([]);

describe("camera QA", () => {
  it("scales FOV rates by fps and maps the issue to the source frame", () => {
    const path = [sample(41, 0, 37), sample(40)];
    expect(checkCameraPath(path, 30, thresholds)).toEqual([]);
    expect(checkCameraPath(path, 60, thresholds)).toMatchObject([
      { severity: "error", frames: [41, 41], measured: { "fov-rate": 120 } },
    ]);
  });

  it("validates even one invalid sample", () => {
    expect(checkCameraPath([sample(50, NaN)], 30, thresholds)[0]?.message).toContain("non-finite");
  });

  it("skips continuity across a gap and reports the missing interval", () => {
    expect(checkCameraPath([sample(31), sample(36, 50)], 30, thresholds)).toMatchObject([
      { severity: "warning", frames: [31, 36], message: expect.stringContaining("skip 4") },
    ]);
  });

  it("translates cuts at absolute frame numbers into sample indices", () => {
    const ctx = QaContextSchema.parse({ intentional: { cuts: [31] } });
    expect(checkCameraPath([sample(30), sample(31, 50, 80)], 30, thresholds, ctx)).toEqual([]);
  });

  it("retains independent speed warnings after a zoom", () => {
    const th = mergeThresholds([{ name: "test", values: { "camera.maxSpeed": 1 } }]).thresholds;
    const path = [sample(0), sample(1, 0.1, 40), sample(2, 0.2, 40)];
    expect(checkCameraPath(path, 30, th)[1]).toMatchObject({ frames: [2, 2], measured: { speed: 3 } });
  });
});
