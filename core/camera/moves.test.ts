import { describe, expect, it } from 'vitest';
import { crane, dolly, dollyZoom, flyThrough, framingMove, keyframeCamera, macro, orbit, reveal, splineCamera, staticShot, tracking, applyRoll } from './moves';
import { validateCameraShot } from './validation';
import { cameraForward, depthOf, lookAtState } from './lookat';
import { sampleShot } from './shot';
import type { CameraShot } from './types';
import { distance3, normalize3, sub3, dot3, type Vec3 } from '../animation/math/vec';
import { quatAngle, quatLookAt, quatToYawPitchRoll } from '../animation/math/quat';
import { DEG2RAD } from '../animation/math/scalar';
import { Easing } from '../animation/easing';

const FPS = 30;
const aimsAt = (shot: CameraShot, frame: number, target: Vec3) => {
  const s = shot.evaluate(frame, FPS);
  return dot3(cameraForward(s), normalize3(sub3(target, s.position)));
};

/** Every move must be finite, deterministic and pass default technical validation. */
const checkCommon = (shot: CameraShot) => {
  const report = validateCameraShot(shot, FPS);
  expect(report.issues, `${shot.name}: ${JSON.stringify(report.issues.slice(0, 3))}`).toEqual([]);
  const a = shot.evaluate(37, FPS);
  shot.evaluate(5, FPS);
  expect(shot.evaluate(37, FPS)).toEqual(a);
  // Clamped outside the range.
  expect(shot.evaluate(-10, FPS)).toEqual(shot.evaluate(0, FPS));
  expect(shot.evaluate(shot.durationInFrames + 50, FPS)).toEqual(shot.evaluate(shot.durationInFrames - 1, FPS));
};

