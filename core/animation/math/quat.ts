/**
 * Quaternion math on [x, y, z, w] tuples (same component order as Three.js).
 * Conventions: right-handed, Y up, a camera looks down its local -Z axis.
 */
import { type Vec3, cross3, normalize3, sub3, length3 } from './vec';

export type Quat = readonly [number, number, number, number];

export const QUAT_IDENTITY: Quat = [0, 0, 0, 1];

export const quatLength = (q: Quat): number => Math.hypot(q[0], q[1], q[2], q[3]);

export const quatNormalize = (q: Quat): Quat => {
  const l = quatLength(q);
  return l > 1e-12 ? [q[0] / l, q[1] / l, q[2] / l, q[3] / l] : QUAT_IDENTITY;
};

export const quatDot = (a: Quat, b: Quat): number =>
  a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3];

export const quatConjugate = (q: Quat): Quat => [-q[0], -q[1], -q[2], q[3]];

/** Hamilton product a * b (apply b first, then a). */
export const quatMultiply = (a: Quat, b: Quat): Quat => [
  a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1],
  a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
  a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3],
  a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2],
];

export const quatFromAxisAngle = (axis: Vec3, angle: number): Quat => {
  const n = normalize3(axis);
  const s = Math.sin(angle / 2);
  return [n[0] * s, n[1] * s, n[2] * s, Math.cos(angle / 2)];
};

/** Euler angles in radians, intrinsic order Y (yaw) -> X (pitch) -> Z (roll), the usual camera order. */
export const quatFromYawPitchRoll = (yaw: number, pitch: number, roll: number): Quat =>
  quatMultiply(
    quatMultiply(quatFromAxisAngle([0, 1, 0], yaw), quatFromAxisAngle([1, 0, 0], pitch)),
    quatFromAxisAngle([0, 0, 1], roll),
  );

/** Rotates vector v by unit quaternion q. */
export const quatRotate = (q: Quat, v: Vec3): Vec3 => {
  const [qx, qy, qz, qw] = q;
  // t = 2 * cross(q.xyz, v)
  const tx = 2 * (qy * v[2] - qz * v[1]);
  const ty = 2 * (qz * v[0] - qx * v[2]);
  const tz = 2 * (qx * v[1] - qy * v[0]);
  return [
    v[0] + qw * tx + (qy * tz - qz * ty),
    v[1] + qw * ty + (qz * tx - qx * tz),
    v[2] + qw * tz + (qx * ty - qy * tx),
  ];
};

/** Builds a quaternion from an orthonormal basis (columns right, up, back). */
const quatFromBasis = (r: Vec3, u: Vec3, b: Vec3): Quat => {
  const m00 = r[0], m01 = u[0], m02 = b[0];
  const m10 = r[1], m11 = u[1], m12 = b[1];
  const m20 = r[2], m21 = u[2], m22 = b[2];
  const trace = m00 + m11 + m22;
  let x: number, y: number, z: number, w: number;
  if (trace > 0) {
    const s = 0.5 / Math.sqrt(trace + 1);
    w = 0.25 / s;
    x = (m21 - m12) * s;
    y = (m02 - m20) * s;
    z = (m10 - m01) * s;
  } else if (m00 > m11 && m00 > m22) {
    const s = 2 * Math.sqrt(1 + m00 - m11 - m22);
    w = (m21 - m12) / s;
    x = 0.25 * s;
    y = (m01 + m10) / s;
    z = (m02 + m20) / s;
  } else if (m11 > m22) {
    const s = 2 * Math.sqrt(1 + m11 - m00 - m22);
    w = (m02 - m20) / s;
    x = (m01 + m10) / s;
    y = 0.25 * s;
    z = (m12 + m21) / s;
  } else {
    const s = 2 * Math.sqrt(1 + m22 - m00 - m11);
    w = (m10 - m01) / s;
    x = (m02 + m20) / s;
    y = (m12 + m21) / s;
    z = 0.25 * s;
  }
  return quatNormalize([x, y, z, w]);
};

/**
 * Orientation that makes an object at `eye` look at `target` (its -Z axis points at
 * the target) with `up` as the reference up direction. Falls back to an alternative
 * up vector when the view direction is parallel to `up`, so it never returns NaN.
 */
export const quatLookAt = (eye: Vec3, target: Vec3, up: Vec3 = [0, 1, 0]): Quat => {
  const back = sub3(eye, target);
  if (length3(back) < 1e-12) return QUAT_IDENTITY;
  const b = normalize3(back);
  let r = cross3(up, b);
  if (length3(r) < 1e-9) {
    // Looking straight along up: pick a stable alternative.
    r = cross3(Math.abs(b[2]) < 0.9 ? [0, 0, 1] : [1, 0, 0], b);
  }
  r = normalize3(r);
  const u = cross3(b, r);
  return quatFromBasis(r, u, b);
};

