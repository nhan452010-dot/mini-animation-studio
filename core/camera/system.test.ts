import { describe, expect, it } from 'vitest';
import { orbit, dolly, staticShot } from './moves';
import { cameraSequence, blendCameraStates } from './sequence';
import { validateCameraShot, validateCameraStates, formatCameraReport, checkClearance, distanceToBox } from './validation';
import { withShake, withFocusOn, withLens, withRetime, withOffset } from './modifiers';
import { rigState, rigShot } from './rig';
import { focalLengthToFov, fovToFocalLength, rackFocus, depthOfField, hyperfocalDistance, circleOfConfusion, fovForFraming } from './lens';
import { cameraPathSvg, frustumCorners, sampleCameraPath, seriesSvg } from './visualize';
import { applyCameraState } from './adapter';
import { lookAtState, cameraForward, pointInFront } from './lookat';
import { sampleShot } from './shot';
import { distance3, dot3 } from '../animation/math/vec';
import { quatAngle } from '../animation/math/quat';
import { Easing } from '../animation/easing';
import type { CameraShot, CameraState } from './types';

const FPS = 30;

describe('blending and sequences', () => {
  const a = orbit({ durationInFrames: 90, center: [0, 1, 0], radius: 8, azimuth: [0, 40], elevation: 15 });
  const b = dolly({ durationInFrames: 90, from: [6, 3, 6], to: [3, 2, 3], target: [0, 1, 0] });

  it('blendCameraStates interpolates every channel', () => {
    const s0 = a.evaluate(0, FPS), s1 = b.evaluate(0, FPS);
    expect(blendCameraStates(s0, s1, 0)).toBe(s0);
    expect(blendCameraStates(s0, s1, 1)).toBe(s1);
    const m = blendCameraStates({ ...s0, focusDistance: 2 }, { ...s1, focusDistance: 8 }, 0.5);
    expect(m.focusDistance).toBeCloseTo(1 / ((0.5 + 0.125) / 2));
    expect(quatAngle(m.quaternion, s0.quaternion)).toBeCloseTo(quatAngle(m.quaternion, s1.quaternion), 6);
  });

  it('blend transitions overlap shots without discontinuities', () => {
    const seq = cameraSequence([{ shot: a }, { shot: b, transition: { type: 'blend', durationInFrames: 30 } }]);
    expect(seq.durationInFrames).toBe(150);
    expect(seq.starts).toEqual([0, 60]);
    expect(seq.cuts).toEqual([]);
    const r = validateCameraShot(seq, FPS);
    expect(r.issues.filter((i) => i.kind.includes('discontinuity'))).toEqual([]);
    expect(seq.evaluate(0, FPS)).toEqual(a.evaluate(0, FPS));
    expect(seq.evaluate(149, FPS)).toEqual(b.evaluate(89, FPS));
  });

  it('cuts are recorded and excluded from continuity checks', () => {
    const seq = cameraSequence([{ shot: a }, { shot: b }]);
    expect(seq.cuts).toEqual([90]);
    expect(validateCameraShot(seq, FPS).ok).toBe(true);
    // Without declaring the cut, the jump is reported.
    expect(validateCameraShot({ ...seq, cuts: undefined, evaluate: seq.evaluate, durationInFrames: seq.durationInFrames, name: 'x' }, FPS, { cuts: [] }).ok).toBe(false);
  });
});

