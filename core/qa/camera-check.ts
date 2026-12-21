/**
 * Camera transform continuity check for QA reports: a thin adapter over the camera system's own
 * validator (core/camera/validation.ts, validateCameraStates), so there is one camera validator.
 *
 * Feed it one sample per frame from any camera source, e.g. a core/camera shot:
 *   checkCameraPath(frames.map((f) => ({ frame: f, ...shot.evaluate(f, fps) })), fps, th, ctx)
 * or values recorded from a three.js camera (position, quaternion [x, y, z, w], fov).
 *
 * Severity: invalid values, position/rotation pops and invalid lenses are errors. Speed and
 * acceleration limits, FOV rate and upside-down frames are warnings, because a whip pan, a snap
 * zoom or a barrel roll can be deliberate; Style Packs tune the limits through `camera.*` thresholds.
 */
import { validateCameraStates, type CameraIssueKind } from "../camera/validation";
import { DEFAULT_LENS, type CameraState } from "../camera/types";
import type { QaContext, QaThresholds } from "./config";
import type { QaIssue, QaSeverity } from "./types";

export interface CameraSample {
  frame: number;
  position: readonly [number, number, number];
  /** Unit quaternion [x, y, z, w] (three.js order). */
  quaternion: readonly [number, number, number, number];
  /** Vertical field of view in degrees; default DEFAULT_LENS.fov. */
  fov?: number;
  near?: number;
  far?: number;
  focusDistance?: number;
}

const SEVERITY: Record<CameraIssueKind, QaSeverity> = {
  "non-finite": "error",
  discontinuity: "error",
  "rotation-discontinuity": "error",
  lens: "error",
  clearance: "error",
  "quaternion-not-normalized": "warning",
  speed: "warning",
  "angular-speed": "warning",
  acceleration: "warning",
  "angular-acceleration": "warning",
  "fov-rate": "warning",
  "upside-down": "warning",
};

/** Symptoms that a pop or invalid frame causes on the frame itself and the next one. */
const SECONDARY = new Set<CameraIssueKind>(["speed", "angular-speed", "acceleration", "angular-acceleration"]);
const PRIMARY = new Set<CameraIssueKind>(["non-finite", "discontinuity", "rotation-discontinuity", "fov-rate"]);

export function checkCameraPath(samples: CameraSample[], fps: number, th: QaThresholds, ctx?: Pick<QaContext, "intentional">): QaIssue[] {
  const issues: QaIssue[] = [];
  const sorted = [...samples].sort((a, b) => a.frame - b.frame);
  if (sorted.length < 2) return issues;

  // The validator works on consecutive states; a gap in the samples is treated like a cut
  // (no continuity check across it) and reported once.
  const cutFrames = new Set(ctx?.intentional.cuts ?? []);
  const cutIndices: number[] = [];
  sorted.forEach((s, i) => {
    if (i === 0) return;
    const prev = sorted[i - 1]!.frame;
    if (s.frame - prev > 1) {
      issues.push({
        check: "camera",
        severity: "warning",
        frames: [prev, s.frame],
        message: `Camera samples skip ${s.frame - prev - 1} frame(s) before frame ${s.frame}; continuity there is unchecked.`,
      });
      cutIndices.push(i);
    } else if (cutFrames.has(s.frame)) cutIndices.push(i);
  });

  const states: CameraState[] = sorted.map((s) => ({
    ...DEFAULT_LENS,
    fov: s.fov ?? DEFAULT_LENS.fov,
    near: s.near ?? DEFAULT_LENS.near,
    far: s.far ?? DEFAULT_LENS.far,
    focusDistance: s.focusDistance ?? DEFAULT_LENS.focusDistance,
    position: s.position,
    quaternion: s.quaternion,
  }));
  const c = th.camera;
  const report = validateCameraStates(states, fps, {
    maxSpeed: c.maxSpeed,
    maxAngularSpeed: c.maxAngularSpeed,
    maxAcceleration: c.maxAcceleration,
    maxAngularAcceleration: c.maxAngularAcceleration,
    popFactor: c.popFactor,
    popFloor: c.popFloor,
    popFloorDeg: c.popFloorDeg,
    maxFovRate: c.maxFovRate,
    cuts: cutIndices,
  });

  // Group by frame; drop speed/acceleration symptoms right after a pop or invalid frame.
  const primaryAt = new Set(report.issues.filter((i) => PRIMARY.has(i.kind)).map((i) => i.frame));
  const byFrame = new Map<number, typeof report.issues>();
  for (const i of report.issues) {
    if (SECONDARY.has(i.kind) && (primaryAt.has(i.frame) || primaryAt.has(i.frame - 1) || primaryAt.has(i.frame - 2))) continue;
    byFrame.set(i.frame, [...(byFrame.get(i.frame) ?? []), i]);
  }
  for (const [index, found] of byFrame) {
    const frame = sorted[index]!.frame;
    const severity: QaSeverity = found.some((i) => SEVERITY[i.kind] === "error") ? "error" : "warning";
    issues.push({
      check: "camera",
      severity,
      frames: [frame, frame],
      message: `Camera at frame ${frame}: ${found.map((i) => `${i.kind} (${i.message}${i.limit !== undefined ? `, limit ${i.limit}` : ""})`).join("; ")}.`,
      measured: Object.fromEntries(found.filter((i) => i.value !== undefined).map((i) => [i.kind, Math.round(i.value! * 1000) / 1000])),
    });
  }
  return issues.sort((a, b) => a.frames![0] - b.frames![0]);
}
