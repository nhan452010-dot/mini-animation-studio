/**
 * Camera motion validation. Samples a shot at every frame and reports technical
 * defects: invalid values, speed / acceleration limits, discontinuities ("pops"),
 * upside-down frames and lens problems.
 *
 * It does NOT judge artistic intent: a locked-off (static) shot is valid, and
 * frames listed as intentional cuts are excluded from continuity checks.
 * Limits are configurable so Style Packs can set their own thresholds.
 */
import { RAD2DEG } from '../animation/math/scalar';
import { distance3, isFinite3, length3 } from '../animation/math/vec';
import { quatAngle, quatLength, quatUp } from '../animation/math/quat';
import type { CameraShot, CameraState } from './types';

export interface CameraLimits {
  /** Max linear speed in world units per second (default 50). */
  maxSpeed?: number;
  /** Max angular speed in degrees per second (default 180). */
  maxAngularSpeed?: number;
  /** Max linear acceleration in units/s^2 (default 200). */
  maxAcceleration?: number;
  /** Max angular acceleration in deg/s^2 (default 2000). */
  maxAngularAcceleration?: number;
  /** A per-frame step larger than popFactor x the local median step is a discontinuity (default 6). */
  popFactor?: number;
  /** Steps below this (units) are never pops (default 0.002). */
  popFloor?: number;
  /** Rotation steps below this (degrees) are never pops (default 0.1). */
  popFloorDeg?: number;
  minFov?: number;
  maxFov?: number;
  /** Max FOV change in degrees per second (default Infinity = unchecked). */
  maxFovRate?: number;
  /** Allow camera up vector to point below the horizon (default false). */
  allowUpsideDown?: boolean;
  /** Frames that start a new shot after an intentional cut. */
  cuts?: readonly number[];
}

export type CameraIssueKind =
  | 'non-finite'
  | 'quaternion-not-normalized'
  | 'lens'
  | 'speed'
  | 'angular-speed'
  | 'acceleration'
  | 'angular-acceleration'
  | 'discontinuity'
  | 'rotation-discontinuity'
  | 'upside-down'
  | 'fov-rate'
  | 'clearance';

export interface CameraIssue {
  frame: number;
  kind: CameraIssueKind;
  message: string;
  value?: number;
  limit?: number;
}

export interface CameraReport {
  shot: string;
  frames: number;
  fps: number;
  ok: boolean;
  issues: CameraIssue[];
  metrics: {
    pathLength: number;
    totalRotationDeg: number;
    maxSpeed: number;
    meanSpeed: number;
    maxAngularSpeed: number;
    maxAcceleration: number;
    maxAngularAcceleration: number;
    /** True when the camera never moves or rotates measurably (an intentional static shot is fine). */
    isStatic: boolean;
  };
  series: { speed: number[]; angularSpeed: number[]; acceleration: number[]; fov: number[] };
}

const median = (xs: number[]): number => {
  if (xs.length === 0) return 0;
  const s = xs.slice().sort((a, b) => a - b);
  const m = s.length >> 1;
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
};

