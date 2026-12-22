import { expect, test } from "vitest";
import { validateCameraShot } from "../../../core/camera";
import { frames, hold, leafCamera } from "./leafCamera";
import storyboard from "../storyboard.json";
import project from "../project.json";

test("the arc lands on the tissue and holds both ends, including on random seeks", () => {
  const at = (f: number) => leafCamera.evaluate(f, project.fps);
  const mid = at(frames / 2);
  expect(storyboard.scenes.find(s => s.id === "leaf")!.timing.seconds * project.fps).toBe(frames);
  expect(at(frames - hold)).toEqual(at(frames - 1));
  expect(at(hold)).toEqual(at(0));
  expect(at(frames / 2)).toEqual(mid);
  expect(mid.focusDistance).toBeLessThan(at(0).focusDistance);
  expect(mid.focusDistance).toBeGreaterThan(at(frames - 1).focusDistance);
  const report = validateCameraShot(leafCamera, project.fps);
  expect(report.issues).toEqual([]);
  expect(report.metrics.isStatic).toBe(false);
});