describe('validation', () => {
  const base = orbit({ durationInFrames: 60, center: [0, 0, 0], radius: 5, azimuth: [0, 30] });

  it('detects an injected position pop', () => {
    const states = sampleShot(base, FPS);
    states[30] = { ...states[30], position: [states[30].position[0] + 0.5, states[30].position[1], states[30].position[2]] };
    const r = validateCameraStates(states, FPS);
    expect(r.ok).toBe(false);
    expect(r.issues.some((i) => i.kind === 'discontinuity' && i.frame === 30)).toBe(true);
  });

  it('detects rotation pops, NaN, bad lens and upside-down cameras', () => {
    const states = sampleShot(base, FPS);
    states[10] = lookAtState(states[10].position, [10, 0, 0]);
    states[20] = { ...states[20], position: [NaN, 0, 0] };
    states[40] = { ...states[40], fov: 179 };
    states[50] = { ...states[50], quaternion: [1, 0, 0, 0] };
    const kinds = new Set(validateCameraStates(states, FPS).issues.map((i) => i.kind));
    for (const k of ['rotation-discontinuity', 'non-finite', 'lens', 'upside-down']) expect(kinds.has(k as never)).toBe(true);
  });

  it('enforces configurable speed limits', () => {
    const fast = dolly({ durationInFrames: 30, from: [0, 1, 0], to: [0, 1, -80], easing: Easing.linear });
    expect(validateCameraShot(fast, FPS).issues.some((i) => i.kind === 'speed')).toBe(true);
    expect(validateCameraShot(fast, FPS, { maxSpeed: 200, maxAcceleration: 1e9 }).ok).toBe(true);
    const md = formatCameraReport(validateCameraShot(fast, FPS));
    expect(md).toContain('FAIL');
    expect(md).toContain('speed');
  });

  it('detects cameras clipping through obstacles', () => {
    const box = { center: [0, 1, 0] as const, size: [2, 2, 2] as const, label: 'box' };
    expect(distanceToBox([0, 1, 0], box)).toBe(0);
    expect(distanceToBox([3, 1, 0], box)).toBeCloseTo(2);
    const through = dolly({ durationInFrames: 30, from: [0, 1, 5], to: [0, 1, -5], easing: Easing.linear });
    const issues = checkClearance(sampleShot(through, FPS), [box], 0.3);
    expect(issues.length).toBeGreaterThan(0);
    expect(issues[0].kind).toBe('clearance');
    expect(checkClearance(sampleShot(through, FPS), [{ ...box, center: [10, 1, 0] }]).length).toBe(0);
  });

  it('optionally limits FOV change rate', () => {
    const zoom = withLens(staticShot({ durationInFrames: 30, position: [0, 1, 5], target: [0, 1, 0] }), (f) => ({ fov: 20 + f * 3 }));
    expect(validateCameraShot(zoom, FPS).ok).toBe(true);
    const r = validateCameraShot(zoom, FPS, { maxFovRate: 60 });
    expect(r.issues.some((i) => i.kind === 'fov-rate')).toBe(true);
    expect(validateCameraShot(zoom, FPS, { maxFovRate: 100 }).ok).toBe(true);
  });

  it('treats a locked-off shot as valid', () => {
    const r = validateCameraShot(staticShot({ durationInFrames: 30, position: [0, 1, 5], target: [0, 1, 0] }), FPS);
    expect(r.ok && r.metrics.isStatic).toBe(true);
    expect(formatCameraReport(r)).toContain('static shot');
  });
});

describe('modifiers', () => {
  const shot = orbit({ durationInFrames: 90, center: [0, 1, 0], radius: 6, azimuth: [0, 30] });
  it('shake is deterministic, bounded and envelope-controlled', () => {
    const shaky = withShake(shot, { seed: 1, position: 0.05, rotation: 0.5 });
    expect(shaky.durationInFrames).toBe(90);
    expect(shaky.evaluate(40, FPS)).toEqual(withShake(shot, { seed: 1, position: 0.05, rotation: 0.5 }).evaluate(40, FPS));
    for (let f = 0; f < 90; f += 3) {
      expect(distance3(shaky.evaluate(f, FPS).position, shot.evaluate(f, FPS).position)).toBeLessThan(0.05 * Math.sqrt(3) + 1e-9);
      expect(quatAngle(shaky.evaluate(f, FPS).quaternion, shot.evaluate(f, FPS).quaternion) * (180 / Math.PI)).toBeLessThan(1.2);
    }
    const off = withShake(shot, { envelope: () => 0 });
    expect(off.evaluate(20, FPS).position).toEqual(shot.evaluate(20, FPS).position);
    expect(validateCameraShot(shaky, FPS).ok).toBe(true);
  });
  it('focus, lens, retime and offset', () => {
    const focused = withFocusOn(shot, [0, 1, 0]);
    expect(focused.evaluate(45, FPS).focusDistance).toBeCloseTo(6, 6);
    expect(withFocusOn(shot, (t) => [0, 1 + t, 0]).evaluate(0, FPS).focusDistance).toBeCloseTo(6, 6);
    expect(withLens(shot, { fov: 25 }).evaluate(10, FPS).fov).toBe(25);
    expect(withLens(shot, (f) => ({ fov: 20 + f })).evaluate(10, FPS).fov).toBe(30);
    const slow = withRetime(shot, Easing.linear, 180);
    expect(slow.durationInFrames).toBe(180);
    expect(slow.evaluate(179, FPS)).toEqual(shot.evaluate(89, FPS));
    expect(withOffset(shot, [0, 1, 0]).evaluate(0, FPS).position[1]).toBeCloseTo(shot.evaluate(0, FPS).position[1] + 1);
  });
});