export const validateCameraStates = (states: readonly CameraState[], fps: number, limits: CameraLimits = {}, shotName = 'shot'): CameraReport => {
  const L = {
    maxSpeed: 50, maxAngularSpeed: 180, maxAcceleration: 200, maxAngularAcceleration: 2000,
    popFactor: 6, popFloor: 0.002, popFloorDeg: 0.1, minFov: 1, maxFov: 150, maxFovRate: Infinity, allowUpsideDown: false,
    ...limits,
  };
  const cuts = new Set(limits.cuts ?? []);
  const issues: CameraIssue[] = [];
  const n = states.length;
  const steps: number[] = new Array(n).fill(0);
  const rots: number[] = new Array(n).fill(0);
  const speed: number[] = new Array(n).fill(0);
  const angularSpeed: number[] = new Array(n).fill(0);
  const acceleration: number[] = new Array(n).fill(0);
  const angAcc: number[] = new Array(n).fill(0);
  const fov = states.map((s) => s.fov);

  states.forEach((s, i) => {
    if (!isFinite3(s.position) || !s.quaternion.every(Number.isFinite) || !Number.isFinite(s.fov) || !Number.isFinite(s.focusDistance)) {
      issues.push({ frame: i, kind: 'non-finite', message: 'Camera has NaN/Infinity values' });
      return;
    }
    const ql = quatLength(s.quaternion);
    if (Math.abs(ql - 1) > 1e-3) issues.push({ frame: i, kind: 'quaternion-not-normalized', message: `|q| = ${ql.toFixed(4)}`, value: ql });
    if (s.fov < L.minFov || s.fov > L.maxFov) issues.push({ frame: i, kind: 'lens', message: `FOV ${s.fov.toFixed(2)} out of range`, value: s.fov });
    if (!(s.near > 0 && s.near < s.far)) issues.push({ frame: i, kind: 'lens', message: `Invalid clipping planes near=${s.near} far=${s.far}` });
    if (!(s.focusDistance > 0)) issues.push({ frame: i, kind: 'lens', message: `Focus distance must be > 0 (${s.focusDistance})` });
    if (!L.allowUpsideDown && quatUp(s.quaternion)[1] < 0) issues.push({ frame: i, kind: 'upside-down', message: 'Camera up vector points below the horizon' });
    if (i === 0 || cuts.has(i)) return;
    const prev = states[i - 1];
    steps[i] = distance3(prev.position, s.position);
    rots[i] = quatAngle(prev.quaternion, s.quaternion) * RAD2DEG;
    speed[i] = steps[i] * fps;
    angularSpeed[i] = rots[i] * fps;
    if (i >= 2 && !cuts.has(i - 1)) {
      const vPrev: [number, number, number] = [
        (prev.position[0] - states[i - 2].position[0]) * fps,
        (prev.position[1] - states[i - 2].position[1]) * fps,
        (prev.position[2] - states[i - 2].position[2]) * fps,
      ];
      const v: [number, number, number] = [
        (s.position[0] - prev.position[0]) * fps,
        (s.position[1] - prev.position[1]) * fps,
        (s.position[2] - prev.position[2]) * fps,
      ];
      acceleration[i] = length3([v[0] - vPrev[0], v[1] - vPrev[1], v[2] - vPrev[2]]) * fps;
      angAcc[i] = Math.abs(angularSpeed[i] - angularSpeed[i - 1]) * fps;
    }
  });

  const firstFrameOfSegment = (i: number) => i === 0 || cuts.has(i);
  for (let i = 1; i < n; i++) {
    if (firstFrameOfSegment(i)) continue;
    if (speed[i] > L.maxSpeed) issues.push({ frame: i, kind: 'speed', message: `Speed ${speed[i].toFixed(2)} u/s`, value: speed[i], limit: L.maxSpeed });
    if (angularSpeed[i] > L.maxAngularSpeed) issues.push({ frame: i, kind: 'angular-speed', message: `Angular speed ${angularSpeed[i].toFixed(1)} deg/s`, value: angularSpeed[i], limit: L.maxAngularSpeed });
    if (acceleration[i] > L.maxAcceleration) issues.push({ frame: i, kind: 'acceleration', message: `Acceleration ${acceleration[i].toFixed(1)} u/s^2`, value: acceleration[i], limit: L.maxAcceleration });
    if (angAcc[i] > L.maxAngularAcceleration) issues.push({ frame: i, kind: 'angular-acceleration', message: `Angular acceleration ${angAcc[i].toFixed(0)} deg/s^2`, value: angAcc[i], limit: L.maxAngularAcceleration });
    const fovRate = Math.abs(fov[i] - fov[i - 1]) * fps;
    if (fovRate > L.maxFovRate) issues.push({ frame: i, kind: 'fov-rate', message: `FOV rate ${fovRate.toFixed(1)} deg/s`, value: fovRate, limit: L.maxFovRate });
    // Pops: compare to the local median step (same segment only).
    const window: number[] = [], rwindow: number[] = [];
    for (let j = i - 5; j <= i + 5; j++) {
      if (j <= 0 || j >= n || j === i || firstFrameOfSegment(j)) continue;
      window.push(steps[j]);
      rwindow.push(rots[j]);
    }
    const m = median(window), rm = median(rwindow);
    if (steps[i] > L.popFloor && steps[i] > L.popFactor * Math.max(m, L.popFloor)) {
      issues.push({ frame: i, kind: 'discontinuity', message: `Position jump ${steps[i].toFixed(4)} vs local median ${m.toFixed(4)}`, value: steps[i] });
    }
    if (rots[i] > L.popFloorDeg && rots[i] > L.popFactor * Math.max(rm, L.popFloorDeg)) {
      issues.push({ frame: i, kind: 'rotation-discontinuity', message: `Rotation jump ${rots[i].toFixed(3)} deg vs local median ${rm.toFixed(3)}`, value: rots[i] });
    }
  }

  const pathLength = steps.reduce((a, b) => a + b, 0);
  const totalRotationDeg = rots.reduce((a, b) => a + b, 0);
  const moving = speed.slice(1);
  return {
    shot: shotName,
    frames: n,
    fps,
    ok: issues.length === 0,
    issues,
    metrics: {
      pathLength,
      totalRotationDeg,
      maxSpeed: Math.max(0, ...speed),
      meanSpeed: moving.length ? moving.reduce((a, b) => a + b, 0) / moving.length : 0,
      maxAngularSpeed: Math.max(0, ...angularSpeed),
      maxAcceleration: Math.max(0, ...acceleration),
      maxAngularAcceleration: Math.max(0, ...angAcc),
      isStatic: pathLength < 1e-6 && totalRotationDeg < 1e-4,
    },
    series: { speed, angularSpeed, acceleration, fov },
  };
};

