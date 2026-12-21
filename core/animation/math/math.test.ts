import { describe, expect, it } from 'vitest';
import { angleDelta, clamp, invLerp, lerpAngle, mod, remap, smoothstep } from './scalar';
import { cross3, fromSpherical, length3, normalize3 } from './vec';
import {
  quatAngle, quatForward, quatFromAxisAngle, quatFromYawPitchRoll, quatLength, quatLookAt,
  quatSlerp, quatToYawPitchRoll, quatUp, quatBlend, QUAT_IDENTITY, quatRotate,
  quatLog, quatExp, quatSquad, quatSquadControl, quatAlignHemispheres,
} from './quat';

const close3 = (a: readonly number[], b: readonly number[], eps = 1e-6) =>
  a.forEach((v, i) => expect(v).toBeCloseTo(b[i], -Math.log10(eps)));

describe('scalar', () => {
  it('clamps, remaps and wraps', () => {
    expect(clamp(5, 0, 1)).toBe(1);
    expect(invLerp(2, 2, 3)).toBe(0);
    expect(remap(5, 0, 10, 100, 200)).toBe(150);
    expect(remap(20, 0, 10, 0, 1, true)).toBe(1);
    expect(mod(-1, 5)).toBe(4);
    expect(smoothstep(0, 1, 0.5)).toBeCloseTo(0.5);
  });
  it('takes the shortest angular path', () => {
    expect(angleDelta(Math.PI * 0.9, -Math.PI * 0.9)).toBeCloseTo(Math.PI * 0.2);
    expect(lerpAngle(-3, 3, 0.5)).toBeCloseTo(Math.sign(-3) * Math.PI, 1);
  });
});

describe('vec', () => {
  it('spherical coordinates follow the documented convention', () => {
    close3(fromSpherical(2, 0, 0), [0, 0, 2]);
    close3(fromSpherical(2, Math.PI / 2, 0), [2, 0, 0]);
    close3(fromSpherical(1, 0, Math.PI / 2), [0, 1, 0]);
    expect(length3(normalize3([3, 4, 0]))).toBeCloseTo(1);
    close3(cross3([1, 0, 0], [0, 1, 0]), [0, 0, 1]);
  });
});

describe('quat', () => {
  it('lookAt aims -Z at the target and keeps the up vector upright', () => {
    const eye = [3, 2, 5] as const, target = [-1, 0.5, 0] as const;
    const q = quatLookAt(eye, target);
    const f = quatForward(q);
    close3(f, normalize3([target[0] - eye[0], target[1] - eye[1], target[2] - eye[2]]));
    expect(quatUp(q)[1]).toBeGreaterThan(0);
    expect(quatLength(q)).toBeCloseTo(1);
  });
  it('lookAt straight up or down never returns NaN', () => {
    for (const t of [[0, 10, 0], [0, -10, 0]] as const) {
      const q = quatLookAt([0, 0, 0], t);
      expect(q.every(Number.isFinite)).toBe(true);
      close3(quatForward(q), normalize3(t));
    }
    expect(quatLookAt([1, 1, 1], [1, 1, 1])).toEqual(QUAT_IDENTITY);
  });
  it('slerp hits endpoints, stays normalized and halves the angle', () => {
    const a = quatFromAxisAngle([0, 1, 0], 0);
    const b = quatFromAxisAngle([0, 1, 0], 2);
    close3(quatSlerp(a, b, 0), a);
    close3(quatSlerp(a, b, 1), b);
    for (let t = 0; t <= 1; t += 0.1) expect(quatLength(quatSlerp(a, b, t))).toBeCloseTo(1, 9);
    expect(quatAngle(a, quatSlerp(a, b, 0.5))).toBeCloseTo(1, 6);
  });
  it('slerp takes the shortest arc for opposite-hemisphere quaternions', () => {
    const a = quatFromAxisAngle([0, 1, 0], 0.1);
    const b = quatFromAxisAngle([0, 1, 0], -0.1);
    const negB = [-b[0], -b[1], -b[2], -b[3]] as const;
    expect(quatAngle(a, quatSlerp(a, negB, 0.5))).toBeCloseTo(0.1, 6);
  });
  it('yaw/pitch/roll round-trips', () => {
    const cases = [[0.3, -0.2, 0.1], [-2.5, 0.8, -0.6], [1, 0, 0]] as const;
    for (const [y, p, r] of cases) {
      const back = quatToYawPitchRoll(quatFromYawPitchRoll(y, p, r));
      expect(back.yaw).toBeCloseTo(y, 6);
      expect(back.pitch).toBeCloseTo(p, 6);
      expect(back.roll).toBeCloseTo(r, 6);
    }
  });
  it('rotates vectors and blends orientations', () => {
    close3(quatRotate(quatFromAxisAngle([0, 0, 1], Math.PI / 2), [1, 0, 0]), [0, 1, 0]);
    const a = quatFromAxisAngle([0, 1, 0], 0), b = quatFromAxisAngle([0, 1, 0], 1);
    expect(quatAngle(quatBlend([a, b], [1, 1]), quatFromAxisAngle([0, 1, 0], 0.5))).toBeLessThan(1e-6);
  });
});

describe('quat squad', () => {
  it('log/exp round-trip', () => {
    const q = quatFromYawPitchRoll(0.4, -0.3, 0.2);
    const back = quatExp(quatLog(q));
    q.forEach((v, i) => expect(back[i]).toBeCloseTo(v, 9));
    expect(quatExp(quatLog(QUAT_IDENTITY))).toEqual(QUAT_IDENTITY);
  });
  it('squad interpolates between keys and is smooth across them', () => {
    const keys = quatAlignHemispheres([0, 0.6, 1.5, 1.8].map((a) => quatFromYawPitchRoll(a, a * 0.3, 0)));
    const s = keys.map((q, i) => quatSquadControl(keys[Math.max(0, i - 1)], q, keys[Math.min(3, i + 1)]));
    const at = (seg: number, t: number) => quatSquad(keys[seg], keys[seg + 1], s[seg], s[seg + 1], t);
    expect(quatAngle(at(0, 0), keys[0])).toBeLessThan(1e-9);
    expect(quatAngle(at(0, 1), keys[1])).toBeLessThan(1e-6);
    // Angular velocity just before and after key 1 should match closely (C1 for even timing).
    const h = 1e-3;
    const before = quatAngle(at(0, 1 - h), at(0, 1)) / h;
    const after = quatAngle(at(1, 0), at(1, h)) / h;
    expect(Math.abs(before - after) / Math.max(before, after)).toBeLessThan(0.05);
    // Plain slerp is not smooth there.
    const sb = quatAngle(quatSlerp(keys[0], keys[1], 1 - h), keys[1]) / h;
    const sa = quatAngle(keys[1], quatSlerp(keys[1], keys[2], h)) / h;
    expect(Math.abs(sb - sa) / Math.max(sb, sa)).toBeGreaterThan(0.2);
  });
});