/** Spherical linear interpolation along the shortest arc. */
export const quatSlerp = (a: Quat, b: Quat, t: number): Quat => {
  let cos = quatDot(a, b);
  let bx = b[0], by = b[1], bz = b[2], bw = b[3];
  if (cos < 0) {
    cos = -cos;
    bx = -bx; by = -by; bz = -bz; bw = -bw;
  }
  if (cos > 0.9995) {
    return quatNormalize([
      a[0] + (bx - a[0]) * t,
      a[1] + (by - a[1]) * t,
      a[2] + (bz - a[2]) * t,
      a[3] + (bw - a[3]) * t,
    ]);
  }
  const theta = Math.acos(Math.min(1, cos));
  const sin = Math.sin(theta);
  const wa = Math.sin((1 - t) * theta) / sin;
  const wb = Math.sin(t * theta) / sin;
  return [a[0] * wa + bx * wb, a[1] * wa + by * wb, a[2] * wa + bz * wb, a[3] * wa + bw * wb];
};

/** Angle in radians between two orientations (0..PI). */
export const quatAngle = (a: Quat, b: Quat): number => {
  const d = Math.min(1, Math.abs(quatDot(quatNormalize(a), quatNormalize(b))));
  return 2 * Math.acos(d);
};

export const quatForward = (q: Quat): Vec3 => quatRotate(q, [0, 0, -1]);
export const quatUp = (q: Quat): Vec3 => quatRotate(q, [0, 1, 0]);
export const quatRight = (q: Quat): Vec3 => quatRotate(q, [1, 0, 0]);

/**
 * Decomposes an orientation into yaw (around world Y), pitch (around local X) and roll
 * (around local Z), in radians, matching quatFromYawPitchRoll.
 */
export const quatToYawPitchRoll = (q: Quat): { yaw: number; pitch: number; roll: number } => {
  const f = quatForward(q);
  const yaw = Math.atan2(-f[0], -f[2]);
  const pitch = Math.asin(Math.max(-1, Math.min(1, f[1])));
  const noRoll = quatFromYawPitchRoll(yaw, pitch, 0);
  const rollQ = quatMultiply(quatConjugate(noRoll), q);
  const roll = 2 * Math.atan2(rollQ[2], rollQ[3]);
  return { yaw, pitch, roll: Math.atan2(Math.sin(roll), Math.cos(roll)) };
};

/** Weighted blend of several orientations (normalized linear blend with hemisphere fix). */
export const quatBlend = (quats: readonly Quat[], weights: readonly number[]): Quat => {
  if (quats.length === 0) return QUAT_IDENTITY;
  const ref = quats[0];
  let x = 0, y = 0, z = 0, w = 0;
  for (let i = 0; i < quats.length; i++) {
    const q = quats[i];
    const s = (quatDot(ref, q) < 0 ? -1 : 1) * (weights[i] ?? 0);
    x += q[0] * s; y += q[1] * s; z += q[2] * s; w += q[3] * s;
  }
  return quatNormalize([x, y, z, w]);
};

/** Quaternion logarithm of a unit quaternion (pure quaternion, w = 0). */
export const quatLog = (q: Quat): Quat => {
  const v = Math.hypot(q[0], q[1], q[2]);
  if (v < 1e-12) return [0, 0, 0, 0];
  const a = Math.atan2(v, q[3]) / v;
  return [q[0] * a, q[1] * a, q[2] * a, 0];
};

/** Exponential of a pure quaternion (inverse of quatLog). */
export const quatExp = (q: Quat): Quat => {
  const a = Math.hypot(q[0], q[1], q[2]);
  if (a < 1e-12) return QUAT_IDENTITY;
  const s = Math.sin(a) / a;
  return [q[0] * s, q[1] * s, q[2] * s, Math.cos(a)];
};

/** Flips each quaternion into the hemisphere of its predecessor so splines take short arcs. */
export const quatAlignHemispheres = (quats: readonly Quat[]): Quat[] => {
  const out: Quat[] = [];
  quats.forEach((q, i) => {
    const prev = out[i - 1];
    out.push(prev && quatDot(prev, q) < 0 ? [-q[0], -q[1], -q[2], -q[3]] : q);
  });
  return out;
};

/** Squad inner control point for key i (Shoemake). Endpoints use themselves as neighbours. */
export const quatSquadControl = (prev: Quat, cur: Quat, next: Quat): Quat => {
  const inv = quatConjugate(cur);
  const a = quatLog(quatMultiply(inv, next));
  const b = quatLog(quatMultiply(inv, prev));
  return quatNormalize(quatMultiply(cur, quatExp([-(a[0] + b[0]) / 4, -(a[1] + b[1]) / 4, -(a[2] + b[2]) / 4, 0])));
};

/**
 * Spherical cubic interpolation between q1 and q2 with inner controls s1, s2
 * (see quatSquadControl). Smooth (C1) across keys for evenly timed keys.
 */
export const quatSquad = (q1: Quat, q2: Quat, s1: Quat, s2: Quat, t: number): Quat =>
  quatSlerp(quatSlerp(q1, q2, t), quatSlerp(s1, s2, t), 2 * t * (1 - t));