/** Validates a shot (or a sequence: its `cuts` are picked up automatically). */
export const validateCameraShot = (shot: CameraShot & { cuts?: readonly number[] }, fps: number, limits: CameraLimits = {}): CameraReport => {
  const states: CameraState[] = [];
  for (let f = 0; f < shot.durationInFrames; f++) states.push(shot.evaluate(f, fps));
  return validateCameraStates(states, fps, { cuts: shot.cuts, ...limits }, shot.name);
};

/** Markdown summary for QA reports. */
export const formatCameraReport = (r: CameraReport, maxIssues = 20): string => {
  const m = r.metrics;
  const lines = [
    `### Camera validation: ${r.shot} — ${r.ok ? 'PASS' : 'FAIL'}`,
    '',
    `Frames: ${r.frames} @ ${r.fps} fps${m.isStatic ? ' (static shot)' : ''}`,
    '',
    '| Metric | Value |',
    '|---|---|',
    `| Path length | ${m.pathLength.toFixed(3)} u |`,
    `| Total rotation | ${m.totalRotationDeg.toFixed(2)} deg |`,
    `| Max / mean speed | ${m.maxSpeed.toFixed(3)} / ${m.meanSpeed.toFixed(3)} u/s |`,
    `| Max angular speed | ${m.maxAngularSpeed.toFixed(2)} deg/s |`,
    `| Max acceleration | ${m.maxAcceleration.toFixed(3)} u/s² |`,
    `| Max angular acceleration | ${m.maxAngularAcceleration.toFixed(1)} deg/s² |`,
  ];
  if (r.issues.length) {
    lines.push('', `Issues (${r.issues.length}${r.issues.length > maxIssues ? `, first ${maxIssues}` : ''}):`, '');
    for (const i of r.issues.slice(0, maxIssues)) lines.push(`- frame ${i.frame}: **${i.kind}** — ${i.message}`);
  }
  return lines.join('\n');
};

/** Axis-aligned box obstacle (center + full size) for clearance checks. */
export interface BoxObstacle {
  center: readonly [number, number, number];
  size: readonly [number, number, number];
  label?: string;
}

/** Distance from a point to an axis-aligned box (0 when inside). */
export const distanceToBox = (p: readonly [number, number, number], box: BoxObstacle): number => {
  const d = [0, 1, 2].map((i) => Math.max(0, Math.abs(p[i] - box.center[i]) - box.size[i] / 2));
  return Math.hypot(d[0], d[1], d[2]);
};

/**
 * Scene-aware check: reports frames where the camera is closer than `minDistance`
 * to any obstacle (camera clipping through geometry). The core camera system does not
 * know the scene, so callers pass simplified obstacles (bounding boxes).
 */
export const checkClearance = (
  states: readonly CameraState[],
  obstacles: readonly BoxObstacle[],
  minDistance = 0.3,
): CameraIssue[] => {
  const issues: CameraIssue[] = [];
  states.forEach((s, frame) => {
    for (const o of obstacles) {
      const d = distanceToBox(s.position, o);
      if (d < minDistance) {
        issues.push({ frame, kind: 'clearance', message: `Camera ${d.toFixed(3)} from ${o.label ?? 'obstacle'}`, value: d, limit: minDistance });
      }
    }
  });
  return issues;
};