describe('camera moves', () => {
  it('static shot is valid and static', () => {
    const s = staticShot({ durationInFrames: 60, position: [0, 2, 8], target: [0, 1, 0] });
    checkCommon(s);
    expect(validateCameraShot(s, FPS).metrics.isStatic).toBe(true);
  });

  it('dolly lands exactly on its endpoints and keeps the target centered', () => {
    const shot = dolly({ durationInFrames: 90, from: [0, 1.5, 10], to: [0, 1.5, 4], target: [0, 1, 0] });
    checkCommon(shot);
    expect(shot.evaluate(0, FPS).position).toEqual([0, 1.5, 10]);
    expect(shot.evaluate(89, FPS).position).toEqual([0, 1.5, 4]);
    for (const f of [0, 30, 89]) expect(aimsAt(shot, f, [0, 1, 0])).toBeCloseTo(1, 9);
    // Eased: slower at the ends than in the middle.
    const r = validateCameraShot(shot, FPS);
    expect(r.series.speed[1]).toBeLessThan(r.series.speed[45] * 0.2);
  });

  it('dolly without a target looks along the travel direction', () => {
    const shot = dolly({ durationInFrames: 30, from: [0, 1, 0], to: [0, 1, -5] });
    expect(cameraForward(shot.evaluate(10, FPS))[2]).toBeCloseTo(-1, 9);
    checkCommon(shot);
  });

  it('orbit keeps a constant radius and sweeps the azimuth', () => {
    const shot = orbit({ durationInFrames: 120, center: [1, 0, 1], radius: 6, azimuth: [0, 90], elevation: 20 });
    checkCommon(shot);
    for (let f = 0; f < 120; f += 7) expect(distance3(shot.evaluate(f, FPS).position, [1, 0, 1])).toBeCloseTo(6, 9);
    const end = shot.evaluate(119, FPS).position;
    expect(end[0]).toBeGreaterThan(5);
    expect(aimsAt(shot, 60, [1, 0, 1])).toBeCloseTo(1, 9);
    const rolled = orbit({ durationInFrames: 10, center: [0, 0, 0], radius: 5, azimuth: 0, roll: 10 });
    expect(quatToYawPitchRoll(rolled.evaluate(5, FPS).quaternion).roll / DEG2RAD).toBeCloseTo(10, 6);
  });

  it('crane keeps the arm length and rises', () => {
    const shot = crane({ durationInFrames: 120, base: [0, 0, 5], columnHeight: 1.5, armLength: 4, boom: [-10, 35], swing: [0, 20], target: [0, 1, 0] });
    checkCommon(shot);
    for (let f = 0; f < 120; f += 10) expect(distance3(shot.evaluate(f, FPS).position, [0, 1.5, 5])).toBeCloseTo(4, 9);
    expect(shot.evaluate(119, FPS).position[1]).toBeGreaterThan(shot.evaluate(0, FPS).position[1] + 2);
    const noTarget = crane({ durationInFrames: 30, base: [0, 0, 0], armLength: 3, boom: 10, tilt: -20 });
    expect(quatToYawPitchRoll(noTarget.evaluate(0, FPS).quaternion).pitch / DEG2RAD).toBeCloseTo(-20, 6);
  });

  it('fly-through follows the path and banks only in turns', () => {
    const pts: Vec3[] = [[0, 2, 20], [0, 2, 10], [6, 3, 0], [0, 4, -10], [-6, 2, -20]];
    const shot = flyThrough({ durationInFrames: 180, path: pts, bank: 15 });
    checkCommon(shot);
    expect(distance3(shot.evaluate(0, FPS).position, pts[0])).toBeLessThan(1e-9);
    expect(distance3(shot.evaluate(179, FPS).position, pts[4])).toBeLessThan(1e-9);
    const rolls = sampleShot(shot, FPS).map((s) => Math.abs(quatToYawPitchRoll(s.quaternion).roll) / DEG2RAD);
    expect(Math.max(...rolls)).toBeGreaterThan(2);
    expect(Math.max(...rolls)).toBeLessThanOrEqual(15 + 1e-6);
    const straight = flyThrough({ durationInFrames: 60, path: [[0, 1, 0], [0, 1, -10], [0, 1, -20]], bank: 15 });
    for (const s of sampleShot(straight, FPS)) expect(Math.abs(quatToYawPitchRoll(s.quaternion).roll)).toBeLessThan(1e-6);
  });

  it('tracking follows with lag and aims at the subject', () => {
    const subject = (t: number): Vec3 => [t * 2, 0.5, 0];
    const shot = tracking({ durationInFrames: 120, subject, offset: [0, 2, 6], lag: 0.4, aimLag: 0 });
    checkCommon(shot);
    const s = shot.evaluate(90, FPS);
    // With lag the camera trails behind subject + offset along the motion direction.
    expect(s.position[0]).toBeLessThan(subject(3)[0]);
    expect(s.position[0]).toBeGreaterThan(subject(3)[0] - 2);
    expect(aimsAt(shot, 90, subject(3))).toBeCloseTo(1, 9);
    const noLag = tracking({ durationInFrames: 30, subject, offset: [0, 2, 6], lag: 0 });
    expect(noLag.evaluate(15, FPS).position[0]).toBeCloseTo(1, 9);
    const chase = tracking({ durationInFrames: 30, subject, offset: [0, 1, 4], relativeToHeading: true, lag: 0 });
    // Heading +X, so "4 behind" means smaller x.
    expect(chase.evaluate(15, FPS).position[0]).toBeCloseTo(1 - 4, 6);
  });

  it('reveals end framed on the subject', () => {
    for (const kind of ['rise', 'pullBack', 'pan'] as const) {
      const shot = reveal({ durationInFrames: 120, subject: [0, 1, 0], endPosition: [0, 2, 8], kind });
      checkCommon(shot);
      expect(aimsAt(shot, 119, [0, 1, 0])).toBeCloseTo(1, 9);
      if (kind === 'pullBack') expect(distance3(shot.evaluate(0, FPS).position, [0, 1, 0])).toBeLessThan(distance3([0, 2, 8], [0, 1, 0]) * 0.5);
      else expect(aimsAt(shot, 0, [0, 1, 0])).toBeLessThan(0.99);
    }
    const fm = framingMove({ durationInFrames: 60, fromPosition: [0, 1, 5], toPosition: [5, 1, 0], fromTarget: [0, 0, 0], toTarget: [0, 1, 0], arcHeight: 2 });
    expect(fm.evaluate(30, FPS).position[1]).toBeGreaterThan(2.5);
  });

  it('macro locks focus to the subject with a narrow lens', () => {
    const shot = macro({ durationInFrames: 90, subject: [0, 0.2, 0], distance: [0.6, 0.25], azimuth: [-10, 10] });
    checkCommon(shot);
    for (const f of [0, 45, 89]) {
      const s = shot.evaluate(f, FPS);
      expect(s.focusDistance).toBeCloseTo(distance3(s.position, [0, 0.2, 0]), 9);
      expect(s.fov).toBe(20);
      expect(s.aperture).toBe(2);
    }
  });

  it('spline camera passes through both position and target splines', () => {
    const shot = splineCamera({
      durationInFrames: 120,
      positions: [[0, 2, 10], [8, 3, 0], [0, 4, -10]],
      targets: [[0, 0, 0], [0, 1, 0], [0, 2, 0]],
      easing: Easing.linear,
    });
    checkCommon(shot);
    expect(distance3(shot.evaluate(119, FPS).position, [0, 4, -10])).toBeLessThan(1e-9);
    expect(aimsAt(shot, 119, [0, 2, 0])).toBeCloseTo(1, 9);
  });

  it('keyframe camera hits keys exactly and slerps orientation', () => {
    const keys = [
      { frame: 0, position: [0, 2, 10] as Vec3, target: [0, 0, 0] as Vec3, fov: 40 },
      { frame: 60, position: [8, 2, 0] as Vec3, target: [0, 1, 0] as Vec3, fov: 30 },
      { frame: 150, position: [0, 6, -8] as Vec3, target: [0, 0, 0] as Vec3, fov: 50 },
    ];
    // Unevenly spaced keys: the time-knotted spline must still be smooth through frame 60.
    const shot = keyframeCamera({ keys });
    checkCommon(shot);
    for (const k of keys) {
      const s = shot.evaluate(k.frame, FPS);
      expect(distance3(s.position, k.position)).toBeLessThan(1e-9);
      expect(quatAngle(s.quaternion, quatLookAt(k.position, k.target))).toBeLessThan(1e-6);
      expect(s.fov).toBeCloseTo(k.fov);
    }
    expect(shot.durationInFrames).toBe(151);
    // Global easing starts and ends at rest.
    const eased = keyframeCamera({ keys, easing: Easing.sine.inOut });
    checkCommon(eased);
    const easedReport = validateCameraShot(eased, FPS);
    expect(easedReport.series.speed[1]).toBeLessThan(easedReport.metrics.maxSpeed * 0.05);
    // Quaternion keys use squad and still hit every key orientation.
    const qKeys = keys.map((k) => ({ frame: k.frame, position: k.position, quaternion: quatLookAt(k.position, k.target) }));
    const qShot = keyframeCamera({ keys: qKeys });
    checkCommon(qShot);
    for (const k of qKeys) expect(quatAngle(qShot.evaluate(k.frame, FPS).quaternion, k.quaternion)).toBeLessThan(1e-6);
    expect(() => keyframeCamera({ keys: [keys[0]] })).toThrow();
    expect(() => keyframeCamera({ keys: [keys[1], keys[0]] })).toThrow();
  });

  it('dolly zoom keeps the subject framing constant', () => {
    const shot = dollyZoom({ durationInFrames: 90, subject: [0, 1, 0], direction: [0, 0, 1], distance: [12, 4], frameHeight: 3 });
    checkCommon(shot);
    for (const f of [0, 30, 89]) {
      const s = shot.evaluate(f, FPS);
      const d = depthOf(s, [0, 1, 0]);
      expect(2 * d * Math.tan((s.fov * DEG2RAD) / 2)).toBeCloseTo(3, 9);
    }
    expect(shot.evaluate(89, FPS).fov).toBeGreaterThan(shot.evaluate(0, FPS).fov * 2);
  });

  it('applyRoll rolls around the view axis without moving the aim', () => {
    const s = lookAtState([0, 1, 5], [0, 1, 0]);
    const r = applyRoll(s, 30);
    expect(dot3(cameraForward(r), cameraForward(s))).toBeCloseTo(1, 9);
    expect(applyRoll(s, 0)).toBe(s);
  });

  it('rejects invalid durations', () => {
    expect(() => staticShot({ durationInFrames: 0, position: [0, 0, 1], target: [0, 0, 0] })).toThrow();
  });
});