describe('rig', () => {
  it('arm orbits the pivot and aims at it', () => {
    const s = rigState({ pivot: [0, 1, 0], yaw: 90, pitch: -20, arm: 5 });
    expect(distance3(s.position, [0, 1, 0])).toBeCloseTo(5, 9);
    expect(dot3(cameraForward(s), [0 - s.position[0], 1 - s.position[1], 0 - s.position[2]].map((v) => v / 5) as [number, number, number])).toBeCloseTo(1, 9);
    expect(s.position[1]).toBeGreaterThan(1); // tilted down => camera above pivot
    expect(s.focusDistance).toBe(5);
    const shot = rigShot('pan', 60, (f) => ({ pivot: [0, 1, 0], yaw: f, arm: 4 }));
    expect(validateCameraShot(shot, FPS).ok).toBe(true);
    expect(rigState({ pivot: [1, 2, 3] }).position).toEqual([1, 2, 3]);
  });
});

describe('lens', () => {
  it('converts between focal length and FOV', () => {
    expect(focalLengthToFov(50)).toBeCloseTo(26.99, 2);
    expect(fovToFocalLength(focalLengthToFov(35))).toBeCloseTo(35, 9);
    expect(fovForFraming(2, 1)).toBeCloseTo(90, 9);
  });
  it('rack focus interpolates in diopters', () => {
    expect(rackFocus(0, 10, 20, 1, 10)).toBe(1);
    expect(rackFocus(40, 10, 20, 1, 10)).toBeCloseTo(10);
    expect(rackFocus(20, 10, 20, 1, 10, Easing.linear)).toBeCloseTo(1 / 0.55);
  });
  it('depth of field brackets the focus distance', () => {
    const dof = depthOfField(50, 2.8, 3);
    expect(dof.near).toBeLessThan(3);
    expect(dof.far).toBeGreaterThan(3);
    expect(depthOfField(50, 8, 100).far).toBe(Infinity);
    expect(hyperfocalDistance(50, 8)).toBeCloseTo(10.47, 1);
    expect(circleOfConfusion(50, 2.8, 3, 3)).toBe(0);
    expect(circleOfConfusion(50, 2.8, 3, 10)).toBeGreaterThan(0.03);
  });
});

describe('visualization and adapter', () => {
  const shot: CameraShot = orbit({ durationInFrames: 60, center: [0, 1, 0], radius: 5, azimuth: [0, 90] });
  it('frustum corners lie at the requested depth', () => {
    const s = shot.evaluate(0, FPS);
    const c = frustumCorners(s, 9 / 16, 2);
    const center = pointInFront(s, 2);
    for (const p of c) expect(dot3([p[0] - s.position[0], p[1] - s.position[1], p[2] - s.position[2]], cameraForward(s))).toBeCloseTo(2, 9);
    expect(distance3(c[0], center)).toBeCloseTo(distance3(c[2], center), 9);
  });
  it('produces SVG plots', () => {
    const samples = sampleCameraPath(shot, FPS, 4);
    expect(samples.states.length).toBe(16);
    const svg = cameraPathSvg(samples, { plane: 'top', markers: [{ position: [0, 1, 0], label: 'subject <1>' }], highlight: 3, title: 'orbit' });
    expect(svg.startsWith('<svg')).toBe(true);
    expect(svg).toContain('subject &lt;1&gt;');
    expect(cameraPathSvg(samples, { plane: 'side' })).toContain('side view');
    expect(seriesSvg([0, 1, 2], { label: 'speed', highlight: 1 })).toContain('polyline');
  });
  it('applies state to a Three-like camera', () => {
    const calls: unknown[] = [];
    const cam = {
      position: { set: (...a: number[]) => calls.push(['p', ...a]) },
      quaternion: { set: (...a: number[]) => calls.push(['q', ...a]) },
      fov: 0, near: 0, far: 0, aspect: 1, focus: 0,
      updateProjectionMatrix: () => calls.push('proj'),
    };
    const s: CameraState = shot.evaluate(10, FPS);
    applyCameraState(cam, s, 0.5625);
    expect(calls[0]).toEqual(['p', ...s.position]);
    expect(calls[1]).toEqual(['q', ...s.quaternion]);
    expect(cam.fov).toBe(s.fov);
    expect(cam.aspect).toBe(0.5625);
    expect(cam.focus).toBe(s.focusDistance);
    expect(calls).toContain('proj');
  });
});
